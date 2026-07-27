"""Export completed user-study responses without names or email addresses.

Run from ``backend/``:
    python -m user_study.export_user_study --output user_study.csv
"""

import argparse
import csv
import json
from pathlib import Path

from sqlalchemy.orm import joinedload

import app.models  # noqa: F401
from app.db.session import SessionLocal
from app.models.user_study import StudyResponse

FIELDNAMES = [
    "participant_code",
    "session_id",
    "created_at",
    "submitted_at",
    "consent_version",
    "model_version",
    "ingredients",
    "selected_diet",
    "recommended_recipe_ids",
    "response_time_ms",
    "selected_recipe_id",
    "selected_rank",
    "relevance",
    "usefulness",
    "acceptance",
    "ease_of_use",
    "satisfaction",
    "optional_comment",
]


def export(output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        responses = (
            db.query(StudyResponse)
            .options(joinedload(StudyResponse.session))
            .order_by(StudyResponse.submitted_at)
            .all()
        )

        with output_path.open("w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(output_file, fieldnames=FIELDNAMES)
            writer.writeheader()
            for response in responses:
                session = response.session
                writer.writerow(
                    {
                        # Stable within this export, without exposing account details.
                        "participant_code": f"P{response.id:04d}",
                        "session_id": session.id,
                        "created_at": session.created_at.isoformat(),
                        "submitted_at": response.submitted_at.isoformat(),
                        "consent_version": session.consent_version,
                        "model_version": session.model_version,
                        "ingredients": json.dumps(session.ingredients),
                        "selected_diet": session.selected_diet,
                        "recommended_recipe_ids": json.dumps(
                            session.recommended_recipe_ids
                        ),
                        "response_time_ms": session.response_time_ms,
                        "selected_recipe_id": response.selected_recipe_id,
                        "selected_rank": response.selected_rank,
                        "relevance": response.relevance,
                        "usefulness": response.usefulness,
                        "acceptance": response.acceptance,
                        "ease_of_use": response.ease_of_use,
                        "satisfaction": response.satisfaction,
                        "optional_comment": response.optional_comment,
                    }
                )
    return len(responses)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("user_study.csv"),
        help="CSV destination (default: user_study.csv)",
    )
    args = parser.parse_args()
    count = export(args.output)
    print(f"Exported {count} completed response(s) to {args.output}")


if __name__ == "__main__":
    main()
