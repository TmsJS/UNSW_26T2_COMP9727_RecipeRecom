import { Heart, Search } from "lucide-react";

import RecipeCard from "../components/RecipeCard";
import type { Recipe } from "../types/recipe";

type LikedRecipesProps = {
  recipes: Recipe[];
  onStartSearch: () => void;
  onToggleFavorite: (recipe: Recipe) => void;
  onViewRecipe: (recipe: Recipe) => void;
};

export default function LikedRecipes({
  recipes,
  onStartSearch,
  onToggleFavorite,
  onViewRecipe,
}: LikedRecipesProps) {
  if (recipes.length === 0) {
    return (
      <section className="flex flex-1 px-5 py-10 md:px-10">
        <div className="mx-auto flex w-full max-w-5xl items-center justify-center">
          <div className="w-full max-w-xl rounded-[28px] border border-[#eadbd2] bg-white p-7 text-center shadow-[0_12px_35px_rgba(79,48,35,0.08)] sm:p-10">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-[#fde9e2] text-[#b84f3a]">
              <Heart size={29} aria-hidden="true" />
            </div>
            <h2 className="mt-5 font-serif text-3xl font-semibold">
              No liked recipes yet
            </h2>
            <p className="mx-auto mt-3 max-w-md leading-7 text-[#76584b]">
              Tap the heart on any recommendation to keep it here for later.
            </p>
            <button
              type="button"
              onClick={onStartSearch}
              className="mx-auto mt-7 flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-[#2f6f3e] px-6 font-semibold text-white shadow-md transition hover:bg-[#285f35] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] focus-visible:ring-offset-2"
            >
              <Search size={18} aria-hidden="true" />
              Find Recipes
            </button>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="flex flex-1 px-5 py-8 md:px-10 md:py-10">
      <div className="mx-auto w-full max-w-5xl">
        <div className="mb-6">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#8f452b]">
            {recipes.length} liked {recipes.length === 1 ? "recipe" : "recipes"}
          </p>
          <h2 className="mt-2 font-serif text-3xl font-semibold sm:text-4xl">
            Recipes saved for later
          </h2>
        </div>

        <ol
          aria-label="Liked recipes"
          className="grid items-stretch gap-5 lg:grid-cols-2"
        >
          {recipes.map((recipe) => (
            <li key={recipe.id}>
              <RecipeCard
                recipe={recipe}
                isFavorite
                onToggleFavorite={onToggleFavorite}
                onViewRecipe={onViewRecipe}
              />
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
