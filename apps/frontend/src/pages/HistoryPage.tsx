import { ChevronLeft, ChevronRight, History } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { DisruptionBadge } from "../components/DisruptionBadge";
import { WeatherIcon } from "../components/WeatherIcon";
import { Alert, Badge, Button, Card, EmptyState, PageHeader } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import {
  describeWeatherCode,
  formatCoordinate,
  formatDateTime,
  formatDistance,
  formatDuration,
} from "../lib/format";
import type { HistoryEntry } from "../types";

const limit = 10;

export function HistoryPage() {
  const [items, setItems] = useState<HistoryEntry[]>([]);
  const [offset, setOffset] = useState(0);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .history(offset, limit)
      .then((entries) => {
        if (active) setItems(entries);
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
  }, [offset, reloadKey]);

  return (
    <>
      <PageHeader
        title="Analysis history"
        description="Browse every route analysis saved to your account."
        actions={
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setReloadKey((key) => key + 1)}
              loading={loading}
            >
              Refresh
            </Button>
            <Link to="/analyze">
              <Button size="sm">New analysis</Button>
            </Link>
          </>
        }
      />

      {error && <Alert tone="error" title="Could not load history">{error}</Alert>}

      {!error && loading && <Card className="p-6 text-sm text-slate-500">Loading history…</Card>}

      {!error && !loading && items.length === 0 && offset === 0 && (
        <EmptyState
          icon={<History className="h-6 w-6" />}
          title="No saved analyses"
          description="Analyses you run will be listed here with their assessment version."
          action={
            <Link to="/analyze">
              <Button>Analyze a route</Button>
            </Link>
          }
        />
      )}

      {!error && items.length > 0 && (
        <Card className="divide-y divide-slate-100">
          {items.map((entry) => {
            const isOpen = expanded === entry.id;
            return (
              <div key={entry.id}>
                <button
                  type="button"
                  onClick={() => setExpanded(isOpen ? null : entry.id)}
                  className="flex w-full flex-col gap-3 p-4 text-left transition hover:bg-slate-50 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">
                      {formatCoordinate(entry.origin_lat, entry.origin_lon)} →{" "}
                      {formatCoordinate(entry.destination_lat, entry.destination_lon)}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      {formatDateTime(entry.created_at)} · {entry.profile} ·{" "}
                      {formatDistance(entry.distance_m / 1000)} ·{" "}
                      {formatDuration(entry.duration_s / 60)}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {entry.assessment ? (
                      <DisruptionBadge level={entry.assessment.weather_disruption} />
                    ) : (
                      <Badge tone="slate">Legacy analysis</Badge>
                    )}
                    <span className="text-xs text-slate-400">{isOpen ? "−" : "+"}</span>
                  </div>
                </button>

                {isOpen && (
                  <div className="border-t border-slate-100 bg-slate-50/60 p-4 sm:p-5">
                    {entry.assessment ? (
                      <>
                        <div className="grid gap-3 lg:grid-cols-3">
                          <div className="rounded-xl border border-slate-200 bg-white p-4">
                            <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                              Summary
                            </p>
                            <p className="mt-2 text-sm leading-relaxed text-slate-700">
                              {entry.assessment.summary}
                            </p>
                          </div>
                          <div className="rounded-xl border border-slate-200 bg-white p-4">
                            <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                              Weather impact
                            </p>
                            <p className="mt-2 text-sm leading-relaxed text-slate-700">
                              {entry.assessment.weather_impact}
                            </p>
                          </div>
                          <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
                            <p className="text-xs font-bold uppercase tracking-wide text-emerald-700">
                              Recommendation
                            </p>
                            <p className="mt-2 text-sm leading-relaxed text-emerald-950">
                              {entry.assessment.recommendation}
                            </p>
                          </div>
                        </div>
                        <p className="mt-3 text-xs text-slate-400">
                          Source: {entry.assessment_source} · Version:{" "}
                          {entry.assessment_version ?? "—"} · Forecast:{" "}
                          {entry.assessment.forecast_source}
                        </p>
                      </>
                    ) : (
                      <div className="rounded-xl border border-slate-200 bg-white p-4">
                        <p className="text-sm font-medium text-slate-700">
                          This row was created before deterministic assessments.
                        </p>
                        <p className="mt-1 text-xs text-slate-500">
                          It is labelled <code>legacy-ai</code> and kept verbatim.
                        </p>
                        {entry.legacy_analysis && (
                          <pre className="mt-3 max-h-64 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-200">
                            {JSON.stringify(entry.legacy_analysis, null, 2)}
                          </pre>
                        )}
                      </div>
                    )}

                    {entry.weather.length > 0 && (
                      <div className="mt-4 flex flex-wrap gap-2">
                        {entry.weather.map((point, index) => (
                          <div
                            key={`${point.location}-${index}`}
                            className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600"
                          >
                            <WeatherIcon code={point.weather_code} className="h-4 w-4 text-sky-600" />
                            <span className="font-medium text-slate-800">{point.location}</span>
                            <span>{describeWeatherCode(point.weather_code)}</span>
                            {point.temperature_2m !== null && <span>{point.temperature_2m}°C</span>}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}

          <div className="flex items-center justify-between gap-3 p-4">
            <Button
              variant="secondary"
              size="sm"
              disabled={offset === 0}
              onClick={() => setOffset((current) => Math.max(0, current - limit))}
            >
              <ChevronLeft className="h-4 w-4" />
              Previous
            </Button>
            <span className="text-xs text-slate-500">Showing {items.length} of up to {limit}</span>
            <Button
              variant="secondary"
              size="sm"
              disabled={items.length < limit}
              onClick={() => setOffset((current) => current + limit)}
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </Card>
      )}
    </>
  );
}
