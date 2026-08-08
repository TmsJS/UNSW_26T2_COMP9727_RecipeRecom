import { useEffect, useRef, type ReactNode } from "react";
import { ArrowLeft, ChefHat } from "lucide-react";
import RecipeCard from "../components/RecipeCard";
import type { Recipe } from "../types/recipe";

type RecommendationsProps = {
  recipes: Recipe[];
  ingredients: string[];
  selectedDiet: string;
  composer: ReactNode;
  onBack: () => void;
  favoriteRecipeIds: Set<number>;
  onToggleFavorite: (recipe: Recipe) => void;
  onViewRecipe: (recipe: Recipe) => void;
  errorMessage: string;
  historyWarning: string;
};

export default function Recommendations({
  recipes,
  ingredients,
  selectedDiet,
  composer,
  onBack,
  favoriteRecipeIds,
  onToggleFavorite,
  onViewRecipe,
  errorMessage,
  historyWarning,
}: RecommendationsProps) {
  const visibleRecipes = recipes.slice(0, 5);
  const resultsHeadingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    resultsHeadingRef.current?.focus({ preventScroll: true });
  }, []);

  return (
    <section className="flex min-h-0 flex-1 flex-col px-5 md:px-10">
      <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col">
        <div className="flex-1 py-8">
          <button
            type="button"
            onClick={onBack}
            className="flex items-center gap-2 font-medium text-[#8f452b] transition hover:text-[#6f321f]"
          >
            <ArrowLeft size={19} />
            Back to search
          </button>

          {errorMessage && (
            <p
              role="alert"
              className="mt-5 rounded-2xl border border-[#e3a48d] bg-[#fdeee8] px-4 py-3 text-sm font-medium text-[#8f452b]"
            >
              {errorMessage}
            </p>
          )}

          {historyWarning && (
            <p
              role="status"
              className="mt-5 rounded-2xl border border-[#e3c2b1] bg-[#fff0e7] px-4 py-3 text-sm font-medium text-[#8f452b]"
            >
              {historyWarning}
            </p>
          )}

          <div className="mt-8 flex justify-end">
            <div className="max-w-xl rounded-[26px] rounded-br-md bg-[#8f452b] px-5 py-4 text-white shadow-sm">
              <p className="text-sm font-semibold">
                {selectedDiet} · {ingredients.length} ingredient
                {ingredients.length === 1 ? "" : "s"}
              </p>
              <p className="mt-1 break-words text-lg">
                {ingredients.join(", ")}
              </p>
            </div>
          </div>

          <div className="mt-8 flex min-w-0 flex-col items-start gap-3 sm:flex-row">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#e4f0e3] text-[#2f6f3e]">
              <ChefHat size={20} />
            </div>

            <div className="min-w-0 flex-1">
              <div>
                <h2
                  ref={resultsHeadingRef}
                  tabIndex={-1}
                  aria-live="polite"
                  className="rounded font-semibold text-[#6d5145] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e]"
                >
                  Top {visibleRecipes.length} recommendations
                </h2>
                <p className="mt-1 text-sm text-[#76584b]">
                  Ranked by ingredient importance and your preferences. “On
                  hand” shows coverage, not the ranking score.
                </p>
              </div>

              <ol
                aria-label="Top recipe recommendations"
                className="mt-5 grid items-stretch gap-5 lg:grid-cols-2"
              >
                {visibleRecipes.map((recipe, index) => (
                  <li
                    key={recipe.id}
                    aria-label={`Rank ${index + 1}: ${recipe.name}`}
                    className={index === 0 ? "lg:col-span-2" : ""}
                  >
                    <RecipeCard
                      recipe={recipe}
                      rank={index + 1}
                      featured={index === 0}
                      isFavorite={favoriteRecipeIds.has(recipe.id)}
                      onToggleFavorite={onToggleFavorite}
                      onViewRecipe={onViewRecipe}
                    />
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>

        <div className="sticky bottom-0 z-10 bg-gradient-to-t from-[#fffaf6] via-[#fffaf6] to-transparent pb-5 pt-6">
          {composer}
          <p
            className="mt-3 text-center text-xs text-[#76584b]"
          >
            Press Enter after each ingredient · commas also work
          </p>
        </div>
      </div>
    </section>
  );
}
