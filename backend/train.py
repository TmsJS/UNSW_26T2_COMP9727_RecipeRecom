#!/usr/bin/env python3
"""Offline training pipeline: raw CSVs -> serving artifacts.

Run once at deploy, then again whenever feedback accumulates (the Kaggle data
is static and this script is seeded, so without new feedback a rerun produces
identical artifacts -- see HANDOFF.md "When to retrain"):

    python train.py

Reads   : data/RAW_recipes.csv, data/RAW_interactions.csv, data/feedback.jsonl
Writes  : artifacts/recipes.parquet, artifacts/model.pkl

This mirrors the validated notebook pipeline (Recipe_v3.ipynb) exactly. Do not
"improve" the cleaning steps casually -- the offline evaluation numbers were
measured against these choices.
"""
import ast
import json
import logging
import math
import pickle
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

import pandas as pd

from recsys import config
from recsys.normalize import ensure_nltk, norm_ing

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s")
log = logging.getLogger("train")


def get_category(tags) -> str:
    """Single-valued dietary category. Vegan is checked first (it implies vegetarian)."""
    if "vegan" in tags:
        return "vegan"
    if "vegetarian" in tags:
        return "vegetarian"
    return "non-vegetarian"


def load_recipes() -> pd.DataFrame:
    log.info("reading %s", config.RECIPES_CSV)
    recipes = pd.read_csv(config.RECIPES_CSV)

    # These columns are stored as strings that LOOK like lists.
    # Parsing them here means the API never has to deal with that.
    for col in ("ingredients", "tags", "nutrition", "steps"):
        recipes[col] = recipes[col].apply(ast.literal_eval)

    log.info("normalising ingredients (%d recipes)", len(recipes))
    recipes["ingredients"] = recipes["ingredients"].apply(
        lambda lst: sorted({n for n in (norm_ing(i) for i in lst) if n})
    )
    recipes["category"] = recipes["tags"].apply(get_category)

    # --- cleaning (identical to the notebook) ---
    recipes = recipes.drop_duplicates(subset=["name"]).dropna(subset=["name"])
    recipes = recipes[
        (recipes["minutes"] > 0) & (recipes["minutes"] <= config.MAX_MINUTES)
    ]
    recipes["calories"] = recipes["nutrition"].apply(lambda x: x[0])
    recipes = recipes[
        (recipes["calories"] > 0) & (recipes["calories"] <= config.MAX_CALORIES)
    ]

    # Recount after normalisation (it dedupes within a recipe, so the original
    # n_ingredients column can be stale).
    recipes["n_ingredients"] = recipes["ingredients"].apply(len)

    log.info("clean recipe catalogue: %d", len(recipes))
    return recipes.reset_index(drop=True)


def load_interactions() -> pd.DataFrame:
    log.info("reading %s", config.INTERACTIONS_CSV)
    interactions = pd.read_csv(
        config.INTERACTIONS_CSV, usecols=["user_id", "recipe_id", "date", "rating"]
    )

    # Fold in ratings collected from our own users. This is what makes the
    # retrain worth running at all.
    if config.FEEDBACK_PATH.exists():
        rows = []
        with open(config.FEEDBACK_PATH) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if ev.get("rating") is None:
                    continue  # thumbs-only events carry no numeric rating
                rows.append(
                    {
                        "user_id": ev["user_id"],
                        "recipe_id": ev["recipe_id"],
                        "date": ev.get("date", ""),
                        "rating": ev["rating"],
                    }
                )
        if rows:
            log.info("folding in %d feedback ratings", len(rows))
            interactions = pd.concat(
                [interactions, pd.DataFrame(rows)], ignore_index=True
            )

    log.info("interactions: %d", len(interactions))
    return interactions


def build_popularity(recipes: pd.DataFrame, interactions: pd.DataFrame) -> pd.DataFrame:
    """Bayesian-shrunk popularity so a single 5-star rating doesn't top the chart."""
    pop = (
        interactions.groupby("recipe_id")
        .agg(avg_rating=("rating", "mean"), rating_count=("rating", "count"))
        .reset_index()
    )
    C = pop["rating_count"].quantile(0.50)   # prior strength
    m = pop["avg_rating"].mean()             # global mean rating
    pop["bayes"] = (pop["rating_count"] * pop["avg_rating"] + C * m) / (
        pop["rating_count"] + C
    )

    lo, hi = pop["bayes"].min(), pop["bayes"].max()
    pop["popularity_score"] = (pop["bayes"] - lo) / (hi - lo) if hi > lo else 0.5

    recipes = recipes.merge(
        pop[["recipe_id", "popularity_score"]],
        left_on="id",
        right_on="recipe_id",
        how="left",
    ).drop(columns=["recipe_id"])

    prior = recipes["popularity_score"].median()
    recipes["popularity_score"] = recipes["popularity_score"].fillna(prior)
    return recipes


def build_idf(recipes: pd.DataFrame) -> dict:
    """Inverse document frequency: pantry staples (salt, butter) score near zero."""
    n = len(recipes)
    doc_freq = Counter()
    for ings in recipes["ingredients"]:
        doc_freq.update(set(ings))
    return {ing: math.log(n / (1 + c)) for ing, c in doc_freq.items()}


def build_inverted_index(recipes: pd.DataFrame) -> dict:
    """ingredient -> [recipe_id, ...]  (the thing that makes serving fast)."""
    index = defaultdict(list)
    for rid, ings in zip(recipes["id"], recipes["ingredients"]):
        for ing in set(ings):
            index[ing].append(int(rid))
    return dict(index)


def train_svd(interactions: pd.DataFrame):
    from surprise import SVD, Dataset, Reader

    log.info("training SVD on %d ratings", len(interactions))
    reader = Reader(rating_scale=(0, 5))
    trainset = Dataset.load_from_df(
        interactions[["user_id", "recipe_id", "rating"]], reader
    ).build_full_trainset()

    svd = SVD(
        n_factors=config.SVD_FACTORS,
        reg_all=config.SVD_REG,
        n_epochs=config.SVD_EPOCHS,
        random_state=config.SVD_SEED,
    )
    svd.fit(trainset)
    return svd


def main() -> int:
    ensure_nltk()

    for path in (config.RECIPES_CSV, config.INTERACTIONS_CSV):
        if not path.exists():
            log.error(
                "missing input %s\nDownload the Kaggle dataset into %s:\n"
                "  kaggle datasets download -d shuyangli94/food-com-recipes-and-user-interactions\n"
                "  unzip -o food-com-recipes-and-user-interactions.zip -d %s",
                path, config.DATA_DIR, config.DATA_DIR,
            )
            return 1

    recipes = load_recipes()
    interactions = load_interactions()

    recipes = build_popularity(recipes, interactions)
    idf = build_idf(recipes)
    index = build_inverted_index(recipes)
    svd = train_svd(interactions)

    config.ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    keep = [
        "id", "name", "minutes", "tags", "steps", "ingredients",
        "n_ingredients", "category", "calories", "popularity_score",
    ]
    recipes_out = config.ARTIFACT_DIR / "recipes.parquet"
    recipes[keep].to_parquet(recipes_out, index=False)
    log.info("wrote %s (%d recipes)", recipes_out, len(recipes))

    model = {
        "svd": svd,
        "idf": idf,
        "inverted_index": index,
        "id_to_pop": {
            int(r): float(p)
            for r, p in zip(recipes["id"], recipes["popularity_score"])
        },
        "prior_pop": float(recipes["popularity_score"].median()),
        "user_rating_counts": interactions.groupby("user_id").size().to_dict(),
        "meta": {
            "built_at": datetime.now(timezone.utc).isoformat(),
            "n_recipes": int(len(recipes)),
            "n_interactions": int(len(interactions)),
            "n_ingredients_vocab": len(idf),
        },
    }
    model_out = config.ARTIFACT_DIR / "model.pkl"
    with open(model_out, "wb") as fh:
        pickle.dump(model, fh, protocol=pickle.HIGHEST_PROTOCOL)
    log.info("wrote %s", model_out)
    log.info("done: %s", model["meta"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
