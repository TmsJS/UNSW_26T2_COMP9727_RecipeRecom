# FridgeFind Backend

FastAPI, SQLite and the trained recommender based on Food.com for the COMP9727 group project.

Thomas has deployed frontend & backend, so if you are not interested with backend implementation details, just visit: https://recital-blandness-feed.ngrok-free.dev

If you want to deploy backend on your own machine, you can follow guides below:

## Backend & ML requirements Setup

Use CPython 3.12:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows, activate venv with:

```powershell
.venv\Scripts\activate
```

The `.env` step is optional in development because defaults are built in.

## Database

Development uses the local `fridgefind.db` SQLite file, so there is no database server to start. The backend creates the authoritative schema automatically on first startup.
SQLite foreign keys are enabled on every application connection.

Databases from older branches are not supported. Development data is local and
gitignored, so remove an old `fridgefind.db` before starting the backend if its
schema does not match the current models.

## Download Dataset and Train model artifacts

Download the Food.com dataset once:

```bash
mkdir -p data
cd data
kaggle datasets download -d shuyangli94/food-com-recipes-and-user-interactions
unzip -o food-com-recipes-and-user-interactions.zip
cd ..
```

Train Recommender Model & Build the serving artifacts:

```bash
python train.py
```

This writes:

```text
artifacts/model.pkl
artifacts/recipes.parquet
```

Both `data/` and `artifacts/` are intentionally gitignored.
Set `RECSYS_DATA_DIR` or `RECSYS_ARTIFACT_DIR` to use another location.

## Optional test before run

```bash
python -m pytest -q
```

## Run Backend

```bash
python -m uvicorn app.main:app --reload
```

- API: <http://127.0.0.1:8000>
- Swagger: <http://127.0.0.1:8000/docs>
- Health/model metadata: <http://127.0.0.1:8000/api/health>

The application loads the trained recommender once at startup.
Missing artifacts cause startup to fail with an instruction to run `python train.py`.

Example recommendation request:

```bash
curl -X POST http://127.0.0.1:8000/api/recipes/recommendations \
  -H 'Content-Type: application/json' \
  -d '{
    "ingredients": ["egg", "flour", "milk", "butter"],
    "diet": "Vegetarian",
    "topN": 5
  }'
```

## Architecture

```text
app/
  main.py              FastAPI entrypoint, DB creation, CORS, model lifecycle
  core/
    config.py          Settings (env vars / .env)
    security.py         Password hashing + JWT helpers
  db/
    base.py             SQLAlchemy declarative base
    session.py          Engine/session, SQLite safeguards, get_db
  models/
    user.py            User accounts, guest accounts, ratings/history relations
    recipe.py          Cached recipe content and aggregate rating fields
    rating.py          One rating/review per user and recipe pair
    search_history.py  Saved ingredient searches and recommended recipe IDs
    user_study.py      One-time study sessions, Top-5 choices, and survey answers
  schemas/
    auth.py            Registration and login request validation
    token.py           JWT login/guest response with current user
    user.py            User profile response and update request
    recipe.py          Recommendation, recipe detail, and search request contracts
    rating.py          Rating/review request and response contracts
    history.py         Search-history create and response contracts
    user_study.py           Consent, Top-5 study, survey, and completion contracts
  api/
    deps.py            DB/auth/model dependencies shared by protected routes
    auth.py            Register, login, guest session, and current-user endpoints
    users.py           Read and update the current user profile
    recipes.py         Recipe list, detail, and recommendation endpoints
    ratings.py         Recipe rating/review read and upsert endpoints
    history.py         Search-history list, create, delete, and clear endpoints
    user_study.py           Protected online user-study endpoints
  services/
    recommender.py      API-to-recsys adapter and recipe cache
    feedback.py         Ratings for the next offline retrain
user_study/
  export_user_study.py  Anonymous completed-study CSV export
recsys/
  engine.py            Candidate generation and hybrid ranking
  normalize.py         Shared ingredient normalisation
  scoring.py           Content/hybrid scoring functions
  config.py            Model paths and tunables
demo/
  personas.json        Synthetic persona definitions and rating histories
  seed_demo_personas.py  Create the demo users/ratings/feedback snapshot
  compare_personas.py  Guest vs persona ranking comparison
  verify_demo.py       Pass/fail acceptance checks for the demo
tests/                 Scoring and application integration tests
  test_scoring.py                  Content scoring, normalisation, and adaptive-alpha unit tests
  test_engine_hybrid.py            Cold-start vs personalized ranking, no artifacts required
  test_database.py                 SQLite foreign-key and lock-timeout configuration tests
  test_recommender_integration.py  Recsys adapter, recipe cache, API, config-path, and feedback tests
  test_feedback_export.py          Latest SQLite ratings to atomic JSONL snapshot tests
  test_demo_seed.py                Demo seeding safety and idempotency tests
  test_study.py                    Top-5 user-study session, response, and validation tests
train.py               Raw Food.com CSVs -> serving artifacts
export_feedback.py     Latest SQLite ratings -> deduplicated feedback.jsonl
```

### Where the model actually lives

`recsys/` is the authoritative production model implementation: candidate
generation, content scoring, the collaborative term and the hybrid blend all
happen there. `app/services/recommender.py` is an **adapter**, not a second
scoring model; it translates frontend diet labels, offsets application user IDs,
maps model cards onto the API schema and caches recommended recipes in SQLite.

There is no `app/ml/` package and no `hybrid_model.py`. Those belonged to an
obsolete branch architecture and should not be restored. If you are looking for
"the model", it is `recsys/engine.py` and `recsys/scoring.py`.

### Cold start and hybrid activation

The final ranking is `alpha * content + (1 - alpha) * CF`, where alpha comes
from the number of ratings the **trained artifact** holds for that user:

- **Guests, and any user absent from the artifact, get `alpha = 1.00`** — pure
  ingredient ranking. The collaborative model is never called at all. This is the
  cold-start mechanism, not a fallback.
- **A user the artifact knows** gets alpha decaying towards `ALPHA_FLOOR = 0.75`,
  so content keeps at least 75% of the weight and SVD contributes at most 25%.
  The floor is deliberately high: CF measured no better than random on the
  Food.com data (see `../notebooks/METHOD.md`).

Internally each ranked card carries `content_score`, `cf_score` (`None` when CF
never ran), `hybrid_score`, `alpha`, `history_count` and `personalized`. These
are diagnostics for the demo and the tests; the public API response does not
expose them.

### How ratings reach the model

Ratings never update the model live. The loop is offline:

```text
in-app rating -> SQLite `ratings` -> export_feedback.py -> feedback.jsonl
              -> train.py -> artifacts/model.pkl -> user appears in
                 user_rating_counts -> hybrid ranking activates for them
```

Until a retrain runs, a user who has just rated ten recipes still ranks as a
cold start. That is expected behaviour, not a bug.

`POST /api/recipes/recommendations` calls the trained `recsys.Recommender`.
Returned Food.com recipes are cached in SQLite so the existing detail and
rating endpoints work without importing all 218,231 recipes into the database.
Application user IDs are offset by `recsys.config.MODEL_USER_ID_OFFSET` before
entering the Food.com model namespace, so a local user 7 is model user
10000000007 and can never collide with a real Food.com account. Training and
serving import that one constant.
Numeric ratings are appended to the configured feedback file (by default
`data/feedback.jsonl`) and are incorporated by the next `python train.py` run.

Before **retraining**, replace the append-only file with the authoritative latest
rating for each user/recipe pair from SQLite:

```bash
python export_feedback.py
python train.py
```

The export preserves the JSON shape expected by `train.py`, applies the same
model-user-ID offset used by the serving adapter, and atomically replaces
the feedback file so a failed export cannot leave a partial training input.

`RECSYS_FEEDBACK_PATH` overrides the feedback location independently of
`RECSYS_DATA_DIR`. That is how the demo below trains against the full Food.com
CSVs while reading an isolated synthetic feedback snapshot.

See `../notebooks/METHOD.md` for detailed ML model methodology and evaluation.

## Hybrid personalization demo

`demo/` contains a reproducible demonstration that the cold-start and
personalized paths behave differently: two synthetic personas with fabricated
rating histories are seeded, retrained into isolated artifacts, and shown to
rank the same query differently from each other and from a guest.

For the complete preparation workflow, run this once from the repository root:

```bash
./prepare_demo.sh
```

The individual commands below are retained for troubleshooting.

```bash
ALLOW_SYNTHETIC_DEMO_DATA=1 DATABASE_URL=sqlite:///./fridgefind-demo.db RECSYS_FEEDBACK_PATH=./demo-data/feedback.jsonl python -m demo.seed_demo_personas
python -m demo.train_demo
RECSYS_ARTIFACT_DIR=./demo-artifacts python -m demo.verify_demo
RECSYS_ARTIFACT_DIR=./demo-artifacts python -m demo.compare_personas
python -m demo.serve_demo
```

The seeder refuses to run unless `ALLOW_SYNTHETIC_DEMO_DATA=1` is set and both
the database URL and feedback path contain `demo`. The training wrapper pins
the demo paths itself and verifies the snapshot against `personas.json`. Normal
training also refuses mixed demo/non-demo feedback and artifact paths.

**The personas are synthetic.** They are not real users, not user-study
participants, and not evidence that personalization improves outcomes. They
demonstrate that the mechanism works. See `demo/README.md` for the full operator
guide, the exact presentation query and the artifact checksums.

## Evaluation and user study

Model alternatives are compared offline in `../notebooks/Recipe_v3.ipynb`.
The reproducible leave-last-out results are documented in
`../notebooks/METHOD.md` as HitRate@5, MRR@5, and NDCG@5. The production
application serves the selected content-heavy hybrid model.

The authenticated `/study` frontend route runs a one-time online evaluation:

1. participant reads and accepts the consent statement;
2. the server records one ordered Top-5 from the final hybrid model;
3. participant selects one recipe they would cook, or “None of these”;
4. participant answers five 1–5 questions on relevance, usefulness,
   acceptance, ease of use, and satisfaction.

Study answers are stored only in `study_sessions` / `study_responses`; they are
never written to the feedback file and never train the model. Normal recipe star
ratings remain the real interaction signal included by the next `python train.py`
run. Study responses, in-app ratings and the synthetic demo personas are three
separate data sources; do not present one as another.

Export completed study data without account names or email addresses:

```bash
python -m user_study.export_user_study --output user_study.csv
```

## API endpoints

### Auth (`/api/auth`)

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | No | Register and receive a JWT |
| POST | `/api/auth/login` | No | Log in and receive a JWT |
| POST | `/api/auth/guest` | No | Create a guest session |
| GET | `/api/auth/me` | Bearer | Current user |

### Recipes and ratings

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/recipes/recommendations` | Optional | Return model-ranked recipes |
| GET | `/api/recipes` | No | List recipes cached in SQLite |
| GET | `/api/recipes/{id}` | No | Recipe detail and rating aggregate |
| GET | `/api/recipes/{id}/ratings` | No | Recipe ratings/reviews |
| POST | `/api/recipes/{id}/ratings` | Bearer | Create or update your rating |

### History (`/api/history`)

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/history` | Bearer | Current user's searches |
| POST | `/api/history` | Bearer | Save a search |
| DELETE | `/api/history/{id}` | Bearer | Delete one search |
| DELETE | `/api/history` | Bearer | Clear all searches |

### User study (`/api/study`)

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/study/status` | Bearer | Check whether this user already completed the study |
| POST | `/api/study/recommendations` | Bearer | Record consent and generate the fixed Top-5 |
| POST | `/api/study/sessions/{id}/response` | Bearer | Submit one choice and the five answers |
