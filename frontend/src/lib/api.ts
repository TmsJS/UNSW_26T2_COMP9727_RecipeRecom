import type { AuthUser } from "../types/auth";
import type { Recipe } from "../types/recipe";
import type { DietPreference, SearchHistoryItem } from "../types/searchHistory";
import type {
  StudyAnswers,
  StudyRecommendationRequest,
  StudyRecommendationResult,
  StudyResponse,
} from "../types/study";

const API_BASE_URL =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, "") ??
  "http://127.0.0.1:8000";

const TOKEN_STORAGE_KEY = "fridgefind-token";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const getToken = (): string | null => {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
};

export const setToken = (token: string | null): void => {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage failures (e.g. private browsing) - session just
    // won't persist across reloads.
  }
};

type RequestOptions = {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  auth?: boolean;
};

async function apiFetch<TResponse>(
  path: string,
  { method = "GET", body, auth = false }: RequestOptions = {},
): Promise<TResponse> {
  const headers: Record<string, string> = {};

  // ngrok's free browser interstitial can intercept cross-origin GET
  // requests before they reach FastAPI. This header is only needed when a
  // local Vite frontend talks directly to an ngrok-free.dev backend.
  if (API_BASE_URL.includes(".ngrok-free.dev")) {
    headers["ngrok-skip-browser-warning"] = "true";
  }

  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (auth) {
    const token = getToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(
      "Could not reach the server. Please check your connection and try again.",
      0,
    );
  }

  if (response.status === 204) {
    return undefined as TResponse;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const payload = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : null;

  if (!response.ok) {
    const detail =
      (payload && typeof payload === "object" && "detail" in payload
        ? (payload as { detail?: unknown }).detail
        : null) ?? response.statusText;

    throw new ApiError(
      typeof detail === "string" ? detail : "Something went wrong.",
      response.status,
    );
  }

  return payload as TResponse;
}

// ---- Auth --------------------------------------------------------------

type TokenResponse = {
  access_token: string;
  token_type: string;
  user: AuthUser;
};

const handleTokenResponse = (response: TokenResponse): AuthUser => {
  setToken(response.access_token);
  return response.user;
};

export const register = async (
  name: string,
  email: string,
  password: string,
): Promise<AuthUser> => {
  const response = await apiFetch<TokenResponse>("/api/auth/register", {
    method: "POST",
    body: { name, email, password },
  });
  return handleTokenResponse(response);
};

export const login = async (
  email: string,
  password: string,
): Promise<AuthUser> => {
  const response = await apiFetch<TokenResponse>("/api/auth/login", {
    method: "POST",
    body: { email, password },
  });
  return handleTokenResponse(response);
};

export const continueAsGuest = async (): Promise<AuthUser> => {
  const response = await apiFetch<TokenResponse>("/api/auth/guest", {
    method: "POST",
  });
  return handleTokenResponse(response);
};

export const getCurrentUser = async (): Promise<AuthUser> =>
  apiFetch<AuthUser>("/api/auth/me", { auth: true });

export const logout = (): void => {
  setToken(null);
};

// ---- Recipes / recommendations -----------------------------------------

type RecommendationRequestBody = {
  ingredients: string[];
  diet: DietPreference;
  topN?: number;
};

export const getRecommendations = async (
  payload: RecommendationRequestBody,
): Promise<Recipe[]> =>
  apiFetch<Recipe[]>("/api/recipes/recommendations", {
    method: "POST",
    body: payload,
    auth: true,
  });

export const listRecipes = async (): Promise<Recipe[]> =>
  apiFetch<Recipe[]>("/api/recipes");

export type RecipeDetail = Recipe & {
  averageRating: number;
  ratingCount: number;
};

export const getRecipe = async (recipeId: number): Promise<RecipeDetail> =>
  apiFetch<RecipeDetail>(`/api/recipes/${recipeId}`);


// ---- Search history ------------------------------------------------------

export const getHistory = async (): Promise<SearchHistoryItem[]> =>
  apiFetch<SearchHistoryItem[]>("/api/history", { auth: true });

export const createHistoryItem = async (
  ingredients: string[],
  selectedDiet: DietPreference,
  recommendedRecipeIds: number[],
): Promise<SearchHistoryItem> =>
  apiFetch<SearchHistoryItem>("/api/history", {
    method: "POST",
    body: { ingredients, selectedDiet, recommendedRecipeIds },
    auth: true,
  });

export const deleteHistoryItem = async (historyId: string): Promise<void> =>
  apiFetch<void>(`/api/history/${historyId}`, {
    method: "DELETE",
    auth: true,
  });

export const clearHistory = async (): Promise<void> =>
  apiFetch<void>("/api/history", { method: "DELETE", auth: true });

// ---- Ratings --------------------------------------------------------------

export type RatingOut = {
  id: number;
  userId: number;
  recipeId: number;
  rating: number;
  review: string | null;
  createdAt: string;
};

export const getRatings = async (recipeId: number): Promise<RatingOut[]> =>
  apiFetch<RatingOut[]>(`/api/recipes/${recipeId}/ratings`);

export const rateRecipe = async (
  recipeId: number,
  rating: number,
  review?: string,
): Promise<RatingOut> =>
  apiFetch<RatingOut>(`/api/recipes/${recipeId}/ratings`, {
    method: "POST",
    body: { rating, review },
    auth: true,
  });

// ---- Online user study ----------------------------------------------------

export const getStudyStatus = async (): Promise<{ completed: boolean }> =>
  apiFetch<{ completed: boolean }>("/api/study/status", { auth: true });

export const getStudyRecommendations = async (
  payload: StudyRecommendationRequest,
): Promise<StudyRecommendationResult> =>
  apiFetch<StudyRecommendationResult>("/api/study/recommendations", {
    method: "POST",
    body: payload,
    auth: true,
  });

export const submitStudyResponse = async (
  sessionId: string,
  payload: StudyAnswers,
): Promise<StudyResponse> =>
  apiFetch<StudyResponse>(`/api/study/sessions/${sessionId}/response`, {
    method: "POST",
    body: payload,
    auth: true,
  });
