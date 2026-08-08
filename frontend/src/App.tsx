import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import {
  ChevronDown,
  ChefHat,
  CirclePlus,
  ClipboardCheck,
  Clock3,
  Heart,
  LogOut,
  Menu,
  RotateCcw,
  Send,
  Settings,
  Sparkles,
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
import LikedRecipes from "./pages/LikedRecipes";
import LoginPage from "./pages/Login";
import Recommendations from "./pages/Recommendations";
import SettingsPage from "./pages/Settings";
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
import type { QuickFilter, Recipe } from "./types/recipe";
import type {
  DietPreference,
  SearchHistoryItem,
} from "./types/searchHistory";
import type { FrontendSettings } from "./types/settings";

type DietType = DietPreference;

type Screen = "search" | "recommendations";

const likedRecipesStorageKey = (userId: number): string =>
  `fridgefind-liked-recipes:${userId}`;

const settingsStorageKey = (userId: number): string =>
  `fridgefind-settings:${userId}`;

const defaultSettings = (user: AuthUser): FrontendSettings => ({
  displayName: user.name,
  defaultDiet: "All Recipes",
  preferredCuisine: "No preference",
  maximumCookingTime: "No limit",
  avoidedIngredients: "",
  appearance: "light",
});

const loadSettings = (user: AuthUser): FrontendSettings => {
  const defaults = defaultSettings(user);

  try {
    const storedValue = localStorage.getItem(settingsStorageKey(user.id));
    if (!storedValue) return defaults;

    const parsedValue = JSON.parse(storedValue) as Partial<FrontendSettings>;
    return { ...defaults, ...parsedValue };
  } catch {
    return defaults;
  }
};

const loadLikedRecipes = (userId: number): Recipe[] => {
  try {
    const storedValue = localStorage.getItem(likedRecipesStorageKey(userId));
    if (!storedValue) return [];

    const parsedValue: unknown = JSON.parse(storedValue);
    if (!Array.isArray(parsedValue)) return [];

    return parsedValue.filter(
      (recipe): recipe is Recipe =>
        typeof recipe === "object" &&
        recipe !== null &&
        typeof (recipe as { id?: unknown }).id === "number",
    );
  } catch {
    return [];
  }
};

const searchDietOptions: DietType[] = [
  "All Recipes",
  "Vegetarian",
  "Non-Vegetarian",
  "Vegan",
];

const quickFilters: QuickFilter[] = ["High Protein", "Vegetable-Forward"];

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
  const isLikedRecipesPage =
    useMatch({ path: "/liked-recipes", end: true }) !== null;
  const isSettingsPage =
    useMatch({ path: "/settings", end: true }) !== null;
  const [settings, setSettings] = useState<FrontendSettings>(() =>
    loadSettings(user),
  );
  const [selectedDiet, setSelectedDiet] =
    useState<DietType>(() => settings.defaultDiet);

  const [currentScreen, setCurrentScreen] =
    useState<Screen>("search");

  const [ingredientInput, setIngredientInput] = useState("");
  const [ingredients, setIngredients] = useState<string[]>([]);
  const [displayedIngredients, setDisplayedIngredients] = useState<string[]>(
    [],
  );
  const [displayedDiet, setDisplayedDiet] = useState<DietType>(
    () => settings.defaultDiet,
  );
  const [displayedRecipes, setDisplayedRecipes] = useState<Recipe[]>([]);
  const [likedRecipes, setLikedRecipes] = useState<Recipe[]>(() =>
    loadLikedRecipes(user.id),
  );
  const [searchHistory, setSearchHistory] = useState<SearchHistoryItem[]>([]);
  const [historyStatusMessage, setHistoryStatusMessage] = useState("");
  const [historyLoadError, setHistoryLoadError] = useState("");
  const [historyError, setHistoryError] = useState("");
  const [historySaveWarning, setHistorySaveWarning] = useState("");
  const [isHistoryLoading, setIsHistoryLoading] = useState(true);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState("");

  const [selectedQuickFilters, setSelectedQuickFilters] = useState<
    QuickFilter[]
  >([]);
  const [viewingRecipe, setViewingRecipe] = useState<Recipe | null>(null);

  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const mainContentRef = useRef<HTMLElement>(null);
  const pageHeadingRef = useRef<HTMLHeadingElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const closeSidebarButtonRef = useRef<HTMLButtonElement>(null);
  const searchRequestIdRef = useRef(0);

  useEffect(() => {
    let isMounted = true;

    getHistory()
      .then((history) => {
        if (isMounted) {
          setSearchHistory(history);
          setHistoryLoadError("");
        }
      })
      .catch(() => {
        if (isMounted) {
          setHistoryLoadError(
            "Could not load search history. You can still search for recipes.",
          );
        }
      })
      .finally(() => {
        if (isMounted) {
          setIsHistoryLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, [user.id]);

  useEffect(() => {
    mainContentRef.current?.scrollTo({ top: 0, behavior: "auto" });
    pageHeadingRef.current?.focus({ preventScroll: true });
  }, [
    currentScreen,
    isHistoryPage,
    isLikedRecipesPage,
    isSettingsPage,
  ]);

  useEffect(() => {
    document.documentElement.classList.toggle(
      "dark",
      settings.appearance === "dark",
    );

    return () => document.documentElement.classList.remove("dark");
  }, [settings.appearance]);

  useEffect(() => {
    try {
      localStorage.setItem(
        likedRecipesStorageKey(user.id),
        JSON.stringify(likedRecipes),
      );
    } catch {
      // Favourites still work for this session if storage is unavailable.
    }
  }, [likedRecipes, user.id]);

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
    searchRequestIdRef.current += 1;
    setIngredients([]);
    setIngredientInput("");
    setSelectedDiet(settings.defaultDiet);
    setSelectedQuickFilters([]);
    setDisplayedIngredients([]);
    setDisplayedDiet(settings.defaultDiet);
    setDisplayedRecipes([]);
    setCurrentScreen("search");
    setSearchError("");
    setHistorySaveWarning("");
    setIsSearching(false);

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
    activeQuickFilters: QuickFilter[] = selectedQuickFilters,
  ) => {
    const requestId = searchRequestIdRef.current + 1;
    searchRequestIdRef.current = requestId;
    setSearchError("");
    setHistorySaveWarning("");
    setIsSearching(true);

    let recommendedRecipes: Recipe[];

    try {
      const maximumCookingTime =
        settings.maximumCookingTime === "No limit"
          ? undefined
          : Number.parseInt(settings.maximumCookingTime, 10);

      recommendedRecipes = await getRecommendations({
        ingredients: searchIngredients,
        diet,
        topN: 5,
        cuisine:
          settings.preferredCuisine === "No preference"
            ? undefined
            : settings.preferredCuisine,
        maximumCookingTime,
        avoidedIngredients: parseIngredients(settings.avoidedIngredients),
        quickFilters: activeQuickFilters,
      });
    } catch (error) {
      if (requestId === searchRequestIdRef.current) {
        setSearchError(
          error instanceof ApiError
            ? error.message
            : "Could not fetch recommendations. Please try again.",
        );
        setIsSearching(false);
      }
      return;
    }

    if (requestId !== searchRequestIdRef.current) return;

    setDisplayedRecipes(recommendedRecipes);
    setDisplayedIngredients(searchIngredients);
    setDisplayedDiet(diet);
    setCurrentScreen("recommendations");
    setIsSearching(false);

    try {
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
    } catch {
      if (requestId === searchRequestIdRef.current) {
        setHistorySaveWarning(
          "Recommendations loaded, but this search could not be saved to history.",
        );
      }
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
    setHistorySaveWarning("");
    navigate("/recipes");

    void runSearch(searchItem.ingredients, searchItem.selectedDiet, []);
  };

  const handleDeleteSearch = async (searchId: string) => {
    setHistoryError("");

    try {
      await deleteHistoryItem(searchId);
      setSearchHistory((currentHistory) =>
        currentHistory.filter((searchItem) => searchItem.id !== searchId),
      );
      setHistoryStatusMessage("Search deleted.");
      window.requestAnimationFrame(() => pageHeadingRef.current?.focus());
    } catch {
      setHistoryError(
        "Could not delete search. Please try again.",
      );
    }
  };

  const handleClearSearchHistory = async () => {
    const shouldClearHistory = window.confirm(
      `Clear all ${searchHistory.length} previous ${
        searchHistory.length === 1 ? "search" : "searches"
      }? This cannot be undone.`,
    );

    if (shouldClearHistory) {
      setHistoryError("");

      try {
        await apiClearHistory();
        setSearchHistory([]);
        setHistoryStatusMessage("Search history cleared.");
        window.requestAnimationFrame(() => pageHeadingRef.current?.focus());
      } catch {
        setHistoryError(
          "Could not clear history. Please try again.",
        );
      }
    }
  };

  const handleViewRecipe = (recipe: Recipe) => {
    setViewingRecipe(recipe);
  };

  const toggleFavorite = (recipe: Recipe) => {
    setLikedRecipes((currentRecipes) =>
      currentRecipes.some((likedRecipe) => likedRecipe.id === recipe.id)
        ? currentRecipes.filter(
            (likedRecipe) => likedRecipe.id !== recipe.id,
          )
        : [recipe, ...currentRecipes],
    );
  };

  const favoriteRecipeIds = new Set(
    likedRecipes.map((recipe) => recipe.id),
  );

  const saveSettings = (nextSettings: FrontendSettings) => {
    setSettings(nextSettings);
    localStorage.setItem(
      settingsStorageKey(user.id),
      JSON.stringify(nextSettings),
    );
  };

  const changeAppearance = (
    appearance: FrontendSettings["appearance"],
  ) => {
    setSettings((currentSettings) => {
      const nextSettings = { ...currentSettings, appearance };
      localStorage.setItem(
        settingsStorageKey(user.id),
        JSON.stringify(nextSettings),
      );
      return nextSettings;
    });
  };

  const clearLikedRecipes = () => {
    if (
      likedRecipes.length > 0 &&
      window.confirm(
        `Clear all ${likedRecipes.length} liked ${
          likedRecipes.length === 1 ? "recipe" : "recipes"
        }?`,
      )
    ) {
      setLikedRecipes([]);
    }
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
    <div className="h-screen overflow-hidden bg-[#fffaf6] text-[#2b1b13] transition-colors dark:bg-[#17130f] dark:text-[#f7eee8]">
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
          className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-[#efcdbb] bg-[#ffe1cf] shadow-xl transition-transform duration-300 dark:border-[#4e4038] dark:bg-[#221b17] lg:visible lg:translate-x-0 lg:shadow-none ${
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
              to="/liked-recipes"
              onClick={handleHistoryNavigation}
              aria-current={isLikedRecipesPage ? "page" : undefined}
              className={`mt-2 flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left font-medium transition ${
                isLikedRecipesPage
                  ? "bg-[#f7c9ad] text-[#8f452b]"
                  : "text-[#5f625f] hover:bg-[#ffd6bf]"
              }`}
            >
              <Heart
                size={19}
                aria-hidden="true"
                className={likedRecipes.length > 0 ? "fill-current" : ""}
              />
              <span className="min-w-0 flex-1">Liked Recipes</span>
              <span
                aria-label={`${likedRecipes.length} liked recipes`}
                className="flex min-w-6 items-center justify-center rounded-full bg-[#fff5ee] px-2 py-0.5 text-xs font-bold text-[#8f452b]"
              >
                {likedRecipes.length}
              </span>
            </NavLink>

            <NavLink
              to="/study"
              onClick={handleHistoryNavigation}
              className="mt-2 flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left font-medium text-[#5f625f] transition hover:bg-[#ffd6bf]"
            >
              <ClipboardCheck size={19} aria-hidden="true" />
              User Study
            </NavLink>

          </nav>

          <div className="mt-auto shrink-0 border-t border-[#edc7b1] p-5 dark:border-[#4e4038]">
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#cc7045] font-semibold uppercase text-white">
                {settings.displayName.charAt(0) ||
                  user.email.charAt(0) ||
                  "F"}
              </div>

              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-[#5e4338]">
                  {settings.displayName || user.email}
                </p>
                <p className="truncate text-xs text-[#76584b]">
                  {user.isGuest ? "Guest mode" : user.email}
                </p>
              </div>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2">
              <NavLink
                to="/settings"
                onClick={handleHistoryNavigation}
                aria-label="Settings"
                className={`flex min-h-10 items-center justify-center gap-2 rounded-xl text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b] ${
                  isSettingsPage
                    ? "bg-[#f7c9ad] text-[#8f452b]"
                    : "text-[#76584b] hover:bg-[#ffd5bd] dark:text-[#c9b8ad] dark:hover:bg-[#332a25]"
                }`}
              >
                <Settings size={17} aria-hidden="true" />
                Settings
              </NavLink>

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
          <header className="sticky top-0 z-20 flex h-20 shrink-0 items-center justify-between border-b border-[#f0ddd3] bg-[#fffaf7] px-5 transition-colors dark:border-[#4e4038] dark:bg-[#1e1916] md:px-10">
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
                  {isHistoryPage
                    ? "Search History"
                    : isLikedRecipesPage
                      ? "Liked Recipes"
                      : isSettingsPage
                        ? "Settings"
                      : "Recipe Finder"}
                </h1>

                <p className="text-xs text-[#76584b]">
                  {isHistoryPage
                    ? "Review your previous recipe searches"
                    : isLikedRecipesPage
                      ? "Your saved recipes in one place"
                      : isSettingsPage
                        ? "Manage your profile and recipe preferences"
                    : currentScreen === "recommendations"
                    ? `${displayedRecipes.length} recipes matched · ${displayedDiet}`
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

          {(historyLoadError || historyError) &&
            (isHistoryPage || isSettingsPage) && (
              <p
                role="alert"
                className="mx-5 mt-6 rounded-2xl border border-[#e3a48d] bg-[#fdeee8] px-4 py-3 text-sm font-medium text-[#8f452b] md:mx-10"
              >
                {historyError || historyLoadError}
              </p>
            )}

          {isHistoryPage ? (
            isHistoryLoading ? (
              <p className="px-5 py-12 text-center text-[#76584b] md:px-10">
                Loading search history...
              </p>
            ) : historyLoadError && searchHistory.length === 0 ? null : (
              <HistoryPage
                searches={searchHistory}
                onStartSearch={resetSearch}
                onSearchAgain={handleSearchAgain}
                onDelete={handleDeleteSearch}
                onClear={handleClearSearchHistory}
                statusMessage={historyStatusMessage}
              />
            )
          ) : isLikedRecipesPage ? (
            <LikedRecipes
              recipes={likedRecipes}
              onStartSearch={resetSearch}
              onToggleFavorite={toggleFavorite}
              onViewRecipe={handleViewRecipe}
            />
          ) : isSettingsPage ? (
            <SettingsPage
              user={user}
              settings={settings}
              searchCount={searchHistory.length}
              likedCount={likedRecipes.length}
              onSave={saveSettings}
              onAppearanceChange={changeAppearance}
              onClearHistory={handleClearSearchHistory}
              onClearLikedRecipes={clearLikedRecipes}
            />
          ) : currentScreen === "recommendations" ? (
            <Recommendations
              recipes={displayedRecipes}
              ingredients={displayedIngredients}
              selectedDiet={displayedDiet}
              composer={recommendationComposer}
              onBack={() => setCurrentScreen("search")}
              favoriteRecipeIds={favoriteRecipeIds}
              onToggleFavorite={toggleFavorite}
              onViewRecipe={handleViewRecipe}
              errorMessage={searchError}
              historyWarning={historySaveWarning}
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
                    <div className="mb-4">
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

                    <div className="flex items-center gap-3">
                      <label className="relative w-40 shrink-0 sm:w-56 md:w-60">
                        <span className="sr-only">Diet preference</span>
                        <select
                          value={selectedDiet}
                          onChange={(event) =>
                            setSelectedDiet(event.target.value as DietType)
                          }
                          className="min-h-14 w-full appearance-none rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] py-3 pl-5 pr-11 text-base font-medium text-[#6d5145] outline-none transition focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
                        >
                          {searchDietOptions.map((option) => (
                            <option key={option} value={option}>
                              {option}
                            </option>
                          ))}
                        </select>
                        <ChevronDown
                          size={18}
                          aria-hidden="true"
                          className="pointer-events-none absolute right-4 top-1/2 -translate-y-1/2 text-[#76584b]"
                        />
                      </label>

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

      {viewingRecipe !== null && (
        <RecipeDetailModal
          key={viewingRecipe.id}
          recipeId={viewingRecipe.id}
          isFavorite={favoriteRecipeIds.has(viewingRecipe.id)}
          missingIngredients={viewingRecipe.missingIngredients}
          onToggleFavorite={() => toggleFavorite(viewingRecipe)}
          onClose={() => setViewingRecipe(null)}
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
        <Route path="/liked-recipes" element={recipeFinder} />
        <Route path="/settings" element={recipeFinder} />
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
