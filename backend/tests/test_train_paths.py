from pathlib import Path

import pytest

import train
from recsys import config


@pytest.mark.parametrize(
    ("artifact_dir", "feedback_path"),
    [
        ("demo-artifacts", "data/feedback.jsonl"),
        ("artifacts", "demo-data/feedback.jsonl"),
    ],
)
def test_training_rejects_mixed_demo_paths(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    artifact_dir: str,
    feedback_path: str,
) -> None:
    monkeypatch.setattr(config, "ARTIFACT_DIR", tmp_path / artifact_dir)
    monkeypatch.setattr(config, "FEEDBACK_PATH", tmp_path / feedback_path)

    with pytest.raises(ValueError, match="refusing to mix demo and non-demo"):
        train.validate_training_paths()


@pytest.mark.parametrize(
    ("artifact_dir", "feedback_path"),
    [
        ("artifacts", "data/feedback.jsonl"),
        ("demo-artifacts", "demo-data/feedback.jsonl"),
    ],
)
def test_training_accepts_consistently_scoped_paths(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    artifact_dir: str,
    feedback_path: str,
) -> None:
    monkeypatch.setattr(config, "ARTIFACT_DIR", tmp_path / artifact_dir)
    monkeypatch.setattr(config, "FEEDBACK_PATH", tmp_path / feedback_path)

    train.validate_training_paths()
