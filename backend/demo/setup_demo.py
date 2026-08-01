#!/usr/bin/env python3
"""Prepare and verify the complete hybrid-personalization presentation demo.

The normal entry point is ``./prepare_demo.sh`` from the repository root. This
module may also be run from backend/ with ``python -m demo.setup_demo``.

The workflow is intentionally non-interactive and stops at the first failure:

1. seed the isolated SQLite database and exact synthetic feedback snapshot;
2. train isolated demo artifacts;
3. run the presentation acceptance checker;
4. write the guest/persona comparison files.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEMO_DATABASE_PATH = BACKEND_DIR / "fridgefind-demo.db"
DEMO_FEEDBACK_PATH = BACKEND_DIR / "demo-data" / "feedback.jsonl"
DEMO_ARTIFACT_DIR = BACKEND_DIR / "demo-artifacts"
DEMO_OUTPUT_DIR = BACKEND_DIR / "demo-output"
PRODUCTION_RECIPE_CATALOGUE = BACKEND_DIR / "artifacts" / "recipes.parquet"


def configure_environment() -> None:
    """Force every mutable path into the isolated demo workspace."""
    os.environ.update(
        {
            "ALLOW_SYNTHETIC_DEMO_DATA": "1",
            "DATABASE_URL": f"sqlite:///{DEMO_DATABASE_PATH}",
            "RECSYS_DATA_DIR": str(BACKEND_DIR / "data"),
            "RECSYS_FEEDBACK_PATH": str(DEMO_FEEDBACK_PATH),
            "RECSYS_ARTIFACT_DIR": str(DEMO_ARTIFACT_DIR),
            "JWT_SECRET": "local-demo-only-secret-not-for-deployment",
        }
    )


# Set the environment before importing modules whose settings are evaluated at
# import time.
configure_environment()

from recsys import config  # noqa: E402


def _require_raw_data() -> bool:
    missing = [
        path
        for path in (config.RECIPES_CSV, config.INTERACTIONS_CSV)
        if not path.exists()
    ]
    if not missing:
        return True

    print("error: required Food.com input file(s) are missing:", file=sys.stderr)
    for path in missing:
        print(f"  {path}", file=sys.stderr)
    print(
        "Follow backend/README.md to install the dataset, then rerun "
        "./prepare_demo.sh.",
        file=sys.stderr,
    )
    return False


def _seed_catalogue() -> Path:
    """Find or build a recipe catalogue containing the persona recipe IDs."""
    demo_catalogue = DEMO_ARTIFACT_DIR / "recipes.parquet"
    for candidate in (demo_catalogue, PRODUCTION_RECIPE_CATALOGUE):
        if candidate.exists():
            return candidate

    # A fresh machine may have the raw CSVs but no generated artifacts. Build
    # only the cleaned catalogue needed by the seeder; the full training step
    # below will replace it with the normal serving parquet and model.
    print("No recipe artifact found; building the seed catalogue from raw data...")
    import train
    from recsys.normalize import ensure_nltk

    ensure_nltk()
    recipes = train.load_recipes()
    columns = [
        "id",
        "name",
        "minutes",
        "ingredients",
        "steps",
        "category",
        "calories",
    ]
    DEMO_ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    recipes[columns].to_parquet(demo_catalogue, index=False)
    return demo_catalogue


def _run_step(number: int, title: str, action) -> bool:
    print()
    print(f"[{number}/4] {title}")
    print("-" * (6 + len(title)))
    result = action()
    if result == 0:
        return True
    print(f"error: step {number} failed; setup stopped.", file=sys.stderr)
    return False


def main() -> int:
    if not _require_raw_data():
        return 1

    catalogue = _seed_catalogue()

    from demo.compare_personas import main as compare_main
    from demo.seed_demo_personas import main as seed_main
    from demo.train_demo import main as train_main
    from demo.verify_demo import main as verify_main

    steps = [
        (
            "Seed isolated personas and feedback",
            lambda: seed_main(["--recipes", str(catalogue)]),
        ),
        ("Train isolated hybrid artifacts", train_main),
        (
            "Verify all presentation acceptance rules",
            lambda: verify_main(["--artifact-dir", str(DEMO_ARTIFACT_DIR)]),
        ),
        (
            "Generate guest/persona comparison output",
            lambda: compare_main(
                [
                    "--artifact-dir",
                    str(DEMO_ARTIFACT_DIR),
                    "--output-dir",
                    str(DEMO_OUTPUT_DIR),
                ]
            ),
        ),
    ]

    for number, (title, action) in enumerate(steps, start=1):
        if not _run_step(number, title, action):
            return 1

    print()
    print("DEMO READY")
    print(f"database  : {DEMO_DATABASE_PATH}")
    print(f"artifacts : {DEMO_ARTIFACT_DIR}")
    print(f"comparison: {DEMO_OUTPUT_DIR / 'comparison.md'}")
    print()
    print("Next: from backend/, run `python -m demo.serve_demo`, then start the UI.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
