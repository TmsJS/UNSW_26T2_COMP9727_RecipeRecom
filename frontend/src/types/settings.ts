import type { DietPreference } from "./searchHistory";

export type AppearanceMode = "light" | "dark";

export type CuisinePreference =
  | "No preference"
  | "Australian"
  | "Chinese"
  | "Indian"
  | "Italian"
  | "Japanese"
  | "Mediterranean"
  | "Mexican"
  | "Thai";

export type MaximumCookingTime =
  | "No limit"
  | "15 minutes"
  | "30 minutes"
  | "45 minutes"
  | "60 minutes";

export type FrontendSettings = {
  displayName: string;
  defaultDiet: DietPreference;
  preferredCuisine: CuisinePreference;
  maximumCookingTime: MaximumCookingTime;
  avoidedIngredients: string;
  appearance: AppearanceMode;
};
