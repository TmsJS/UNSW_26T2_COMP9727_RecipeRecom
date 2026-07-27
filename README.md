# Recipe Recommender (COMP9727)

Ingredient-based recipe recommender: enter what's in your fridge plus a dietary
preference, get the top-5 recipes you can actually make.

## Structure

| Path | What |
|---|---|
| `src/` | React + TypeScript + Vite frontend |
| `backend/` | Recommendation **model pipeline** (Python) — see [`backend/HANDOFF.md`](backend/HANDOFF.md) |
| `backend/notebooks/` | Research notebook the model was derived from |

The model is a plain Python object; `backend/serve.py` is a *reference* FastAPI
wrapper showing how to call it, not a finished service.

**Backend integration starts here → [`backend/HANDOFF.md`](backend/HANDOFF.md)**

---

# React + TypeScript + Vite

COMP9727 (UNSW 26T2) group project: a hybrid (content-based + collaborative
filtering) recipe recommender. Given the ingredients a user has on hand and
an optional diet preference, the app recommends the best-matching recipes.

## Project layout

This is a two-part monorepo:

```
UNSW_26T2_COMP9727_RecipeRecom/
├── frontend/     React + TypeScript + Vite + Tailwind web app
└── backend/      FastAPI + SQLAlchemy + SQLite API + ML recommender
```

See each folder's own README for setup/run instructions:
- [`frontend/README.md`](frontend/README.md)
- [`backend/README.md`](backend/README.md)

## Quick start

**Backend** (from `backend/`):
```bash
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

**Frontend** (from `frontend/`):
```bash
npm install
npm run dev
```
App: http://localhost:5173

> Note: the frontend is not yet wired up to call the backend API — it
> currently uses `localStorage` and a static recipe list. See
> `backend/README.md` for the API contract it's designed to match.

## Architecture

- **Frontend**: React 19 + React Router + Tailwind CSS, built with Vite.
- **Backend**: FastAPI app exposing `/api/auth`, `/api/users`, `/api/recipes`,
  `/api/recipes/{id}/ratings`, and `/api/history` — see `backend/README.md`
  for the full endpoint list.
- **Recommender**: hybrid scoring (`Hybrid Score = alpha * Content Score +
  (1 - alpha) * Collaborative Score`). The content-based half (ingredient
  overlap) is implemented and working today; the collaborative-filtering
  half (SVD trained on the Food.com dataset) is scaffolded as a stub in
  `backend/app/ml/` for the ML teammate to implement — see
  `backend/app/ml/README.md`.
