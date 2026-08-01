#!/usr/bin/env python3
"""Train the presentation artifact with fixed, isolated demo paths.

Run from backend/:

    python -m demo.train_demo

This wrapper exists so operators cannot accidentally split shell environment
assignments across commands and train ``demo-artifacts`` from the normal
application feedback file.
"""

from __future__ import annotations

import sys
from pathlib import Path

from demo import load_personas
from recsys import config

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEMO_FEEDBACK_PATH = BACKEND_DIR / "demo-data" / "feedback.jsonl"
DEMO_ARTIFACT_DIR = BACKEND_DIR / "demo-artifacts"


def configure_demo_paths() -> None:
    """Pin every training input/output that differs from normal training."""
    config.DATA_DIR = BACKEND_DIR / "data"
    config.RECIPES_CSV = config.DATA_DIR / "RAW_recipes.csv"
    config.INTERACTIONS_CSV = config.DATA_DIR / "RAW_interactions.csv"
    config.FEEDBACK_PATH = DEMO_FEEDBACK_PATH
    config.ARTIFACT_DIR = DEMO_ARTIFACT_DIR


def _feedback_signature(rows: list[dict]) -> list[tuple[int, int, int]]:
    return sorted(
        (int(row["user_id"]), int(row["recipe_id"]), int(row["rating"]))
        for row in rows
    )


def _expected_signature(document: dict) -> list[tuple[int, int, int]]:
    return sorted(
        (
            config.MODEL_USER_ID_OFFSET + persona["localUserId"],
            entry["recipeId"],
            entry["rating"],
        )
        for persona in document["personas"]
        for entry in persona["ratings"]
    )


def main() -> int:
    configure_demo_paths()

    # Import after configuring: train.py reads the shared config module.
    import train

    document = load_personas()
    feedback_rows = train.load_feedback_rows()
    raw_event_count = (
        sum(
            1
            for line in config.FEEDBACK_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        if config.FEEDBACK_PATH.exists()
        else 0
    )
    if (
        raw_event_count != len(feedback_rows)
        or _feedback_signature(feedback_rows) != _expected_signature(document)
    ):
        print(
            "error: demo-data/feedback.jsonl does not exactly match "
            "demo/personas.json. Run the seed command first.",
            file=sys.stderr,
        )
        return 1

    print(
        f"feedback : {config.FEEDBACK_PATH}  ({len(feedback_rows)} ratings)",
        flush=True,
    )
    print(f"artifacts: {config.ARTIFACT_DIR}", flush=True)
    return train.main()


if __name__ == "__main__":
    sys.exit(main())
