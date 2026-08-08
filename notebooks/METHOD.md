# How the model was developed (Recipe_v3)

The development history of the recommendation pipeline: what was built, what was
tried and discarded, and the evidence behind each decision. The research record
itself is `Recipe_v3.ipynb`; the production translation is
`../backend/recsys/` (see `../backend/README.md`).

## TL;DR (the 30-second version)

We built an ingredient-based recipe recommender on the Food.com dataset (218k
recipes after cleaning, 1.13M ratings). We tried three ranking approaches -
content-based ingredient matching, SVD collaborative filtering, and item-kNN.
Naive evaluation crowned kNN, but that turned out to be a popularity artifact:
under a fair evaluation (targets and negatives from the same pool), kNN fell to
worse-than-random and was dropped, SVD also landed below random, and
**content matching was the only method that beat chance**. So the final model is
content-primary: IDF-weighted ingredient matching (rare ingredients count more
than salt), with SVD retained at ≤25% weight as a personalisation slot that
becomes useful once real user feedback accumulates. New users get pure
ingredient matching - that's the cold-start story.
NCF and DeepFM were added as neural baselines and both beat random chance
(naive protocol, n=1854: NCF HitRate@5 = 0.070, DeepFM 0.079), but neither comes
close to content matching's 0.132 under that same protocol - the limit is
sparsity, not model capacity.

---

## 1. Data preparation - Food.com Kaggle dataset

Started from 231,637 recipes and 1.13M user ratings
(`shuyangli94/food-com-recipes-and-user-interactions`). The list-like columns
(`ingredients`, `tags`, `steps`, `nutrition`) are stored as strings and had to
be parsed. Ingredients were normalised into matching keys: lowercase,
preparation words dropped ("chopped", "diced", "fresh"...), lemmatised to
singular ("tomatoes" -> "tomato"). Diet categories (vegan is a subset of
vegetarian) were derived from the user-supplied tags - the only diet signal in
the dataset.

**Cleaning decisions** (each checked against the data before applying):

- dropped duplicate/missing names (1,452 rows);
- dropped cook times of 0 or over 5 hours (the column contains garbage values up
  to 2 *billion* minutes);
- dropped recipes with 0 or more than 5,000 calories.

Final catalogue: **218,231 recipes**.

## 2. Components built

- **Popularity score.** Raw average rating was tried first and rejected - a
  recipe with a single 5-star rating tops the chart. Replaced with a
  Bayesian-shrunk rating (prior strength = median rating count), min-maxed to
  [0, 1]. Also reused as the CF fallback score for recipes the CF model has
  never seen.
- **Content-based matching, two variants.** Plain coverage
  `|user ∩ recipe| / |recipe|` (interpretable - this is the % shown on cards)
  and IDF-weighted coverage (pantry staples like salt count for almost nothing;
  used for ranking). Recipes missing more than 4 ingredients get a x0.5 penalty.
- **Collaborative filtering, two variants.** SVD (50 factors) on the full
  ratings matrix, and item-based kNN - which cannot scale to 230k items (the
  item-item similarity matrix is infeasible), so it was fit on the 6,000
  most-rated recipes.
- **Hybrid.** `alpha * content + (1 - alpha) * CF`, with alpha adapting to the
  user's rating history; a brand-new/anonymous user gets alpha = 1.0 (pure
  ingredient matching), which is the cold-start mechanism.

## 3. Evaluation design

Time-based leave-last-out with a three-way split:

- **TEST** = each user's most recent >=4-star rating (final reporting only -
  never tuned on);
- **VALIDATION** = each user's second-most-recent positive, carved out of train,
  used *only* to tune the hybrid weight alpha;
- **TRAIN** = everything earlier (taste profiles + the SVD used for reporting).

The target is ranked against 100 randomly sampled negatives, scored with
HitRate@5 / MRR@5 / NDCG@5, plus catalogue coverage as a diversity guardrail.
SVD is retrained without the held-out ratings (leakage-free); the alpha sweep
uses a *separate* SVD that has seen neither validation nor test, so no
hyperparameter ever touches the test set. (Note: with a single held-out item per
user, HitRate@5 equals Recall@5 and Precision@5 = HitRate@5 / 5, so these slide
metrics are covered under different names.)

### Why SVD for the CF term

SVD (matrix factorisation) was chosen over fancier collaborative filters because
it fits this project's constraints:

- **Right size for the data.** The rating matrix is 99.998% sparse with 73% of
  users having a single rating. SVD's handful of latent factors regularise
  cleanly here, where a high-capacity neural CF model would mostly overfit.
- **Cheap and dependency-light.** Trains in ~12 s on CPU via `scikit-surprise`,
  no GPU - it slots into a nightly-style retrain and a plain Python service.
- **Clean hybrid interface.** It emits one scalar per (user, recipe) that drops
  straight into `alpha * content + (1 - alpha) * CF`.
- **Held up under fair evaluation.** It matched/edged the item-kNN alternative on
  ranking once the popularity artifact was removed, and is retained as the
  low-weight personalisation term. Heavier CF models (NCF / GNN / sequence) are
  the subject of a separate benchmark, expected to be limited by the same
  sparsity.

### On the "select a loss function" step

Recommender workflow diagrams include a loss-function choice (Sampled Softmax,
InfoNCE, BPR, DirectAU, margin-based, ...). That step does **not** apply to the
methods chosen here: content matching is a deterministic IDF-weighted set
overlap with nothing to train, and SVD is fit by `surprise` with a fixed
regularised squared-error objective (we tune factors / regularisation / epochs,
not the loss family). Ranking losses are a property of the embedding-based
models - they become relevant only in the NCF/GNN/sequence benchmark, not in
this pipeline.

## 4. First results - and why we didn't trust them

| Model | HitRate@5 | NDCG@5 |
|---|---|---|
| Item-kNN | **0.232** | **0.181** |
| Content | 0.132 | 0.085 |
| Hybrid (alpha=0.5) | 0.129 | 0.084 |
| SVD | 0.105 | 0.069 |

kNN looked like the clear winner. But its setup was suspicious: the held-out
targets are popular in-core recipes, while random negatives almost never fall in
the 6,000-recipe core - kNN gives all out-of-core items one flat fallback score,
so it was effectively just separating "known popular recipe" from a wall of tied
unknowns. That is a popularity/exposure artifact, not taste modelling.

A second clue pointed the same way: kNN had the *best* rating accuracy
(RMSE 0.49 vs SVD's 0.73) yet this didn't translate to ranking - which is why
rating-accuracy metrics were rejected as the selection criterion altogether.

## 5. The fair re-evaluation - the decisive experiment

Re-ran with targets **and** negatives both drawn from the same 6,000-recipe
core, so no model gets a free in-core/out-of-core separation. Chance level =
5/101 ≈ 0.0495:

| Model | HitRate@5 | MRR@5 | NDCG@5 | vs chance |
|---|---:|---:|---:|---|
| Content | **0.0922** | **0.0467** | **0.0578** | **only method clearly above chance** (n=879, ≈5.5σ) |
| Hybrid (α=0.5) | 0.0808 | 0.0429 | 0.0521 | below content - a 50/50 blend doesn't help |
| SVD | 0.0364 | 0.0193 | 0.0235 | below random |
| Item-kNN | 0.0307 | 0.0112 | 0.0160 | *worse* than random |

*(Evaluations use a fixed per-call RNG seed, so these are reproducible and
independent of cell run-order. The finding is the ordering: content clearly beats
the 0.0495 baseline; SVD and kNN fall below it.)*

## 6. What was kept, what was discarded, and why

- **Dropped: item-kNN.** Its lead was entirely a sampling artifact; under fair
  evaluation it was the worst model. Do not resurrect it without re-running
  the fair evaluation.
- **Dropped: rating accuracy (RMSE/MAE) as the model-selection target.** It
  anti-correlated with ranking quality here.
- **Dropped: pure CF (alpha = 0).** Clearly the worst point in the alpha sweep.
- **Kept: content-based IDF matching as the primary signal** - the only method
  with real evidence behind it.
- **Kept at reduced weight: SVD, capped at 25% (alpha floor = 0.75).** Alpha is
  tuned on the validation fold under the *same* popularity-controlled (in-core)
  protocol as the model comparison, **not** on naive negatives, which
  would inherit the popularity bias and wrongly recommend a CF-heavy blend (a
  naive-negative sweep peaks near alpha=0.25, i.e. 75% CF; that is the same
  artifact that inflates kNN). Under the fair protocol the sweep rises
  monotonically to a peak at **alpha=0.75** - exactly the production floor - with
  alpha=0.75 (25% CF) even edging out pure content (alpha=1.0), while pure CF
  (alpha=0) is worst. CF is near-useless on this dataset (99.998%
  sparse; 73% of users rated exactly once), but the slot is retained because it
  becomes useful once our own users generate dense feedback. That path is
  in-app ratings -> SQLite `ratings` table -> `export_feedback.py` -> JSONL ->
  `train.py`; there is no online learning.
- **Added as benchmarks: NCF and DeepFM.** Both neural models beat the random
  baseline, evaluated under the **naive** protocol (`evaluate()`, negatives drawn
  from the full catalogue, n=1854):

  | Model | HitRate@5 | MRR@5 | NDCG@5 | Coverage |
  |---|---:|---:|---:|---:|
  | DeepFM | 0.0787 | 0.0386 | 0.0484 | 0.0650 |
  | NCF | 0.0696 | 0.0316 | 0.0409 | 0.0682 |

  DeepFM edges out NCF. Neither closes the gap with content-based matching, which
  scores **0.132** under that same naive protocol (§4). The 0.092 content figure
  in §5 is from the *fair in-core* protocol (n=879) and is **not** comparable to
  these numbers - NCF and DeepFM were never re-run in-core. The bottleneck is data
  sparsity - 99.998% sparse matrix, 73% of users with a single rating - not model
  capacity.

## 7. Productionisation (`../backend/recsys/`) - deltas from the notebook

Three deliberate serving-time changes, described in `../backend/README.md`:

1. alpha floor raised 0.3 -> 0.75, per the evidence above;
2. `MIN_INGREDIENTS = 4` guardrail - the notebook's own demo showed
   `[egg, water]` recipes flooding the top-5 at 100% match;
3. inverted-index candidate retrieval + CF scored only for the top-200 content
   matches (~13 ms per query vs seconds for exhaustive scoring).

## Honest caveats

- The offline evaluation measures "predict the user's next rated recipe" - a
  proxy task, not the fridge-matching task itself. The product experience is
  validated by the feedback loop, not these numbers.
- The final ranking is by IDF-weighted score, so a lower-coverage card can
  legitimately outrank a higher-coverage one ("ranked by relevance").
- Diet labels are tag-only and unverified: they come straight from Food.com's
  crowd-sourced tags, so they should not be relied on for a genuine dietary
  restriction.
- The synthetic persona demo in `../backend/demo/` validates system mechanics
  only. Its personas are fabricated, so it shows that the
  feedback-to-retraining-to-personalization path works; it says nothing about
  real-world recommendation quality and is not user-study evidence.
