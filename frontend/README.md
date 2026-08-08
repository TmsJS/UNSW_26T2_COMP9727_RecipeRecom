# FridgeFind Frontend

React, TypeScript, Vite and Tailwind single-page application for FridgeFind.

## Local setup

```bash
npm install
npm run dev
```

The app runs at <http://localhost:5173> and expects the backend at
<http://127.0.0.1:8000> by default. 

Set a different backend URL when needed:

```bash
VITE_API_URL=https://your-backend.example npm run dev
```

## Build

```bash
npm run build
```

## Backend integration

The frontend is connected to the FastAPI backend through `src/lib/api.ts`.
This file provides the shared API functions used by the React pages and
components. It is responsible for:

- registering users, logging in, and creating guest sessions;
- sending the user's ingredients and dietary preference to the hybrid
  recommender;
- loading recipe details and submitting recipe ratings or reviews;
- creating, listing, and deleting the current user's search history.

After login or guest access, the backend returns a JWT access token. The
frontend saves this token in the browser's `localStorage` and includes it in
authenticated API requests. Because the token is stored locally, the user
remains signed in after refreshing the page until the token expires or the
user logs out.

Recommendations, recipe details, ratings, and search history come from the
FastAPI backend. The legacy sample in `src/data/recipes.ts` is not imported by
the application.
