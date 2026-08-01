"""Cold-start vs personalized ranking, without loading the real artifacts.

Everything here is a hand-built in-memory catalogue and a fake SVD, so the tests
run in milliseconds and assert the *mechanism*: a guest never reaches the
collaborative model, a user the artifact knows does, and the two can end up with
different orderings for the same query.
"""

import pandas as pd
import pytest

from recsys import config
from recsys.engine import Recommender
from recsys.scoring import adaptive_alpha

KNOWN_USER = config.MODEL_USER_ID_OFFSET + 910001
KNOWN_USER_HISTORY = 20

# Four recipes sharing the same query ingredients, so ranking (not filtering) is
# what the assertions are about. Each has >= config.MIN_INGREDIENTS ingredients.
RECIPES = [
    {
        "id": 1,
        "name": "tomato bean stew",
        "ingredients": ["bean", "garlic", "olive oil", "onion", "tomato"],
        "tags": ["vegetarian", "vegan"],
        "category": "vegan",
    },
    {
        "id": 2,
        "name": "garlic rice pilaf",
        "ingredients": ["butter", "garlic", "onion", "rice", "stock"],
        "tags": ["vegetarian"],
        "category": "vegetarian",
    },
    {
        "id": 3,
        "name": "beef and tomato skillet",
        "ingredients": ["beef", "garlic", "onion", "pepper", "tomato"],
        "tags": [],
        "category": "non-vegetarian",
    },
    {
        "id": 4,
        "name": "chicken rice bowl",
        "ingredients": ["chicken", "garlic", "onion", "rice", "soy sauce"],
        "tags": [],
        "category": "non-vegetarian",
    },
]

QUERY = ["tomato", "onion", "garlic", "rice", "bean"]

# CF estimates chosen so the collaborative signal disagrees with the content
# ordering: this persona is pushed towards the meat dishes.
CF_ESTIMATES = {1: 1.0, 2: 1.5, 3: 5.0, 4: 4.5}


class FakeTrainset:
    def __init__(self, known_ids: set[int]) -> None:
        self.known_ids = known_ids

    def to_inner_iid(self, recipe_id: int) -> int:
        if recipe_id not in self.known_ids:
            raise ValueError(f"unknown item {recipe_id}")
        return recipe_id


class FakePrediction:
    def __init__(self, est: float) -> None:
        self.est = est


class FakeSVD:
    """Records every predict() call so tests can prove CF ran (or did not)."""

    def __init__(self, estimates: dict[int, float]) -> None:
        self.estimates = estimates
        self.trainset = FakeTrainset(set(estimates))
        self.calls: list[tuple[int, int]] = []

    def predict(self, user_id: int, recipe_id: int) -> FakePrediction:
        self.calls.append((user_id, recipe_id))
        return FakePrediction(self.estimates[recipe_id])


def _recipes_frame() -> pd.DataFrame:
    rows = []
    for recipe in RECIPES:
        rows.append(
            {
                "id": recipe["id"],
                "name": recipe["name"],
                "minutes": 30,
                "tags": recipe["tags"],
                "steps": ["step one", "step two"],
                "ingredients": recipe["ingredients"],
                "n_ingredients": len(recipe["ingredients"]),
                "category": recipe["category"],
                "calories": 400.0,
                "popularity_score": 0.5,
            }
        )
    return pd.DataFrame(rows)


def _idf() -> dict[str, float]:
    # Distinctive ingredients score higher than staples, as in the real artifact.
    return {
        "bean": 3.0, "beef": 3.0, "butter": 0.5, "chicken": 3.0, "garlic": 1.0,
        "olive oil": 1.0, "onion": 1.0, "pepper": 1.0, "rice": 2.0,
        "soy sauce": 2.5, "stock": 2.0, "tomato": 2.0,
    }


def _inverted_index() -> dict[str, list[int]]:
    index: dict[str, list[int]] = {}
    for recipe in RECIPES:
        for ingredient in recipe["ingredients"]:
            index.setdefault(ingredient, []).append(recipe["id"])
    return index


@pytest.fixture
def svd() -> FakeSVD:
    return FakeSVD(CF_ESTIMATES)


@pytest.fixture
def recommender(svd: FakeSVD) -> Recommender:
    model = {
        "svd": svd,
        "idf": _idf(),
        "inverted_index": _inverted_index(),
        "id_to_pop": {r["id"]: 0.5 for r in RECIPES},
        "prior_pop": 0.5,
        "user_rating_counts": {KNOWN_USER: KNOWN_USER_HISTORY},
        "meta": {"pipeline_version": "test", "n_app_users": 1},
    }
    return Recommender(_recipes_frame(), model)


# ------------------------------------------------------------------- guest
def test_guest_request_is_content_only_and_never_calls_svd(
    recommender: Recommender, svd: FakeSVD
) -> None:
    cards = recommender.recommend(QUERY, diet="all", user_id=None, top_n=4)

    assert cards
    assert svd.calls == []
    for card in cards:
        assert card["alpha"] == 1.0
        assert card["personalized"] is False
        assert card["cf_score"] is None
        assert card["history_count"] == 0
        assert card["score"] == card["hybrid_score"]


def test_unknown_user_is_treated_as_cold_start(
    recommender: Recommender, svd: FakeSVD
) -> None:
    # A user who has rated in the app but has not been retrained into the
    # artifact yet is indistinguishable from a guest, by design.
    cards = recommender.recommend(QUERY, diet="all", user_id=999, top_n=4)

    assert svd.calls == []
    assert all(card["personalized"] is False for card in cards)
    assert all(card["cf_score"] is None for card in cards)


# ------------------------------------------------------------- known user
def test_known_user_request_blends_collaborative_scores(
    recommender: Recommender, svd: FakeSVD
) -> None:
    cards = recommender.recommend(QUERY, diet="all", user_id=KNOWN_USER, top_n=4)

    assert cards
    assert svd.calls, "SVD should have been consulted for a trained user"
    assert {call[0] for call in svd.calls} == {KNOWN_USER}

    expected_alpha = round(adaptive_alpha(KNOWN_USER_HISTORY), 2)
    for card in cards:
        assert card["alpha"] == expected_alpha
        assert card["alpha"] < 1.0
        assert card["personalized"] is True
        assert card["cf_score"] is not None
        assert card["history_count"] == KNOWN_USER_HISTORY


def test_personalized_ranking_differs_from_guest_ranking(
    recommender: Recommender,
) -> None:
    guest = recommender.recommend(QUERY, diet="all", user_id=None, top_n=4)
    known = recommender.recommend(QUERY, diet="all", user_id=KNOWN_USER, top_n=4)

    guest_order = [card["recipe_id"] for card in guest]
    known_order = [card["recipe_id"] for card in known]
    assert guest_order != known_order


def test_hybrid_score_matches_the_documented_blend(
    recommender: Recommender,
) -> None:
    cards = recommender.recommend(QUERY, diet="all", user_id=KNOWN_USER, top_n=4)
    alpha = adaptive_alpha(KNOWN_USER_HISTORY)

    for card in cards:
        expected = alpha * card["content_score"] + (1.0 - alpha) * card["cf_score"]
        assert card["hybrid_score"] == pytest.approx(expected, abs=1e-3)


# ------------------------------------------------------------- invariants
@pytest.mark.parametrize("user_id", [None, KNOWN_USER])
def test_every_recommendation_shares_a_requested_ingredient(
    recommender: Recommender, user_id: int | None
) -> None:
    cards = recommender.recommend(QUERY, diet="all", user_id=user_id, top_n=4)

    assert cards
    for card in cards:
        assert set(card["ingredients"]) & set(QUERY)
        assert card["matched"]


def test_diagnostics_are_plain_json_types(recommender: Recommender) -> None:
    import json

    cards = recommender.recommend(QUERY, diet="all", user_id=KNOWN_USER, top_n=4)
    diagnostics = [
        {
            key: card[key]
            for key in (
                "content_score", "cf_score", "hybrid_score",
                "alpha", "history_count", "personalized",
            )
        }
        for card in cards
    ]
    assert json.loads(json.dumps(diagnostics)) == diagnostics


@pytest.mark.parametrize("top_n", [0, -1, 21, True, 2.5])
def test_invalid_top_n_is_rejected(
    recommender: Recommender, top_n: object
) -> None:
    with pytest.raises(ValueError, match="between 1 and 20"):
        recommender.recommend(QUERY, diet="all", user_id=None, top_n=top_n)
