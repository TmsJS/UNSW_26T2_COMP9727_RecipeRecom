# FridgeFind: Smart Fridge Recipe Recommender

COMP9727 group project: enter available ingredients and a dietary preference
to receive five recipes ranked by an ingredient-first hybrid recommender.

## Deployment

The current hosted app is available at
<https://recital-blandness-feed.ngrok-free.dev>.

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

## One-command presentation demo

After installing the backend dependencies and Food.com dataset, run this from
the repository root:

```bash
./prepare_demo.sh
```

It seeds the isolated synthetic personas, trains only `demo-artifacts/`, runs
all acceptance checks, and generates the comparison table. See
[`backend/demo/README.md`](backend/demo/README.md) for credentials and launch
instructions. To start the correctly configured API afterward, run
`python -m demo.serve_demo` from `backend/`.
