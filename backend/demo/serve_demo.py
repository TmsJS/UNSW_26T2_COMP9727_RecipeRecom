#!/usr/bin/env python3
"""Start FastAPI with the verified synthetic demo database and artifacts.

Run from backend/:

    python -m demo.serve_demo

Unlike a shell command containing several temporary environment assignments,
this launcher pins every demo path before importing the FastAPI application.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEMO_DATABASE_PATH = BACKEND_DIR / "fridgefind-demo.db"
DEMO_FEEDBACK_PATH = BACKEND_DIR / "demo-data" / "feedback.jsonl"
DEMO_ARTIFACT_DIR = BACKEND_DIR / "demo-artifacts"


def configure_environment() -> None:
    """Pin settings before app.core.config and recsys.config are imported."""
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--reload", action="store_true", help="restart the API after code changes"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="validate accounts and artifacts, then exit without starting the API",
    )
    return parser


def preflight() -> bool:
    """Confirm the exact login credentials and serving artifacts are ready."""
    from app.core.security import verify_password
    from demo import load_personas

    required_artifacts = [
        DEMO_ARTIFACT_DIR / "model.pkl",
        DEMO_ARTIFACT_DIR / "recipes.parquet",
    ]
    missing = [path for path in required_artifacts if not path.exists()]
    if not DEMO_DATABASE_PATH.exists() or missing:
        print(
            "error: demo database or artifacts are missing. Run "
            "`../prepare_demo.sh` from backend/ first.",
            file=sys.stderr,
        )
        return False

    with sqlite3.connect(DEMO_DATABASE_PATH) as connection:
        accounts = {
            email: hashed_password
            for email, hashed_password in connection.execute(
                "SELECT email, hashed_password FROM users WHERE is_guest = 0"
            )
        }

    invalid = []
    for persona in load_personas()["personas"]:
        password_hash = accounts.get(persona["email"])
        if password_hash is None or not verify_password(
            persona["password"], password_hash
        ):
            invalid.append(persona["email"])

    if invalid:
        print(
            "error: demo login preflight failed for "
            f"{', '.join(invalid)}. Run `../prepare_demo.sh` again.",
            file=sys.stderr,
        )
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_environment()
    if not preflight():
        return 1

    print("demo login preflight: PASS")
    print(f"database : {DEMO_DATABASE_PATH}")
    print(f"artifacts: {DEMO_ARTIFACT_DIR}")
    if args.check:
        return 0

    print(f"API      : http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")

    # Import only after configure_environment(), because app settings and the
    # SQLAlchemy engine are created at import time.
    import uvicorn

    uvicorn.run("app.main:app", host=args.host, port=args.port, reload=args.reload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
