import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RouteAnalysisHistory, User
from app.schemas import RouteAnalysisRequest, RouteAnalysisResponse
from app.services import security, trips

logger = logging.getLogger("transito.analysis")

router = APIRouter(prefix="/analyze", tags=["analysis"])


@router.post("/route", response_model=RouteAnalysisResponse)
def analyze_route(
    req: RouteAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user),
):
    """Return a deterministic route, weather, and weather-disruption assessment.

    Ollama is intentionally not involved: this endpoint keeps working when the
    chat provider is unavailable.
    """
    try:
        result = trips.analyze_trip(req)
    except trips.RouteRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except trips.RouteGeometryError as exc:
        logger.warning("Routing service returned unusable geometry: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc))
    except trips.RoutingServiceError as exc:
        logger.exception("Routing service failed")
        raise HTTPException(status_code=502, detail=str(exc))
    except trips.WeatherServiceError as exc:
        logger.exception("Weather service failed")
        raise HTTPException(status_code=502, detail=str(exc))

    history = RouteAnalysisHistory(
        user_id=current_user.id,
        origin_lat=req.origin.lat,
        origin_lon=req.origin.lon,
        destination_lat=req.destination.lat,
        destination_lon=req.destination.lon,
        profile=req.profile,
        distance_m=result.distance_m,
        duration_s=result.duration_s,
        weather_json=json.dumps(
            [snapshot.model_dump() for snapshot in result.weather], ensure_ascii=False
        ),
        analysis=result.assessment.model_dump_json(),
        assessment_source="rules",
        assessment_version=result.assessment.version,
        model=None,
    )
    db.add(history)
    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Could not save route analysis")
        raise HTTPException(status_code=500, detail="Could not save route analysis")

    return RouteAnalysisResponse(
        route=result.route,
        weather=result.weather,
        assessment=result.assessment,
    )
