export type RecipeBase = {
  id: number;
  name: string;
  image: string;
  calories: number;
  cookingTime: number;
  ingredients: string[];
  instructions: string[];
  diet: "Vegetarian" | "Vegan" | "Non-Vegetarian";
};

export type Recipe = RecipeBase & {
  matchPercentage: number;
  missingIngredients: string[];
};

export type RecipeDetail = RecipeBase & {
  averageRating: number;
  ratingCount: number;
};

export type QuickFilter = "High Protein" | "Vegetable-Forward";
