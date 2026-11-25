import json

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RouteAnalysisHistory, User
from app.schemas import (
    AssessmentSource,
    DeterministicAssessment,
    HistoryEntry,
    WeatherSnapshot,
)
from app.services import security

router = APIRouter(prefix="/history", tags=["history"])


def _to_entry(row: RouteAnalysisHistory) -> HistoryEntry:
    payload = json.loads(row.analysis)
    # Rows written before the deterministic assessment existed are labelled
    # legacy-ai by the migration; they are returned verbatim, never relabelled.
    source: AssessmentSource = "legacy-ai"
    assessment = None
    legacy_analysis = None
    if row.assessment_source == "rules":
        source = "rules"
        assessment = DeterministicAssessment.model_validate(payload)
    else:
        legacy_analysis = payload

    return HistoryEntry(
        id=row.id,
        user_id=row.user_id,
        origin_lat=row.origin_lat,
        origin_lon=row.origin_lon,
        destination_lat=row.destination_lat,
        destination_lon=row.destination_lon,
        profile=row.profile,
        distance_m=row.distance_m,
        duration_s=row.duration_s,
        weather=[WeatherSnapshot.model_validate(item) for item in json.loads(row.weather_json)],
        assessment=assessment,
        legacy_analysis=legacy_analysis,
        assessment_source=source,
        assessment_version=row.assessment_version,
        model=row.model,
        created_at=row.created_at,
    )


@router.get("", response_model=list[HistoryEntry])
def list_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    rows = (
        db.query(RouteAnalysisHistory)
        .filter(RouteAnalysisHistory.user_id == current_user.id)
        .order_by(RouteAnalysisHistory.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [_to_entry(row) for row in rows]
