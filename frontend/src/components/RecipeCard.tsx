import {
  Clock3,
  Flame,
  ListChecks,
  ShoppingBasket,
} from "lucide-react";
import type { Recipe } from "../types/recipe";

type RecipeCardProps = {
  recipe: Recipe;
  rank?: number;
  featured?: boolean;
  onViewRecipe: (recipe: Recipe) => void;
};

export default function RecipeCard({
  recipe,
  rank,
  featured = false,
  onViewRecipe,
}: RecipeCardProps) {
  return (
    <article
      className={`h-full overflow-hidden rounded-[26px] border bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-xl ${
        featured
          ? "border-[#c8ddcb] lg:grid lg:grid-cols-[minmax(0,1.15fr)_minmax(320px,0.85fr)]"
          : "flex flex-col border-[#eadbd2]"
      }`}
    >
      <div
        className={`relative shrink-0 overflow-hidden ${
          featured ? "h-60 lg:h-full lg:min-h-[430px]" : "h-52"
        }`}
      >
        <img
          src={recipe.image}
          alt={recipe.name}
          className="h-full w-full object-cover transition duration-500 hover:scale-105"
        />

        <span className="absolute left-3 top-3 rounded-full bg-[#2f6f3e] px-3 py-1.5 text-xs font-bold text-white shadow-md">
          {recipe.matchPercentage}% match
        </span>

        <span className="absolute right-3 top-3 rounded-full bg-white/95 px-2.5 py-1.5 text-[11px] font-semibold text-[#72584b] shadow">
          {recipe.diet}
        </span>
      </div>

      <div className="flex flex-1 flex-col p-5">
        {rank !== undefined && (
          <p className="mb-2 text-xs font-bold uppercase tracking-[0.16em] text-[#8f452b]">
            {rank === 1 ? "Best match · Rank 1" : `Rank ${rank}`}
          </p>
        )}

        <h3 className="text-xl font-bold text-[#2b1b13]">
          {recipe.name}
        </h3>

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
