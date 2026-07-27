# ML Integration Guide

This folder is where the hybrid recommender (content-based + collaborative
filtering) described in the project design doc gets implemented. The rest
of the backend is already wired up to call into this code through a single
seam: `app/services/recommender.py`.

## What's already done for you

- **Database tables** you'll load data into / read from:
  - `app/models/recipe.py` — `Recipe` table (id, name, ingredients, instructions, calories, cooking_time, diet, tags)
  - `app/models/rating.py` — `Rating` table (user_id, recipe_id, rating 1-5, review) — this is the live, in-app user-item interaction data.
- **A working content-based baseline** in `app/services/recommender.py`
  (`content_based_score`) using ingredient-overlap (Jaccard-style similarity),
  so the `/api/recipes/recommendations` endpoint already returns sensible
  results today, even before your model is plugged in.
- **Stub files with exact expected signatures**:
  - `data_loader.py` — load the Food.com Kaggle CSVs into `Recipe` (and optionally use interactions for training).
  - `hybrid_model.py` — `CollaborativeModel.train()` / `.predict()`, plus a
    module-level `collaborative_model` singleton.

## What you need to do

1. **Data loading** (`data_loader.py`):
   - Implement `load_recipes_from_csv(...)` to populate the `recipes` table
     from the Food.com `RAW_recipes.csv` (clean/normalize ingredients,
     derive `diet` from tags, per design doc section 2.2).
   - Decide how to source training interactions for the collaborative model
     — either via `load_interactions_from_csv(...)` or by loading the raw
     Kaggle interactions CSV directly with pandas inside your training
     script (recommended, since Kaggle user ids won't match our users).

2. **Collaborative model** (`hybrid_model.py`):
   - Implement `CollaborativeModel.train(interactions)` — build a user-item
     matrix and fit SVD (e.g. `scikit-learn.decomposition.TruncatedSVD` or
     the `surprise` package — add whichever you use to `requirements.txt`).
   - Implement `CollaborativeModel.predict(user_id, recipe_id) -> float | None`
     returning a 0–1 normalized score, or `None` for cold-start / unknown users
     (see design doc section 1.4 — cold start falls back to content-based only).
   - Populate the module-level `collaborative_model` singleton, or provide a
     loader function that `app/services/recommender.py` can call at startup
     to load a persisted trained model (e.g. a pickle file).

3. **Wire it into the hybrid score** in `app/services/recommender.py`:
   - Find `HybridRecommender.recommend(...)`.
   - It already computes `content_score` for every candidate recipe.
   - Replace the `collaborative_score = 0.0  # TODO(ml)` line with a real
     call to `collaborative_model.predict(user_id, recipe.id)`, falling back
     to `0.0` (or re-weighting alpha) when it returns `None`.
   - The alpha weighting (`Hybrid Score = alpha * content + (1 - alpha) * collab`)
     is already implemented — default `alpha=0.5` per the design doc, tune
     as needed during evaluation.

4. **Evaluation** (design doc section 4.1): Precision@5 / Recall@5 / NDCG@5
   — this is intentionally left out of the API/backend; do this as an
   offline notebook/script against a held-out split of the Kaggle dataset.

## Where NOT to make changes

- Please don't change the request/response shapes in
  `app/schemas/recipe.py` or the route in `app/api/recipes.py` — the
  frontend depends on that exact contract. If you need extra fields
  internally, add them to the `Recipe` model/DB, not the API response,
  unless we agree on a contract change together.
