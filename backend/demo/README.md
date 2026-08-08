# Hybrid personalization demo

> **Synthetic demonstration data.** The two personas in `personas.json` are
> fabricated. Their ratings are not real users, not user-study responses, and not
> evidence that personalization improves anyone's experience. They exist to show
> that the implemented mechanism (rate -> export -> retrain -> personalized
> ranking) works end to end.

## What this demonstrates

| Case | Rating history in artifact | Alpha | Behaviour |
|---|---:|---:|---|
| Guest / new user | none | `1.00` | pure ingredient ranking, SVD never called |
| Persona A (plant forward) | 30 | `0.75` | content-primary ranking, reranked by Persona A's history |
| Persona B (meat and savoury focused) | 30 | `0.75` | content-primary ranking, reranked by Persona B's history |

Ingredient relevance stays dominant because `ALPHA_FLOOR = 0.75` caps the
collaborative contribution at 25%. New ratings do **not** change the model
immediately; they only take effect after the export-and-retrain cycle below.

## The presentation query

Use exactly this for all three users:

```text
ingredients: garlic, onion, rice, mushroom, butter, beef broth, coconut milk, worcestershire sauce
diet:        All Recipes
top N:       5
```

The same diet for all three is deliberate. If the personas used different diet
filters, any difference in results could be explained by the hard dietary filter
rather than by personalization.

## Demo credentials

Public demo-only credentials, committed on purpose. Never reuse them anywhere.

| Local ID | Model ID | Email | Password |
|---:|---:|---|---|
| 910001 | 10000910001 | `demo-plant@example.com` | `DemoOnly-Plant-2026` |
| 910002 | 10000910002 | `demo-meat@example.com` | `DemoOnly-Meat-2026` |

## One-command preparation

After installing the backend dependencies and Food.com dataset, run from the
repository root:

```bash
./prepare_demo.sh
```

The script locates the project's virtual environment and performs steps 1-4
below. It stops at the first failure. A successful run ends with `DEMO READY`.

## Manual operator instructions

These are the equivalent individual commands. Run them from `backend/` with the
virtualenv active only when troubleshooting.

### 1. Seed the demo database and feedback snapshot

```bash
ALLOW_SYNTHETIC_DEMO_DATA=1 DATABASE_URL=sqlite:///./fridgefind-demo.db RECSYS_FEEDBACK_PATH=./demo-data/feedback.jsonl python -m demo.seed_demo_personas
```

Idempotent: running it twice produces the same users, ratings and snapshot. It
refuses to run unless `ALLOW_SYNTHETIC_DEMO_DATA=1` and both the database URL
and the feedback path contain `demo`. It also rejects a database containing
ratings from users not listed in `personas.json`, preventing accidental mixed
or stale feedback from entering the presentation artifact.

Expected output: 30 ratings per persona, 60 feedback events.

### 2. Train isolated demo artifacts

```bash
python -m demo.train_demo
```

Takes roughly one minute. The wrapper first confirms that the feedback snapshot
exactly matches `personas.json`, then pins all input and output paths inside the
demo. It writes `demo-artifacts/model.pkl` and `demo-artifacts/recipes.parquet`
and never overwrites `backend/artifacts/`.

Expected metadata: `n_app_users: 2`, `n_feedback_ratings: 60`.

### 3. Verify the demo is presentation-ready

```bash
RECSYS_ARTIFACT_DIR=./demo-artifacts python -m demo.verify_demo
```

Exits 0 only when all 31 checks pass. If anything fails it prints exactly what.

### 4. Produce the diagnostic comparison table

```bash
RECSYS_ARTIFACT_DIR=./demo-artifacts python -m demo.compare_personas
```

Writes `demo-output/comparison.json` and `demo-output/comparison.md`. Pass
`--ingredients`, `--diet` and `--top-n` to try a different query.

### 5. Run the application against the demo model

```bash
python -m demo.serve_demo
```

The launcher pins the demo database and artifacts before FastAPI is imported,
then verifies that both documented passwords match the seeded hashes. If port
8000 is already occupied, stop the old backend with Ctrl+C before running it.

Frontend, from another terminal:

```bash
cd ../frontend && npm install && npm run dev
```

`frontend/.env` must contain `VITE_API_URL=http://127.0.0.1:8000`.

Confirm `/api/health` reports `n_app_users: 2`. If it reports `0`, the server is
loading the wrong artifact directory.

## Recorded state

### Baseline before this work (`backend/artifacts/`, captured 2026-08-01)

```text
meta        : built_at 2026-07-30T06:43:19Z, n_recipes 218231,
              n_interactions 1132367, n_ingredients_vocab 13018
app users   : 0
sha256      : model.pkl        697a784f8ff9806431a014cfa2fdd84a01cef838cf301e8d942639813b30432c
              recipes.parquet  42f3e33eb506abeca471585fb9d9e05c806b8cd965f888f2831e0c5d1f2fa2fc
```

Baseline cold-start query `tomato, onion, garlic, rice, beans` / `all` / top 5,
all at `alpha = 1.00`:

```text
1  69761   frijoles refritos  classic mexican refried beans
2  500043  afghan eggs and tomato  tukhum bonjan or agay bonjan
3  14764   solo sweet onion rice
4  42217   easy roasted garlic salsa fresca
5  16465   perfect crock pot rice
```

These checksums must still match after the demo work: the demo never writes to
`backend/artifacts/`.

### Presentation artifacts (`backend/demo-artifacts/`)

```text
meta        : pipeline_version recipe-v3-hybrid-demo-v1, n_recipes 218231,
              n_interactions 1132427, n_ingredients_vocab 13018,
              n_feedback_ratings 60, n_app_users 2
sha256      : model.pkl        5acf8640a35972d14b0f7967798a26bbd36563add5ded73c7f499b2d2b27ac52
              recipes.parquet  de6454f401c0af4548ad99239c91abd7e79bb765addefbc2e6b874f463a03f82
```

Note: `meta.built_at` is a timestamp inside `model.pkl`, so retraining produces a
different checksum even with identical inputs. These hashes identify *this*
training run. Every presenter must receive both files from the same run, and the
ranking they produce is deterministic.

### Result on the presentation query

| user | rank 1 | rank 2 | rank 3 | rank 4 | rank 5 |
|---|---|---|---|---|---|
| Guest | 308897 | 455420 | 314589 | 16465 | 403872 |
| Persona A | 455420 | 308897 | 314589 | 403872 | 233151 |
| Persona B | 314589 | 308897 | 455420 | 403872 | 233151 |

Both personas keep four of the guest's five recipes, so the results stay
ingredient-relevant, while their histories produce different top choices.
Persona A moves vegan coconut rice from rank 2 to rank 1. Persona B moves the
mushroom steak topper from rank 3 to rank 1. This is a mechanism demonstration,
not evidence that these synthetic preferences generalise to real users.

## Presentation wording

Use: "synthetic persona", "demonstration rating history", "offline retraining",
"adaptive content-primary hybrid", "mechanism validation".

Avoid: "real users preferred...", "our user study trained the model...", "the
model learns instantly", "the hybrid is always active", "this proves
personalization improves satisfaction".

## Files this generates (all git-ignored)

```text
backend/fridgefind-demo.db
backend/demo-data/feedback.jsonl
backend/demo-artifacts/model.pkl
backend/demo-artifacts/recipes.parquet
backend/demo-output/comparison.json
backend/demo-output/comparison.md
```

Share the artifacts through the team's agreed file-sharing location, never Git.
