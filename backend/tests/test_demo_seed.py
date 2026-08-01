"""Safety and idempotency tests for the synthetic persona seeder.

These run against a temporary SQLite database, a temporary feedback path and a
tiny parquet fixture, so nothing here can touch the real development data.
"""

import json
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.config import settings
from app.models.rating import Rating
from app.models.user import User
from app.models.user_study import StudyResponse, StudySession
from demo import DEMO_FLAG, load_personas
from demo.seed_demo_personas import main
from recsys import config

REAL_FEEDBACK_PATH = Path(__file__).resolve().parent.parent / "data" / "feedback.jsonl"

RECIPE_IDS = list(range(1001, 1021))


@pytest.fixture
def catalogue(tmp_path: Path) -> Path:
    """A 20-recipe stand-in for artifacts/recipes.parquet."""
    frame = pd.DataFrame(
        [
            {
                "id": recipe_id,
                "name": f"demo recipe {recipe_id}",
                "minutes": 30,
                "ingredients": ["garlic", "onion", "tomato", "rice"],
                "steps": ["step one", "step two"],
                "category": "vegetarian" if recipe_id % 2 else "non-vegetarian",
                "calories": 350.0,
            }
            for recipe_id in RECIPE_IDS
        ]
    )
    path = tmp_path / "recipes.parquet"
    frame.to_parquet(path, index=False)
    return path


def _persona(local_id: int, name: str, flip: bool) -> dict:
    return {
        "localUserId": local_id,
        "name": name,
        "email": f"demo-{local_id}@example.com",
        "password": f"DemoOnly-{local_id}",
        "description": "Synthetic test persona.",
        "ratings": [
            {
                "recipeId": recipe_id,
                # The two personas rate the same recipes in opposite directions.
                "rating": (5 if (index < 14) != flip else 1),
                "rationale": "test fixture",
            }
            for index, recipe_id in enumerate(RECIPE_IDS)
        ],
    }


@pytest.fixture
def personas_file(tmp_path: Path) -> Path:
    document = {
        "schemaVersion": 1,
        "disclosure": "Synthetic demonstration data. Not real users.",
        "personas": [
            _persona(910001, "Demo A", flip=False),
            _persona(910002, "Demo B", flip=True),
        ],
    }
    path = tmp_path / "personas.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


@pytest.fixture
def demo_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[str, Path]:
    """Isolated demo database URL and feedback path, with the safety flag set."""
    database_path = tmp_path / "fridgefind-demo.db"
    database_url = f"sqlite:///{database_path}"
    feedback_path = tmp_path / "demo-data" / "feedback.jsonl"

    monkeypatch.setenv(DEMO_FLAG, "1")
    monkeypatch.setattr(settings, "database_url", database_url)
    monkeypatch.setattr(config, "FEEDBACK_PATH", feedback_path)
    return database_url, feedback_path


def _run(personas_file: Path, catalogue: Path) -> int:
    return main(["--personas", str(personas_file), "--recipes", str(catalogue)])


# ----------------------------------------------------------------- guards
def test_safety_flag_is_mandatory(
    demo_env, personas_file: Path, catalogue: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(DEMO_FLAG, raising=False)
    assert _run(personas_file, catalogue) == 1


def test_safety_flag_must_be_exactly_one(
    demo_env, personas_file: Path, catalogue: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(DEMO_FLAG, "true")
    assert _run(personas_file, catalogue) == 1


def test_non_demo_database_is_rejected(
    demo_env, personas_file: Path, catalogue: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///./fridgefind.db")
    assert _run(personas_file, catalogue) == 1


def test_non_demo_feedback_path_is_rejected(
    demo_env, personas_file: Path, catalogue: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "FEEDBACK_PATH", Path("./data/feedback.jsonl"))
    assert _run(personas_file, catalogue) == 1


def test_unknown_recipe_id_is_rejected_before_any_write(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    database_url, feedback_path = demo_env
    document = json.loads(personas_file.read_text(encoding="utf-8"))
    document["personas"][0]["ratings"][0]["recipeId"] = 999999
    personas_file.write_text(json.dumps(document), encoding="utf-8")

    assert _run(personas_file, catalogue) == 1
    assert not feedback_path.exists()
    assert not Path(database_url.replace("sqlite:///", "")).exists()


def test_persona_with_too_few_ratings_is_rejected(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    document = json.loads(personas_file.read_text(encoding="utf-8"))
    document["personas"][0]["ratings"] = document["personas"][0]["ratings"][:5]
    personas_file.write_text(json.dumps(document), encoding="utf-8")

    assert _run(personas_file, catalogue) == 1


def test_login_incompatible_persona_email_is_rejected_before_any_write(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    database_url, feedback_path = demo_env
    document = json.loads(personas_file.read_text(encoding="utf-8"))
    document["personas"][0]["email"] = "demo-a@example.invalid"
    personas_file.write_text(json.dumps(document), encoding="utf-8")

    assert _run(personas_file, catalogue) == 1
    assert not feedback_path.exists()
    assert not Path(database_url.replace("sqlite:///", "")).exists()


def test_duplicate_persona_email_is_rejected_before_any_write(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    database_url, feedback_path = demo_env
    document = json.loads(personas_file.read_text(encoding="utf-8"))
    document["personas"][1]["email"] = document["personas"][0]["email"].upper()
    personas_file.write_text(json.dumps(document), encoding="utf-8")

    assert _run(personas_file, catalogue) == 1
    assert not feedback_path.exists()
    assert not Path(database_url.replace("sqlite:///", "")).exists()


# ------------------------------------------------------------- seeding
def test_seeding_writes_personas_ratings_and_offset_feedback(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    database_url, feedback_path = demo_env
    assert _run(personas_file, catalogue) == 0

    engine = create_engine(database_url)
    try:
        with Session(engine) as db:
            assert db.query(User).count() == 2
            assert db.query(Rating).count() == 2 * len(RECIPE_IDS)
            assert {u.id for u in db.query(User).all()} == {910001, 910002}
            # User-study data is a separate source and must stay untouched.
            assert db.query(StudySession).count() == 0
            assert db.query(StudyResponse).count() == 0
    finally:
        engine.dispose()

    events = [
        json.loads(line)
        for line in feedback_path.read_text(encoding="utf-8").splitlines()
    ]
    assert len(events) == 2 * len(RECIPE_IDS)
    assert {e["user_id"] for e in events} == {
        config.MODEL_USER_ID_OFFSET + 910001,
        config.MODEL_USER_ID_OFFSET + 910002,
    }


def test_seeding_twice_is_idempotent(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    database_url, feedback_path = demo_env

    assert _run(personas_file, catalogue) == 0
    first = feedback_path.read_text(encoding="utf-8")

    assert _run(personas_file, catalogue) == 0
    second = feedback_path.read_text(encoding="utf-8")

    assert first == second

    engine = create_engine(database_url)
    try:
        with Session(engine) as db:
            assert db.query(User).count() == 2
            assert db.query(Rating).count() == 2 * len(RECIPE_IDS)
            pairs = {(r.user_id, r.recipe_id) for r in db.query(Rating).all()}
            assert len(pairs) == 2 * len(RECIPE_IDS)
    finally:
        engine.dispose()


def test_reseeding_drops_ratings_removed_from_the_configuration(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    database_url, feedback_path = demo_env
    assert _run(personas_file, catalogue) == 0

    document = json.loads(personas_file.read_text(encoding="utf-8"))
    document["personas"][0]["ratings"] = document["personas"][0]["ratings"][:20]
    personas_file.write_text(json.dumps(document), encoding="utf-8")
    assert _run(personas_file, catalogue) == 0

    engine = create_engine(database_url)
    try:
        with Session(engine) as db:
            assert db.query(Rating).filter(Rating.user_id == 910001).count() == 20
            assert db.query(Rating).filter(Rating.user_id == 910002).count() == len(
                RECIPE_IDS
            )
    finally:
        engine.dispose()

    events = feedback_path.read_text(encoding="utf-8").splitlines()
    assert len(events) == 20 + len(RECIPE_IDS)


def test_reseeding_rejects_ratings_from_a_non_configured_user(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    database_url, feedback_path = demo_env
    assert _run(personas_file, catalogue) == 0
    original_feedback = feedback_path.read_bytes()

    engine = create_engine(database_url)
    try:
        with Session(engine) as db:
            db.add(
                User(
                    id=910003,
                    name="Unexpected demo user",
                    email="unexpected@example.com",
                    hashed_password="not-used",
                    is_guest=False,
                )
            )
            db.add(Rating(user_id=910003, recipe_id=RECIPE_IDS[0], rating=3))
            db.commit()
    finally:
        engine.dispose()

    assert _run(personas_file, catalogue) == 1
    assert feedback_path.read_bytes() == original_feedback

    engine = create_engine(database_url)
    try:
        with Session(engine) as db:
            assert db.query(Rating).filter(Rating.user_id == 910003).count() == 1
    finally:
        engine.dispose()


def test_seeding_never_touches_the_real_feedback_file(
    demo_env, personas_file: Path, catalogue: Path
) -> None:
    before = (
        REAL_FEEDBACK_PATH.read_bytes() if REAL_FEEDBACK_PATH.exists() else None
    )

    assert _run(personas_file, catalogue) == 0

    after = REAL_FEEDBACK_PATH.read_bytes() if REAL_FEEDBACK_PATH.exists() else None
    assert after == before


# ------------------------------------------------------- committed config
def test_committed_personas_configuration_is_valid() -> None:
    document = load_personas()
    assert "Synthetic" in document["disclosure"]

    personas = document["personas"]
    assert len(personas) == 2
    for persona in personas:
        assert persona["localUserId"] >= 910_000
        assert len(persona["ratings"]) >= 20
        # example.com is IANA-reserved for documentation, so the addresses can
        # never reach a real mailbox.
        assert persona["email"].endswith("@example.com")
        assert any(e["rating"] >= 4 for e in persona["ratings"])
        assert any(e["rating"] <= 2 for e in persona["ratings"])


def test_persona_emails_are_accepted_by_the_login_endpoint() -> None:
    # The login schema validates with EmailStr, which rejects special-use TLDs
    # such as .invalid and .local. A persona the API cannot authenticate is
    # useless for the live demo, so pin it here rather than find out on stage.
    from app.schemas.auth import LoginRequest

    for persona in load_personas()["personas"]:
        LoginRequest(email=persona["email"], password=persona["password"])
