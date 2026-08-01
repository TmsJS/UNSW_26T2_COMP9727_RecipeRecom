import { useEffect, useMemo, useRef, useState } from "react";
import { Heart, Star, X } from "lucide-react";

import {
  ApiError,
  getRatings,
  getRecipe,
  rateRecipe,
  type RatingOut,
  type RecipeDetail,
} from "../lib/api";

type RecipeDetailModalProps = {
  recipeId: number;
  isFavorite: boolean;
  /**
   * Ingredients the user does not have on hand, from the search that surfaced
   * this recipe. Empty when the recipe is opened outside a search (e.g. from
   * liked recipes), in which case every ingredient renders as "on hand".
   */
  missingIngredients?: string[];
  onToggleFavorite: () => void;
  onClose: () => void;
};

const normalizeIngredient = (ingredient: string) =>
  ingredient.trim().toLowerCase();


function StarInput({
  value,
  onChange,
  disabled,
}: {
  value: number;
  onChange: (rating: number) => void;
  disabled?: boolean;
}) {
  const [hoverValue, setHoverValue] = useState<number | null>(null);
  const displayValue = hoverValue ?? value;

  return (
    <div
      role="radiogroup"
      aria-label="Your rating"
      className="flex items-center gap-1"
    >
      {[1, 2, 3, 4, 5].map((star) => (
        <button
          key={star}
          type="button"
          role="radio"
          aria-checked={value === star}
          aria-label={`${star} star${star === 1 ? "" : "s"}`}
          disabled={disabled}
          onClick={() => onChange(star)}
          onMouseEnter={() => setHoverValue(star)}
          onMouseLeave={() => setHoverValue(null)}
          className="rounded p-0.5 transition disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e]"
        >
          <Star
            size={26}
            className={
              star <= displayValue
                ? "fill-[#e0a233] text-[#e0a233]"
                : "fill-transparent text-[#d8c6bb]"
            }
          />
        </button>
      ))}
    </div>
  );
}

export default function RecipeDetailModal({
  recipeId,
  isFavorite,
  missingIngredients = [],
  onToggleFavorite,
  onClose,
}: RecipeDetailModalProps) {
  const [recipe, setRecipe] = useState<RecipeDetail | null>(null);
  const [ratings, setRatings] = useState<RatingOut[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const [myRating, setMyRating] = useState(0);
  const [myReview, setMyReview] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [submitSuccess, setSubmitSuccess] = useState(false);

  const dialogRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);

  const missingLookup = useMemo(
    () => new Set(missingIngredients.map(normalizeIngredient)),
    [missingIngredients],
  );

  useEffect(() => {
    let isMounted = true;

    Promise.all([getRecipe(recipeId), getRatings(recipeId)])
      .then(([recipeDetail, recipeRatings]) => {
        if (!isMounted) return;
        setRecipe(recipeDetail);
        setRatings(recipeRatings);
      })
      .catch((error) => {

        if (!isMounted) return;
        setLoadError(
          error instanceof ApiError
            ? error.message
            : "Could not load this recipe. Please try again.",
        );
      })
      .finally(() => {
        if (isMounted) setIsLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [recipeId]);

  useEffect(() => {
    closeButtonRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const handleSubmitRating = async () => {
    if (myRating === 0) {
      setSubmitError("Please select a star rating before submitting.");
      return;
    }

    setIsSubmitting(true);
    setSubmitError("");

    try {
      const savedRating = await rateRecipe(
        recipeId,
        myRating,
        myReview.trim() || undefined,
      );

      setRatings((currentRatings) => {
        const withoutMine = currentRatings.filter(
          (rating) => rating.userId !== savedRating.userId,
        );
        return [savedRating, ...withoutMine];
      });

      setRecipe((currentRecipe) => {
        if (!currentRecipe) return currentRecipe;
        const updatedRatings = [
          savedRating,
          ...ratings.filter((rating) => rating.userId !== savedRating.userId),
        ];
        const averageRating =
          updatedRatings.reduce((sum, rating) => sum + rating.rating, 0) /
          updatedRatings.length;
        return {
          ...currentRecipe,
          averageRating: Math.round(averageRating * 100) / 100,
          ratingCount: updatedRatings.length,
        };
      });

      setSubmitSuccess(true);
    } catch (error) {
      setSubmitError(
        error instanceof ApiError
          ? error.message
          : "Could not submit your rating. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      role="presentation"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#2b1b13]/45 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="recipe-detail-title"
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-[28px] bg-white shadow-2xl"
      >
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-[#eadbd2] bg-white/95 px-6 py-4 backdrop-blur">
          <h2
            id="recipe-detail-title"
            className="font-serif text-2xl font-semibold text-[#2b1b13]"
          >
            {recipe?.name ?? "Recipe details"}
          </h2>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={onToggleFavorite}
              aria-pressed={isFavorite}
              aria-label={
                isFavorite
                  ? "Remove recipe from liked recipes"
                  : "Add recipe to liked recipes"
              }
              className={`flex h-10 w-10 items-center justify-center rounded-full transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b] ${
                isFavorite
                  ? "bg-[#fde9e2] text-[#b84f3a]"
                  : "text-[#76584b] hover:bg-[#f7e8df]"
              }`}
            >
              <Heart
                size={20}
                aria-hidden="true"
                className={isFavorite ? "fill-current" : ""}
              />
            </button>
            <button
              ref={closeButtonRef}
              type="button"
              onClick={onClose}
              aria-label="Close recipe details"
              className="flex h-10 w-10 items-center justify-center rounded-full text-[#76584b] transition hover:bg-[#f7e8df] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b]"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        <div className="px-6 py-5">
          {isLoading && (
            <p className="py-10 text-center text-[#76584b]">Loading...</p>
          )}

          {!isLoading && loadError && (
            <p
              role="alert"
              className="rounded-2xl border border-[#e3a48d] bg-[#fdeee8] px-4 py-3 text-sm font-medium text-[#8f452b]"
            >
              {loadError}
            </p>
          )}

          {!isLoading && recipe && (
            <>
              <div className="flex flex-wrap items-center gap-4 text-sm text-[#76584b]">
                <span className="rounded-full bg-[#fff0e7] px-3 py-1 text-xs font-semibold text-[#8f452b]">
                  {recipe.diet}
                </span>
                <span>{recipe.calories} kcal</span>
                <span>{recipe.cookingTime} min</span>
                <span className="flex items-center gap-1">
                  <Star
                    size={16}
                    className="fill-[#e0a233] text-[#e0a233]"
                  />
                  {recipe.averageRating > 0
                    ? recipe.averageRating.toFixed(1)
                    : "No ratings yet"}
                  {recipe.ratingCount > 0 && (
                    <span className="text-[#9a877c]">
                      ({recipe.ratingCount})
                    </span>
                  )}
                </span>
              </div>

              <div className="mt-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h3 className="text-sm font-bold uppercase tracking-[0.14em] text-[#6d5145]">
                    Ingredients
                  </h3>
                  {missingLookup.size > 0 && (
                    <div className="flex items-center gap-3 text-xs text-[#76584b]">
                      <span className="flex items-center gap-1.5">
                        <span
                          aria-hidden="true"
                          className="h-2.5 w-2.5 rounded-full bg-[#7fae86]"
                        />
                        On hand
                      </span>
                      <span className="flex items-center gap-1.5">
                        <span
                          aria-hidden="true"
                          className="h-2.5 w-2.5 rounded-full bg-[#d98b75]"
                        />
                        Missing
                      </span>
                    </div>
                  )}
                </div>
                <ul className="mt-3 flex flex-wrap gap-2">
                  {recipe.ingredients.map((ingredient) => {
                    const isMissing = missingLookup.has(
                      normalizeIngredient(ingredient),
                    );

                    return (
                      <li
                        key={ingredient}
                        className={`rounded-full px-3 py-1.5 text-sm font-medium ${
                          isMissing
                            ? "border border-[#e3a48d] bg-[#fdeee8] text-[#a95d3e]"
                            : "bg-[#e8f2e7] text-[#316b3c]"
                        }`}
                      >
                        {ingredient}
                        {isMissing && <span className="sr-only"> (missing)</span>}
                      </li>
                    );
                  })}
                </ul>
              </div>

              <div className="mt-6">
                <h3 className="text-sm font-bold uppercase tracking-[0.14em] text-[#6d5145]">
                  Instructions
                </h3>
                <ol className="mt-3 space-y-2">
                  {recipe.instructions.map((instruction, index) => (
                    <li key={index} className="flex gap-3 text-[#4a3a30]">
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#2f6f3e] text-xs font-bold text-white">
                        {index + 1}
                      </span>
                      <span className="pt-0.5">{instruction}</span>
                    </li>
                  ))}
                </ol>
              </div>

              <div className="mt-7 rounded-2xl border border-[#eadbd2] bg-[#fffaf6] p-5">
                <h3 className="text-sm font-bold uppercase tracking-[0.14em] text-[#6d5145]">
                  Rate this recipe
                </h3>

                {submitSuccess ? (
                  <p className="mt-3 text-sm font-medium text-[#2f6f3e]">
                    Thanks for your rating!
                  </p>
                ) : (
                  <div className="mt-3 space-y-3">
                    <StarInput
                      value={myRating}
                      onChange={(rating) => {
                        setMyRating(rating);
                        setSubmitError("");
                      }}
                      disabled={isSubmitting}
                    />

                    <textarea
                      value={myReview}
                      onChange={(event) => setMyReview(event.target.value)}
                      disabled={isSubmitting}
                      placeholder="Optional review..."
                      maxLength={2000}
                      rows={3}
                      className="w-full rounded-2xl border border-[#e4d8cf] bg-white px-4 py-3 text-sm outline-none transition placeholder:text-[#9a877c] focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
                    />

                    {submitError && (
                      <p role="alert" className="text-sm text-[#8f452b]">
                        {submitError}
                      </p>
                    )}

                    <button
                      type="button"
                      onClick={handleSubmitRating}
                      disabled={isSubmitting}
                      className="rounded-xl bg-[#2f6f3e] px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#285f35] disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {isSubmitting ? "Submitting..." : "Submit Rating"}
                    </button>
                  </div>
                )}
              </div>

              {ratings.length > 0 && (
                <div className="mt-6">
                  <h3 className="text-sm font-bold uppercase tracking-[0.14em] text-[#6d5145]">
                    Reviews
                  </h3>
                  <ul className="mt-3 space-y-3">
                    {ratings
                      .filter((rating) => rating.review)
                      .map((rating) => (
                        <li
                          key={rating.id}
                          className="rounded-2xl border border-[#eadbd2] p-4"
                        >
                          <div className="flex items-center gap-1">
                            {[1, 2, 3, 4, 5].map((star) => (
                              <Star
                                key={star}
                                size={14}
                                className={
                                  star <= rating.rating
                                    ? "fill-[#e0a233] text-[#e0a233]"
                                    : "fill-transparent text-[#d8c6bb]"
                                }
                              />
                            ))}
                          </div>
                          <p className="mt-2 text-sm text-[#4a3a30]">
                            {rating.review}
                          </p>
                        </li>
                      ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
