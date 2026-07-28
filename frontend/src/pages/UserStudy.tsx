import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowLeft,
  Check,
  ChefHat,
  ChevronDown,
  ChevronUp,
  Clock3,
  Send,
} from "lucide-react";
import { Link } from "react-router-dom";

import {
  ApiError,
  getStudyRecommendations,
  getStudyStatus,
  submitStudyResponse,
} from "../lib/api";
import type { Recipe } from "../types/recipe";
import type { DietPreference } from "../types/searchHistory";
import type { StudyAnswers } from "../types/study";

const CONSENT_VERSION = "2026-07-28";
const diets: DietPreference[] = [
  "All Recipes",
  "Vegetarian",
  "Vegan",
  "Non-Vegetarian",
  "Gluten-Free",
];

const questions = [
  {
    key: "relevance",
    text: "The recommended recipes matched my available ingredients.",
  },
  {
    key: "usefulness",
    text: "The recommended recipes were useful for deciding what to cook.",
  },
  {
    key: "acceptance",
    text: "I would cook at least one of the recommended recipes.",
  },
  { key: "easeOfUse", text: "The system was easy to use." },
  {
    key: "satisfaction",
    text: "Overall, I am satisfied with the recommender system.",
  },
] as const;

type QuestionKey = (typeof questions)[number]["key"];
type Stage = "loading" | "consent" | "recommendations" | "survey" | "complete";

const parseIngredients = (value: string): string[] =>
  [...new Set(
    value
      .split(",")
      .map((ingredient) => ingredient.trim())
      .filter(Boolean),
  )];

function StudyRecipe({
  recipe,
  rank,
  selected,
  onSelect,
}: {
  recipe: Recipe;
  rank: number;
  selected: boolean;
  onSelect: () => void;
}) {
  const [expanded, setExpanded] = useState(false);

  return (
    <article
      className={`rounded-3xl border bg-white p-5 shadow-sm transition ${
        selected
          ? "border-[#2f6f3e] ring-2 ring-[#b8d5bd]"
          : "border-[#eadbd2]"
      }`}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#8f452b]">
            Rank {rank}
          </p>
          <h3 className="mt-2 text-xl font-bold capitalize">{recipe.name}</h3>
        </div>
        <span className="rounded-full bg-[#e8f2e7] px-3 py-1 text-sm font-bold text-[#2f6f3e]">
          {recipe.matchPercentage}% match
        </span>
      </div>

      <div className="mt-4 flex flex-wrap gap-3 text-sm text-[#76584b]">
        <span className="flex items-center gap-1">
          <Clock3 size={16} aria-hidden="true" />
          {recipe.cookingTime} min
        </span>
        <span>{Math.round(recipe.calories)} kcal</span>
        <span>{recipe.diet}</span>
      </div>

      {recipe.missingIngredients.length > 0 && (
        <p className="mt-4 text-sm text-[#76584b]">
          Missing: {recipe.missingIngredients.join(", ")}
        </p>
      )}

      <button
        type="button"
        onClick={() => setExpanded((current) => !current)}
        aria-expanded={expanded}
        className="mt-4 flex items-center gap-1 text-sm font-semibold text-[#8f452b]"
      >
        {expanded ? <ChevronUp size={17} /> : <ChevronDown size={17} />}
        {expanded ? "Hide details" : "View ingredients and instructions"}
      </button>

      {expanded && (
        <div className="mt-4 grid gap-5 border-t border-[#efe1d9] pt-4 text-sm md:grid-cols-2">
          <div>
            <h4 className="font-bold">Ingredients</h4>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-[#76584b]">
              {recipe.ingredients.map((ingredient, index) => (
                <li key={`${ingredient}-${index}`}>{ingredient}</li>
              ))}
            </ul>
          </div>
          <div>
            <h4 className="font-bold">Instructions</h4>
            <ol className="mt-2 list-decimal space-y-2 pl-5 text-[#76584b]">
              {recipe.instructions.map((instruction, index) => (
                <li key={index}>{instruction}</li>
              ))}
            </ol>
          </div>
        </div>
      )}

      <button
        type="button"
        onClick={onSelect}
        className={`mt-5 flex min-h-11 w-full items-center justify-center gap-2 rounded-xl px-4 font-semibold transition ${
          selected
            ? "bg-[#2f6f3e] text-white"
            : "border border-[#bdd3c1] text-[#2f6f3e] hover:bg-[#eef6ef]"
        }`}
      >
        {selected && <Check size={18} />}
        {selected ? "Selected" : "I would cook this"}
      </button>
    </article>
  );
}

export default function UserStudy() {
  const pageRef = useRef<HTMLElement>(null);
  const [stage, setStage] = useState<Stage>("loading");
  const [consented, setConsented] = useState(false);
  const [ingredientInput, setIngredientInput] = useState("");
  const [diet, setDiet] = useState<DietPreference>("All Recipes");
  const [sessionId, setSessionId] = useState("");
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [selectedRecipeId, setSelectedRecipeId] = useState<
    number | null | undefined
  >(undefined);
  const [answers, setAnswers] = useState<Record<QuestionKey, number>>({
    relevance: 0,
    usefulness: 0,
    acceptance: 0,
    easeOfUse: 0,
    satisfaction: 0,
  });
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    getStudyStatus()
      .then(({ completed }) => setStage(completed ? "complete" : "consent"))
      .catch((caughtError) => {
        setError(
          caughtError instanceof ApiError
            ? caughtError.message
            : "Could not load the study.",
        );
        setStage("consent");
      });
  }, []);

  useEffect(() => {
    pageRef.current?.scrollTo({ top: 0, behavior: "smooth" });
  }, [stage]);

  const startStudy = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    const ingredients = parseIngredients(ingredientInput);
    if (!consented || ingredients.length === 0) {
      setError("Accept the consent statement and enter at least one ingredient.");
      return;
    }

    setIsSubmitting(true);
    try {
      const result = await getStudyRecommendations({
        ingredients,
        diet,
        consentAccepted: true,
        consentVersion: CONSENT_VERSION,
      });
      setSessionId(result.sessionId);
      setRecipes(result.recommendations);
      setStage("recommendations");
    } catch (caughtError) {
      setError(
        caughtError instanceof ApiError
          ? caughtError.message
          : "Could not generate the study recommendations.",
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const continueToSurvey = () => {
    if (selectedRecipeId === undefined) {
      setError("Select one recipe, or choose “None of these”.");
      return;
    }
    setError("");
    setStage("survey");
  };

  const submitSurvey = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (Object.values(answers).some((answer) => answer === 0)) {
      setError("Please answer all five questions.");
      return;
    }

    setError("");
    setIsSubmitting(true);
    const payload: StudyAnswers = {
      selectedRecipeId: selectedRecipeId ?? null,
      ...answers,
      optionalComment: comment.trim() || undefined,
    };
    try {
      await submitStudyResponse(sessionId, payload);
      setStage("complete");
    } catch (caughtError) {
      setError(
        caughtError instanceof ApiError
          ? caughtError.message
          : "Could not submit your response.",
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main
      ref={pageRef}
      className="h-screen overflow-y-auto overscroll-y-contain bg-[#fffaf6] px-5 py-8 text-[#2b1b13] md:px-10"
    >
      <div className="mx-auto w-full max-w-5xl">
        <Link
          to="/recipes"
          className="inline-flex items-center gap-2 font-semibold text-[#8f452b]"
        >
          <ArrowLeft size={18} />
          Back to FridgeFind
        </Link>

        <header className="mt-6 rounded-[32px] bg-[#2f6f3e] p-7 text-white shadow-lg md:p-10">
          <div className="flex items-center gap-3">
            <ChefHat size={30} />
            <p className="font-serif text-2xl font-bold">FridgeFind User Study</p>
          </div>
          <h1 className="mt-6 max-w-3xl text-3xl font-bold md:text-4xl">
            Help us evaluate the final hybrid recommender
          </h1>
          <p className="mt-3 max-w-3xl leading-7 text-[#e8f2e7]">
            You will receive exactly five recipes, choose the one you would
            most likely cook (or none), then answer five short questions.
          </p>
        </header>

        {error && (
          <p
            role="alert"
            className="mt-6 rounded-2xl border border-[#e3a48d] bg-[#fdeee8] px-4 py-3 font-medium text-[#8f452b]"
          >
            {error}
          </p>
        )}

        {stage === "loading" && <p className="py-12 text-center">Loading…</p>}

        {stage === "consent" && (
          <form
            onSubmit={startStudy}
            className="mt-8 rounded-[28px] border border-[#eadbd2] bg-white p-6 shadow-sm md:p-8"
          >
            <h2 className="text-2xl font-bold">Before you begin</h2>
            <div className="mt-4 space-y-3 leading-7 text-[#76584b]">
              <p>
                Participation is voluntary. We will store your ingredient
                query, the ordered recommendations, your choice, five
                questionnaire answers, response time, and any optional comment.
              </p>
              <p>
                Study answers evaluate this final hybrid system only. They are
                not added to model training data. Recipe star ratings submitted
                elsewhere in FridgeFind may be used in future retraining.
              </p>
            </div>

            <label className="mt-6 flex cursor-pointer items-start gap-3 rounded-2xl bg-[#f3f8f3] p-4">
              <input
                type="checkbox"
                checked={consented}
                onChange={(event) => setConsented(event.target.checked)}
                className="mt-1 h-5 w-5 accent-[#2f6f3e]"
              />
              <span className="font-medium">
                I understand what will be collected and voluntarily agree to
                participate.
              </span>
            </label>

            <div className="mt-7 grid gap-5 md:grid-cols-[1fr_220px]">
              <label className="font-semibold">
                Available ingredients
                <input
                  value={ingredientInput}
                  onChange={(event) => setIngredientInput(event.target.value)}
                  required
                  placeholder="e.g. chicken, tomato, rice"
                  className="mt-2 min-h-14 w-full rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] px-4 font-normal outline-none focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
                />
                <span className="mt-2 block text-xs font-normal text-[#76584b]">
                  Separate ingredients with commas.
                </span>
              </label>
              <label className="font-semibold">
                Diet
                <select
                  value={diet}
                  onChange={(event) =>
                    setDiet(event.target.value as DietPreference)
                  }
                  className="mt-2 min-h-14 w-full rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] px-4 font-normal outline-none"
                >
                  {diets.map((option) => (
                    <option key={option}>{option}</option>
                  ))}
                </select>
              </label>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="mt-7 flex min-h-14 w-full items-center justify-center gap-2 rounded-2xl bg-[#2f6f3e] px-6 font-bold text-white disabled:opacity-60 md:w-auto"
            >
              {isSubmitting ? "Generating Top-5…" : "Start and show my Top-5"}
              <Send size={18} />
            </button>
          </form>
        )}

        {stage === "recommendations" && (
          <section className="mt-8">
            <h2 className="text-2xl font-bold">Your Top-5 recommendations</h2>
            <p className="mt-2 text-[#76584b]">
              Browse the details, then select the one recipe you would most
              likely cook. Ratings from other users are hidden during the study.
            </p>
            <div className="mt-6 grid gap-5 md:grid-cols-2">
              {recipes.map((recipe, index) => (
                <StudyRecipe
                  key={recipe.id}
                  recipe={recipe}
                  rank={index + 1}
                  selected={selectedRecipeId === recipe.id}
                  onSelect={() => setSelectedRecipeId(recipe.id)}
                />
              ))}
            </div>

            <button
              type="button"
              onClick={() => setSelectedRecipeId(null)}
              className={`mt-5 min-h-12 w-full rounded-2xl border px-5 font-semibold ${
                selectedRecipeId === null
                  ? "border-[#8f452b] bg-[#fff0e7] text-[#8f452b]"
                  : "border-[#dfc7ba] bg-white text-[#76584b]"
              }`}
            >
              None of these recipes
            </button>
            <button
              type="button"
              onClick={continueToSurvey}
              className="mt-5 min-h-14 w-full rounded-2xl bg-[#2f6f3e] px-6 font-bold text-white"
            >
              Continue to the five questions
            </button>
          </section>
        )}

        {stage === "survey" && (
          <form
            onSubmit={submitSurvey}
            className="mt-8 rounded-[28px] border border-[#eadbd2] bg-white p-6 shadow-sm md:p-8"
          >
            <h2 className="text-2xl font-bold">Five short questions</h2>
            <p className="mt-2 text-[#76584b]">
              1 = Strongly disagree · 5 = Strongly agree
            </p>

            <div className="mt-7 space-y-7">
              {questions.map((question, questionIndex) => (
                <fieldset key={question.key}>
                  <legend className="font-semibold">
                    {questionIndex + 1}. {question.text}
                  </legend>
                  <div className="mt-3 grid grid-cols-5 gap-2">
                    {[1, 2, 3, 4, 5].map((score) => (
                      <label
                        key={score}
                        className={`flex cursor-pointer flex-col items-center rounded-xl border p-3 ${
                          answers[question.key] === score
                            ? "border-[#2f6f3e] bg-[#eef6ef] text-[#2f6f3e]"
                            : "border-[#e4d8cf]"
                        }`}
                      >
                        <input
                          type="radio"
                          name={question.key}
                          value={score}
                          checked={answers[question.key] === score}
                          onChange={() =>
                            setAnswers((current) => ({
                              ...current,
                              [question.key]: score,
                            }))
                          }
                          required
                          className="sr-only"
                        />
                        <span className="text-lg font-bold">{score}</span>
                        <span className="mt-1 hidden text-center text-xs sm:block">
                          {score === 1
                            ? "Strongly disagree"
                            : score === 5
                              ? "Strongly agree"
                              : ""}
                        </span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              ))}
            </div>

            <label className="mt-8 block font-semibold">
              Optional comment
              <textarea
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                maxLength={2000}
                rows={4}
                placeholder="What worked well, or what should improve?"
                className="mt-2 w-full rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] p-4 font-normal outline-none focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
              />
            </label>

            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              <button
                type="button"
                onClick={() => setStage("recommendations")}
                className="min-h-12 rounded-2xl border border-[#dfc7ba] px-5 font-semibold text-[#76584b]"
              >
                Back to recommendations
              </button>
              <button
                type="submit"
                disabled={isSubmitting}
                className="min-h-12 flex-1 rounded-2xl bg-[#2f6f3e] px-6 font-bold text-white disabled:opacity-60"
              >
                {isSubmitting ? "Submitting…" : "Submit study response"}
              </button>
            </div>
          </form>
        )}

        {stage === "complete" && (
          <section className="mt-8 rounded-[28px] border border-[#bdd3c1] bg-white p-8 text-center shadow-sm">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-[#e8f2e7] text-[#2f6f3e]">
              <Check size={34} />
            </div>
            <h2 className="mt-5 text-3xl font-bold">Thank you</h2>
            <p className="mx-auto mt-3 max-w-xl leading-7 text-[#76584b]">
              Your one-time response has been recorded. You can continue using
              FridgeFind and rate recipes you actually know or try; those star
              ratings form a separate feedback stream for future retraining.
            </p>
            <Link
              to="/recipes"
              className="mt-6 inline-flex min-h-12 items-center rounded-2xl bg-[#2f6f3e] px-6 font-bold text-white"
            >
              Return to Recipe Finder
            </Link>
          </section>
        )}
      </div>
    </main>
  );
}
