import json

from app.models import RouteAnalysisHistory, User
from app.services import routing, weather
from app.services.llm import ollama

ROUTE = {
    "distance_m": 10_000,
    "duration_s": 900,
    "coordinates": [
        {"lat": -23.5, "lon": -46.2},
        {"lat": -23.51, "lon": -46.21},
        {"lat": -23.52, "lon": -46.22},
    ],
}


def use_fake_route(monkeypatch, route=None):
    monkeypatch.setattr(routing, "fetch_route", lambda *_: route or ROUTE)


def use_fake_weather(monkeypatch, **conditions):
    def fetch(lat, lon, target):
        return {
            "temperature_2m": 22,
            "weather_code": conditions.get("weather_code", 0),
            "precipitation": conditions.get("precipitation", 0),
            "wind_speed_10m": conditions.get("wind_speed_10m", 0),
            "time": target.isoformat(),
        }

    monkeypatch.setattr(
        weather,
        "fetch_weather_batch",
        lambda points: [fetch(lat, lon, target) for lat, lon, target in points],
    )


def analyze(api, auth):
    return api.post(
        "/analyze/route",
        json={
            "origin": {"lat": -23.5, "lon": -46.2},
            "destination": {"lat": -23.52, "lon": -46.22},
        },
        headers=auth,
    )


def test_route_analysis_is_deterministic_and_persisted(api, register_user, monkeypatch):
    use_fake_route(monkeypatch)
    use_fake_weather(monkeypatch)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("route analysis must not call Ollama")

    monkeypatch.setattr(ollama, "request_with_retries", fail_if_called)
    auth = register_user("user@example.com")

    result = analyze(api, auth)

    assert result.status_code == 200, result.text
    body = result.json()
    assert body["assessment"]["weather_disruption"] == "none"
    assert body["assessment"]["source"] == "rules"
    assert body["assessment"]["forecast_source"] == "open-meteo"
    assert body["assessment"]["version"] == "weather-rules-v1"
    assert len(body["assessment"]["forecast_times"]) == 5
    assert "delay_risk" not in body["assessment"]
    assert len(body["weather"]) == 5
    assert body["weather"][0]["location"] == "origin"
    assert body["weather"][-1]["location"] == "destination"

    history = api.get("/history?offset=0&limit=1", headers=auth)
    assert history.status_code == 200
    entry = history.json()[0]
    assert entry["assessment_source"] == "rules"
    assert entry["assessment"]["weather_disruption"] == "none"
    assert entry["legacy_analysis"] is None
    assert entry["model"] is None
    assert entry["weather"][0]["location"] == "origin"


def test_history_keeps_legacy_model_output_separate(api, register_user, db_session):
    auth = register_user("legacy@example.com")
    user = db_session.query(User).filter(User.email == "legacy@example.com").one()
    db_session.add(
        RouteAnalysisHistory(
            user_id=user.id,
            origin_lat=1,
            origin_lon=2,
            destination_lat=3,
            destination_lon=4,
            profile="driving-car",
            distance_m=1000,
            duration_s=120,
            weather_json=json.dumps([]),
            analysis=json.dumps(
                {
                    "summary": "Old model summary",
                    "weather_impact": "Rain",
                    "delay_risk": "low",
                    "recommendation": "Travel",
                }
            ),
            assessment_source="legacy-ai",
            model="qwen3:4b",
        )
    )
    db_session.commit()

    response = api.get("/history", headers=auth)

    assert response.status_code == 200
    entry = response.json()[0]
    assert entry["assessment"] is None
    assert entry["assessment_source"] == "legacy-ai"
    assert entry["legacy_analysis"]["delay_risk"] == "low"
    assert entry["model"] == "qwen3:4b"


def test_rejects_same_origin_and_destination(api, register_user):
    auth = register_user("same@example.com")

    response = api.post(
        "/analyze/route",
        json={"origin": {"lat": 1, "lon": 1}, "destination": {"lat": 1, "lon": 1}},
        headers=auth,
    )

    assert response.status_code == 422


def test_returns_bad_gateway_for_invalid_route_geometry(api, register_user, monkeypatch):
    use_fake_route(
        monkeypatch,
        {"distance_m": 1, "duration_s": 1, "coordinates": [{"lat": 1, "lon": 1}]},
    )
    auth = register_user("geometry@example.com")

    response = analyze(api, auth)

    assert response.status_code == 502
    assert response.json()["detail"] == "Routing service returned unusable route geometry"


def test_returns_bad_request_for_invalid_routing_configuration(api, register_user, monkeypatch):
    monkeypatch.setattr(
        routing,
        "fetch_route",
        lambda *_: (_ for _ in ()).throw(ValueError("OPENROUTE_API_KEY is not configured")),
    )
    auth = register_user("config@example.com")

    response = analyze(api, auth)

    assert response.status_code == 400


def test_returns_bad_request_when_no_route_is_found(api, register_user, monkeypatch):
    def no_route(*_):
        raise ValueError("No route found between the given coordinates")

    monkeypatch.setattr(routing, "fetch_route", no_route)
    auth = register_user("noroute@example.com")

    response = analyze(api, auth)

    assert response.status_code == 400
    assert response.json()["detail"] == "No route found between the given coordinates"


def test_returns_bad_gateway_when_routing_service_fails(api, register_user, monkeypatch):
    monkeypatch.setattr(
        routing, "fetch_route", lambda *_: (_ for _ in ()).throw(RuntimeError("down"))
    )
    auth = register_user("routing@example.com")

    response = analyze(api, auth)

    assert response.status_code == 502
    assert response.json()["detail"] == "Routing service unavailable"


def test_returns_bad_gateway_when_weather_service_fails(api, register_user, monkeypatch):
    use_fake_route(monkeypatch)
    monkeypatch.setattr(
        weather,
        "fetch_weather_batch",
        lambda *_: (_ for _ in ()).throw(RuntimeError("down")),
    )
    auth = register_user("weather@example.com")

    response = analyze(api, auth)

    assert response.status_code == 502
    assert response.json()["detail"] == "Weather service unavailable"


def test_history_rejects_out_of_bounds_pagination(api, register_user):
    auth = register_user("paging@example.com")

    assert api.get("/history?offset=-1", headers=auth).status_code == 422
    assert api.get("/history?limit=0", headers=auth).status_code == 422
    assert api.get("/history?limit=101", headers=auth).status_code == 422


def test_ready_returns_service_unavailable_when_database_is_down(api, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "is_database_ready", lambda: False)

    response = api.get("/ready")

    assert response.status_code == 503


def test_rejects_invalid_token(api):
    response = api.get("/history", headers={"Authorization": "Bearer invalid"})

    assert response.status_code == 401


def test_limits_authentication_attempts(api):
    for number in range(5):
        response = api.post(
            "/auth/register",
            json={
                "email": f"limit-{number}@example.com",
                "password": "safe-password-123",
            },
        )
        assert response.status_code == 201
    response = api.post(
        "/auth/register",
        json={"email": "limit-six@example.com", "password": "safe-password-123"},
    )

    assert response.status_code == 429
