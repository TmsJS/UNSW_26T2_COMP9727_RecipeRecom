# FridgeFind Backend

FastAPI backend for the Smart Fridge Recipe Recommender (COMP9727 project).

## Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
copy .env.example .env        # optional, defaults work out of the box
```

## Run

```bash
uvicorn app.main:app --reload
```

- API base URL: `http://127.0.0.1:8000`
- Interactive docs (Swagger UI): `http://127.0.0.1:8000/docs`
- On first run, a SQLite file `fridgefind.db` is created and seeded with 5
  sample recipes (same ones currently hardcoded in `src/data/recipes.ts`).

## Project structure

```
app/
  main.py              FastAPI app entrypoint, CORS, startup DB seeding
  core/
    config.py          Settings (env vars / .env)
    security.py         Password hashing + JWT helpers
  db/
    base.py             SQLAlchemy declarative base
    session.py          Engine/session + get_db dependency
    seed.py             Sample recipe seeding
  models/               SQLAlchemy ORM models (User, Recipe, Rating, SearchHistory)
  schemas/              Pydantic request/response models (API contract)
  api/
    deps.py             get_current_user / get_current_user_optional
    auth.py             /api/auth/*
    users.py            /api/users/*
    recipes.py          /api/recipes/* (list, detail, recommendations)
    ratings.py          /api/recipes/{id}/ratings
    history.py          /api/history/*
  services/
    recommender.py      Content-based baseline + hybrid-score seam for ML
  ml/                   ML teammate's integration point (see ml/README.md)
```

## API Endpoints

### Auth (`/api/auth`)
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | - | `{name, email, password}` -> `{access_token, user}` |
| POST | `/api/auth/login` | - | `{email, password}` -> `{access_token, user}` |
| POST | `/api/auth/guest` | - | Creates a guest user session |
| GET | `/api/auth/me` | Bearer | Current user |

### Users (`/api/users`)
| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/users/me` | Bearer | Current user profile |
| PATCH | `/api/users/me` | Bearer | `{name}` update |

### Recipes (`/api/recipes`)
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/recipes/recommendations` | optional | `{ingredients, diet, topN}` -> ranked recipes |
| GET | `/api/recipes` | - | List all recipes |
| GET | `/api/recipes/{id}` | - | Recipe detail incl. average rating |
| GET | `/api/recipes/{id}/ratings` | - | List ratings/reviews for a recipe |
| POST | `/api/recipes/{id}/ratings` | Bearer | `{rating, review?}` create/update your rating |

### History (`/api/history`)
| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/history` | Bearer | List current user's search history |
| POST | `/api/history` | Bearer | Save a search |
| DELETE | `/api/history/{id}` | Bearer | Delete one search |
| DELETE | `/api/history` | Bearer | Clear all history |

Authenticated requests use `Authorization: Bearer <access_token>`.

## Frontend integration notes

The response shapes are designed to match the existing frontend TypeScript
types 1:1 (camelCase fields):
- `UserOut` -> `src/types/auth.ts` `AuthUser`
- `RecipeRecommendation` -> `src/types/recipe.ts` `Recipe`
- `SearchHistoryOut` -> `src/types/searchHistory.ts` `SearchHistoryItem`

No frontend code was changed as part of this backend work - wiring the
React app to call these endpoints (instead of localStorage/static data) is
a separate follow-up task.

## ML integration

See [`app/ml/README.md`](app/ml/README.md) for exactly what the ML
teammate needs to implement and how it plugs into
`app/services/recommender.py`. The recommendation endpoint already works
today using a simple content-based (ingredient overlap) baseline; the
collaborative-filtering half will blend in automatically once
`app/ml/hybrid_model.py` is implemented, with no other code changes
required.
