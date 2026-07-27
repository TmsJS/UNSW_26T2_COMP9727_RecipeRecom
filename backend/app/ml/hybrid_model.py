"""STUB for the ML teammate.

Purpose
-------
Implement the hybrid recommendation model described in the design doc
(section 3.1):

    Hybrid Score = alpha * Content Score + (1 - alpha) * Collaborative Score

This module should NOT depend on FastAPI/HTTP concepts - it's a plain
Python module so it can be trained/tested offline (e.g. in a notebook) and
then wired into `app/services/recommender.py`, which is the only place
that should import from this module for use in the API.

Content Score
--------------
Already implemented as a working baseline in
`app/services/recommender.py::content_based_score` (Jaccard-similarity-style
ingredient overlap). Feel free to replace/extend it, e.g. with:
  - TF-IDF over ingredient text + cosine similarity
  - accounting for `tags`/dietary metadata

Collaborative Score
--------------------
To be implemented here using the Food.com interactions dataset (or the
in-app `ratings` table once it has enough data):
  1. Build a user-item interaction matrix (users x recipes, values = ratings).
  2. Fit an SVD model (e.g. via `scikit-learn` TruncatedSVD, or the
     `surprise` library's SVD - see requirements.txt, you may need to add
     these deps) to learn latent factors.
  3. Predict a rating/score for (user, recipe) pairs the user hasn't rated.

Suggested signatures to implement below - `app/services/recommender.py`
will call `predict_collaborative_score` when composing the hybrid score,
falling back to 0 (i.e. pure content-based) if this returns None (e.g. for
a cold-start / guest user with no ratings yet, per design doc section 1.4).
"""

from __future__ import annotations


class CollaborativeModel:
    """Wraps a trained collaborative-filtering model (e.g. SVD).

    The recommender service holds a singleton instance of this class. Until
    `train()` has been called with real data, `predict()` should return
    None for every input so the hybrid score gracefully degrades to
    content-based-only (handles the cold-start case from design doc 1.4).
    """

    def __init__(self) -> None:
        self._is_trained = False
        # TODO(ml): store trained model/matrices here, e.g.
        # self.user_factors = None
        # self.item_factors = None
        # self.user_id_to_index = {}
        # self.recipe_id_to_index = {}

    def train(self, interactions: list[tuple[int, int, float]]) -> None:
        """Train the collaborative model.

        Args:
            interactions: list of (user_id, recipe_id, rating) tuples,
                typically the contents of the `ratings` table (see
                app/models/rating.py) and/or the Food.com interactions CSV
                loaded via data_loader.py.
        """
        raise NotImplementedError("TODO(ml): implement SVD training")

    def predict(self, user_id: int, recipe_id: int) -> float | None:
        """Predict a 0-1 normalized collaborative score for (user, recipe).

        Return None if the model isn't trained yet or the user/recipe is
        unknown to the model (cold start) - the caller will treat this as
        "no collaborative signal available".
        """
        if not self._is_trained:
            return None
        raise NotImplementedError("TODO(ml): implement SVD prediction")


# Singleton used by app/services/recommender.py. Training this (calling
# .train(...)) is intentionally left as a manual/offline step (e.g. a
# script or startup hook) for the ML teammate to wire up.
collaborative_model = CollaborativeModel()
