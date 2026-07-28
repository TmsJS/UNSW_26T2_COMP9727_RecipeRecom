import type { DietPreference } from "./searchHistory";

export type AppearanceMode = "light" | "dark";

export type FrontendSettings = {
  displayName: string;
  defaultDiet: DietPreference;
  preferredCuisine: string;
  maximumCookingTime: string;
  avoidedIngredients: string;
  appearance: AppearanceMode;
};
