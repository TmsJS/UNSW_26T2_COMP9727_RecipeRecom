import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import {
  ArrowLeft,
  ChefHat,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import RecipeCard from "../components/RecipeCard";
import type { Recipe } from "../types/recipe";

type RecommendationsProps = {
  recipes: Recipe[];
  ingredients: string[];
  selectedDiet: string;
  composer: ReactNode;
  onBack: () => void;
  onViewRecipe: (recipe: Recipe) => void;
};

export default function Recommendations({
  recipes,
  ingredients,
  selectedDiet,
  composer,
  onBack,
  onViewRecipe,
}: RecommendationsProps) {
  const visibleRecipes = recipes.slice(0, 5);
  const recipeOrder = visibleRecipes.map((recipe) => recipe.id).join(",");
  const carouselRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const resultsHeadingRef = useRef<HTMLHeadingElement>(null);
  const [canScrollBack, setCanScrollBack] = useState(false);
  const [canScrollForward, setCanScrollForward] = useState(
    visibleRecipes.length > 1,
  );

  const updateScrollControls = useCallback(() => {
    const carousel = carouselRef.current;

    if (!carousel) {
      return;
    }

    setCanScrollBack(carousel.scrollLeft > 2);
    setCanScrollForward(
      carousel.scrollLeft + carousel.clientWidth <
        carousel.scrollWidth - 2,
    );
  }, []);

  useEffect(() => {
    resultsHeadingRef.current?.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    const carousel = carouselRef.current;

    if (!carousel) {
      return;
    }

    carousel.scrollTo({ left: 0, behavior: "auto" });

    const resizeObserver = new ResizeObserver(updateScrollControls);
    resizeObserver.observe(carousel);

    return () => resizeObserver.disconnect();
  }, [recipeOrder, updateScrollControls]);

  const scrollByRecipe = (direction: -1 | 1) => {
    const carousel = carouselRef.current;
    const list = listRef.current;
    const firstRecipe = list?.querySelector<HTMLElement>(
      "[data-recipe-slide]",
    );

    if (!carousel || !list || !firstRecipe) {
      return;
    }

    const gap = Number.parseFloat(window.getComputedStyle(list).columnGap) || 0;
    const reduceMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;

    carousel.scrollBy({
      left: direction * (firstRecipe.offsetWidth + gap),
      behavior: reduceMotion ? "auto" : "smooth",
    });
  };

  const handleCarouselKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.target !== event.currentTarget) {
      return;
    }

    if (event.key === "ArrowLeft") {
      event.preventDefault();
      scrollByRecipe(-1);
    }

    if (event.key === "ArrowRight") {
      event.preventDefault();
      scrollByRecipe(1);
    }
  };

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
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2
                    ref={resultsHeadingRef}
                    tabIndex={-1}
                    aria-live="polite"
                    className="rounded font-semibold text-[#6d5145] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e]"
                  >
                    Found {visibleRecipes.length} matching recipes
                  </h2>
                  <p className="mt-1 text-sm text-[#76584b]">
                    Swipe or use the arrows to browse the full row.
                  </p>
                </div>

                <div
                  role="group"
                  aria-label="Recipe carousel controls"
                  className="flex shrink-0 gap-2"
                >
                  <button
                    type="button"
                    aria-label="Previous recipe"
                    aria-controls="recipe-carousel"
                    disabled={!canScrollBack}
                    onClick={() => scrollByRecipe(-1)}
                    className="flex h-11 w-11 items-center justify-center rounded-full border border-[#dfc7ba] bg-white text-[#70584c] transition hover:bg-[#fff1e8] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <ChevronLeft size={20} />
                  </button>

                  <button
                    type="button"
                    aria-label="Next recipe"
                    aria-controls="recipe-carousel"
                    disabled={!canScrollForward}
                    onClick={() => scrollByRecipe(1)}
                    className="flex h-11 w-11 items-center justify-center rounded-full border border-[#dfc7ba] bg-white text-[#70584c] transition hover:bg-[#fff1e8] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <ChevronRight size={20} />
                  </button>
                </div>
              </div>

              <div
                id="recipe-carousel"
                ref={carouselRef}
                role="region"
                aria-roledescription="carousel"
                aria-label="Top recipe recommendations"
                tabIndex={0}
                onScroll={updateScrollControls}
                onKeyDown={handleCarouselKeyDown}
                className="mt-5 min-w-0 snap-x snap-mandatory overflow-x-auto overscroll-x-contain pb-4 pt-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] [scrollbar-color:#dfc7ba_transparent] [scrollbar-width:thin]"
              >
                <ul ref={listRef} className="flex items-stretch gap-4 md:gap-6">
                  {visibleRecipes.map((recipe, index) => (
                    <li
                      key={recipe.id}
                      data-recipe-slide
                      role="group"
                      aria-roledescription="slide"
                      aria-label={`Recipe ${index + 1} of ${visibleRecipes.length}`}
                      className="w-[94%] shrink-0 snap-start md:w-[calc(50%_-_0.75rem)] 2xl:w-[calc(33.333%_-_1rem)]"
                    >
                      <RecipeCard
                        recipe={recipe}
                        onViewRecipe={onViewRecipe}
                      />
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </div>

        <div className="sticky bottom-0 z-10 bg-gradient-to-t from-[#fffaf6] via-[#fffaf6] to-transparent pb-5 pt-6">
          {composer}
          <p
            id="recommendation-input-help"
            className="mt-3 text-center text-xs text-[#76584b]"
          >
            Press Enter after each ingredient · commas also work
          </p>
        </div>
      </div>
    </section>
  );
}
