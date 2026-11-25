import {
  ArrowRight,
  CloudSun,
  History,
  Route,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { DisruptionBadge } from "../components/DisruptionBadge";
import { Alert, Button, Card, EmptyState, PageHeader } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { formatCoordinate, formatDateTime, formatDistance } from "../lib/format";
import type { HistoryEntry } from "../types";

const features = [
  {
    icon: Route,
    title: "Deterministic analysis",
    text: "Route facts and weather impact are computed by rules, not by a language model.",
    tone: "bg-emerald-50 text-emerald-600",
  },
  {
    icon: CloudSun,
    title: "Corridor forecasts",
    text: "Five points along your route with arrival-time weather from Open-Meteo.",
    tone: "bg-sky-50 text-sky-600",
  },
  {
    icon: History,
    title: "Personal history",
    text: "Every analysis is saved with the assessment source and version that produced it.",
    tone: "bg-violet-50 text-violet-600",
  },
  {
    icon: Sparkles,
    title: "AI assistant",
    text: "Ask follow-up questions grounded in allowlisted route and history tools.",
    tone: "bg-amber-50 text-amber-600",
  },
];

export function DashboardPage() {
  const [recent, setRecent] = useState<HistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .history(0, 5)
      .then((entries) => {
        if (active) setRecent(entries);
      })
      .catch((err) => {
        if (active) setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <>
      <PageHeader
        title="Overview"
        description="Your route intelligence workspace."
        actions={
          <Link to="/analyze">
            <Button>
              <Route className="h-4 w-4" />
              New analysis
            </Button>
          </Link>
        }
      />

      <Card className="relative mb-6 overflow-hidden border-0 bg-slate-900 p-7 text-white sm:p-9">
        <div className="pointer-events-none absolute -right-16 -top-24 h-72 w-72 rounded-full bg-emerald-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 right-48 h-64 w-64 rounded-full bg-sky-500/20 blur-3xl" />
        <div className="relative max-w-2xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-emerald-200 ring-1 ring-inset ring-white/10">
            <ShieldCheck className="h-3.5 w-3.5" />
            Explainable by design
          </span>
          <h2 className="mt-4 text-3xl font-bold leading-tight tracking-tight sm:text-4xl">
            Know the weather before you hit the road.
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-slate-300 sm:text-base">
            Enter an origin and destination to get a route summary, sampled forecasts, and a clear
            weather-disruption assessment — with no model in the decision path.
          </p>
          <Link to="/analyze" className="mt-6 inline-flex">
            <Button variant="secondary">
              Analyze a route
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {features.map(({ icon: Icon, title, text, tone }) => (
          <Card key={title} className="p-5">
            <div className={`mb-4 flex h-10 w-10 items-center justify-center rounded-xl ${tone}`}>
              <Icon className="h-5 w-5" />
            </div>
            <p className="text-sm font-semibold text-slate-900">{title}</p>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-500">{text}</p>
          </Card>
        ))}
      </div>

      <div className="mt-8">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Recent analyses</h2>
            <p className="text-sm text-slate-500">Your latest saved routes.</p>
          </div>
          <Link to="/history" className="text-sm font-semibold text-emerald-700 hover:text-emerald-800">
            View all
          </Link>
        </div>

        {error && <Alert tone="error">{error}</Alert>}

        {!error && loading && (
          <Card className="p-6 text-sm text-slate-500">Loading recent analyses…</Card>
        )}

        {!error && !loading && recent.length === 0 && (
          <EmptyState
            icon={<Route className="h-6 w-6" />}
            title="No analyses yet"
            description="Run your first route analysis and it will appear here."
            action={
              <Link to="/analyze">
                <Button>Analyze a route</Button>
              </Link>
            }
          />
        )}

        {!error && recent.length > 0 && (
          <Card className="divide-y divide-slate-100">
            {recent.map((entry) => (
              <div key={entry.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-900">
                    {formatCoordinate(entry.origin_lat, entry.origin_lon)} →{" "}
                    {formatCoordinate(entry.destination_lat, entry.destination_lon)}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {formatDateTime(entry.created_at)} · {formatDistance(entry.distance_m / 1000)} ·{" "}
                    {entry.profile}
                  </p>
                </div>
                {entry.assessment && <DisruptionBadge level={entry.assessment.weather_disruption} />}
              </div>
            ))}
          </Card>
        )}
      </div>
    </>
  );
}
