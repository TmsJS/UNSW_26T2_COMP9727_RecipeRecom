"""Load trained artifacts and rank recipes.

Serving pipeline (per request):
  1. dietary hard filter
  2. inverted-index candidate shortlist
  3. display coverage and IDF-weighted content score
  4. CF score for the top content matches only
  5. min-max normalised hybrid blend with adaptive alpha
  6. top-N cards
"""
import pickle
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import config
from .normalize import norm_ing_set
from .scoring import adaptive_alpha, calculate_match, minmax


_FILTER_TAGS = frozenset(
    {
        "australian",
        "chinese",
        "gluten-free",
        "greek",
        "high-protein",
        "indian",
        "italian",
        "japanese",
        "lebanese",
        "middle-eastern",
        "moroccan",
        "mexican",
        "spanish",
        "thai",
        "turkish",
        "vegan",
        "vegetables",
        "vegetarian",
    }
)


def _contains_avoided_ingredient(
    recipe_ingredient: str,
    avoided_ingredient: str,
) -> bool:
    return f" {avoided_ingredient} " in f" {recipe_ingredient} "


class Recommender:
    def __init__(self, recipes: pd.DataFrame, model: dict):
        self.svd = model["svd"]
        self.idf: Dict[str, float] = model["idf"]
        self.index: Dict[str, list] = model["inverted_index"]
        self.id_to_pop: Dict[int, float] = model["id_to_pop"]
        self.prior_pop: float = model["prior_pop"]
        self.user_counts: Dict[int, int] = model["user_rating_counts"]
        self.meta: dict = model.get("meta", {})

        self.df = recipes.set_index("id", drop=False)

        # Cache sets because candidate scoring performs repeated intersections.
        self.ing_sets = {
            int(rid): frozenset(ings)
            for rid, ings in zip(recipes["id"], recipes["ingredients"])
        }

        # Tag filtering keeps vegan recipes in the vegetarian result set.
        ids = recipes["id"].astype(int)
        tag_ids = {tag: set() for tag in _FILTER_TAGS}
        for recipe_id, tags in zip(ids, recipes["tags"]):
            for tag in set(tags) & _FILTER_TAGS:
                tag_ids[tag].add(int(recipe_id))
        self.tag_ids = {
            tag: frozenset(recipe_ids) for tag, recipe_ids in tag_ids.items()
        }

        all_ids = frozenset(int(r) for r in ids)
        omnivore = frozenset(
            int(r) for r, c in zip(ids, recipes["category"]) if c == "non-vegetarian"
        )
        self.diet_ids = {
            "all": all_ids,
            "vegetarian": self.tag_ids["vegetarian"],
            "vegan": self.tag_ids["vegan"],
            "gluten-free": self.tag_ids["gluten-free"],
            "omnivore": omnivore,
            "non-vegetarian": omnivore,  # alias
        }

        self.minutes = {
            int(recipe_id): int(minutes)
            for recipe_id, minutes in zip(ids, recipes["minutes"])
        }

        # Exclude trivially short recipes (see config.MIN_INGREDIENTS).
        self.eligible_ids = frozenset(
            int(r) for r, n in zip(ids, recipes["n_ingredients"])
            if n >= config.MIN_INGREDIENTS
        )

    @classmethod
    def load(cls, artifact_dir: Optional[Path] = None) -> "Recommender":
        d = Path(artifact_dir or config.ARTIFACT_DIR)
        recipes_path, model_path = d / "recipes.parquet", d / "model.pkl"
        if not recipes_path.exists() or not model_path.exists():
            raise FileNotFoundError(
                f"Artifacts missing in {d}. Run `python train.py` first."
            )
        recipes = pd.read_parquet(recipes_path)
        with open(model_path, "rb") as fh:
            model = pickle.load(fh)
        return cls(recipes, model)

    def _candidates(
        self,
        user_set: set,
        diet: str,
        maximum_minutes: Optional[int] = None,
        avoided_ingredients: Optional[set] = None,
        any_tags: Optional[List[str]] = None,
        required_tags: Optional[List[str]] = None,
    ) -> set:
        """Shortlist recipes worth scoring, via the inverted index.

        Ingredients are processed from highest to lowest IDF to avoid filling
        the shortlist with recipes matched only by pantry staples.
        """
        allowed = self.diet_ids[diet] & self.eligible_ids
        has_extra_filters = any(
            (
                maximum_minutes is not None,
                bool(avoided_ingredients),
                bool(any_tags),
                bool(required_tags),
            )
        )

        if has_extra_filters:
            allowed = set(allowed)

            if maximum_minutes is not None:
                allowed = {
                    recipe_id
                    for recipe_id in allowed
                    if self.minutes[recipe_id] <= maximum_minutes
                }

            for tag in required_tags or []:
                allowed &= self.tag_ids.get(tag, frozenset())

            if any_tags:
                tagged_ids: set = set()
                for tag in any_tags:
                    tagged_ids.update(self.tag_ids.get(tag, frozenset()))
                allowed &= tagged_ids

            if avoided_ingredients:
                for recipe_ingredient, postings in self.index.items():
                    if any(
                        _contains_avoided_ingredient(
                            recipe_ingredient,
                            avoided_ingredient,
                        )
                        for avoided_ingredient in avoided_ingredients
                    ):
                        allowed.difference_update(postings)

            if not allowed:
                return set()

        ranked = sorted(user_set, key=lambda i: self.idf.get(i, 0.0), reverse=True)
        cands: set = set()
        for ing in ranked:
            postings = self.index.get(ing)
            if not postings:
                continue

            if has_extra_filters:
                for recipe_id in postings:
                    if recipe_id in allowed:
                        cands.add(recipe_id)
                        if len(cands) >= config.CANDIDATE_CAP:
                            break
            else:
                cands.update(postings)

            if len(cands) >= config.CANDIDATE_CAP:
                break

        # Return an empty result when nothing matches; do not substitute
        # unrelated popular recipes.
        return cands & allowed

    def _cf_score(self, user_id: int, recipe_id: int) -> float:
        """CF score in rating units (0-5).

        A recipe the CF model has never seen falls back to a popularity /
        exploration prior mapped onto the rating scale.
        """
        try:
            self.svd.trainset.to_inner_iid(recipe_id)  # raises if item unknown
            return float(self.svd.predict(user_id, recipe_id).est)
        except (ValueError, AttributeError):
            return 1.0 + 4.0 * self.id_to_pop.get(recipe_id, self.prior_pop)

    # Match the labels in frontend/src/types/recipe.ts.
    _DIET_LABEL = {
        "vegan": "Vegan",
        "vegetarian": "Vegetarian",
        "non-vegetarian": "Non-Vegetarian",
    }

    def _card(
        self,
        row: tuple,
        *,
        content_score: float,
        cf_score: Optional[float],
        hybrid_score: float,
        alpha: float,
        history_count: int,
        personalized: bool,
    ) -> dict:
        """Build one recipe card.

        Diagnostic scores support tests and the demo but are not exposed by the
        public API schema.
        """
        rid, coverage, _content, matched, missing = row
        r = self.df.loc[rid]
        return {
            "recipe_id": int(rid),
            "name": r["name"],
            "diet": self._DIET_LABEL.get(r["category"], "Non-Vegetarian"),
            "match_pct": round(coverage * 100, 1),
            "matched": matched,
            "missing": missing,
            "n_ingredients": int(r["n_ingredients"]),
            "ingredients": list(r["ingredients"]),
            "calories": float(r["calories"]),
            "minutes": int(r["minutes"]),
            "steps": list(r["steps"]),
            # `score` is retained as an alias for existing callers.
            "score": round(float(hybrid_score), 4),
            "content_score": round(float(content_score), 4),
            # None distinguishes skipped CF from a valid score of zero.
            "cf_score": None if cf_score is None else round(float(cf_score), 4),
            "hybrid_score": round(float(hybrid_score), 4),
            "alpha": round(float(alpha), 2),
            "history_count": int(history_count),
            "personalized": bool(personalized),
        }

    def recommend(
        self,
        ingredients: List[str],
        diet: str = "all",
        user_id: Optional[int] = None,
        top_n: Optional[int] = None,
        maximum_minutes: Optional[int] = None,
        avoided_ingredients: Optional[List[str]] = None,
        any_tags: Optional[List[str]] = None,
        required_tags: Optional[List[str]] = None,
    ) -> List[dict]:
        """Return the top-N recipe cards for a fridge query.

        Raises ValueError for an unknown diet instead of weakening the filter.
        """
        if diet not in self.diet_ids:
            raise ValueError(
                f"unknown diet {diet!r}; expected one of {sorted(self.diet_ids)}"
            )
        top_n = config.TOP_N if top_n is None else top_n
        if (
            not isinstance(top_n, int)
            or isinstance(top_n, bool)
            or not 1 <= top_n <= 20
        ):
            raise ValueError("top_n must be an integer between 1 and 20")

        user_set = norm_ing_set(ingredients)
        if not user_set:
            return []

        avoided_set = norm_ing_set(avoided_ingredients or [])
        cand_ids = self._candidates(
            user_set,
            diet,
            maximum_minutes=maximum_minutes,
            avoided_ingredients=avoided_set,
            any_tags=any_tags,
            required_tags=required_tags,
        )
        if not cand_ids:
            return []

        rows = []
        for rid in cand_ids:
            ings = self.ing_sets.get(rid)
            if not ings:
                continue
            coverage, content, matched, missing = calculate_match(user_set, ings, self.idf)
            if content <= 0.0:
                continue
            rows.append((rid, coverage, content, matched, missing))

        if not rows:
            return []

        # Limit the more expensive CF calls to the content shortlist.
        rows.sort(key=lambda r: r[2], reverse=True)
        rows = rows[: config.CF_SHORTLIST]

        n_hist = 0 if user_id is None else int(self.user_counts.get(user_id, 0))
        alpha = adaptive_alpha(n_hist)

        content_norm = minmax([r[2] for r in rows])

        # Users absent from the artifact stay on the content-only path.
        personalized = n_hist > 0 and alpha < 1.0
        if personalized:
            cf_norm = minmax([self._cf_score(user_id, r[0]) for r in rows])
            scores = alpha * content_norm + (1.0 - alpha) * cf_norm
        else:
            cf_norm = None
            scores = content_norm  # cold start: pure ingredient matching

        order = np.argsort(-scores)[:top_n]
        return [
            self._card(
                rows[i],
                content_score=content_norm[i],
                cf_score=None if cf_norm is None else cf_norm[i],
                hybrid_score=scores[i],
                alpha=alpha,
                history_count=n_hist,
                personalized=personalized,
            )
            for i in order
        ]
