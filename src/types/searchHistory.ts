export type DietPreference =
  | "All Recipes"
  | "Vegetarian"
  | "Vegan"
  | "Non-Vegetarian"
  | "Gluten-Free";

export type SearchHistoryItem = {
  id: string;
  ingredients: string[];
  selectedDiet: DietPreference;
  searchedAt: string;
  recommendedRecipeIds: number[];
};
