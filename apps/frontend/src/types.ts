export type Profile =
  | "driving-car"
  | "driving-hgv"
  | "foot-walking"
  | "foot-hiking"
  | "cycling-regular"
  | "cycling-road"
  | "cycling-mountain"
  | "cycling-electric"
  | "wheelchair";

export const PROFILES: { value: Profile; label: string }[] = [
  { value: "driving-car", label: "Car" },
  { value: "driving-hgv", label: "Heavy goods vehicle" },
  { value: "foot-walking", label: "Walking" },
  { value: "foot-hiking", label: "Hiking" },
  { value: "cycling-regular", label: "Cycling" },
  { value: "cycling-road", label: "Road cycling" },
  { value: "cycling-mountain", label: "Mountain biking" },
  { value: "cycling-electric", label: "E-bike" },
  { value: "wheelchair", label: "Wheelchair" },
];

export type WeatherDisruption = "none" | "minor" | "moderate" | "high";

export interface Coordinates {
  lat: number;
  lon: number;
}

export interface User {
  id: number;
  email: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
}

export type LoginRequest = RegisterRequest;

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  user: User;
}

export interface WeatherSnapshot {
  location: string;
  latitude: number;
  longitude: number;
  temperature_2m: number | null;
  apparent_temperature: number | null;
  relative_humidity_2m: number | null;
  precipitation: number | null;
  weather_code: number | null;
  wind_speed_10m: number | null;
  wind_direction_10m: number | null;
  time: string | null;
}

export interface RouteSummary {
  profile: string;
  distance_km: number;
  duration_min: number;
}

export interface DeterministicAssessment {
  summary: string;
  weather_impact: string;
  weather_disruption: WeatherDisruption;
  recommendation: string;
  source: "rules";
  version: string;
  forecast_source: "open-meteo";
  forecast_times: string[];
  limitations: string;
}

export interface RouteAnalysisRequest {
  origin: Coordinates;
  destination: Coordinates;
  profile: Profile;
}

export interface RouteAnalysisResponse {
  route: RouteSummary;
  weather: WeatherSnapshot[];
  assessment: DeterministicAssessment;
}

export interface HistoryEntry {
  id: number;
  user_id: number | null;
  origin_lat: number;
  origin_lon: number;
  destination_lat: number;
  destination_lon: number;
  profile: string;
  distance_m: number;
  duration_s: number;
  weather: WeatherSnapshot[];
  assessment: DeterministicAssessment | null;
  legacy_analysis: Record<string, unknown> | null;
  assessment_source: "rules" | "legacy-ai";
  assessment_version: string | null;
  model: string | null;
  created_at: string;
}

export interface ChatRequest {
  message: string;
  conversation_id?: number;
}

export interface ChatResponse {
  conversation_id: number;
  message: string;
  tools_used: string[];
}

export interface ChatMessageEntry {
  id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface ConversationSummary {
  id: number;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationDetail {
  id: number;
  created_at: string;
  updated_at: string;
  messages: ChatMessageEntry[];
}
