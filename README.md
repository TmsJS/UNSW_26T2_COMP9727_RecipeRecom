# FridgeFind — Smart Fridge Recipe Recommender

COMP9727 group project: enter available ingredients and a dietary preference
to receive five recipes ranked by an ingredient-first hybrid recommender.

## Project Deployment
Click: https://recital-blandness-feed.ngrok-free.dev

## Project layout

```text
frontend/   React + TypeScript + Vite + Tailwind application
backend/    FastAPI + SQLAlchemy + SQLite + trained Food.com recommender
```

The frontend is connected to the backend for authentication, recommendations,
recipe details, ratings, search history, and the one-time online user study.
The backend loads the trained
`recsys.Recommender` once at startup and exposes it through
`POST /api/recipes/recommendations`.

## Quick start

Train the model and start the backend by following
[`backend/README.md`](backend/README.md). Then start the frontend:

```bash
cd frontend
npm install
npm run dev
```

- App: <http://localhost:5173>
- User study: <http://localhost:5173/study>
- API docs: <http://127.0.0.1:8000/docs>

Model methodology, evaluation and serving decisions are documented in
[`notebooks/METHOD.md`](notebooks/METHOD.md).
