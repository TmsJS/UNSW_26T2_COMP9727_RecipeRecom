"""Pins the settled scoring maths (HANDOFF: "treat the scoring as settled").

Pure functions only -- no dataset, no artifacts, no NLTK download needed.
Run from backend/:  python -m pytest

If one of these fails, either the scoring changed by accident (revert it) or it
changed deliberately with new evidence (update the pinned values AND the offline
evaluation the HANDOFF cites).
"""
import numpy as np
import pytest

from recsys import config
from recsys.scoring import adaptive_alpha, calculate_match, minmax

# Hand-picked IDF values: staples low, distinctive ingredients high.
IDF = {
    "butter": 1.0, "egg": 2.0, "flour": 2.0, "milk": 2.0, "salt": 0.5,
    "saffron": 6.0, "onion": 1.5, "carrot": 1.5, "celery": 1.5, "stock": 2.5,
}


# ------------------------------------------------------------ calculate_match
def test_coverage_and_idf_content():
    coverage, content, matched, missing = calculate_match(
        {"egg", "flour", "milk"},
        {"butter", "egg", "flour", "milk", "salt"},
        IDF,
    )
    assert coverage == pytest.approx(3 / 5)
    # matched IDF mass / recipe IDF mass = (2+2+2) / (1+2+2+2+0.5)
    assert content == pytest.approx(6.0 / 7.5)
    assert matched == ["egg", "flour", "milk"]
    assert missing == ["butter", "salt"]


def test_missing_penalty_applied_beyond_threshold():
    # 6-ingredient recipe, only saffron matched -> 5 missing > threshold of 4.
    recipe = {"saffron", "onion", "carrot", "celery", "stock", "butter"}
    coverage, content, _, missing = calculate_match({"saffron"}, recipe, IDF)
    assert len(missing) > config.MISSING_PENALTY_THRESHOLD
    base = 6.0 / (6.0 + 1.5 * 3 + 2.5 + 1.0)          # 6 / 14
    assert content == pytest.approx(base * config.MISSING_PENALTY_FACTOR)
    assert coverage == pytest.approx(1 / 6)


def test_distinctive_match_outranks_staple_match():
    # The documented behaviour behind HANDOFF gotcha 2: a lower-coverage recipe
    # can outrank a higher-coverage one when its matched ingredients are rarer.
    recipe = {"salt", "butter", "saffron"}
    cov_staples, content_staples, _, _ = calculate_match({"salt", "butter"}, recipe, IDF)
    cov_rare, content_rare, _, _ = calculate_match({"saffron"}, recipe, IDF)
    assert cov_staples > cov_rare            # 2/3 vs 1/3 shown on the card
    assert content_rare > content_staples    # but the rare match ranks higher


def test_empty_recipe_scores_zero():
    assert calculate_match({"egg"}, set(), IDF) == (0.0, 0.0, [], [])


def test_unknown_ingredients_score_zero_content():
    _, content, _, _ = calculate_match({"egg"}, {"unobtainium"}, IDF)
    assert content == 0.0


def test_utilisation_blend(monkeypatch):
    monkeypatch.setattr(config, "UTILISATION_WEIGHT", 0.25)
    _, content, _, _ = calculate_match(
        {"egg", "flour", "milk", "saffron"},
        {"butter", "egg", "flour", "milk", "salt"},
        IDF,
    )
    # 3 of the user's 4 ingredients used -> utilisation 0.75, blended at w=0.25.
    assert content == pytest.approx(0.75 * (6.0 / 7.5) + 0.25 * 0.75)


# ------------------------------------------------------------- adaptive_alpha
def test_cold_start_is_pure_content():
    assert adaptive_alpha(0) == 1.0
    assert adaptive_alpha(-1) == 1.0


def test_alpha_decays_but_never_below_floor():
    first = adaptive_alpha(1)
    assert first == max(config.ALPHA_FLOOR, config.ALPHA_K / (config.ALPHA_K + 1))
    assert adaptive_alpha(10_000) == config.ALPHA_FLOOR

    values = [adaptive_alpha(n) for n in range(0, 200)]
    assert all(a >= b for a, b in zip(values, values[1:]))   # monotone decay
    assert min(values) >= config.ALPHA_FLOOR


# --------------------------------------------------------------------- minmax
def test_minmax_scales_to_unit_interval():
    np.testing.assert_allclose(minmax([1.0, 2.0, 3.0]), [0.0, 0.5, 1.0])


def test_minmax_degenerate_input_is_zeros_not_nan():
    np.testing.assert_array_equal(minmax([2.0, 2.0, 2.0]), [0.0, 0.0, 0.0])


def test_minmax_empty_input():
    assert minmax([]).size == 0
