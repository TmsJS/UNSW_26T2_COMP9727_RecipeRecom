import type { Recipe } from "./recipe";
import type { DietPreference } from "./searchHistory";

export type StudyRecommendationRequest = {
  ingredients: string[];
  diet: DietPreference;
  consentAccepted: true;
  consentVersion: string;
};

export type StudyRecommendationResult = {
  sessionId: string;
  recommendations: Recipe[];
  modelVersion: string;
  responseTimeMs: number;
};

export type StudyAnswers = {
  selectedRecipeId: number | null;
  relevance: number;
  usefulness: number;
  acceptance: number;
  easeOfUse: number;
  satisfaction: number;
  optionalComment?: string;
};

export type StudyResponse = {
  sessionId: string;
  selectedRecipeId: number | null;
  selectedRank: number | null;
  submittedAt: string;
};
