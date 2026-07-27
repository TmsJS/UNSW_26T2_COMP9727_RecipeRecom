#!/usr/bin/env python3
"""Export the latest SQLite ratings to the JSONL consumed by ``train.py``.

Run from ``backend/`` immediately before retraining:

    python export_feedback.py
    python train.py
"""

import argparse
from pathlib import Path

from app.db.session import SessionLocal
from app.services.feedback import export_rating_feedback
from recsys import config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=config.FEEDBACK_PATH,
        help=f"JSONL destination (default: {config.FEEDBACK_PATH})",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        count = export_rating_feedback(db, args.output)

    print(f"Exported {count} latest rating(s) to {args.output}")


if __name__ == "__main__":
    main()
