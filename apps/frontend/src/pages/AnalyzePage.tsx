import {
  CloudSun,
  Droplets,
  MapPin,
  Navigation,
  ShieldCheck,
  Thermometer,
  Wind,
} from "lucide-react";
import { useState, type FormEvent } from "react";

import { DisruptionBadge } from "../components/DisruptionBadge";
import { WeatherIcon } from "../components/WeatherIcon";
import { Alert, Button, Card, Field, PageHeader, Select, TextInput } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import {
  describeWeatherCode,
  formatDateTime,
  formatDistance,
  formatDuration,
} from "../lib/format";
import {
  PROFILES,
  type Profile,
  type RouteAnalysisResponse,
  type WeatherSnapshot,
} from "../types";

interface FormState {
  originLat: string;
  originLon: string;
  destinationLat: string;
  destinationLon: string;
  profile: Profile;
}

const example: FormState = {
  originLat: "-23.5213",
  originLon: "-46.1967",
  destinationLat: "-23.5213",
  destinationLon: "-46.2254",
  profile: "driving-car",
};

type FormErrors = Partial<Record<keyof FormState, string>>;

function validate(form: FormState): { values?: { originLat: number; originLon: number; destinationLat: number; destinationLon: number }; errors: FormErrors } {
  const errors: FormErrors = {};
  const parsed = {
    originLat: Number(form.originLat),
    originLon: Number(form.originLon),
    destinationLat: Number(form.destinationLat),
    destinationLon: Number(form.destinationLon),
  };

  const check = (key: keyof typeof parsed, min: number, max: number, label: string) => {
    const raw = form[key].trim();
    if (!raw || !Number.isFinite(parsed[key])) {
      errors[key] = `${label} must be a number`;
    } else if (parsed[key] < min || parsed[key] > max) {
      errors[key] = `${label} must be between ${min} and ${max}`;
    }
  };

  check("originLat", -90, 90, "Origin latitude");
  check("originLon", -180, 180, "Origin longitude");
  check("destinationLat", -90, 90, "Destination latitude");
  check("destinationLon", -180, 180, "Destination longitude");

  if (
    !errors.originLat &&
    !errors.originLon &&
    !errors.destinationLat &&
    !errors.destinationLon &&
    parsed.originLat === parsed.destinationLat &&
    parsed.originLon === parsed.destinationLon
  ) {
    errors.destinationLat = "Destination must differ from origin";
  }

  return Object.keys(errors).length ? { errors } : { values: parsed, errors };
}

function WeatherCard({ point }: { point: WeatherSnapshot }) {
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-slate-900">{point.location}</p>
          <p className="mt-0.5 text-xs text-slate-500">{formatDateTime(point.time)}</p>
        </div>
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-sky-50 text-sky-600">
          <WeatherIcon code={point.weather_code} />
        </div>
      </div>
      <p className="mt-3 text-sm font-medium text-slate-700">
        {describeWeatherCode(point.weather_code)}
      </p>
      <div className="mt-3 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3 text-xs text-slate-500">
        <span className="flex items-center gap-1.5">
          <Thermometer className="h-3.5 w-3.5 text-slate-400" />
          {point.temperature_2m !== null ? `${point.temperature_2m}°C` : "—"}
        </span>
        <span className="flex items-center gap-1.5">
          <Wind className="h-3.5 w-3.5 text-slate-400" />
          {point.wind_speed_10m !== null ? `${point.wind_speed_10m} km/h` : "—"}
        </span>
        <span className="flex items-center gap-1.5">
          <Droplets className="h-3.5 w-3.5 text-slate-400" />
          {point.precipitation !== null ? `${point.precipitation} mm` : "—"}
        </span>
        <span className="flex items-center gap-1.5">
          <CloudSun className="h-3.5 w-3.5 text-slate-400" />
          {point.apparent_temperature !== null ? `Feels ${point.apparent_temperature}°` : "—"}
        </span>
      </div>
    </Card>
  );
}

export function AnalyzePage() {
  const [form, setForm] = useState<FormState>(example);
  const [errors, setErrors] = useState<FormErrors>({});
  const [result, setResult] = useState<RouteAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const update = (key: keyof FormState, value: string) => {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const validation = validate(form);
    if (!validation.values) {
      setErrors(validation.errors);
      return;
    }

    setErrors({});
    setError(null);
    setResult(null);
    setLoading(true);
    try {
      const data = await api.analyze({
        origin: { lat: validation.values.originLat, lon: validation.values.originLon },
        destination: {
          lat: validation.values.destinationLat,
          lon: validation.values.destinationLon,
        },
        profile: form.profile,
      });
      setResult(data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Analyze a route"
        description="Get route facts and explainable weather impact along the corridor."
        actions={
          <Button variant="secondary" size="sm" onClick={() => { setForm(example); setErrors({}); }}>
            Use example
          </Button>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[380px_minmax(0,1fr)]">
        <Card className="h-fit p-5">
          <h2 className="text-base font-bold text-slate-900">Trip details</h2>
          <p className="mt-1 text-sm text-slate-500">Coordinates use decimal degrees (WGS 84).</p>

          <form onSubmit={handleSubmit} className="mt-5 space-y-4" noValidate>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <p className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                <MapPin className="h-3.5 w-3.5" /> Origin
              </p>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Latitude" error={errors.originLat}>
                  <TextInput
                    inputMode="decimal"
                    value={form.originLat}
                    onChange={(event) => update("originLat", event.target.value)}
                  />
                </Field>
                <Field label="Longitude" error={errors.originLon}>
                  <TextInput
                    inputMode="decimal"
                    value={form.originLon}
                    onChange={(event) => update("originLon", event.target.value)}
                  />
                </Field>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <p className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                <Navigation className="h-3.5 w-3.5" /> Destination
              </p>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Latitude" error={errors.destinationLat}>
                  <TextInput
                    inputMode="decimal"
                    value={form.destinationLat}
                    onChange={(event) => update("destinationLat", event.target.value)}
                  />
                </Field>
                <Field label="Longitude" error={errors.destinationLon}>
                  <TextInput
                    inputMode="decimal"
                    value={form.destinationLon}
                    onChange={(event) => update("destinationLon", event.target.value)}
                  />
                </Field>
              </div>
            </div>

            <Field label="Travel profile">
              <Select
                value={form.profile}
                onChange={(event) => update("profile", event.target.value)}
              >
                {PROFILES.map(({ value, label }) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>

            <Button type="submit" loading={loading} className="w-full">
              Run analysis
            </Button>
          </form>

          <p className="mt-4 flex items-start gap-2 text-xs leading-relaxed text-slate-400">
            <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            This endpoint is fully deterministic and does not call the chat model.
          </p>
        </Card>

        <div className="space-y-5">
          {error && <Alert tone="error" title="Analysis failed">{error}</Alert>}

          {!result && !error && !loading && (
            <Card className="flex min-h-[420px] flex-col items-center justify-center p-10 text-center">
              <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
                <CloudSun className="h-7 w-7" />
              </div>
              <h2 className="text-lg font-bold text-slate-900">Ready when you are</h2>
              <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-500">
                Fill in the trip details and run an analysis to see the route summary, corridor
                forecasts and weather-disruption assessment.
              </p>
            </Card>
          )}

          {result && (
            <>
              <Card className="p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-base font-bold text-slate-900">Route summary</h2>
                  <DisruptionBadge level={result.assessment.weather_disruption} />
                </div>
                <div className="mt-4 grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl bg-slate-50 p-4">
                    <p className="text-xs font-medium text-slate-500">Distance</p>
                    <p className="mt-1 text-xl font-bold text-slate-900">
                      {formatDistance(result.route.distance_km)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-4">
                    <p className="text-xs font-medium text-slate-500">Duration</p>
                    <p className="mt-1 text-xl font-bold text-slate-900">
                      {formatDuration(result.route.duration_min)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-4">
                    <p className="text-xs font-medium text-slate-500">Profile</p>
                    <p className="mt-1 truncate text-sm font-semibold text-slate-900">
                      {result.route.profile}
                    </p>
                  </div>
                </div>
              </Card>

              <Card className="p-5">
                <h2 className="text-base font-bold text-slate-900">Weather assessment</h2>
                <p className="mt-3 text-sm leading-relaxed text-slate-700">
                  {result.assessment.summary}
                </p>
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-slate-200 p-4">
                    <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                      Weather impact
                    </p>
                    <p className="mt-2 text-sm leading-relaxed text-slate-700">
                      {result.assessment.weather_impact}
                    </p>
                  </div>
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
                    <p className="text-xs font-bold uppercase tracking-wide text-emerald-700">
                      Recommendation
                    </p>
                    <p className="mt-2 text-sm leading-relaxed text-emerald-950">
                      {result.assessment.recommendation}
                    </p>
                  </div>
                </div>
                <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-400">
                  <span>Source: {result.assessment.source}</span>
                  <span>Version: {result.assessment.version}</span>
                  <span>Forecast: {result.assessment.forecast_source}</span>
                  {result.assessment.forecast_times.length > 0 && (
                    <span>{result.assessment.forecast_times.length} forecast times</span>
                  )}
                </div>
                <p className="mt-4 border-t border-slate-100 pt-3 text-xs leading-relaxed text-slate-500">
                  {result.assessment.limitations}
                </p>
              </Card>

              {result.weather.length > 0 && (
                <Card className="p-5">
                  <div className="flex items-center justify-between">
                    <h2 className="text-base font-bold text-slate-900">Corridor samples</h2>
                    <span className="text-xs text-slate-400">
                      {result.weather.length} forecast points
                    </span>
                  </div>
                  <div className="relative mt-5 rounded-xl bg-slate-50 px-4 py-5">
                    <div className="absolute left-8 right-8 top-1/2 h-px bg-emerald-200" />
                    <div className="relative flex items-center justify-between gap-1">
                      {result.weather.map((point, index) => (
                        <div key={`${point.location}-${index}`} className="flex flex-col items-center">
                          <div className="flex h-8 w-8 items-center justify-center rounded-full border-2 border-emerald-200 bg-white text-emerald-600 shadow-sm">
                            <WeatherIcon code={point.weather_code} className="h-4 w-4" />
                          </div>
                          <span className="mt-2 text-[10px] font-semibold text-slate-500">
                            P{index + 1}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                    {result.weather.map((point, index) => (
                      <WeatherCard key={`${point.location}-${index}`} point={point} />
                    ))}
                  </div>
                </Card>
              )}
            </>
          )}
        </div>
      </div>
    </>
  );
}
