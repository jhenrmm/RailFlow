"""Deterministic route-and-weather analysis reused by HTTP and chat tools.

This service never calls a language model: route analysis remains available
when Ollama is down or not configured.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.schemas import (
    CompareProfilesRequest,
    DeterministicAssessment,
    RouteAnalysisRequest,
    RouteSummary,
    WeatherSnapshot,
)
from app.services import assessment, geo, routing, weather


class TripServiceError(RuntimeError):
    """Base class for failures while building a deterministic analysis."""


class RouteRequestError(TripServiceError):
    """The routing request itself is invalid (bad configuration or profile)."""


class RoutingServiceError(TripServiceError):
    """The routing provider could not produce a route."""


class RouteGeometryError(TripServiceError):
    """The routing provider returned geometry that cannot be sampled."""


class WeatherServiceError(TripServiceError):
    """The weather provider could not produce forecast data."""


@dataclass(frozen=True)
class TripAnalysis:
    route: RouteSummary
    weather: list[WeatherSnapshot]
    assessment: DeterministicAssessment
    # Provider-native values are kept for persistence without rounding loss.
    distance_m: float
    duration_s: float


def analyze_trip(request: RouteAnalysisRequest) -> TripAnalysis:
    """Fetch a route, sample its corridor, and classify forecast weather."""
    try:
        route = routing.fetch_route(request.origin, request.destination, request.profile)
    except ValueError as exc:
        raise RouteRequestError(str(exc)) from exc
    except Exception as exc:
        raise RoutingServiceError("Routing service unavailable") from exc

    try:
        points = geo.sample_corridor_points(route)
    except geo.InvalidRouteGeometryError as exc:
        raise RouteGeometryError("Routing service returned unusable route geometry") from exc

    departure = datetime.now(timezone.utc)

    def fetch(point: tuple[str, float, float, float]) -> WeatherSnapshot:
        label, lat, lon, progress = point
        arrival = departure + timedelta(seconds=route["duration_s"] * progress)
        data = weather.fetch_weather(lat, lon, arrival)
        return WeatherSnapshot(location=label, latitude=lat, longitude=lon, **data)

    try:
        with ThreadPoolExecutor(max_workers=len(points)) as executor:
            snapshots = list(executor.map(fetch, points))
    except Exception as exc:
        raise WeatherServiceError("Weather service unavailable") from exc

    summary = RouteSummary(
        profile=request.profile,
        distance_km=round(route["distance_m"] / 1000, 2),
        duration_min=round(route["duration_s"] / 60, 1),
    )
    return TripAnalysis(
        route=summary,
        weather=snapshots,
        assessment=assessment.assess_weather(snapshots, request.profile),
        distance_m=route["distance_m"],
        duration_s=route["duration_s"],
    )


def compare_profiles(request: CompareProfilesRequest) -> dict[str, dict]:
    """Re-run the deterministic service per profile for a what-if comparison.

    The comparison is intentionally limited to route/profile inputs. Only the
    compact summary is returned; a chat tool does not need the full corridor.
    """
    results: dict[str, dict] = {}
    # Deduplicate so a repeated profile cannot multiply outbound provider calls.
    for profile in dict.fromkeys(request.profiles):
        result = analyze_trip(
            RouteAnalysisRequest(
                origin=request.origin,
                destination=request.destination,
                profile=profile,
            )
        )
        results[profile] = {
            "route": result.route.model_dump(),
            "weather_disruption": result.assessment.weather_disruption,
            "weather_impact": result.assessment.weather_impact,
            "recommendation": result.assessment.recommendation,
            "assessment_version": result.assessment.version,
        }
    return results
