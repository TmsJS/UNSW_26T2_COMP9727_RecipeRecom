import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import {
  ChefHat,
  CirclePlus,
  ClipboardCheck,
  Clock3,
  Drumstick,
  Leaf,
  LogOut,
  Menu,
  RotateCcw,
  Send,
  Settings,
  Sparkles,
  Sprout,
  Utensils,
  Wheat,
  X,
} from "lucide-react";
import {
  Navigate,
  NavLink,
  Outlet,
  Route,
  Routes,
  useMatch,
  useLocation,
  useNavigate,
} from "react-router-dom";

import RecipeDetailModal from "./components/RecipeDetailModal";
import HistoryPage from "./pages/History";
import LoginPage from "./pages/Login";
import Recommendations from "./pages/Recommendations";
import UserStudy from "./pages/UserStudy";

import {
  ApiError,
  clearHistory as apiClearHistory,
  createHistoryItem,
  deleteHistoryItem,
  getCurrentUser,
  getHistory,
  getRecommendations,
  getToken,
  logout as apiLogout,
} from "./lib/api";
import type { AuthUser } from "./types/auth";
import type { Recipe } from "./types/recipe";
import type {
  DietPreference,
  SearchHistoryItem,
} from "./types/searchHistory";

type DietType = DietPreference;

type Screen = "search" | "recommendations";

const dietOptions: {
  label: DietType;
  icon: ReactNode;
}[] = [
  {
    label: "All Recipes",
    icon: <Utensils size={19} />,
  },
  {
    label: "Vegetarian",
    icon: <Sprout size={19} />,
  },
  {
    label: "Vegan",
    icon: <Leaf size={19} />,
  },
  {
    label: "Non-Vegetarian",
    icon: <Drumstick size={19} />,
  },
  {
    label: "Gluten-Free",
    icon: <Wheat size={19} />,
  },
];

const quickFilters = [
  "High Protein",
  "Pantry Staples",
  "Use Leftovers",
  "Vegetable-Forward",
] as const;

type QuickFilter = (typeof quickFilters)[number];

const parseIngredients = (input: string): string[] =>
  input
    .split(",")
    .map((ingredient) => ingredient.trim().replace(/\s+/g, " "))
    .filter(Boolean);

const mergeIngredients = (
  currentIngredients: string[],
  newIngredients: string[],
): string[] => {
  const seenIngredients = new Set(
    currentIngredients.map((ingredient) => ingredient.toLowerCase()),
  );

  const uniqueIngredients = [...currentIngredients];

  newIngredients.forEach((ingredient) => {
    const displayIngredient =
      ingredient.charAt(0).toUpperCase() +
      ingredient.slice(1).toLowerCase();

    const ingredientKey = displayIngredient.toLowerCase();

    if (!seenIngredients.has(ingredientKey)) {
      seenIngredients.add(ingredientKey);
      uniqueIngredients.push(displayIngredient);
    }
  });

  return uniqueIngredients;
};

const getGreeting = (): string => {
  const hour = new Date().getHours();

  if (hour < 12) return "Good morning!";
  if (hour < 18) return "Good afternoon!";
  return "Good evening!";
};

type RecipeFinderProps = {
  user: AuthUser;
  onLogout: () => void;
};

function RecipeFinder({ user, onLogout }: RecipeFinderProps) {
  const greeting = getGreeting();
  const navigate = useNavigate();
  const isHistoryPage =
    useMatch({ path: "/history", end: true }) !== null;
  const [selectedDiet, setSelectedDiet] =
    useState<DietType>("All Recipes");

  const [currentScreen, setCurrentScreen] =
    useState<Screen>("search");

  const [ingredientInput, setIngredientInput] = useState("");
  const [ingredients, setIngredients] = useState<string[]>([]);
  const [displayedRecipes, setDisplayedRecipes] = useState<Recipe[]>([]);
  const [searchHistory, setSearchHistory] = useState<SearchHistoryItem[]>([]);
  const [historyStatusMessage, setHistoryStatusMessage] = useState("");
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState("");

  const [selectedQuickFilters, setSelectedQuickFilters] = useState<
    QuickFilter[]
  >([]);
  const [viewingRecipeId, setViewingRecipeId] = useState<number | null>(
    null,
  );

  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const mainContentRef = useRef<HTMLElement>(null);
  const pageHeadingRef = useRef<HTMLHeadingElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const closeSidebarButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let isMounted = true;

    getHistory()
      .then((history) => {
        if (isMounted) {
          setSearchHistory(history);
        }
      })
      .catch(() => {
        // Guest/first-time users may have no history yet - fail silently.
      });

    return () => {
      isMounted = false;
    };
  }, [user.id]);

  useEffect(() => {
    mainContentRef.current?.scrollTo({ top: 0, behavior: "auto" });
    pageHeadingRef.current?.focus({ preventScroll: true });
  }, [currentScreen, isHistoryPage]);

  useEffect(() => {
    if (!isSidebarOpen) {
      return;
    }

    closeSidebarButtonRef.current?.focus();

    const handleEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsSidebarOpen(false);
        window.requestAnimationFrame(() => menuButtonRef.current?.focus());
      }
    };

    window.addEventListener("keydown", handleEscape);

    return () => window.removeEventListener("keydown", handleEscape);
  }, [isSidebarOpen]);

  useEffect(() => {
    const desktopLayout = window.matchMedia("(min-width: 1024px)");
    const closeDrawerForDesktop = (event: MediaQueryListEvent) => {
      if (event.matches) {
        setIsSidebarOpen(false);
      }
    };

    desktopLayout.addEventListener("change", closeDrawerForDesktop);

    return () =>
      desktopLayout.removeEventListener("change", closeDrawerForDesktop);
  }, []);

  const closeMobileSidebar = () => {
    setIsSidebarOpen(false);
    window.requestAnimationFrame(() => menuButtonRef.current?.focus());
  };

  const selectDiet = (diet: DietType) => {
    setSelectedDiet(diet);
    navigate("/recipes");

    if (isSidebarOpen) {
      closeMobileSidebar();
    }
  };

  const addIngredient = () => {
    const values = parseIngredients(ingredientInput);

    if (values.length === 0) {
      return;
    }

    setIngredients((currentIngredients) =>
      mergeIngredients(currentIngredients, values),
    );

    setIngredientInput("");
  };

  const handleIngredientKeyDown = (
    event: KeyboardEvent<HTMLInputElement>,
  ) => {
    if (
      !event.nativeEvent.isComposing &&
      (event.key === "Enter" || event.key === ",")
    ) {
      event.preventDefault();
      addIngredient();
    }
  };

  const toggleQuickFilter = (filter: QuickFilter) => {
    setSelectedQuickFilters((currentFilters) =>
      currentFilters.includes(filter)
        ? currentFilters.filter(
            (currentFilter) => currentFilter !== filter,
          )
        : [...currentFilters, filter],
    );
  };

  const removeIngredient = (ingredientToRemove: string) => {
    setIngredients((currentIngredients) =>
      currentIngredients.filter(
        (ingredient) => ingredient !== ingredientToRemove,
      ),
    );
  };

  const resetSearch = () => {
    setIngredients([]);
    setIngredientInput("");
    setSelectedDiet("All Recipes");
    setSelectedQuickFilters([]);
    setCurrentScreen("search");
    setSearchError("");

    if (isSidebarOpen) {
      closeMobileSidebar();
    }

    navigate("/recipes");
  };

  const handleHistoryNavigation = () => {
    if (isSidebarOpen) {
      closeMobileSidebar();
    }
  };

  const handleLogout = () => {
    setIsSidebarOpen(false);
    onLogout();
    navigate("/login", { replace: true });
  };

  const runSearch = async (
    searchIngredients: string[],
    diet: DietType,
  ) => {
    setSearchError("");
    setIsSearching(true);

    try {
      const recommendedRecipes = await getRecommendations({
        ingredients: searchIngredients,
        diet,
        topN: 5,
      });

      setDisplayedRecipes(recommendedRecipes);
      setCurrentScreen("recommendations");

      const historyItem = await createHistoryItem(
        searchIngredients,
        diet,
        recommendedRecipes.map((recipe) => recipe.id),
      );

      setSearchHistory((currentHistory) => [
        historyItem,
        ...currentHistory,
      ]);
      setHistoryStatusMessage("");
    } catch (error) {
      setSearchError(
        error instanceof ApiError
          ? error.message
          : "Could not fetch recommendations. Please try again.",
      );
    } finally {
      setIsSearching(false);
    }
  };

  const handleFindRecipes = () => {
    const pendingIngredients = parseIngredients(ingredientInput);

    const allIngredients = mergeIngredients(
      ingredients,
      pendingIngredients,
    );

    if (allIngredients.length === 0) {
      window.alert("Please enter at least one ingredient.");
      return;
    }

    setIngredients(allIngredients);
    setIngredientInput("");

    void runSearch(allIngredients, selectedDiet);
  };

  const handleSearchAgain = (searchItem: SearchHistoryItem) => {
    setIngredients([...searchItem.ingredients]);
    setIngredientInput("");
    setSelectedDiet(searchItem.selectedDiet);
    setSelectedQuickFilters([]);
    setHistoryStatusMessage("");
    navigate("/recipes");

    void runSearch(searchItem.ingredients, searchItem.selectedDiet);
  };

  const handleDeleteSearch = (searchId: string) => {
    setSearchHistory((currentHistory) =>
      currentHistory.filter((searchItem) => searchItem.id !== searchId),
    );
    setHistoryStatusMessage("Search deleted.");
    window.requestAnimationFrame(() => pageHeadingRef.current?.focus());

    deleteHistoryItem(searchId).catch(() => {
      setHistoryStatusMessage(
        "Could not delete search. Please try again.",
      );
    });
  };

  const handleClearSearchHistory = () => {
    const shouldClearHistory = window.confirm(
      `Clear all ${searchHistory.length} previous ${
        searchHistory.length === 1 ? "search" : "searches"
      }? This cannot be undone.`,
    );

    if (shouldClearHistory) {
      setSearchHistory([]);
      setHistoryStatusMessage("Search history cleared.");
      window.requestAnimationFrame(() => pageHeadingRef.current?.focus());

      apiClearHistory().catch(() => {
        setHistoryStatusMessage(
          "Could not clear history. Please try again.",
        );
      });
    }
  };

  const handleViewRecipe = (recipe: Recipe) => {
    setViewingRecipeId(recipe.id);
  };


  const recommendationComposer = (
    <div className="rounded-[28px] border border-[#eadbd2] bg-white p-4 shadow-[0_12px_35px_rgba(79,48,35,0.10)]">
      <label
        htmlFor="recommendation-ingredient-input"
        className="font-semibold text-[#6d5145]"
      >
        Add more ingredients to refine the results
      </label>
      <p id="recommendation-input-help" className="sr-only">
        Press Enter after each ingredient or use commas.
      </p>

      <div className="mt-3 flex flex-col gap-3 sm:flex-row">
        <label className="shrink-0">
          <span className="sr-only">Diet filter</span>
          <select
            value={selectedDiet}
            onChange={(event) =>
              setSelectedDiet(event.target.value as DietType)
            }
            className="min-h-14 w-full rounded-2xl border border-[#e3c2b1] bg-[#fff0e7] px-4 font-semibold text-[#6d5145] outline-none focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1] sm:w-auto"
          >
            {dietOptions.map((option) => (
              <option key={option.label} value={option.label}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <input
          id="recommendation-ingredient-input"
          value={ingredientInput}
          onChange={(event) => setIngredientInput(event.target.value)}
          onKeyDown={handleIngredientKeyDown}
          aria-describedby="recommendation-input-help"
          placeholder="e.g. spinach, mushrooms..."
          className="min-h-14 min-w-0 flex-1 rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] px-5 text-base outline-none transition placeholder:text-[#756a63] focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
        />

        <button
          type="button"
          onClick={handleFindRecipes}
          disabled={isSearching}
          aria-label="Update recipe recommendations"
          className="flex h-14 w-full shrink-0 items-center justify-center rounded-2xl bg-[#2f6f3e] text-white shadow-md transition hover:bg-[#285f35] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60 sm:w-14"
        >
          <Send size={19} />
        </button>
      </div>
    </div>
  );

  return (
    <div className="h-screen overflow-hidden bg-[#fffaf6] text-[#2b1b13]">
      <div className="relative h-full overflow-hidden">
        {isSidebarOpen && (
          <button
            type="button"
            aria-label="Close navigation menu"
            onClick={closeMobileSidebar}
            className="fixed inset-0 z-30 bg-[#2b1b13]/35 lg:hidden"
          />
        )}

        <aside
          id="app-sidebar"
          aria-label="FridgeFind navigation"
          className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-[#efcdbb] bg-[#ffe1cf] shadow-xl transition-transform duration-300 lg:visible lg:translate-x-0 lg:shadow-none ${
            isSidebarOpen
              ? "visible translate-x-0"
              : "invisible -translate-x-full"
          }`}
        >
          <div className="flex shrink-0 items-center justify-between gap-3 px-6 py-6">
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#cc7045] text-white shadow-sm">
                <ChefHat size={24} />
              </div>

              <div className="min-w-0">
                <p className="truncate text-xl font-bold">FridgeFind</p>
                <p className="truncate text-xs text-[#76584b]">
                  Smart recipe recommender
                </p>
              </div>
            </div>

            <button
              ref={closeSidebarButtonRef}
              type="button"
              onClick={closeMobileSidebar}
              aria-label="Close navigation menu"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-[#76584b] transition hover:bg-[#ffd5bd] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b] lg:hidden"
            >
              <X size={20} />
            </button>
          </div>

          <div className="shrink-0 px-5">
            <button
              type="button"
              onClick={resetSearch}
              className="flex w-full items-center gap-3 rounded-2xl border border-[#e7aa88] px-4 py-3 font-semibold text-[#8f452b] transition hover:bg-[#ffd5bd]"
            >
              <CirclePlus size={20} />
              New Search
            </button>
          </div>

          <nav
            aria-label="Main navigation"
            className="mt-6 min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 pb-4"
          >
            <NavLink
              to="/history"
              onClick={handleHistoryNavigation}
              aria-current={isHistoryPage ? "page" : undefined}
              className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left font-medium transition ${
                isHistoryPage
                  ? "bg-[#f7c9ad] text-[#8f452b]"
                  : "text-[#5f625f] hover:bg-[#ffd6bf]"
              }`}
            >
              <Clock3 size={19} aria-hidden="true" />
              Search History
            </NavLink>

            <NavLink
              to="/study"
              onClick={handleHistoryNavigation}
              className="mt-2 flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left font-medium text-[#5f625f] transition hover:bg-[#ffd6bf]"
            >
              <ClipboardCheck size={19} aria-hidden="true" />
              User Study
            </NavLink>

            <div role="group" aria-label="Diet filters" className="mt-7">
              <p className="mb-3 px-2 text-xs font-bold uppercase tracking-[0.2em] text-[#76584b]">
                Diet
              </p>

              <div className="space-y-2">
                {dietOptions.map((option) => {
                  const isActive = selectedDiet === option.label;

                  return (
                    <button
                      type="button"
                      key={option.label}
                      onClick={() => selectDiet(option.label)}
                      aria-pressed={isActive}
                      className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left font-medium transition ${
                        isActive
                          ? "bg-[#f7c9ad] text-[#8f452b]"
                          : "text-[#5f625f] hover:bg-[#ffd6bf]"
                      }`}
                    >
                      {option.icon}
                      {option.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </nav>

          <div className="mt-auto shrink-0 border-t border-[#edc7b1] p-5">
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#cc7045] font-semibold uppercase text-white">
                {user.name.charAt(0) || user.email.charAt(0) || "F"}
              </div>

              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-[#5e4338]">
                  {user.name || user.email}
                </p>
                <p className="truncate text-xs text-[#76584b]">
                  {user.isGuest ? "Guest mode" : user.email}
                </p>
              </div>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2">
              <button
                type="button"
                aria-label="Settings"
                className="flex min-h-10 items-center justify-center gap-2 rounded-xl text-sm font-medium text-[#76584b] transition hover:bg-[#ffd5bd] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b]"
              >
                <Settings size={17} aria-hidden="true" />
                Settings
              </button>

              <button
                type="button"
                onClick={handleLogout}
                className="flex min-h-10 items-center justify-center gap-2 rounded-xl text-sm font-medium text-[#8f452b] transition hover:bg-[#ffd5bd] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b]"
              >
                <LogOut size={17} aria-hidden="true" />
                Logout
              </button>
            </div>
          </div>
        </aside>

        <main
          ref={mainContentRef}
          inert={isSidebarOpen ? true : undefined}
          className="flex h-screen min-w-0 flex-col overflow-y-auto overscroll-y-contain lg:ml-72"
        >
          <header className="sticky top-0 z-20 flex h-20 shrink-0 items-center justify-between border-b border-[#f0ddd3] bg-[#fffaf7] px-5 md:px-10">
            <div className="flex items-center gap-3">
              <button
                ref={menuButtonRef}
                type="button"
                onClick={() => setIsSidebarOpen(true)}
                aria-label="Open navigation menu"
                aria-controls="app-sidebar"
                aria-expanded={isSidebarOpen}
                className="flex h-10 w-10 items-center justify-center rounded-full bg-[#2f6f3e] text-white transition hover:bg-[#285f35] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] focus-visible:ring-offset-2 lg:hidden"
              >
                <Menu size={21} />
              </button>

              <div>
                <h1
                  ref={pageHeadingRef}
                  tabIndex={-1}
                  className="font-semibold text-[#76584b] focus:outline-none"
                >
                  {isHistoryPage ? "Search History" : "Recipe Finder"}
                </h1>

                <p className="text-xs text-[#76584b]">
                  {isHistoryPage
                    ? "Review your previous recipe searches"
                    : currentScreen === "recommendations"
                    ? `${displayedRecipes.length} recipes matched · ${selectedDiet}`
                    : "Find meals from ingredients you already have"}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={resetSearch}
              aria-label={
                isHistoryPage || currentScreen === "recommendations"
                  ? "Start a new search"
                  : "Reset search"
              }
              className="rounded-full p-3 text-[#7c695e] transition hover:bg-[#f7e8df]"
            >
              <RotateCcw size={21} />
            </button>
          </header>

          {isHistoryPage ? (
            <HistoryPage
              searches={searchHistory}
              onStartSearch={resetSearch}
              onSearchAgain={handleSearchAgain}
              onDelete={handleDeleteSearch}
              onClear={handleClearSearchHistory}
              statusMessage={historyStatusMessage}
            />
          ) : currentScreen === "recommendations" ? (
            <Recommendations
              recipes={displayedRecipes}
              ingredients={ingredients}
              selectedDiet={selectedDiet}
              composer={recommendationComposer}
              onBack={() => setCurrentScreen("search")}
              onViewRecipe={handleViewRecipe}
            />
          ) : (
            <section className="flex flex-1 flex-col px-5 py-10 md:px-10">
            <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col">
              <div className="mx-auto mt-8 max-w-3xl text-center md:mt-16">
                <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-[#e4f0e3] text-[#2f6f3e]">
                  <ChefHat size={30} />
                </div>

                <h2 className="font-serif text-4xl font-semibold md:text-6xl">
                  {greeting}
                </h2>

                <p className="mt-3 text-lg text-[#8d6d5f] md:text-xl">
                  What&apos;s in your fridge today?
                </p>

                <div
                  role="group"
                  aria-label="Quick filters"
                  className="mt-8 flex flex-wrap justify-center gap-3"
                >
                  {quickFilters.map((filter) => {
                    const isActive =
                      selectedQuickFilters.includes(filter);

                    return (
                      <button
                        type="button"
                        key={filter}
                        onClick={() =>
                          toggleQuickFilter(filter)
                        }
                        aria-pressed={isActive}
                        className={`flex items-center gap-2 rounded-full border px-5 py-3 text-sm font-medium shadow-sm transition hover:-translate-y-0.5 hover:border-[#d49b7d] hover:shadow-md ${
                          isActive
                            ? "border-[#8f452b] bg-[#fff0e7] text-[#8f452b]"
                            : "border-[#eadbd2] bg-white text-[#655b55]"
                        }`}
                      >
                        <Sparkles
                          size={16}
                          className="text-[#cf754f]"
                        />
                        {filter}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="mt-auto pt-14">
                <div className="mx-auto w-full max-w-4xl">
                  {searchError && (
                    <p
                      role="alert"
                      className="mb-4 rounded-2xl border border-[#e3a48d] bg-[#fdeee8] px-4 py-3 text-center text-sm font-medium text-[#8f452b]"
                    >
                      {searchError}
                    </p>
                  )}

                  <div className="rounded-[28px] border border-[#eadbd2] bg-white p-4 shadow-[0_12px_35px_rgba(79,48,35,0.10)] md:p-5">
                    <div className="mb-4 flex flex-col items-start gap-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                      <div>
                        <label
                          htmlFor="ingredient-input"
                          className="font-semibold text-[#6d5145]"
                        >
                          Add ingredients from your fridge
                        </label>

                        <p
                          id="ingredient-instructions"
                          className="mt-1 text-sm text-[#76584b]"
                        >
                          Press Enter after each ingredient
                          or use commas
                        </p>
                      </div>

                      <label className="w-full sm:w-auto lg:hidden">
                        <span className="sr-only">
                          Diet filter
                        </span>

                        <select
                          value={selectedDiet}
                          onChange={(event) =>
                            setSelectedDiet(
                              event.target
                                .value as DietType,
                            )
                          }
                          className="min-h-11 w-full rounded-xl border border-[#e3c2b1] bg-[#fffaf7] px-3 text-sm font-semibold text-[#6d5145] outline-none focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1] sm:w-auto"
                        >
                          {dietOptions.map((option) => (
                            <option
                              key={option.label}
                              value={option.label}
                            >
                              {option.label}
                            </option>
                          ))}
                        </select>
                      </label>

                      <span className="hidden rounded-full bg-[#fff0e7] px-3 py-1 text-xs font-semibold text-[#8f452b] lg:inline">
                        {selectedDiet}
                      </span>
                    </div>

                    {ingredients.length > 0 && (
                      <ul
                        aria-label="Added ingredients"
                        className="mb-4 flex flex-wrap gap-2"
                      >
                        {ingredients.map((ingredient) => (
                          <li
                            key={ingredient}
                            className="flex items-center gap-2 rounded-full bg-[#e8f2e7] px-3 py-2 text-sm font-medium text-[#316b3c]"
                          >
                            {ingredient}

                            <button
                              type="button"
                              onClick={() =>
                                removeIngredient(
                                  ingredient,
                                )
                              }
                              aria-label={`Remove ${ingredient}`}
                              className="flex h-6 w-6 items-center justify-center rounded-full transition hover:bg-[#d3e6d1]"
                            >
                              <X size={14} />
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}

                    <div className="flex flex-col gap-3 sm:flex-row">
                      <input
                        id="ingredient-input"
                        value={ingredientInput}
                        onChange={(event) =>
                          setIngredientInput(
                            event.target.value,
                          )
                        }
                        onKeyDown={
                          handleIngredientKeyDown
                        }
                        aria-describedby="ingredient-instructions"
                        placeholder="e.g. chicken, garlic, tomato, cream..."
                        className="min-h-14 min-w-0 flex-1 rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] px-5 text-base outline-none transition placeholder:text-[#756a63] focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
                      />

                      <button
                        type="button"
                        onClick={addIngredient}
                        className="min-h-14 rounded-2xl border border-[#e3c2b1] px-5 font-semibold text-[#8f452b] transition hover:bg-[#fff0e7]"
                      >
                        Add
                      </button>

                      <button
                        type="button"
                        onClick={handleFindRecipes}
                        disabled={isSearching}
                        className="flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-[#2f6f3e] px-6 font-semibold text-white shadow-md transition hover:-translate-y-0.5 hover:bg-[#285f35] hover:shadow-lg disabled:cursor-not-allowed disabled:opacity-60"
                      >
                        {isSearching ? "Searching..." : "Find Recipes"}
                        <Send size={18} />
                      </button>
                    </div>
                  </div>

                  <p className="mt-4 text-center text-sm text-[#76584b]">
                    Add your available ingredients and
                    we&apos;ll recommend the five best
                    matching recipes.
                  </p>
                </div>
              </div>
            </div>
            </section>
          )}
        </main>
      </div>

      {viewingRecipeId !== null && (
        <RecipeDetailModal
          key={viewingRecipeId}
          recipeId={viewingRecipeId}
          onClose={() => setViewingRecipeId(null)}
        />
      )}
    </div>
  );
}

function RequireAuth({ user }: { user: AuthUser | null }) {
  const location = useLocation();

  return user ? (
    <Outlet />
  ) : (
    <Navigate
      to={`/login?next=${encodeURIComponent(location.pathname)}`}
      replace
    />
  );
}

function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isCheckingSession, setIsCheckingSession] = useState(
    () => getToken() !== null,
  );

  useEffect(() => {
    const token = getToken();

    if (!token) {
      return;
    }

    getCurrentUser()
      .then((currentUser) => setUser(currentUser))
      .catch(() => {
        apiLogout();
        setUser(null);
      })
      .finally(() => setIsCheckingSession(false));
  }, []);

  const handleLogin = (nextUser: AuthUser) => {
    setUser(nextUser);
  };

  const handleLogout = () => {
    apiLogout();
    setUser(null);
  };

  if (isCheckingSession) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#fffaf6] text-[#76584b]">
        Loading...
      </div>
    );
  }

  const recipeFinder = user ? (
    <RecipeFinder user={user} onLogout={handleLogout} />
  ) : null;

  return (
    <Routes>
      <Route
        path="/"
        element={
          <Navigate to={user ? "/recipes" : "/login"} replace />
        }
      />
      <Route
        path="/login"
        element={
          user ? (
            <Navigate to="/recipes" replace />
          ) : (
            <LoginPage onLogin={handleLogin} />
          )
        }
      />

      <Route element={<RequireAuth user={user} />}>
        <Route path="/recipes" element={recipeFinder} />
        <Route path="/history" element={recipeFinder} />
        <Route path="/study" element={<UserStudy />} />
      </Route>

      <Route
        path="*"
        element={
          <Navigate to={user ? "/recipes" : "/login"} replace />
        }
      />
    </Routes>
  );
}

export default App;
