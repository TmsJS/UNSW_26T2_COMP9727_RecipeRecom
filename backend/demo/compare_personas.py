#!/usr/bin/env python3
"""Compare guest and persona rankings for one identical query.

Run from backend/:

    RECSYS_ARTIFACT_DIR=./demo-artifacts \\
    python -m demo.compare_personas \\
      --ingredients tomato onion garlic rice beans \\
      --diet all \\
      --top-n 5

Writes demo-output/comparison.json (machine readable) and
demo-output/comparison.md (a table to paste beside the UI during the demo).

This reads the model directly. It does not start the API and does not write to
any database, so it is safe to run against any artifact directory.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from demo import DEMO_OUTPUT_DIR, load_personas
from recsys import config
from recsys.engine import Recommender

# The selected presentation query. Chosen because it passes every rule in
# verify_demo: all three users get five relevant, diet-safe recipes, each
# persona keeps four of the guest's five, and the profile histories produce
# visibly coherent top results (vegan coconut rice vs mushroom steak topper).
DEFAULT_INGREDIENTS = [
    "garlic",
    "onion",
    "rice",
    "mushroom",
    "butter",
    "beef broth",
    "coconut milk",
    "worcestershire sauce",
]
DEFAULT_DIET = "all"
DEFAULT_TOP_N = 5

COLUMNS = [
    ("user", "user/persona"),
    ("rank", "rank"),
    ("recipe_id", "recipe id"),
    ("name", "recipe name"),
    ("match_pct", "match %"),
    ("content_score", "content"),
    ("cf_score", "cf"),
    ("alpha", "alpha"),
    ("hybrid_score", "hybrid"),
    ("history_count", "history"),
    ("personalized", "personalized"),
]


def parse_top_n(value: str) -> int:
    """Match the API's supported recommendation range at the CLI boundary."""
    try:
        top_n = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("top-n must be an integer") from exc
    if not 1 <= top_n <= 20:
        raise argparse.ArgumentTypeError("top-n must be between 1 and 20")
    return top_n


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ingredients", nargs="+", default=DEFAULT_INGREDIENTS)
    parser.add_argument("--diet", default=DEFAULT_DIET, choices=sorted(config.DIETS))
    parser.add_argument("--top-n", type=parse_top_n, default=DEFAULT_TOP_N)
    parser.add_argument(
        "--artifact-dir",
        type=Path,
        default=None,
        help="model artifacts (default: RECSYS_ARTIFACT_DIR)",
    )
    parser.add_argument("--output-dir", type=Path, default=DEMO_OUTPUT_DIR)
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="print the table but do not write demo-output files",
    )
    return parser


def _rows(label: str, cards: list[dict]) -> list[dict]:
    return [
        {
            "user": label,
            "rank": index + 1,
            "recipe_id": card["recipe_id"],
            "name": card["name"],
            "match_pct": card["match_pct"],
            "content_score": card["content_score"],
            "cf_score": card["cf_score"],
            "alpha": card["alpha"],
            "hybrid_score": card["hybrid_score"],
            "history_count": card["history_count"],
            "personalized": card["personalized"],
        }
        for index, card in enumerate(cards)
    ]


def run_comparison(
    recommender: Recommender,
    personas: list[dict],
    ingredients: list[str],
    diet: str,
    top_n: int,
) -> dict:
    """Run the identical query as a guest and as each persona.

    Personas are queried with their MODEL user IDs (local ID + offset). Passing
    a raw local ID here would silently look up a user the artifact has never
    seen, and every result would look like a cold start.
    """
    results = [
        {
            "label": "Guest",
            "local_user_id": None,
            "model_user_id": None,
            "cards": recommender.recommend(
                ingredients=ingredients, diet=diet, user_id=None, top_n=top_n
            ),
        }
    ]

    for persona in personas:
        model_user_id = config.MODEL_USER_ID_OFFSET + persona["localUserId"]
        results.append(
            {
                "label": persona["name"],
                "local_user_id": persona["localUserId"],
                "model_user_id": model_user_id,
                "cards": recommender.recommend(
                    ingredients=ingredients,
                    diet=diet,
                    user_id=model_user_id,
                    top_n=top_n,
                ),
            }
        )

    return {
        "query": {"ingredients": ingredients, "diet": diet, "top_n": top_n},
        "artifact_meta": recommender.meta,
        "results": [
            {**result, "rows": _rows(result["label"], result["cards"])}
            for result in results
        ],
    }


def _display(value: object) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def format_table(comparison: dict) -> str:
    rows = [row for result in comparison["results"] for row in result["rows"]]
    headers = [header for _, header in COLUMNS]
    cells = [[_display(row[key]) for key, _ in COLUMNS] for row in rows]

    widths = [
        max(len(headers[i]), *(len(cell[i]) for cell in cells))
        for i in range(len(headers))
    ]
    lines = [
        "  ".join(header.ljust(widths[i]) for i, header in enumerate(headers)),
        "  ".join("-" * width for width in widths),
    ]
    lines += [
        "  ".join(cell[i].ljust(widths[i]) for i in range(len(headers)))
        for cell in cells
    ]
    return "\n".join(lines)


def format_markdown(comparison: dict, disclosure: str) -> str:
    query = comparison["query"]
    lines = [
        "# Hybrid personalization comparison",
        "",
        f"> {disclosure}",
        "",
        f"**Ingredients:** {', '.join(query['ingredients'])}  ",
        f"**Diet:** {query['diet']}  ",
        f"**Top N:** {query['top_n']}  ",
        f"**Artifact:** `{json.dumps(comparison['artifact_meta'], default=str)}`",
        "",
        "| " + " | ".join(header for _, header in COLUMNS) + " |",
        "|" + "|".join("---" for _ in COLUMNS) + "|",
    ]
    for result in comparison["results"]:
        for row in result["rows"]:
            lines.append(
                "| " + " | ".join(_display(row[key]) for key, _ in COLUMNS) + " |"
            )
    lines += [
        "",
        "`cf = N/A` means the collaborative model was never consulted: that user "
        "has no rating history in this artifact, so alpha stays at 1.00 and the "
        "ranking is pure ingredient matching.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    document = load_personas()
    recommender = Recommender.load(args.artifact_dir)
    comparison = run_comparison(
        recommender,
        document["personas"],
        args.ingredients,
        args.diet,
        args.top_n,
    )

    print(document["disclosure"])
    print()
    print(format_table(comparison))

    if args.no_write:
        return 0

    args.output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "disclosure": document["disclosure"],
        "query": comparison["query"],
        "artifact_meta": comparison["artifact_meta"],
        "results": [
            {
                "label": result["label"],
                "local_user_id": result["local_user_id"],
                "model_user_id": result["model_user_id"],
                "rows": result["rows"],
            }
            for result in comparison["results"]
        ],
    }
    json_path = args.output_dir / "comparison.json"
    json_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    markdown_path = args.output_dir / "comparison.md"
    markdown_path.write_text(
        format_markdown(comparison, document["disclosure"]), encoding="utf-8"
    )

    print()
    print(f"wrote {json_path}")
    print(f"wrote {markdown_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
