import { useState, type KeyboardEvent } from "react";
import {
  ChefHat,
  CirclePlus,
  Drumstick,
  Leaf,
  RotateCcw,
  Send,
  Settings,
  Sparkles,
  Sprout,
  Utensils,
  Wheat,
  X,
} from "lucide-react";

type DietType =
  | "All Recipes"
  | "Vegetarian"
  | "Vegan"
  | "Non-Vegetarian"
  | "Gluten-Free";

const dietOptions: {
  label: DietType;
  icon: React.ReactNode;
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
];

function App() {
  const [selectedDiet, setSelectedDiet] =
    useState<DietType>("All Recipes");

  const [ingredientInput, setIngredientInput] = useState("");
  const [ingredients, setIngredients] = useState<string[]>([]);

  const addIngredient = () => {
    const values = ingredientInput
      .split(",")
      .map((ingredient) => ingredient.trim())
      .filter(Boolean);

    if (values.length === 0) {
      return;
    }

    setIngredients((currentIngredients) => {
      const combined = [...currentIngredients, ...values];

      return Array.from(
        new Set(
          combined.map(
            (ingredient) =>
              ingredient.charAt(0).toUpperCase() +
              ingredient.slice(1).toLowerCase(),
          ),
        ),
      );
    });

    setIngredientInput("");
  };

  const handleIngredientKeyDown = (
    event: KeyboardEvent<HTMLInputElement>,
  ) => {
    if (event.key === "Enter") {
      event.preventDefault();
      addIngredient();
    }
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
  };

  const handleFindRecipes = () => {
    if (ingredients.length === 0) {
      alert("Please enter at least one ingredient.");
      return;
    }

    alert(
      `Finding ${selectedDiet.toLowerCase()} recipes using: ${ingredients.join(
        ", ",
      )}`,
    );
  };

  return (
    <div className="min-h-screen bg-[#fffaf6] text-[#2b1b13]">
      <div className="flex min-h-screen">
        <aside className="hidden w-72 shrink-0 flex-col border-r border-[#efcdbb] bg-[#ffe1cf] lg:flex">
          <div className="flex items-center gap-3 px-6 py-6">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#cc7045] text-white shadow-sm">
              <ChefHat size={24} />
            </div>

            <div>
              <h1 className="text-xl font-bold">FridgeFind</h1>
              <p className="text-xs text-[#89695b]">
                Smart recipe recommender
              </p>
            </div>
          </div>

          <div className="px-5">
            <button
              onClick={resetSearch}
              className="flex w-full items-center gap-3 rounded-2xl border border-[#e7aa88] px-4 py-3 font-semibold text-[#bd6340] transition hover:bg-[#ffd5bd]"
            >
              <CirclePlus size={20} />
              New Search
            </button>
          </div>

          <nav className="mt-8 flex-1 px-5">
            <p className="mb-3 px-2 text-xs font-bold uppercase tracking-[0.2em] text-[#8e6d5d]">
              Diet
            </p>

            <div className="space-y-2">
              {dietOptions.map((option) => {
                const isActive = selectedDiet === option.label;

                return (
                  <button
                    key={option.label}
                    onClick={() => setSelectedDiet(option.label)}
                    className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left font-medium transition ${
                      isActive
                        ? "bg-[#f7c9ad] text-[#b95e3c]"
                        : "text-[#5f625f] hover:bg-[#ffd6bf]"
                    }`}
                  >
                    {option.icon}
                    {option.label}
                  </button>
                );
              })}
            </div>
          </nav>

          <div className="border-t border-[#edc7b1] p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#cc7045] font-semibold text-white">
                  F
                </div>

                <span className="text-sm font-medium text-[#76584b]">
                  FridgeFind
                </span>
              </div>

              <Settings size={18} className="text-[#76584b]" />
            </div>
          </div>
        </aside>

        <main className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-20 items-center justify-between border-b border-[#f0ddd3] bg-[#fffaf7] px-5 md:px-10">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#2f6f3e] text-white lg:hidden">
                <ChefHat size={21} />
              </div>

              <div>
                <h2 className="font-semibold text-[#76584b]">
                  Recipe Finder
                </h2>
                <p className="text-xs text-[#a18172]">
                  Find meals from ingredients you already have
                </p>
              </div>
            </div>

            <button
              onClick={resetSearch}
              aria-label="Reset search"
              className="rounded-full p-3 text-[#7c695e] transition hover:bg-[#f7e8df]"
            >
              <RotateCcw size={21} />
            </button>
          </header>

          <section className="flex flex-1 flex-col px-5 py-10 md:px-10">
            <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col">
              <div className="mx-auto mt-8 max-w-3xl text-center md:mt-16">
                <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-[#e4f0e3] text-[#2f6f3e]">
                  <ChefHat size={30} />
                </div>

                <h2 className="font-serif text-4xl font-semibold md:text-6xl">
                  Good evening!
                </h2>

                <p className="mt-3 text-lg text-[#8d6d5f] md:text-xl">
                  What&apos;s in your fridge today?
                </p>

                <div className="mt-8 flex flex-wrap justify-center gap-3">
                  {quickFilters.map((filter) => (
                    <button
                      key={filter}
                      className="flex items-center gap-2 rounded-full border border-[#eadbd2] bg-white px-5 py-3 text-sm font-medium text-[#655b55] shadow-sm transition hover:-translate-y-0.5 hover:border-[#d49b7d] hover:shadow-md"
                    >
                      <Sparkles size={16} className="text-[#cf754f]" />
                      {filter}
                    </button>
                  ))}
                </div>
              </div>

              <div className="mt-auto pt-14">
                <div className="mx-auto w-full max-w-4xl">
                  <div className="rounded-[28px] border border-[#eadbd2] bg-white p-4 shadow-[0_12px_35px_rgba(79,48,35,0.10)] md:p-5">
                    <div className="mb-4 flex items-center justify-between gap-4">
                      <div>
                        <p className="font-semibold text-[#6d5145]">
                          Add ingredients from your fridge
                        </p>
                        <p className="mt-1 text-sm text-[#a08376]">
                          Press Enter after each ingredient or use commas
                        </p>
                      </div>

                      <span className="hidden rounded-full bg-[#fff0e7] px-3 py-1 text-xs font-semibold text-[#bd6743] sm:inline">
                        {selectedDiet}
                      </span>
                    </div>

                    {ingredients.length > 0 && (
                      <div className="mb-4 flex flex-wrap gap-2">
                        {ingredients.map((ingredient) => (
                          <span
                            key={ingredient}
                            className="flex items-center gap-2 rounded-full bg-[#e8f2e7] px-3 py-2 text-sm font-medium text-[#316b3c]"
                          >
                            {ingredient}

                            <button
                              onClick={() => removeIngredient(ingredient)}
                              aria-label={`Remove ${ingredient}`}
                              className="rounded-full p-0.5 transition hover:bg-[#d3e6d1]"
                            >
                              <X size={14} />
                            </button>
                          </span>
                        ))}
                      </div>
                    )}

                    <div className="flex flex-col gap-3 sm:flex-row">
                      <input
                        value={ingredientInput}
                        onChange={(event) =>
                          setIngredientInput(event.target.value)
                        }
                        onKeyDown={handleIngredientKeyDown}
                        placeholder="e.g. chicken, garlic, tomato, cream..."
                        className="min-h-14 flex-1 rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] px-5 text-base outline-none transition placeholder:text-[#aa9b91] focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
                      />

                      <button
                        onClick={addIngredient}
                        className="min-h-14 rounded-2xl border border-[#e3c2b1] px-5 font-semibold text-[#b46140] transition hover:bg-[#fff0e7]"
                      >
                        Add
                      </button>

                      <button
                        onClick={handleFindRecipes}
                        className="flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-[#2f6f3e] px-6 font-semibold text-white shadow-md transition hover:-translate-y-0.5 hover:bg-[#285f35] hover:shadow-lg"
                      >
                        Find Recipes
                        <Send size={18} />
                      </button>
                    </div>
                  </div>

                  <p className="mt-4 text-center text-sm text-[#9b7e70]">
                    Add your available ingredients and we&apos;ll recommend
                    the five best matching recipes.
                  </p>
                </div>
              </div>
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}

export default App;