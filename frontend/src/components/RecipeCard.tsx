import {
  Clock3,
  Flame,
  Heart,
  ListChecks,
  ShoppingBasket,
} from "lucide-react";
import type { Recipe } from "../types/recipe";

type RecipeCardProps = {
  recipe: Recipe;
  rank?: number;
  featured?: boolean;
  isFavorite: boolean;
  onToggleFavorite: (recipe: Recipe) => void;
  onViewRecipe: (recipe: Recipe) => void;
};

export default function RecipeCard({
  recipe,
  rank,
  featured = false,
  isFavorite,
  onToggleFavorite,
  onViewRecipe,
}: RecipeCardProps) {
  return (
    <article
      className={`flex h-full flex-col rounded-[26px] border bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-xl ${
        featured ? "border-[#c8ddcb]" : "border-[#eadbd2]"
      }`}
    >
      <div className={`flex flex-1 flex-col ${featured ? "p-6 md:p-8" : "p-5"}`}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            {rank !== undefined && (
              <p className="mb-2 text-xs font-bold uppercase tracking-[0.16em] text-[#8f452b]">
                {rank === 1 ? "Top recommendation · Rank 1" : `Rank ${rank}`}
              </p>
            )}
            <h3 className={`${featured ? "text-2xl md:text-3xl" : "text-xl"} font-bold text-[#2b1b13]`}>
              {recipe.name}
            </h3>
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <button
              type="button"
              onClick={() => onToggleFavorite(recipe)}
              aria-pressed={isFavorite}
              aria-label={
                isFavorite
                  ? `Remove ${recipe.name} from liked recipes`
                  : `Add ${recipe.name} to liked recipes`
              }
              className={`flex h-8 w-8 items-center justify-center rounded-full border transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b] focus-visible:ring-offset-2 ${
                isFavorite
                  ? "border-[#d98b75] bg-[#fde9e2] text-[#b84f3a]"
                  : "border-[#eadbd2] bg-white text-[#80695d] hover:border-[#d98b75] hover:text-[#b84f3a]"
              }`}
            >
              <Heart
                size={17}
                aria-hidden="true"
                className={isFavorite ? "fill-current" : ""}
              />
            </button>
            <span
              className="rounded-full bg-[#2f6f3e] px-3 py-1.5 text-xs font-bold text-white"
              aria-label={`Ingredient coverage: ${recipe.matchPercentage} percent on hand`}
              title="Percentage of this recipe's ingredients already on hand"
            >
              {recipe.matchPercentage}% on hand
            </span>
            <span className="rounded-full bg-[#fff0e7] px-3 py-1.5 text-xs font-semibold text-[#72584b]">
              {recipe.diet}
            </span>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-4 text-sm text-[#80695d]">
          <span className="flex items-center gap-1.5">
            <Flame size={17} className="text-[#d36d43]" />
            {recipe.calories} kcal
          </span>

          <span className="flex items-center gap-1.5">
            <Clock3 size={17} className="text-[#2f6f3e]" />
            {recipe.cookingTime} min
          </span>
        </div>

        <div className="mt-5 rounded-2xl bg-[#fff5ee] p-4">
          <p className="flex items-center gap-2 text-sm font-semibold text-[#a95d3e]">
            <ShoppingBasket size={17} />
            Missing ingredients
          </p>

          <div className="mt-3 flex flex-wrap gap-2">
            {recipe.missingIngredients.map((ingredient) => (
              <span
                key={ingredient}
                className="rounded-full bg-white px-3 py-1.5 text-xs font-medium text-[#865e4d]"
              >
                {ingredient}
              </span>
            ))}
          </div>
        </div>

        <div className="mt-auto pt-5">
          <button
            type="button"
            onClick={() => onViewRecipe(recipe)}
            className="flex w-full items-center justify-center gap-2 rounded-2xl bg-[#2f6f3e] px-5 py-3 font-semibold text-white transition hover:bg-[#285f35]"
          >
            <ListChecks size={18} />
            View Recipe
          </button>
        </div>
      </div>
    </article>
  );
}
