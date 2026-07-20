# How the model was developed (Recipe_v3)

The development history of the recommendation pipeline: what was built, what was
tried and discarded, and the evidence behind each decision. The research record
itself is `Recipe_v3.ipynb`; the production translation is `../recsys/` (see
`../HANDOFF.md`).

## TL;DR (the 30-second version)

We built an ingredient-based recipe recommender on the Food.com dataset (218k
recipes after cleaning, 1.13M ratings). We tried three ranking approaches —
content-based ingredient matching, SVD collaborative filtering, and item-kNN.
Naive evaluation crowned kNN, but that turned out to be a popularity artifact:
under a fair evaluation (targets and negatives from the same pool), kNN fell to
worse-than-random and was dropped, SVD was indistinguishable from random, and
**content matching was the only method that beat chance**. So the final model is
content-primary: IDF-weighted ingredient matching (rare ingredients count more
than salt), with SVD retained at ≤25% weight as a personalisation slot that
becomes useful once real user feedback accumulates. New users get pure
ingredient matching — that's the cold-start story.

---

## 1. Data preparation — Food.com Kaggle dataset

Started from 231,637 recipes and 1.13M user ratings
(`shuyangli94/food-com-recipes-and-user-interactions`). The list-like columns
(`ingredients`, `tags`, `steps`, `nutrition`) are stored as strings and had to
be parsed. Ingredients were normalised into matching keys: lowercase,
preparation words dropped ("chopped", "diced", "fresh"...), lemmatised to
singular ("tomatoes" -> "tomato"). Diet categories (vegan is a subset of
vegetarian) were derived from the user-supplied tags — the only diet signal in
the dataset.

**Cleaning decisions** (each checked against the data before applying):

- dropped duplicate/missing names (1,452 rows);
- dropped cook times of 0 or over 5 hours (the column contains garbage values up
  to 2 *billion* minutes);
- dropped recipes with 0 or more than 5,000 calories.

Final catalogue: **218,231 recipes**.

## 2. Components built

- **Popularity score.** Raw average rating was tried first and rejected — a
  recipe with a single 5-star rating tops the chart. Replaced with a
  Bayesian-shrunk rating (prior strength = median rating count), min-maxed to
  [0, 1]. Also reused as the CF fallback score for recipes the CF model has
  never seen.
- **Content-based matching, two variants.** Plain coverage
  `|user ∩ recipe| / |recipe|` (interpretable — this is the % shown on cards)
  and IDF-weighted coverage (pantry staples like salt count for almost nothing;
  used for ranking). Recipes missing more than 4 ingredients get a x0.5 penalty.
- **Collaborative filtering, two variants.** SVD (50 factors) on the full
  ratings matrix, and item-based kNN — which cannot scale to 230k items (the
  item-item similarity matrix is infeasible), so it was fit on the 6,000
  most-rated recipes.
- **Hybrid.** `alpha * content + (1 - alpha) * CF`, with alpha adapting to the
  user's rating history; a brand-new/anonymous user gets alpha = 1.0 (pure
  ingredient matching), which is the cold-start mechanism.

## 3. Evaluation design

Time-based leave-last-out: each user's most recent >=4-star rating held out as
the target, SVD retrained without the held-out ratings (leakage-free), target
ranked against 100 randomly sampled negatives, scored with HitRate@5 / MRR@5 /
NDCG@5, plus catalogue coverage as a diversity guardrail.

## 4. First results — and why we didn't trust them

| Model | HitRate@5 | NDCG@5 |
|---|---|---|
| Item-kNN | **0.232** | **0.180** |
| Hybrid (alpha=0.5) | 0.139 | 0.087 |
| Content | 0.132 | 0.085 |
| SVD | 0.103 | 0.069 |

kNN looked like the clear winner. But its setup was suspicious: the held-out
targets are popular in-core recipes, while random negatives almost never fall in
the 6,000-recipe core — kNN gives all out-of-core items one flat fallback score,
so it was effectively just separating "known popular recipe" from a wall of tied
unknowns. That is a popularity/exposure artifact, not taste modelling.

A second clue pointed the same way: kNN had the *best* rating accuracy
(RMSE 0.49 vs SVD's 0.73) yet this didn't translate to ranking — which is why
rating-accuracy metrics were rejected as the selection criterion altogether.

## 5. The fair re-evaluation — the decisive experiment

Re-ran with targets **and** negatives both drawn from the same 6,000-recipe
core, so no model gets a free in-core/out-of-core separation. Chance level =
5/101 ≈ 0.0495:

| Model | HitRate@5 | vs chance |
|---|---|---|
| Content | **0.083** | **only method above chance** (n=879, ≈4.6 sigma) |
| Hybrid | 0.084 | ≈ content (CF adds nothing) |
| SVD | 0.041 | ≈ random |
| Item-kNN | 0.027 | *worse* than random |

## 6. What was kept, what was discarded, and why

- **Dropped: item-kNN.** Its lead was entirely a sampling artifact; under fair
  evaluation it was the worst model. (HANDOFF explicitly warns against
  resurrecting it without re-running the fair evaluation.)
- **Dropped: rating accuracy (RMSE/MAE) as the model-selection target.** It
  anti-correlated with ranking quality here.
- **Dropped: pure CF (alpha = 0).** Clearly the worst point in the alpha sweep.
- **Kept: content-based IDF matching as the primary signal** — the only method
  with real evidence behind it.
- **Kept at reduced weight: SVD, capped at 25% (alpha floor = 0.75).** The alpha
  sweep peaked at 0.75 (though it is statistically flat across 0.5-1.0). CF is
  near-useless on this dataset (99.998% sparse; 73% of users rated exactly
  once), but the slot is retained because it becomes useful once our own users
  generate dense feedback via `/feedback` + retraining.

## 7. Productionisation (`../recsys/`) — deltas from the notebook

Three deliberate serving-time changes, documented in `../HANDOFF.md`
("Serving-time deviations from the notebook"):

1. alpha floor raised 0.3 -> 0.75, per the evidence above;
2. `MIN_INGREDIENTS = 4` guardrail — the notebook's own demo showed
   `[egg, water]` recipes flooding the top-5 at 100% match;
3. inverted-index candidate retrieval + CF scored only for the top-200 content
   matches (~13 ms per query vs seconds for exhaustive scoring).

## Honest caveats

- The offline evaluation measures "predict the user's next rated recipe" — a
  proxy task, not the fridge-matching task itself. The product experience is
  validated by the feedback loop, not these numbers.
- The final ranking is by IDF-weighted score, so a lower-coverage card can
  legitimately outrank a higher-coverage one ("ranked by relevance").
- Diet labels are tag-only and unverified — see "Known limitations / future
  work" in `../HANDOFF.md`.
