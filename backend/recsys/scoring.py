"""Pure scoring functions -- no I/O, no model loading, easy to unit test.

These are ported verbatim (modulo config knobs) from the validated notebook so
that serving behaviour matches what was measured offline.
"""
from typing import Dict, Iterable, List, Tuple

import numpy as np

from . import config


def calculate_match(
    user_set: set,
    recipe_set: Iterable[str],
    idf: Dict[str, float],
) -> Tuple[float, float, List[str], List[str]]:
    """Score one recipe against the user's ingredients.

    Both inputs must already be normalised (see normalize.norm_ing).

    Returns (coverage, content_score, matched, missing):
      coverage      -- plain |U n R| / |R|. This is the interpretable
                       "Ingredient Match %" shown on the card. Never use the
                       IDF score for display; it isn't a fraction of anything
                       the user can see.
      content_score -- IDF-weighted coverage used for RANKING, so pantry
                       staples (salt, butter) count for less than distinctive
                       ingredients. Optionally blended with a utilisation term.
    """
    recipe_set = frozenset(recipe_set)
    matched = user_set & recipe_set
    missing = recipe_set - user_set

    coverage = len(matched) / len(recipe_set) if recipe_set else 0.0

    denom = sum(idf.get(i, 0.0) for i in recipe_set)
    num = sum(idf.get(i, 0.0) for i in matched)
    content = num / denom if denom else 0.0

    # Recipes needing a lot of extra shopping are technically matched but
    # logistically inconvenient -- down-weight them (design 3.1).
    if len(missing) > config.MISSING_PENALTY_THRESHOLD:
        content *= config.MISSING_PENALTY_FACTOR

    # Optional: reward recipes that use more of what the user actually has.
    w = config.UTILISATION_WEIGHT
    if w > 0.0 and user_set:
        utilisation = len(matched) / len(user_set)
        content = (1.0 - w) * content + w * utilisation

    return coverage, content, sorted(matched), sorted(missing)


def adaptive_alpha(n_ratings: int) -> float:
    """Weight on the content term for a user with `n_ratings` logged ratings.

    1.0 for a brand-new user (pure ingredient matching, no CF needed -> this is
    the cold-start mechanism), decaying toward config.ALPHA_FLOOR as history
    accumulates. The floor is deliberately high because CF measured no better
    than random on the Food.com data; see config.ALPHA_FLOOR.
    """
    if n_ratings <= 0:
        return 1.0
    return max(config.ALPHA_FLOOR, config.ALPHA_K / (config.ALPHA_K + n_ratings))


def minmax(values) -> np.ndarray:
    """Min-max normalise to [0, 1]; all-equal input maps to zeros (no div-by-0)."""
    x = np.asarray(values, dtype=float)
    if x.size == 0:
        return x
    lo, hi = x.min(), x.max()
    rng = hi - lo
    return (x - lo) / rng if rng else np.zeros_like(x)
