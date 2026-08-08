"""Paths and tunable values for the recipe recommender."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # .../backend
PROJECT_ROOT = BASE_DIR.parent                             # repo root


def _default_data_dir() -> Path:
    """Find the dataset in ``backend/data`` or the repository-level ``data``."""
    for candidate in (BASE_DIR / "data", PROJECT_ROOT / "data"):
        if (candidate / "RAW_recipes.csv").exists():
            return candidate
    return BASE_DIR / "data"                               # first-run default


DATA_DIR = Path(os.getenv("RECSYS_DATA_DIR", _default_data_dir()))
ARTIFACT_DIR = Path(os.getenv("RECSYS_ARTIFACT_DIR", BASE_DIR / "artifacts"))

# Raw inputs (Kaggle: shuyangli94/food-com-recipes-and-user-interactions)
RECIPES_CSV = DATA_DIR / "RAW_recipes.csv"
INTERACTIONS_CSV = DATA_DIR / "RAW_interactions.csv"

# App ratings included in the next retrain. The independent override lets the
# demo reuse raw CSVs while keeping its feedback isolated.
FEEDBACK_PATH = Path(os.getenv("RECSYS_FEEDBACK_PATH", DATA_DIR / "feedback.jsonl"))

# Keep application IDs separate from historical Food.com user IDs.
MODEL_USER_ID_OFFSET = 10_000_000_000

# Cleaning values evaluated in Recipe_v3.ipynb.
MAX_MINUTES = 300
MAX_CALORIES = 5000

# Content scoring. The minimum removes trivial recipes that can dominate on
# coverage alone; it is a product guardrail, not an evaluated model parameter.
MIN_INGREDIENTS = 4

# Soft penalty for recipes needing many extra ingredients.
MISSING_PENALTY_THRESHOLD = 4
MISSING_PENALTY_FACTOR = 0.5

# Optional blend with |matched| / |user ingredients|. Zero matches the evaluated
# scoring function.
UTILISATION_WEIGHT = 0.0

# Hybrid: score = alpha * content + (1 - alpha) * CF.
# The validation sweep favoured 0.75; guests start at 1.0.
ALPHA_K = 10
ALPHA_FLOOR = 0.75

# Score CF only for the strongest content candidates. This serving-time latency
# optimisation was not part of the offline evaluation.
CF_SHORTLIST = 200

# Upper bound on candidates pulled from the inverted index per query.
CANDIDATE_CAP = 20000

TOP_N = 5

# SVD parameters.
SVD_FACTORS = 50
SVD_REG = 0.05
SVD_EPOCHS = 20
SVD_SEED = 42

DIETS = ("all", "vegetarian", "vegan", "omnivore", "gluten-free")
