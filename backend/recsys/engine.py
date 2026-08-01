"""The Recommender: loads trained artifacts and answers queries.

Serving pipeline (per request):
  1. knowledge-based dietary hard filter   (disallowed recipes removed, not ranked down)
  2. candidate shortlist via inverted index (avoid scanning all ~218k recipes)
  3. content match: coverage (display) + IDF-weighted (ranking)
  4. CF score for the top content matches only
  5. hybrid blend with adaptive alpha, min-max normalised
  6. top N cards
"""
import pickle
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import config
from .normalize import norm_ing_set
from .scoring import adaptive_alpha, calculate_match, minmax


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

        # Pre-materialise ingredient sets: set intersection per candidate is the
        # hot path, and rebuilding sets from parquet arrays per request is slow.
        self.ing_sets = {
            int(rid): frozenset(ings)
            for rid, ings in zip(recipes["id"], recipes["ingredients"])
        }

        # Pre-compute id sets so the hard filters are O(1) set intersections.
        # NOTE: vegan recipes also carry the 'vegetarian' tag in this dataset, so
        # filtering by tag (not by the single-valued category) correctly makes
        # vegan a subset of vegetarian.
        ids = recipes["id"].astype(int)
        tag_pairs = list(zip(ids, recipes["tags"]))

        def ids_with_tag(tag: str) -> frozenset:
            return frozenset(int(r) for r, tags in tag_pairs if tag in set(tags))

        all_ids = frozenset(int(r) for r in ids)
        omnivore = frozenset(
            int(r) for r, c in zip(ids, recipes["category"]) if c == "non-vegetarian"
        )
        self.diet_ids = {
            "all": all_ids,
            "vegetarian": ids_with_tag("vegetarian"),
            "vegan": ids_with_tag("vegan"),
            "gluten-free": ids_with_tag("gluten-free"),
            "omnivore": omnivore,
            "non-vegetarian": omnivore,  # alias
        }

        # Exclude trivially short recipes (see config.MIN_INGREDIENTS).
        self.eligible_ids = frozenset(
            int(r) for r, n in zip(ids, recipes["n_ingredients"])
            if n >= config.MIN_INGREDIENTS
        )

    # ------------------------------------------------------------------ load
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

    # ------------------------------------------------------------ internals
    def _candidates(self, user_set: set, diet: str) -> set:
        """Shortlist recipes worth scoring, via the inverted index.

        We walk the user's ingredients from RAREST to most common (by IDF).
        Starting with 'salt' would pull in most of the catalogue and defeat the
        purpose; starting with 'sumac' pulls a precise, useful set.
        """
        allowed = self.diet_ids[diet] & self.eligible_ids

        ranked = sorted(user_set, key=lambda i: self.idf.get(i, 0.0), reverse=True)
        cands: set = set()
        for ing in ranked:
            postings = self.index.get(ing)
            if not postings:
                continue
            cands.update(postings)
            if len(cands) >= config.CANDIDATE_CAP:
                break

        # An empty result here means no recipe in this diet shares ANY of the
        # user's ingredients (typo, or an ingredient not in the 13k vocabulary).
        # We deliberately do NOT fall back to popular recipes: every candidate
        # would score 0% match, and showing unrelated recipes on a "cook what I
        # have" screen is worse than an honest empty state. The API returns
        # count=0 so the frontend can prompt for different ingredients.
        return cands & allowed

    def _cf_score(self, user_id: int, recipe_id: int) -> float:
        """CF score in rating units (0-5).

        A recipe the CF model has never seen falls back to a popularity /
        exploration prior mapped onto the rating scale, so brand-new recipes are
        not permanently buried behind established ones (design 1.3).
        """
        try:
            self.svd.trainset.to_inner_iid(recipe_id)  # raises if item unknown
            return float(self.svd.predict(user_id, recipe_id).est)
        except (ValueError, AttributeError):
            return 1.0 + 4.0 * self.id_to_pop.get(recipe_id, self.prior_pop)

    # Internal category -> the exact casing the frontend's Recipe type expects
    # (src/types/recipe.ts), so the UI adapter doesn't have to remap it.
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

        The diagnostic keys (content_score, cf_score, hybrid_score,
        history_count, personalized) exist so the demo and tests can prove which
        ranking path ran. They are internal: the API schema does not expose them.
        Values are plain Python scalars so the cards stay JSON-serialisable.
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
            # `score` is the historical name for the final ranking score; kept
            # so existing callers keep working. `hybrid_score` is the same value.
            "score": round(float(hybrid_score), 4),
            "content_score": round(float(content_score), 4),
            # None (not 0.0) when CF never ran -- 0.0 would read as "CF scored
            # this recipe lowest", which is a different claim entirely.
            "cf_score": None if cf_score is None else round(float(cf_score), 4),
            "hybrid_score": round(float(hybrid_score), 4),
            "alpha": round(float(alpha), 2),
            "history_count": int(history_count),
            "personalized": bool(personalized),
        }

    # -------------------------------------------------------------- public
    def recommend(
        self,
        ingredients: List[str],
        diet: str = "all",
        user_id: Optional[int] = None,
        top_n: Optional[int] = None,
    ) -> List[dict]:
        """Return the top-N recipe cards for a fridge query.

        Raises ValueError for an unknown `diet` -- silently treating a typo as
        "all" would serve disallowed recipes to someone with a dietary need.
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

        cand_ids = self._candidates(user_set, diet)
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

        # CF is the expensive part -- only score the best content matches.
        rows.sort(key=lambda r: r[2], reverse=True)
        rows = rows[: config.CF_SHORTLIST]

        n_hist = 0 if user_id is None else int(self.user_counts.get(user_id, 0))
        alpha = adaptive_alpha(n_hist)

        content_norm = minmax([r[2] for r in rows])

        # CF only runs for a user the trained artifact actually knows. A guest,
        # or a user whose ratings have not been retrained in yet, gets alpha 1.0
        # and never reaches the SVD model at all.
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
