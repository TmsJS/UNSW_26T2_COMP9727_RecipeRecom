#!/usr/bin/env python3
"""Pass/fail acceptance checks for the presentation demo.

Run from backend/:

    RECSYS_ARTIFACT_DIR=./demo-artifacts python -m demo.verify_demo

Exits 0 only when every rule below holds. Otherwise it exits non-zero and prints
exactly which rule failed, so a presenter can tell in one command whether the
machine in front of them is demo-ready.
"""

from __future__ import annotations

import sys
from pathlib import Path

from demo import load_personas
from demo.compare_personas import (
    DEFAULT_DIET,
    DEFAULT_INGREDIENTS,
    DEFAULT_TOP_N,
    parse_top_n,
    run_comparison,
)
from recsys import config
from recsys.engine import Recommender
from recsys.normalize import norm_ing_set

# How many of the guest's top five a persona should still keep. Too few means
# the recommendations stopped being ingredient-driven; too many means the
# personalization is invisible.
MIN_SHARED_WITH_GUEST = 2
MAX_SHARED_WITH_GUEST = 4


class Checker:
    """Collects results so a run reports every failure, not just the first."""

    def __init__(self) -> None:
        self.failures: list[str] = []
        self.passes: list[str] = []

    def check(self, ok: bool, description: str, detail: str = "") -> bool:
        if ok:
            self.passes.append(description)
        else:
            self.failures.append(f"{description}{f' -- {detail}' if detail else ''}")
        return ok


def check_artifact(checker: Checker, recommender: Recommender, personas: list[dict]) -> None:
    meta = recommender.meta
    expected_ratings = sum(len(p["ratings"]) for p in personas)

    checker.check(
        meta.get("n_app_users") == len(personas),
        f"artifact reports {len(personas)} application users",
        f"got {meta.get('n_app_users')!r}",
    )
    checker.check(
        meta.get("n_feedback_ratings") == expected_ratings,
        f"artifact folded in {expected_ratings} feedback ratings",
        f"got {meta.get('n_feedback_ratings')!r}",
    )

    for persona in personas:
        model_user_id = config.MODEL_USER_ID_OFFSET + persona["localUserId"]
        history = recommender.user_counts.get(model_user_id)
        checker.check(
            history is not None,
            f"persona {persona['localUserId']} is present in user_rating_counts "
            f"as model ID {model_user_id}",
            "absent -- the feedback snapshot was probably not trained in",
        )
        if history is not None:
            checker.check(
                int(history) == len(persona["ratings"]),
                f"persona {persona['localUserId']} has "
                f"{len(persona['ratings'])} trained ratings",
                f"got {history}",
            )


def check_comparison(
    checker: Checker,
    recommender: Recommender,
    comparison: dict,
    top_n: int,
    diet: str,
    ingredients: list[str],
) -> None:
    guest, *persona_results = comparison["results"]
    user_set = norm_ing_set(ingredients)
    allowed_ids = recommender.diet_ids[diet]

    # --- guest is a pure cold start -------------------------------------
    checker.check(
        all(card["alpha"] == 1.0 for card in guest["cards"]),
        "guest alpha is exactly 1.00",
        str({card["alpha"] for card in guest["cards"]}),
    )
    checker.check(
        all(card["personalized"] is False for card in guest["cards"]),
        "guest cards report personalized = false",
    )
    checker.check(
        all(card["cf_score"] is None for card in guest["cards"]),
        "guest cards report no collaborative score",
    )

    # --- personas actually use the collaborative model -------------------
    for result in persona_results:
        label = result["label"]
        checker.check(
            all(card["personalized"] is True for card in result["cards"]),
            f"{label} cards report personalized = true",
        )
        checker.check(
            all(0.0 < card["alpha"] < 1.0 for card in result["cards"]),
            f"{label} alpha is below 1.00",
            str({card["alpha"] for card in result["cards"]}),
        )
        checker.check(
            all(card["cf_score"] is not None for card in result["cards"]),
            f"{label} cards carry a collaborative score",
        )
        checker.check(
            all(card["alpha"] == config.ALPHA_FLOOR for card in result["cards"]),
            f"{label} alpha sits at the configured floor "
            f"({config.ALPHA_FLOOR})",
            str({card["alpha"] for card in result["cards"]}),
        )

    # --- results stay relevant and diet-safe for everyone ----------------
    for result in comparison["results"]:
        label = result["label"]
        cards = result["cards"]
        checker.check(len(cards) == top_n, f"{label} returned {top_n} recipes", f"got {len(cards)}")
        checker.check(
            all(user_set & set(card["ingredients"]) for card in cards),
            f"{label} recipes all share a requested ingredient",
        )
        checker.check(
            all(card["recipe_id"] in allowed_ids for card in cards),
            f"{label} recipes all satisfy the '{diet}' filter",
        )

    # --- the personas are visibly different ------------------------------
    orders = {
        result["label"]: [card["recipe_id"] for card in result["cards"]]
        for result in comparison["results"]
    }
    guest_order = orders[guest["label"]]
    persona_orders = [orders[result["label"]] for result in persona_results]

    if len(persona_orders) >= 2:
        checker.check(
            persona_orders[0][0] != persona_orders[1][0],
            "the two personas have different top results",
            f"both ranked {persona_orders[0][0]} first",
        )
    checker.check(
        any(order != guest_order for order in persona_orders),
        "at least one persona ranks differently from the guest",
    )

    if top_n == 5:
        for result, order in zip(persona_results, persona_orders):
            shared = len(set(order) & set(guest_order))
            checker.check(
                MIN_SHARED_WITH_GUEST <= shared <= MAX_SHARED_WITH_GUEST,
                f"{result['label']} keeps {MIN_SHARED_WITH_GUEST}-"
                f"{MAX_SHARED_WITH_GUEST} of the guest's top five",
                f"shares {shared}",
            )


def check_determinism(
    checker: Checker,
    recommender: Recommender,
    personas: list[dict],
    comparison: dict,
    ingredients: list[str],
    diet: str,
    top_n: int,
) -> None:
    repeat = run_comparison(recommender, personas, ingredients, diet, top_n)
    first = [
        [card["recipe_id"] for card in result["cards"]]
        for result in comparison["results"]
    ]
    second = [
        [card["recipe_id"] for card in result["cards"]] for result in repeat["results"]
    ]
    checker.check(first == second, "repeated runs produce identical rankings")


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ingredients", nargs="+", default=DEFAULT_INGREDIENTS)
    parser.add_argument("--diet", default=DEFAULT_DIET, choices=sorted(config.DIETS))
    parser.add_argument("--top-n", type=parse_top_n, default=DEFAULT_TOP_N)
    parser.add_argument("--artifact-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    document = load_personas()
    personas = document["personas"]
    recommender = Recommender.load(args.artifact_dir)

    checker = Checker()
    check_artifact(checker, recommender, personas)

    comparison = run_comparison(
        recommender, personas, args.ingredients, args.diet, args.top_n
    )
    check_comparison(
        checker, recommender, comparison, args.top_n, args.diet, args.ingredients
    )
    check_determinism(
        checker, recommender, personas, comparison,
        args.ingredients, args.diet, args.top_n,
    )

    print(document["disclosure"])
    print()
    print(f"query    : {args.ingredients} / diet={args.diet} / top-n={args.top_n}")
    print(f"artifact : {args.artifact_dir or config.ARTIFACT_DIR}")
    print()
    for description in checker.passes:
        print(f"  PASS  {description}")
    for description in checker.failures:
        print(f"  FAIL  {description}")
    print()

    if checker.failures:
        print(f"{len(checker.failures)} check(s) failed; the demo is NOT ready.")
        return 1
    print(f"all {len(checker.passes)} checks passed; the demo is ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
