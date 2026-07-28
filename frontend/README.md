# FridgeFind Frontend

React, TypeScript, Vite and Tailwind single-page application for FridgeFind.

## Frontend & Backend Local Setup and run

```bash
npm install
npm run dev
```

The app runs at <http://localhost:5173> and expects the backend at
<http://127.0.0.1:8000> by default. 

Override backend URL when necessary if truly deployed:
```bash
VITE_API_URL=https://recital-blandness-feed.ngrok-free.dev npm run dev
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

Recommendations, recipe details, ratings, and search history now come from the
FastAPI backend. The old static recipe sample file is no longer used as the
application's data source.

