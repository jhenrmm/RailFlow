from datetime import datetime, timezone

import httpx
import pytest

from app.schemas import Coordinates
from app.services import http as http_service
from app.services import places, routing, trips, weather
from app.services.http import UpstreamResponseError, UpstreamServiceError


def test_extracts_geojson_route():
    extracted = routing._extract(
        {
            "features": [
                {
                    "properties": {"summary": {"distance": 1234, "duration": 321}},
                    "geometry": {"coordinates": [[-46.2, -23.5], [-46.3, -23.6]]},
                }
            ]
        }
    )

    assert extracted == {
        "distance_m": 1234,
        "duration_s": 321,
        "coordinates": [{"lat": -23.5, "lon": -46.2}, {"lat": -23.6, "lon": -46.3}],
    }


def test_weather_uses_closest_hourly_forecast():
    data = {
        "current": {"temperature_2m": 10},
        "hourly": {
            "time": ["2026-01-01T10:00", "2026-01-01T11:00"],
            "temperature_2m": [20, 21],
            "weather_code": [1, 2],
        },
    }

    result = weather._context(data, datetime(2026, 1, 1, 10, 40, tzinfo=timezone.utc))

    assert result["time"] == "2026-01-01T11:00"
    assert result["temperature_2m"] == 21
    assert result["weather_code"] == 2


def test_weather_falls_back_to_current_without_hourly_data():
    data = {"current": {"time": "2026-01-01T10:00", "temperature_2m": 10}}

    result = weather._context(data, datetime(2026, 1, 1, 10, 40, tzinfo=timezone.utc))

    assert result["time"] == "2026-01-01T10:00"
    assert result["temperature_2m"] == 10
    assert result["precipitation"] is None


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


def test_place_search_returns_compact_candidates(monkeypatch):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return FakeResponse(
            {
                "results": [
                    {
                        "name": "Sao Paulo",
                        "latitude": -23.5,
                        "longitude": -46.6,
                        "country": "Brazil",
                        "admin1": "Sao Paulo",
                        "ignored": "metadata",
                    },
                    {"name": "Sao Paulo", "latitude": 40.0, "longitude": -8.0},
                    {"name": "Missing coordinates"},
                ]
            }
        )

    monkeypatch.setattr(places, "request_with_retries", fake_request)

    result = places.search_places("  Sao Paulo  ", limit=2)

    assert len(result) == 2
    assert result[0] == {
        "name": "Sao Paulo",
        "latitude": -23.5,
        "longitude": -46.6,
        "country": "Brazil",
        "admin1": "Sao Paulo",
    }
    assert result[1]["country"] is None
    assert calls[0][2]["params"]["name"] == "Sao Paulo"
    assert calls[0][2]["params"]["count"] == 2


def test_place_search_handles_no_results(monkeypatch):
    monkeypatch.setattr(places, "request_with_retries", lambda *a, **k: FakeResponse({}))

    assert places.search_places("nowhere") == []


@pytest.mark.parametrize("name", ["", "   "])
def test_place_search_rejects_empty_name(name):
    with pytest.raises(ValueError):
        places.search_places(name)


def test_upstream_errors_are_exposed_as_service_error(monkeypatch):
    monkeypatch.setattr(
        routing,
        "request_with_retries",
        lambda *args, **kwargs: (_ for _ in ()).throw(UpstreamServiceError("down")),
    )

    with pytest.raises(UpstreamServiceError):
        routing.fetch_route(
            type("Coordinates", (), {"lat": 1, "lon": 2})(),
            type("Coordinates", (), {"lat": 3, "lon": 4})(),
            "driving-car",
        )


@pytest.mark.parametrize(
    ("status", "expected"),
    [(404, ValueError), (401, UpstreamServiceError)],
)
def test_routing_maps_client_errors(monkeypatch, status, expected):
    monkeypatch.setattr(
        routing,
        "request_with_retries",
        lambda *args, **kwargs: (_ for _ in ()).throw(UpstreamResponseError("failed", status)),
    )

    with pytest.raises(expected):
        routing.fetch_route(
            type("Coordinates", (), {"lat": 1, "lon": 2})(),
            type("Coordinates", (), {"lat": 3, "lon": 4})(),
            "driving-car",
        )


def test_weather_batch_uses_one_request_for_all_points(monkeypatch):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append(kwargs["params"])
        return FakeResponse(
            [
                {"current": {"temperature_2m": 10}},
                {"current": {"temperature_2m": 20}},
            ]
        )

    monkeypatch.setattr(weather, "request_with_retries", fake_request)

    result = weather.fetch_weather_batch([(1.0, 2.0, None), (3.0, 4.0, None)])

    assert len(calls) == 1
    assert calls[0]["latitude"] == "1.0,3.0"
    assert calls[0]["longitude"] == "2.0,4.0"
    assert [item["temperature_2m"] for item in result] == [10, 20]


def test_weather_batch_reuses_cached_payload(monkeypatch):
    weather._cache.clear()
    monkeypatch.setattr(weather, "WEATHER_CACHE_TTL_SECONDS", 60)
    calls = []

    def fake_request(*args, **kwargs):
        calls.append(kwargs["params"])
        return FakeResponse({"current": {"temperature_2m": 10}})

    monkeypatch.setattr(weather, "request_with_retries", fake_request)

    first = weather.fetch_weather_batch([(1.0, 2.0, None)])
    second = weather.fetch_weather_batch([(1.0, 2.0, None)])

    assert first == second
    assert len(calls) == 1


def test_analyze_trip_fetches_all_points_with_one_call(monkeypatch):
    route = {
        "distance_m": 1000,
        "duration_s": 600,
        "coordinates": [
            {"lat": -23.5, "lon": -46.2},
            {"lat": -23.52, "lon": -46.22},
        ],
    }
    monkeypatch.setattr(trips.routing, "fetch_route", lambda *_: route)
    calls = []

    def fake_batch(points):
        calls.append(points)
        return [{"temperature_2m": 20} for _ in points]

    monkeypatch.setattr(trips.weather, "fetch_weather_batch", fake_batch)

    result = trips.analyze_trip(
        trips.RouteAnalysisRequest(
            origin=Coordinates(lat=-23.5, lon=-46.2),
            destination=Coordinates(lat=-23.52, lon=-46.22),
        )
    )

    assert len(calls) == 1
    assert len(calls[0]) == 5
    assert len(result.weather) == 5


def test_http_retry_honours_retry_after(monkeypatch):
    monkeypatch.setattr(http_service, "HTTP_RATE_LIMIT_BACKOFF_SECONDS", 5)
    monkeypatch.setattr(http_service, "HTTP_MAX_RETRY_DELAY_SECONDS", 30)
    delays: list[float] = []
    monkeypatch.setattr(http_service.time, "sleep", delays.append)
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": "7"})
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(http_service, "_get_client", lambda: client)

    response = http_service.request_with_retries("GET", "https://example.test", timeout=1)

    assert response.status_code == 200
    assert len(calls) == 2
    assert delays == [7.0]


def test_http_retry_uses_longer_backoff_for_rate_limits(monkeypatch):
    monkeypatch.setattr(http_service, "HTTP_RATE_LIMIT_BACKOFF_SECONDS", 5)
    monkeypatch.setattr(http_service, "HTTP_MAX_RETRY_DELAY_SECONDS", 30)
    delays: list[float] = []
    monkeypatch.setattr(http_service.time, "sleep", delays.append)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(429)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(http_service, "_get_client", lambda: client)

    with pytest.raises(UpstreamServiceError):
        http_service.request_with_retries("GET", "https://example.test", timeout=1)

    assert len(calls) == 3
    assert delays == [5.0, 10.0]
