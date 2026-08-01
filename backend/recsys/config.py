"""Central configuration for the recipe recommender.

Every tunable lives here so the serving behaviour can be changed without
touching model code. Values marked (validated) were chosen from the offline
evaluation in Recipe_v3.ipynb -- change them only with new evidence.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # .../backend
PROJECT_ROOT = BASE_DIR.parent                             # repo root


def _default_data_dir() -> Path:
    """Find the dataset. Supports both `backend/data/` and a shared `data/` at
    the project root (which is where the Kaggle CSVs currently live)."""
    for candidate in (BASE_DIR / "data", PROJECT_ROOT / "data"):
        if (candidate / "RAW_recipes.csv").exists():
            return candidate
    return BASE_DIR / "data"                               # first-run default


DATA_DIR = Path(os.getenv("RECSYS_DATA_DIR", _default_data_dir()))
ARTIFACT_DIR = Path(os.getenv("RECSYS_ARTIFACT_DIR", BASE_DIR / "artifacts"))

# Raw inputs (Kaggle: shuyangli94/food-com-recipes-and-user-interactions)
RECIPES_CSV = DATA_DIR / "RAW_recipes.csv"
INTERACTIONS_CSV = DATA_DIR / "RAW_interactions.csv"

# Ratings collected from our own users; folded in on the next retrain.
# RECSYS_FEEDBACK_PATH overrides this independently of DATA_DIR, so a demo run
# can reuse the large raw CSVs while writing its feedback somewhere isolated.
FEEDBACK_PATH = Path(os.getenv("RECSYS_FEEDBACK_PATH", DATA_DIR / "feedback.jsonl"))

# Application user IDs are shifted into their own namespace before they reach
# the model, so they can never collide with historical Food.com user IDs.
# Training and serving must agree on this value, hence it lives here.
MODEL_USER_ID_OFFSET = 10_000_000_000

# --- Cleaning (mirrors the validated notebook pipeline) ---------------------
MAX_MINUTES = 300
MAX_CALORIES = 5000

# --- Content scoring -------------------------------------------------------
# Recipes shorter than this are excluded. Without it, 1-2 ingredient recipes
# ("poached egg" = [egg, water]) score a perfect 100% coverage and dominate the
# top-5, which is useless for a "cook what's in my fridge" product.
# NOTE: this filter is NOT part of the evaluated notebook pipeline -- the offline
# metrics were measured without it. The failure mode it prevents is visible in
# the notebook's stored demo output; the value 4 itself is a product judgment.
MIN_INGREDIENTS = 4

# Soft penalty for recipes needing many extra ingredients (design 3.1).
MISSING_PENALTY_THRESHOLD = 4
MISSING_PENALTY_FACTOR = 0.5

# Optional "use up my fridge" term: blends |matched|/|user ingredients| into the
# content score. 0.0 reproduces the evaluated behaviour exactly. Try 0.2-0.3 if
# results feel like they under-use what the user actually has.
UTILISATION_WEIGHT = 0.0

# --- Hybrid blend: score = alpha * content + (1 - alpha) * CF --------------
# (validated) The alpha sweep peaked at 0.75, and on a popularity-controlled
# evaluation the CF term performed no better than random. So alpha starts at 1.0
# (content only) for a brand-new user and decays no further than ALPHA_FLOOR --
# CF never gets more than 25% of the weight.
#
# When real user feedback makes CF competitive, LOWER ALPHA_FLOOR to let the
# collaborative signal matter more. That is the main dial to revisit.
ALPHA_K = 10
ALPHA_FLOOR = 0.75

# Only the top-N content matches get a CF score (CF is the expensive part: the
# notebook scored and min-max normalised over the whole filtered catalogue, but
# ~20k surprise predict() calls per query would cost seconds against the ~13 ms
# budget). A latency approximation, not evaluated offline -- see the
# "Serving-time deviations from the notebook" section of notebooks/METHOD.md.
CF_SHORTLIST = 200

# Upper bound on candidates pulled from the inverted index per query.
CANDIDATE_CAP = 20000

TOP_N = 5

# --- SVD (collaborative filtering) ----------------------------------------
SVD_FACTORS = 50
SVD_REG = 0.05
SVD_EPOCHS = 20
SVD_SEED = 42

DIETS = ("all", "vegetarian", "vegan", "omnivore", "gluten-free")
