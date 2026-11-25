from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.config import CHAT_MAX_MESSAGE_CHARS

Profile = Literal[
    "driving-car",
    "driving-hgv",
    "foot-walking",
    "cycling-regular",
    "cycling-road",
    "cycling-mountain",
    "cycling-electric",
    "foot-hiking",
    "wheelchair",
]

WeatherDisruption = Literal["none", "minor", "moderate", "high"]
AssessmentSource = Literal["rules", "legacy-ai"]


class Coordinates(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RouteAnalysisRequest(BaseModel):
    origin: Coordinates
    destination: Coordinates
    profile: Profile = "driving-car"

    @field_validator("destination")
    @classmethod
    def destination_differs_from_origin(cls, value: Coordinates, info):
        origin = info.data.get("origin")
        if origin and origin.lat == value.lat and origin.lon == value.lon:
            raise ValueError("origin and destination must be different")
        return value


class CompareProfilesRequest(BaseModel):
    """What-if input for comparing travel modes over the same route."""

    origin: Coordinates
    destination: Coordinates
    profiles: list[Profile] = Field(min_length=1, max_length=3)

    @field_validator("destination")
    @classmethod
    def destination_differs_from_origin(cls, value: Coordinates, info):
        origin = info.data.get("origin")
        if origin and origin.lat == value.lat and origin.lon == value.lon:
            raise ValueError("origin and destination must be different")
        return value


class WeatherSnapshot(BaseModel):
    location: str
    latitude: float
    longitude: float
    temperature_2m: float | None = None
    apparent_temperature: float | None = None
    relative_humidity_2m: float | None = None
    precipitation: float | None = None
    weather_code: int | None = None
    wind_speed_10m: float | None = None
    wind_direction_10m: float | None = None
    time: str | None = None


class RouteSummary(BaseModel):
    profile: str
    distance_km: float
    duration_min: float


class DeterministicAssessment(BaseModel):
    """Explainable weather-impact result produced without a language model."""

    summary: str = Field(min_length=1, max_length=2_000)
    weather_impact: str = Field(min_length=1, max_length=2_000)
    weather_disruption: WeatherDisruption
    recommendation: str = Field(min_length=1, max_length=2_000)
    source: Literal["rules"] = "rules"
    version: str
    forecast_source: Literal["open-meteo"] = "open-meteo"
    forecast_times: list[str] = Field(default_factory=list)
    limitations: str = Field(
        default=(
            "Based on one forecast per sampled corridor point. Weather can change and "
            "local road conditions are not observed, so this is not a traffic-delay or "
            "authoritative safety assessment."
        ),
        max_length=2_000,
    )


class RouteAnalysisResponse(BaseModel):
    route: RouteSummary
    weather: list[WeatherSnapshot]
    assessment: DeterministicAssessment


class HistoryEntry(BaseModel):
    """A stored analysis.

    ``rules`` entries carry a deterministic assessment. Legacy rows created by
    the former LLM route analysis keep their original payload under
    ``legacy_analysis`` and are never relabelled as deterministic results.
    """

    id: int
    user_id: int | None
    origin_lat: float
    origin_lon: float
    destination_lat: float
    destination_lon: float
    profile: str
    distance_m: float
    duration_s: float
    weather: list[WeatherSnapshot]
    assessment: DeterministicAssessment | None = None
    legacy_analysis: dict[str, Any] | None = None
    assessment_source: AssessmentSource
    assessment_version: str | None = None
    model: str | None = None
    created_at: datetime


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        return value.lower()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        return value.lower()


class UserResponse(BaseModel):
    id: int
    email: EmailStr


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserResponse


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=CHAT_MAX_MESSAGE_CHARS)
    conversation_id: int | None = Field(default=None, ge=1)


class ChatResponse(BaseModel):
    conversation_id: int
    message: str
    tools_used: list[str] = Field(default_factory=list)


class ChatMessageEntry(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class ConversationSummary(BaseModel):
    id: int
    created_at: datetime
    updated_at: datetime
    message_count: int


class ConversationDetail(BaseModel):
    id: int
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageEntry]
