import { useState, type FormEvent } from "react";
import {
  CheckCircle2,
  Clock3,
  Heart,
  Moon,
  Save,
  Sun,
  Trash2,
  UserRound,
  Utensils,
} from "lucide-react";

import type { AuthUser } from "../types/auth";
import type {
  CuisinePreference,
  FrontendSettings,
  MaximumCookingTime,
} from "../types/settings";

type SettingsPageProps = {
  user: AuthUser;
  settings: FrontendSettings;
  searchCount: number;
  likedCount: number;
  onSave: (settings: FrontendSettings) => void;
  onAppearanceChange: (appearance: FrontendSettings["appearance"]) => void;
  onClearHistory: () => void;
  onClearLikedRecipes: () => void;
};

const dietOptions = [
  "All Recipes",
  "Vegetarian",
  "Non-Vegetarian",
  "Vegan",
] as const;

const cuisineOptions: CuisinePreference[] = [
  "No preference",
  "Australian",
  "Chinese",
  "Indian",
  "Italian",
  "Japanese",
  "Mediterranean",
  "Mexican",
  "Thai",
];

const cookingTimeOptions: MaximumCookingTime[] = [
  "No limit",
  "15 minutes",
  "30 minutes",
  "45 minutes",
  "60 minutes",
];

const sectionClass =
  "rounded-[28px] border border-[#eadbd2] bg-white p-6 shadow-[0_8px_24px_rgba(79,48,35,0.07)] sm:p-7 dark:border-[#4e4038] dark:bg-[#27211d]";
const controlClass =
  "mt-2 min-h-12 w-full rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] px-4 text-[#2b1b13] outline-none transition focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1] dark:border-[#5e4d43] dark:bg-[#1e1916] dark:text-[#f7eee8] dark:focus:ring-[#714c3c]";

export default function SettingsPage({
  user,
  settings,
  searchCount,
  likedCount,
  onSave,
  onAppearanceChange,
  onClearHistory,
  onClearLikedRecipes,
}: SettingsPageProps) {
  const [draft, setDraft] = useState(settings);
  const [showSuccess, setShowSuccess] = useState(false);

  const updateDraft = <Key extends keyof FrontendSettings>(
    key: Key,
    value: FrontendSettings[Key],
  ) => {
    setDraft((current) => ({ ...current, [key]: value }));
    setShowSuccess(false);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSave({ ...draft, displayName: draft.displayName.trim() || user.name });
    setShowSuccess(true);
  };

  return (
    <section className="flex flex-1 px-5 py-8 md:px-10 md:py-10">
      <form onSubmit={handleSubmit} className="mx-auto w-full max-w-4xl">
        <div className="mb-7">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#8f452b] dark:text-[#e39a7d]">
            Personalise FridgeFind
          </p>
          <h2 className="mt-2 font-serif text-3xl font-semibold sm:text-4xl">
            Your settings
          </h2>
          <p className="mt-2 text-[#76584b] dark:text-[#c9b8ad]">
            Choose defaults that make every recipe search feel more like you.
          </p>
        </div>

        <div className="space-y-5">
          <div className={sectionClass}>
            <div className="flex items-center gap-3">
              <UserRound className="text-[#8f452b] dark:text-[#e39a7d]" />
              <h3 className="text-xl font-bold">Profile</h3>
            </div>
            <div className="mt-5 grid gap-5 sm:grid-cols-2">
              <label className="font-semibold">
                Display name
                <input
                  value={draft.displayName}
                  onChange={(event) =>
                    updateDraft("displayName", event.target.value)
                  }
                  className={controlClass}
                />
              </label>
              <label className="font-semibold">
                Email
                <input
                  value={user.email}
                  readOnly
                  aria-readonly="true"
                  className={`${controlClass} cursor-not-allowed opacity-70`}
                />
              </label>
            </div>
          </div>

          <div className={sectionClass}>
            <div className="flex items-center gap-3">
              <Utensils className="text-[#2f6f3e] dark:text-[#8fc398]" />
              <h3 className="text-xl font-bold">Default Recipe Preferences</h3>
            </div>
            <div className="mt-5 grid gap-5 sm:grid-cols-2">
              <label className="font-semibold">
                Default diet
                <select
                  value={draft.defaultDiet}
                  onChange={(event) =>
                    updateDraft(
                      "defaultDiet",
                      event.target.value as FrontendSettings["defaultDiet"],
                    )
                  }
                  className={controlClass}
                >
                  {dietOptions.map((option) => (
                    <option key={option}>{option}</option>
                  ))}
                </select>
              </label>
              <label className="font-semibold">
                Preferred cuisine
                <select
                  value={draft.preferredCuisine}
                  onChange={(event) =>
                    updateDraft(
                      "preferredCuisine",
                      event.target.value as CuisinePreference,
                    )
                  }
                  className={controlClass}
                >
                  {cuisineOptions.map((option) => (
                    <option key={option}>{option}</option>
                  ))}
                </select>
              </label>
              <label className="font-semibold">
                Maximum cooking time
                <select
                  value={draft.maximumCookingTime}
                  onChange={(event) =>
                    updateDraft(
                      "maximumCookingTime",
                      event.target.value as MaximumCookingTime,
                    )
                  }
                  className={controlClass}
                >
                  {cookingTimeOptions.map((option) => (
                    <option key={option}>{option}</option>
                  ))}
                </select>
              </label>
              <label className="font-semibold">
                Ingredients to avoid
                <input
                  value={draft.avoidedIngredients}
                  onChange={(event) =>
                    updateDraft("avoidedIngredients", event.target.value)
                  }
                  maxLength={120}
                  placeholder="e.g. peanut, shrimp"
                  className={controlClass}
                />
              </label>
            </div>
          </div>

          <div className={sectionClass}>
            <div className="flex items-center gap-3">
              {draft.appearance === "light" ? (
                <Sun className="text-[#d36d43]" />
              ) : (
                <Moon className="text-[#8fc398]" />
              )}
              <h3 className="text-xl font-bold">Appearance</h3>
            </div>
            <div
              role="radiogroup"
              aria-label="Appearance mode"
              className="mt-5 grid gap-3 sm:grid-cols-2"
            >
              {(["light", "dark"] as const).map((mode) => {
                const selected = draft.appearance === mode;
                const Icon = mode === "light" ? Sun : Moon;
                return (
                  <button
                    key={mode}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => {
                      updateDraft("appearance", mode);
                      onAppearanceChange(mode);
                    }}
                    className={`flex min-h-14 items-center gap-3 rounded-2xl border px-5 font-semibold capitalize transition ${
                      selected
                        ? "border-[#2f6f3e] bg-[#e8f2e7] text-[#2f6f3e] dark:border-[#8fc398] dark:bg-[#304036] dark:text-[#b8ddbe]"
                        : "border-[#e4d8cf] text-[#76584b] hover:bg-[#faf7f1] dark:border-[#5e4d43] dark:text-[#c9b8ad] dark:hover:bg-[#332a25]"
                    }`}
                  >
                    <Icon size={20} />
                    {mode} mode
                  </button>
                );
              })}
            </div>
          </div>

          <div className={sectionClass}>
            <div className="flex items-center gap-3">
              <Trash2 className="text-[#8f452b] dark:text-[#e39a7d]" />
              <h3 className="text-xl font-bold">Data Management</h3>
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              <button
                type="button"
                onClick={onClearHistory}
                disabled={searchCount === 0}
                className="flex min-h-12 items-center justify-center gap-2 rounded-2xl border border-[#e3c2b1] px-5 font-semibold text-[#8f452b] transition hover:bg-[#fff0e7] disabled:cursor-not-allowed disabled:opacity-50 dark:border-[#805d4d] dark:text-[#e39a7d] dark:hover:bg-[#382821]"
              >
                <Clock3 size={18} />
                Clear Search History ({searchCount})
              </button>
              <button
                type="button"
                onClick={onClearLikedRecipes}
                disabled={likedCount === 0}
                className="flex min-h-12 items-center justify-center gap-2 rounded-2xl border border-[#e3c2b1] px-5 font-semibold text-[#8f452b] transition hover:bg-[#fff0e7] disabled:cursor-not-allowed disabled:opacity-50 dark:border-[#805d4d] dark:text-[#e39a7d] dark:hover:bg-[#382821]"
              >
                <Heart size={18} />
                Clear Liked Recipes ({likedCount})
              </button>
            </div>
          </div>
        </div>

        <div className="mt-7 flex flex-col-reverse items-stretch gap-3 sm:flex-row sm:items-center sm:justify-end">
          {showSuccess && (
            <p
              role="status"
              className="flex items-center justify-center gap-2 font-semibold text-[#2f6f3e] dark:text-[#8fc398]"
            >
              <CheckCircle2 size={19} />
              Settings saved successfully.
            </p>
          )}
          <button
            type="submit"
            className="flex min-h-13 items-center justify-center gap-2 rounded-2xl bg-[#2f6f3e] px-7 font-bold text-white shadow-md transition hover:bg-[#285f35] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] focus-visible:ring-offset-2"
          >
            <Save size={18} />
            Save Changes
          </button>
        </div>
      </form>
    </section>
  );
}
