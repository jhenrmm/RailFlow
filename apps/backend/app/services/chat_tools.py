"""Allowlisted tools the chatbot may call.

Every tool has a Pydantic argument model, a narrow purpose, and no access to
arbitrary SQL, URLs, or network resources. Database access is always scoped to
the authenticated user id passed by the chat orchestrator.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.config import CHAT_MAX_TOOL_RESULT_CHARS
from app.models import RouteAnalysisHistory
from app.schemas import CompareProfilesRequest, RouteAnalysisRequest
from app.services import places, trips, weather
from app.services.http import UpstreamServiceError

logger = logging.getLogger("transito.chat_tools")


class SavedAnalysisArgs(BaseModel):
    analysis_id: int = Field(ge=1, description="Id returned by GET /history.")


class PlaceWeatherArgs(BaseModel):
    place: str = Field(
        min_length=1,
        max_length=120,
        description="Name of a specific city or place, optionally including its country.",
    )


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Callable[[Any, Session, int], Any]


def _analyze_route(args: RouteAnalysisRequest, _db: Session, _user_id: int) -> dict:
    result = trips.analyze_trip(args)
    return {
        "route": result.route.model_dump(),
        "weather": [snapshot.model_dump() for snapshot in result.weather],
        "assessment": result.assessment.model_dump(),
    }


def _get_saved_analysis(args: SavedAnalysisArgs, db: Session, user_id: int) -> dict:
    row = (
        db.query(RouteAnalysisHistory)
        .filter(
            RouteAnalysisHistory.id == args.analysis_id,
            # Ownership is enforced in the query itself, not only after loading.
            RouteAnalysisHistory.user_id == user_id,
        )
        .first()
    )
    if row is None:
        return {
            "error": "not_found",
            "detail": "No saved analysis with that id belongs to the current user.",
        }

    response: dict[str, Any] = {
        "analysis_id": row.id,
        "assessment_source": row.assessment_source,
        "assessment_version": row.assessment_version,
        "created_at": row.created_at.isoformat(),
        "profile": row.profile,
        "route": {
            "origin": {"lat": row.origin_lat, "lon": row.origin_lon},
            "destination": {"lat": row.destination_lat, "lon": row.destination_lon},
            "distance_m": row.distance_m,
            "duration_s": row.duration_s,
        },
        "weather": json.loads(row.weather_json),
        "assessment": json.loads(row.analysis),
    }
    if row.assessment_source != "rules":
        response["note"] = (
            "This entry was created by the former LLM route analysis. Its payload is "
            "historical model output, not the deterministic weather-disruption rules."
        )
    return response


def _get_place_weather(args: PlaceWeatherArgs, _db: Session, _user_id: int) -> dict:
    candidates = places.search_places(args.place)
    if not candidates:
        return {
            "error": "place_not_found",
            "detail": f"No matching place was found for '{args.place}'. Ask the user to clarify.",
        }
    place = candidates[0]
    return {
        "place": place,
        "other_matches": [
            {key: candidate.get(key) for key in ("name", "admin1", "country") if candidate.get(key)}
            for candidate in candidates[1:]
        ],
        "weather": weather.fetch_weather(place["latitude"], place["longitude"]),
        "forecast_source": "open-meteo",
    }


def _compare_profiles(args: CompareProfilesRequest, _db: Session, _user_id: int) -> dict:
    return {"profiles": trips.compare_profiles(args)}


_TOOLS: dict[str, ToolSpec] = {
    "analyze_route": ToolSpec(
        name="analyze_route",
        description=(
            "Run the deterministic route analysis for an origin, destination, and travel "
            "profile. Returns route summary, sampled weather, and a rules-based "
            "weather-disruption assessment. Use this for current conditions."
        ),
        args_model=RouteAnalysisRequest,
        handler=_analyze_route,
    ),
    "get_weather_for_place": ToolSpec(
        name="get_weather_for_place",
        description=(
            "Look up a place by name and return the current weather forecast for that "
            "specific place, including which place was selected and any other matches. "
            "Use this for weather questions about a named place; never guess the weather."
        ),
        args_model=PlaceWeatherArgs,
        handler=_get_place_weather,
    ),
    "get_saved_analysis": ToolSpec(
        name="get_saved_analysis",
        description=(
            "Retrieve one of the current user's saved analyses by id. It cannot access "
            "another user's data. Legacy entries are returned labelled as legacy-ai."
        ),
        args_model=SavedAnalysisArgs,
        handler=_get_saved_analysis,
    ),
    "compare_profiles": ToolSpec(
        name="compare_profiles",
        description=(
            "Compare up to three travel profiles over the same origin and destination by "
            "re-running the deterministic route and weather services for each profile."
        ),
        args_model=CompareProfilesRequest,
        handler=_compare_profiles,
    ),
}


def tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": spec.name,
                "description": spec.description,
                "parameters": spec.args_model.model_json_schema(),
            },
        }
        for spec in _TOOLS.values()
    ]


def _bounded(payload: dict[str, Any]) -> str:
    serialized = json.dumps(payload, ensure_ascii=False, default=str)
    if len(serialized) <= CHAT_MAX_TOOL_RESULT_CHARS:
        return serialized
    return json.dumps(
        {
            "truncated": True,
            "content": serialized[:CHAT_MAX_TOOL_RESULT_CHARS],
        },
        ensure_ascii=False,
    )


def execute_tool(name: str, arguments: dict[str, Any], db: Session, user_id: int) -> str:
    """Validate and run one tool call, returning JSON for the model.

    Invalid arguments, unknown tools, and tool failures become structured error
    results instead of exceptions: the model can explain the problem and the
    conversation stays bounded.
    """
    spec = _TOOLS.get(name)
    if spec is None:
        return _bounded(
            {"error": "unknown_tool", "allowed_tools": sorted(_TOOLS)},
        )

    try:
        args = spec.args_model.model_validate(arguments)
    except ValidationError as exc:
        return _bounded(
            {
                "error": "invalid_arguments",
                "details": exc.errors(include_url=False)[:5],
            }
        )

    try:
        return _bounded(spec.handler(args, db, user_id))
    except (trips.TripServiceError, UpstreamServiceError) as exc:
        return _bounded({"error": "tool_unavailable", "detail": str(exc)})
    except Exception:
        logger.exception("Chat tool %s failed", name)
        return _bounded({"error": "tool_failed"})
