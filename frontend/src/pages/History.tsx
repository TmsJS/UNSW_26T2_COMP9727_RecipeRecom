import {
  CalendarDays,
  ChefHat,
  Clock3,
  RotateCcw,
  Search,
  Trash2,
  Utensils,
} from "lucide-react";

import type { SearchHistoryItem } from "../types/searchHistory";

type HistoryProps = {
  searches: SearchHistoryItem[];
  onStartSearch: () => void;
  onSearchAgain: (search: SearchHistoryItem) => void;
  onDelete: (searchId: string) => void;
  onClear: () => void;
  statusMessage: string;
};

const searchDateFormatter = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

function History({
  searches,
  onStartSearch,
  onSearchAgain,
  onDelete,
  onClear,
  statusMessage,
}: HistoryProps) {
  if (searches.length === 0) {
    return (
      <section className="flex flex-1 px-5 py-10 md:px-10">
        <p className="sr-only" aria-live="polite">
          {statusMessage}
        </p>
        <div className="mx-auto flex w-full max-w-5xl items-center justify-center">
          <div className="w-full max-w-xl rounded-[28px] border border-[#eadbd2] bg-white p-7 text-center shadow-[0_12px_35px_rgba(79,48,35,0.08)] sm:p-10">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-[#fff0e7] text-[#8f452b]">
              <Clock3 size={29} aria-hidden="true" />
            </div>

            <h2 className="mt-5 font-serif text-3xl font-semibold">
              No previous searches yet
            </h2>
            <p className="mx-auto mt-3 max-w-md leading-7 text-[#76584b]">
              Your ingredient searches will appear here so you can quickly run
              them again.
            </p>

            <button
              type="button"
              onClick={onStartSearch}
              className="mx-auto mt-7 flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-[#2f6f3e] px-6 font-semibold text-white shadow-md transition hover:bg-[#285f35] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] focus-visible:ring-offset-2"
            >
              <Search size={18} aria-hidden="true" />
              Start a Search
            </button>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="flex flex-1 px-5 py-8 md:px-10 md:py-10">
      <p className="sr-only" aria-live="polite">
        {statusMessage}
      </p>
      <div className="mx-auto w-full max-w-5xl">
        <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#8f452b]">
              {searches.length} saved {searches.length === 1 ? "search" : "searches"}
            </p>
            <h2 className="mt-2 font-serif text-3xl font-semibold sm:text-4xl">
              Previous searches
            </h2>
          </div>

          <button
            type="button"
            onClick={onClear}
            className="flex min-h-11 items-center justify-center gap-2 self-start rounded-xl border border-[#e3c2b1] px-4 text-sm font-semibold text-[#8f452b] transition hover:bg-[#fff0e7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b] focus-visible:ring-offset-2 sm:self-auto"
          >
            <Trash2 size={17} aria-hidden="true" />
            Clear History
          </button>
        </div>

        <ol aria-label="Previous ingredient searches" className="space-y-4">
          {searches.map((searchItem) => {
            const formattedDate = searchDateFormatter.format(
              new Date(searchItem.searchedAt),
            );

            return (
              <li key={searchItem.id}>
                <article className="rounded-[24px] border border-[#eadbd2] bg-white p-5 shadow-[0_8px_24px_rgba(79,48,35,0.07)] sm:p-6">
                  <h3 className="sr-only">
                    Ingredient search from {formattedDate}
                  </h3>
                  <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-[#76584b]">
                        <span className="flex items-center gap-2">
                          <CalendarDays
                            size={17}
                            aria-hidden="true"
                            className="text-[#c96f4b]"
                          />
                          <time dateTime={searchItem.searchedAt}>
                            {formattedDate}
                          </time>
                        </span>

                        <span className="flex items-center gap-2">
                          <Utensils
                            size={17}
                            aria-hidden="true"
                            className="text-[#2f6f3e]"
                          />
                          {searchItem.selectedDiet}
                        </span>

                        <span className="flex items-center gap-2">
                          <ChefHat
                            size={17}
                            aria-hidden="true"
                            className="text-[#2f6f3e]"
                          />
                          {searchItem.recommendedRecipeIds.length}{" "}
                          {searchItem.recommendedRecipeIds.length === 1
                            ? "recipe match"
                            : "recipe matches"}
                        </span>
                      </div>

                      <p className="mt-4 text-sm font-bold uppercase tracking-[0.14em] text-[#6d5145]">
                        Ingredients
                      </p>
                      <ul
                        aria-label={`Ingredients searched on ${formattedDate}`}
                        className="mt-3 flex flex-wrap gap-2"
                      >
                        {searchItem.ingredients.map((ingredient) => (
                          <li
                            key={ingredient}
                            className="break-words rounded-full bg-[#e8f2e7] px-3 py-2 text-sm font-medium text-[#316b3c]"
                          >
                            {ingredient}
                          </li>
                        ))}
                      </ul>
                    </div>

                    <div className="flex shrink-0 flex-col gap-2 sm:flex-row lg:flex-col">
                      <button
                        type="button"
                        onClick={() => onSearchAgain(searchItem)}
                        aria-label={`Search again with ${searchItem.ingredients.join(
                          ", ",
                        )}`}
                        className="flex min-h-11 items-center justify-center gap-2 rounded-xl bg-[#2f6f3e] px-5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#285f35] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] focus-visible:ring-offset-2"
                      >
                        <RotateCcw size={17} aria-hidden="true" />
                        Search Again
                      </button>

                      <button
                        type="button"
                        onClick={() => onDelete(searchItem.id)}
                        aria-label={`Delete search from ${formattedDate}`}
                        className="flex min-h-11 items-center justify-center gap-2 rounded-xl border border-[#e3c2b1] px-5 text-sm font-semibold text-[#8f452b] transition hover:bg-[#fff0e7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b] focus-visible:ring-offset-2"
                      >
                        <Trash2 size={17} aria-hidden="true" />
                        Delete
                      </button>
                    </div>
                  </div>
                </article>
              </li>
            );
          })}
        </ol>

        <div className="mt-7 flex justify-center">
          <button
            type="button"
            onClick={onStartSearch}
            className="flex min-h-11 items-center justify-center gap-2 rounded-xl px-4 text-sm font-semibold text-[#2f6f3e] transition hover:bg-[#e8f2e7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] focus-visible:ring-offset-2"
          >
            <Search size={17} aria-hidden="true" />
            Start a New Search
          </button>
        </div>
      </div>
    </section>
  );
}

export default History;
