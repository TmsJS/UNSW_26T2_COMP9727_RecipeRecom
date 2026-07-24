import { useState, type FormEvent } from "react";
import {
  ArrowRight,
  ChefHat,
  LockKeyhole,
  Mail,
  UserRound,
} from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import type { AuthUser } from "../types/auth";

type LoginProps = {
  onLogin: (user: AuthUser) => void;
};

const getNameFromEmail = (email: string): string => {
  const emailName = email.split("@")[0]?.replace(/[._-]+/g, " ").trim();

  if (!emailName) {
    return "FridgeFind User";
  }

  return emailName.replace(/\b\w/g, (character) => character.toUpperCase());
};

function Login({ onLogin }: LoginProps) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const isCreatingAccount = searchParams.get("mode") === "create";
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const finishLogin = (user: AuthUser) => {
    onLogin(user);
    navigate("/recipes", { replace: true });
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const trimmedEmail = email.trim().toLowerCase();
    const trimmedName = name.trim();

    finishLogin({
      name:
        isCreatingAccount && trimmedName
          ? trimmedName
          : getNameFromEmail(trimmedEmail),
      email: trimmedEmail,
    });
  };

  const continueAsGuest = () => {
    finishLogin({
      name: "Guest",
      email: "guest@fridgefind.local",
      isGuest: true,
    });
  };

  return (
    <main className="h-screen overflow-y-auto bg-[#fffaf6] px-5 py-8 text-[#2b1b13] sm:px-8 sm:py-12">
      <div className="mx-auto flex min-h-full w-full max-w-md items-center">
        <section
          aria-labelledby="login-title"
          className="w-full rounded-[32px] border border-[#eadbd2] bg-white p-6 shadow-[0_18px_55px_rgba(79,48,35,0.12)] sm:p-9"
        >
          <div className="mb-8 text-center">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-[22px] bg-[#cc7045] text-white shadow-sm">
              <ChefHat size={32} aria-hidden="true" />
            </div>

            <p className="mt-4 font-serif text-3xl font-bold">FridgeFind</p>
            <p className="mt-1 text-sm text-[#76584b]">
              Smart recipe recommender
            </p>
          </div>

          <div className="mb-6">
            <h1 id="login-title" className="text-2xl font-bold">
              {isCreatingAccount ? "Create your account" : "Welcome back"}
            </h1>
            <p className="mt-2 text-sm leading-6 text-[#76584b]">
              {isCreatingAccount
                ? "Create a mock account to start finding recipes."
                : "Sign in to continue to your recipe finder."}
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            {isCreatingAccount && (
              <div>
                <label
                  htmlFor="login-name"
                  className="mb-2 block text-sm font-semibold text-[#6d5145]"
                >
                  Name
                </label>
                <div className="relative">
                  <UserRound
                    size={19}
                    aria-hidden="true"
                    className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-[#9a7b6d]"
                  />
                  <input
                    id="login-name"
                    name="name"
                    type="text"
                    autoComplete="name"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    required
                    placeholder="Your name"
                    className="min-h-14 w-full rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] py-3 pl-12 pr-4 outline-none transition placeholder:text-[#756a63] focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
                  />
                </div>
              </div>
            )}

            <div>
              <label
                htmlFor="login-email"
                className="mb-2 block text-sm font-semibold text-[#6d5145]"
              >
                Email
              </label>
              <div className="relative">
                <Mail
                  size={19}
                  aria-hidden="true"
                  className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-[#9a7b6d]"
                />
                <input
                  id="login-email"
                  name="email"
                  type="email"
                  inputMode="email"
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                  placeholder="you@example.com"
                  className="min-h-14 w-full rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] py-3 pl-12 pr-4 outline-none transition placeholder:text-[#756a63] focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="mb-2 block text-sm font-semibold text-[#6d5145]"
              >
                Password
              </label>
              <div className="relative">
                <LockKeyhole
                  size={19}
                  aria-hidden="true"
                  className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-[#9a7b6d]"
                />
                <input
                  id="login-password"
                  name="password"
                  type="password"
                  autoComplete={
                    isCreatingAccount ? "new-password" : "current-password"
                  }
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                  minLength={6}
                  placeholder="At least 6 characters"
                  className="min-h-14 w-full rounded-2xl border border-[#e4d8cf] bg-[#faf7f1] py-3 pl-12 pr-4 outline-none transition placeholder:text-[#756a63] focus:border-[#c77a56] focus:ring-4 focus:ring-[#f7dfd1]"
                />
              </div>
            </div>

            <button
              type="submit"
              className="flex min-h-14 w-full items-center justify-center gap-2 rounded-2xl bg-[#2f6f3e] px-5 font-semibold text-white shadow-md transition hover:-translate-y-0.5 hover:bg-[#285f35] hover:shadow-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2f6f3e] focus-visible:ring-offset-2"
            >
              {isCreatingAccount ? "Create Account" : "Sign In"}
              <ArrowRight size={19} aria-hidden="true" />
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-[#76584b]">
            {isCreatingAccount ? "Already have an account?" : "New here?"}{" "}
            <Link
              to={isCreatingAccount ? "/login" : "/login?mode=create"}
              className="font-semibold text-[#8f452b] underline-offset-4 hover:underline focus-visible:rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b]"
            >
              {isCreatingAccount ? "Sign In" : "Create Account"}
            </Link>
          </p>

          <div className="my-6 flex items-center gap-3" aria-hidden="true">
            <div className="h-px flex-1 bg-[#eadbd2]" />
            <span className="text-xs font-semibold uppercase tracking-[0.16em] text-[#9a7b6d]">
              or
            </span>
            <div className="h-px flex-1 bg-[#eadbd2]" />
          </div>

          <button
            type="button"
            onClick={continueAsGuest}
            className="min-h-12 w-full rounded-2xl border border-[#e3c2b1] px-5 font-semibold text-[#8f452b] transition hover:bg-[#fff0e7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8f452b] focus-visible:ring-offset-2"
          >
            Continue as Guest
          </button>

          <p className="mt-5 text-center text-xs leading-5 text-[#76584b]">
            Demo sign-in only. Your password is not stored or sent anywhere.
          </p>
        </section>
      </div>
    </main>
  );
}

export default Login;
