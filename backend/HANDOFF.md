# Recipe Recommender — Model Pipeline (handoff to backend)

Ingredient-based recipe recommender (COMP9727). Given the user's available
ingredients plus a dietary preference, it returns the top-5 matching recipes.

This is the **recommendation model**, packaged from the research notebook
(`notebooks/Recipe_v3.ipynb`) so it's callable from a real service. The method pipeline is
already built and validated — **you should not need to read the notebook, and
you shouldn't need to reimplement any of the scoring.**

## Who owns what

| | Files | Notes |
|---|---|---|
| **Model pipeline** (done, validated) | `recsys/`, `train.py` | The recommendation method: cleaning, ingredient normalisation, IDF, popularity, SVD, hybrid scoring, cold start. Please treat the scoring as settled — the numbers in "Why the model is the way it is" were measured against this method. Three deliberate serving-time deltas from the notebook are documented in "Serving-time deviations from the notebook" below. |
| **The service** (yours) | everything else | API framework, routing, auth, user accounts, persistence, deploy. |
| `serve.py` | reference only | A **working example** FastAPI app, not a mandate. It exists to prove the model works over HTTP and to show the wiring. Keep it, replace it, or lift the parts you want. |

## The integration point is three lines

You don't have to use my API design at all. The model is a plain Python object:

```python
from recsys.engine import Recommender

rec = Recommender.load()                       # load artifacts once, at startup
cards = rec.recommend(
    ["egg", "flour", "milk"],                  # user's ingredients
    diet="vegetarian",                         # all|vegetarian|vegan|omnivore|gluten-free
    user_id=None,                              # None = anonymous -> cold start
)                                              # -> list of 5 dicts (see API contract)
```

Everything below — the HTTP endpoints, the JSON shape, the feedback file — is
**one suggested way** to expose that call. The only hard requirements are:
load the artifacts once (not per request), and don't reimplement the scoring.

---

## Quickstart

> **Status: verified end-to-end.** `train.py` was run against the real Kaggle
> dataset (Python 3.12, pandas 3.0.3, numpy 2.5.1, scikit-surprise 1.1.5) and
> produced a **218,231-recipe catalogue — exactly matching the notebook**. Every
> API endpoint was then exercised, including validation and error paths.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. Data (~614 MB, NOT in the repo). Download it once:
mkdir -p data && cd data
kaggle datasets download -d shuyangli94/food-com-recipes-and-user-interactions
unzip -o food-com-recipes-and-user-interactions.zip && cd ..
#    Already have it elsewhere? Point at it instead of copying:
#      export RECSYS_DATA_DIR=/path/to/data

# 2. Build artifacts (~1.5 min: ~40 s CSV parse, ~12 s SVD, rest I/O)
python train.py

# 3. Serve
uvicorn serve:app --reload --port 8000
```

`config.py` looks for the data in `backend/data/` then `<repo root>/data/`, and
`RECSYS_DATA_DIR` / `RECSYS_ARTIFACT_DIR` override both.

Training writes `artifacts/model.pkl` (~232 MB) and `artifacts/recipes.parquet`
(~72 MB). Startup loads them in ~3.5 s; warm query latency is **~13 ms**.

Interactive API docs: <http://localhost:8000/docs>

```bash
curl -X POST localhost:8000/recommend -H 'content-type: application/json' \
  -d '{"ingredients":["egg","flour","milk","butter"],"diet":"vegetarian"}'
```

---

## File map

| File | Purpose |
|---|---|
| `recsys/config.py` | **Every tunable.** Change behaviour here, not in model code. |
| `recsys/normalize.py` | `norm_ing()` — ingredient text normalisation. Shared by train + serve. |
| `recsys/scoring.py` | Pure scoring maths (match, adaptive alpha, min-max). No I/O — unit-testable. |
| `recsys/engine.py` | `Recommender` — loads artifacts, answers queries. The main class. |
| `train.py` | Offline: raw CSVs → `artifacts/`. Run once at deploy; rerun only when feedback accumulates (see "When to retrain"). |
| `serve.py` | FastAPI app: `/recommend`, `/feedback`, `/health`, `/diets`. |
| `tests/test_scoring.py` | Pins the settled scoring maths. Run `python -m pytest` from `backend/`. |
| `notebooks/METHOD.md` | Development history: what was tried, what was dropped, and the evidence. |

`data/` and `artifacts/` are gitignored — both are large and regenerable.

---

## How a request is served

1. **Dietary hard filter** — disallowed recipes are *removed*, never just ranked down.
2. **Candidate shortlist** — the inverted index pulls only recipes sharing an
   ingredient with the user, walking their ingredients **rarest-first** (starting
   from `salt` would pull the whole catalogue).
3. **Content match** — plain coverage `|U∩R|/|R|` for the displayed %, IDF-weighted
   coverage for ranking, ×0.5 penalty if >4 ingredients are missing.
4. **CF score** — SVD, applied only to the top 200 content matches.
5. **Hybrid blend** — `α·content + (1−α)·CF`, both min-max normalised.
6. **Top 5 cards.**

### Cold start
A request with no `user_id` (anonymous or brand-new user) gets `α = 1.0` — pure
ingredient matching, no CF involved. This is the system's cold-start mechanism;
it needs no special-casing from you.

### Serving-time deviations from the notebook

Serving deliberately differs from the notebook run the offline numbers came from
in exactly three places. Each is auditable:

| Deviation | Why it exists | Evidence status |
|---|---|---|
| `ALPHA_FLOOR = 0.75` (the notebook's helper used 0.3) | The fair-protocol α sweep peaks at exactly 0.75, and SVD scores at/below random, so CF is capped at 25% weight. | Backed by the notebook's validation-fold α sweep + fair in-core evaluation. The 0.3 in the notebook is the superseded value. |
| `MIN_INGREDIENTS = 4` (no such filter in the notebook) | Without it, 1–2 ingredient recipes (`[egg, water]`) score a perfect 100% match and flood the top-5. | The failure mode is visible in the notebook's stored demo output; the threshold value **4** itself is a product judgment, not evaluated offline. |
| Inverted-index candidates + `CF_SHORTLIST = 200` (the notebook scores the whole filtered catalogue) | Latency: ~20k surprise `predict()` calls per query costs O(seconds) against the ~13 ms budget. Min-max normalisation therefore runs over the shortlist, not the full set. | Engineering necessity. With α ≥ 0.75 the ranking impact is small, but note the offline metrics were measured on exhaustive scoring. |

---

## API contract (reference implementation — `serve.py`)

> This is a suggestion, not a spec. The authoritative interface is
> `Recommender.recommend()` above; these endpoints just wrap it. Change the
> shapes freely to suit your service — the `results` items are exactly the dicts
> that method returns.

**`POST /recommend`**
```jsonc
// request
{ "ingredients": ["egg","flour","milk"], "diet": "vegetarian", "user_id": 38094, "top_n": 5 }

// response
{ "count": 5, "diet": "vegetarian", "results": [
  { "recipe_id": 12345, "name": "crazy pancakes", "diet": "Vegetarian",
    "match_pct": 80.0,
    "matched": ["egg","flour","milk"],
    "missing": ["butter"],
    "n_ingredients": 5, "calories": 312.4, "minutes": 25,
    "steps": ["mix the dry ingredients", "..."],   // already a real array
    "ingredients": ["butter","egg","flour","milk","salt"],
    "score": 0.9812, "alpha": 0.75 }
]}
```

Request `diet` ∈ `all | vegetarian | vegan | omnivore | gluten-free` — drive the
filter dropdown off `GET /diets`. Vegan is a strict subset of vegetarian. An
unknown diet string makes `Recommender.recommend()` raise `ValueError` (it used
to silently fall back to `all`); `serve.py` already validates before calling.

**`POST /feedback`** — `{user_id, recipe_id, rating?: 1-5, thumb?: "up"|"down"}`.
Appends to `data/feedback.jsonl`; the next `train.py` run folds ratings into the
model. At least one of `rating`/`thumb` is required.

Two things to know before wiring this up:

- **⚠️ `user_id` shares a namespace with the Food.com dataset's user ids.**
  `train.py` folds feedback straight into that interactions table, so if your
  app's user 38094 collides with Food.com's user 38094, the new user inherits a
  stranger's rating history, α, and CF taste. Allocate app user ids that cannot
  collide — e.g. offset them by `10_000_000_000`.
- **Thumbs are currently write-only.** `train.py` folds in numeric ratings only;
  `thumb: up/down` events are stored for future use but do not affect the model
  yet. Don't promise users otherwise in the UI.

---

## Frontend integration (`src/types/recipe.ts`)

The API is snake_case (Python convention); the existing `Recipe` type is
camelCase. Write one adapter and the rest is direct:

| `Recipe` field | API field | Note |
|---|---|---|
| `id` | `recipe_id` | |
| `name` | `name` | |
| `matchPercentage` | `match_pct` | already 0–100 |
| `calories` | `calories` | |
| `cookingTime` | `minutes` | |
| `missingIngredients` | `missing` | |
| `ingredients` | `ingredients` | |
| `instructions` | `steps` | |
| `diet` | `diet` | returned in your exact casing — no remap needed |
| `image` | **— none —** | see below |

Three things to plan for:

1. **⚠️ There are no images.** The Food.com dataset has no image URLs, so the API
   cannot supply `image`. The mock data in `src/data/recipes.ts` uses Unsplash
   links. You need a decision: a category-based placeholder, a generated
   illustration, or make `image` optional in the type. **This will block the
   recipe cards rendering as designed**, so decide early.
2. **Ingredient strings are normalised** — lowercase and singularised
   (`"eggs"` → `"egg"`, `"diced tomatoes"` → `"tomato"`). They're matching keys,
   not display copy. Title-case them in the UI if you want them to look like the
   mock data.
3. **`diet` on a card is one of 3 values; the *filter* has 5.** Gluten-free is a
   filter, not a category — a gluten-free recipe still reports
   `Vegetarian`/`Vegan`/`Non-Vegetarian`. Your `Recipe` type needs no change; only
   the dropdown does.

---

## Config dials that actually matter

| Setting | Default | Why |
|---|---|---|
| `ALPHA_FLOOR` | `0.75` | CF never exceeds 25% weight. **Lower this once real feedback makes CF useful** — the most important dial to revisit. |
| `MIN_INGREDIENTS` | `4` | Excludes trivially short recipes. Without it `[egg, water]` scores a perfect 100% match and floods the top-5. |
| `UTILISATION_WEIGHT` | `0.0` | Set to ~0.2–0.3 to reward recipes that use *more* of the user's fridge. `0.0` reproduces the evaluated behaviour exactly. |
| `CF_SHORTLIST` | `200` | Latency/quality trade-off. Lower = faster. |
| `CANDIDATE_CAP` | `20000` | Upper bound on recipes scored per query. |

---

## Gotchas (please read before debugging)

1. **`scikit-surprise` may compile from source.** Prebuilt wheels exist for macOS
   arm64 / common CPython versions (installs in seconds). On some Linux/Docker
   images pip falls back to a source build needing a C compiler — historically the
   most likely thing to break a deploy. Test the install in your real target image
   early. Fallback: `pip install numpy && pip install --no-build-isolation scikit-surprise`.

2. **⚠️ Cards are NOT ordered by `match_pct`.** Ranking uses the IDF-weighted score
   (a 25%-coverage recipe can outrank a 50% one, because the ingredients it
   matched are more distinctive). A user reading "25% match" above "50% match"
   will find that confusing. **Frontend decision:** either label the list "ranked
   by relevance", or sort the 5 returned cards by `match_pct` before display.
   Don't change the ranking itself — that's the validated behaviour.

3. **A no-match query returns `count: 0`, not a fallback.** If none of the user's
   ingredients are in the 13k-ingredient vocabulary, you get an empty list. This
   is deliberate: showing popular-but-unrelated recipes at 0% match on a "cook
   what I have" screen is worse than an honest empty state. Show a "try different
   ingredients" prompt.

4. **NLTK data must exist before the first request.** `ensure_nltk()` downloads it,
   but in a container run it at **build** time or the first request stalls on a
   network call.

5. **Never normalise ingredients differently in train vs serve.** If they diverge,
   matching silently returns nothing. Both import `recsys.normalize` — keep it so.

6. **Artifacts load once at startup**, not per request (`serve.py` lifespan).

7. **`steps`/`ingredients` are already real arrays.** `train.py` parses them; the
   raw CSV stores them as strings that merely *look* like lists. Don't re-parse.

8. **CORS is currently `allow_origins=["*"]`.** Restrict it to the Vite dev server
   origin (and later the deployed frontend) before shipping.

9. **Feedback storage is append-only JSONL** — deliberately simple. Swapping in a
   real DB touches exactly one function (`serve.feedback`).

10. **⚠️ `data/feedback.jsonl` is the one file in `data/` that is NOT regenerable.**
    The Kaggle CSVs and `artifacts/` can always be rebuilt; collected user
    feedback cannot. It lives in a gitignored directory, so back it up before
    cleaning `data/`, and add it to whatever backup story your service has.

---

## When to retrain

The Kaggle dataset is historical and never changes, and `train.py` is fully
seeded — rerunning it on the same inputs produces identical artifacts. The ONLY
input that changes over time is `data/feedback.jsonl` (our own users' ratings),
and SVD is a batch model with no online updates: a rating does nothing until a
retrain folds it into the SVD factors, popularity scores, and the per-user
rating counts that drive α decay.

So the cadence is **event-driven, not scheduled**: run `train.py` once at
deploy, then rerun when meaningful feedback has accumulated (realistically
hundreds of ratings — CF is capped at 25% weight and needs dense data to
matter). A nightly cron is harmless but pointless until the app has active
raters.

## Known limitations / future work

**Diet labels are tag-only.** `category` comes solely from Food.com's
user-supplied `vegetarian`/`vegan` tags. Filtering fails safe (untagged
vegetarian recipes are excluded, meat is never served to a vegetarian), but a
recipe *wrongly tagged* vegetarian would pass the filter, and untagged
vegetarian dishes display as "Non-Vegetarian" on cards. The planned follow-up,
deferred to keep the handoff stable, is model-pipeline work (not yours):

1. **Audit first**: build a meat/fish/gelatin blocklist over the normalised
   ingredient vocabulary (the Kaggle `ingr_map.pkl` can help) and count recipes
   tagged vegetarian that contain a blocklisted ingredient — this measures how
   trustworthy the tags actually are before changing anything.
2. **Then optionally demote**: strip the vegetarian/vegan label from recipes
   failing the check. Ingredient evidence may only ever REMOVE a
   vegetarian/vegan claim, never add one — ambiguous ingredients
   (Worcestershire sauce, stock, marshmallow) make positive inference unsafe.

Until then: the UI must not present the diet filter as verified or
allergy-safe.

## Why the model is the way it is

Offline evaluation used a time-based leave-last-out split (each user's most recent
4–5★ rating held out for test, the second-most-recent used as a validation fold
for tuning α), scored with HitRate/MRR/NDCG@5. Full development history, including
the discarded approaches, is in `notebooks/METHOD.md`.

- **Content-based matching is the primary signal, by evidence.** On a
  popularity-controlled (in-core) evaluation it was the *only* method to clearly beat
  the 0.0495 random baseline (content HitRate@5 ≈ 0.090, ≈5.5σ; n=879). SVD (≈0.036)
  and item-kNN (≈0.031) both fell *below* random.
- **Hence `ALPHA_FLOOR = 0.75`.** α is tuned on the validation fold under the *same*
  popularity-controlled protocol (tuning on naive negatives would inherit the
  popularity bias and wrongly favour CF). Under it the sweep peaks at exactly
  α=0.75 — a 25% CF blend that even edges out pure content — while pure CF is worst.
  CF is weak on this dataset (99.998% sparse; 73% of users have exactly one rating),
  so it is capped at 25% weight — retained at low weight only because it becomes
  genuinely more useful once *your* users generate dense feedback, which is what
  `/feedback` + the retrain are for.
- **Item-kNN was evaluated and deliberately dropped.** It looked best under naive
  negative sampling (NDCG 0.18), but that was a popularity artifact — it collapsed
  to 0.016, worst of all models, once targets and negatives were drawn from the
  same pool. Don't resurrect it without re-running that fair evaluation.
- **Why SVD (and not a neural CF model):** it is the right-sized latent-factor
  baseline for a 99.998%-sparse matrix (few parameters, regularises cleanly where
  neural CF overfits), trains in ~12 s on CPU with no GPU, and emits one scalar per
  (user, recipe) that drops straight into the hybrid blend. Neural alternatives
  (NCF/GNN/sequence) are a separate benchmark, expected to hit the same sparsity wall.
- **There is no ranking loss to select.** Content matching is deterministic
  (untrained); SVD uses `surprise`'s fixed regularised squared-error objective —
  we tune factors/reg/epochs, not the loss. Losses like BPR/InfoNCE/DirectAU only
  matter for the embedding-based benchmark, not this pipeline.

## Please don't

- Don't "improve" the cleaning steps in `train.py` casually — the evaluation
  numbers were measured against those exact choices.
- Don't use the IDF score as the displayed match % — it isn't a fraction of
  anything a user can see. Use `match_pct` (plain coverage).
- Don't port anything from the notebook's evaluation cells — that's offline
  analysis, not serving code.
