import { CloudSun, Route, ShieldCheck, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { Alert, Button, Field, TextInput } from "../components/ui";
import { errorMessage } from "../lib/api";

const highlights = [
  {
    icon: Route,
    title: "Explainable route analysis",
    text: "Distance, corridor weather and a deterministic disruption assessment.",
  },
  {
    icon: CloudSun,
    title: "Forecast along the way",
    text: "Five sampled points with arrival-time forecasts from Open-Meteo.",
  },
  {
    icon: Sparkles,
    title: "AI travel assistant",
    text: "Ask questions grounded in your own saved analyses and route tools.",
  },
];

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const isRegister = mode === "register";
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (isRegister) {
        await register(email, password);
      } else {
        await login(email, password);
      }
      navigate("/", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-slate-900 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="pointer-events-none absolute -left-24 -top-24 h-80 w-80 rounded-full bg-emerald-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 -right-16 h-96 w-96 rounded-full bg-sky-500/20 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500">
            <Route className="h-6 w-6" />
          </div>
          <div>
            <p className="text-lg font-bold leading-none">Transito</p>
            <p className="mt-1 text-[10px] font-semibold uppercase tracking-widest text-emerald-300">
              Route intelligence
            </p>
          </div>
        </div>

        <div className="relative max-w-lg">
          <h2 className="text-4xl font-bold leading-tight tracking-tight">
            Better trips start with better context.
          </h2>
          <p className="mt-4 text-base leading-relaxed text-slate-300">
            Analyze a corridor before you leave, understand the weather exposure, and keep every
            result in your personal history.
          </p>

          <div className="mt-10 space-y-4">
            {highlights.map(({ icon: Icon, title, text }) => (
              <div key={title} className="flex gap-3">
                <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/10 text-emerald-300">
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-sm font-semibold">{title}</p>
                  <p className="mt-0.5 text-sm text-slate-400">{text}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="relative flex items-center gap-2 text-xs text-slate-500">
          <ShieldCheck className="h-4 w-4" />
          Route analysis never calls a language model.
        </p>
      </div>

      <div className="flex items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white">
              <Route className="h-5 w-5" />
            </div>
            <span className="text-lg font-bold text-slate-900">Transito</span>
          </div>

          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            {isRegister ? "Create your account" : "Welcome back"}
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            {isRegister
              ? "Start analyzing routes in a few seconds."
              : "Sign in to continue to your dashboard."}
          </p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-5">
            {error && <Alert tone="error">{error}</Alert>}

            <Field label="Email address">
              <TextInput
                type="email"
                autoComplete="email"
                required
                placeholder="you@example.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </Field>

            <Field
              label="Password"
              hint={isRegister ? "At least 8 characters." : undefined}
            >
              <TextInput
                type="password"
                autoComplete={isRegister ? "new-password" : "current-password"}
                required
                minLength={isRegister ? 8 : undefined}
                placeholder="••••••••"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </Field>

            <Button type="submit" loading={loading} className="w-full">
              {isRegister ? "Create account" : "Sign in"}
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-500">
            {isRegister ? "Already have an account? " : "New to Transito? "}
            <Link
              to={isRegister ? "/login" : "/register"}
              className="font-semibold text-emerald-700 hover:text-emerald-800"
            >
              {isRegister ? "Sign in" : "Create an account"}
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
