export type Recipe = {
  id: number;
  name: string;
  image: string;
  matchPercentage: number;
  calories: number;
  cookingTime: number;
  missingIngredients: string[];
  ingredients: string[];
  instructions: string[];
  diet: "Vegetarian" | "Vegan" | "Non-Vegetarian";
};