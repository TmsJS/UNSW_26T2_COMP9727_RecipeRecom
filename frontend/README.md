# FridgeFind Frontend

React + TypeScript + Vite + Tailwind CSS single-page app for the Smart
Fridge Recipe Recommender (COMP9727 project).

## Setup

```bash
npm install
```

## Run (development)

```bash
npm run dev
```

App runs at http://localhost:5173

## Build

```bash
npm run build
```

## Project structure

```
src/
  App.tsx           Main app shell: routing, auth state, search state
  main.tsx           React entrypoint
  data/recipes.ts     Static sample recipe data (placeholder until wired to backend)
  types/              Shared TypeScript types (AuthUser, Recipe, SearchHistoryItem)
  pages/
    Login.tsx          Login / register / guest screen
    Recommendations.tsx View recommended recipes for a search
    History.tsx         View/manage past searches
  components/
    RecipeCard.tsx      Recipe display card
```

## Current state & backend integration

This frontend currently runs fully client-side:
- Auth (`AuthUser`) is stored in `localStorage`, no real password checking.
- Search history is stored per-user in `localStorage`.
- Recipes come from the static `src/data/recipes.ts` list, with match
  percentage etc. not actually computed from ingredients.

The `../backend` FastAPI service implements matching endpoints designed to
be a drop-in replacement (see `../backend/README.md`), but the frontend has
not yet been updated to call them. That integration (adding an API client,
storing a JWT, replacing the `localStorage` calls in `App.tsx`) is a
follow-up task.
