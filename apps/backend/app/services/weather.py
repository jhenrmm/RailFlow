"""Open-Meteo forecast access: batched coordinates and a short-lived cache."""

import threading
from collections import OrderedDict
from collections.abc import Sequence
from datetime import datetime, timezone
from time import monotonic
from typing import Any

from app.config import OPEN_METEO_URL, WEATHER_CACHE_TTL_SECONDS, WEATHER_TIMEOUT
from app.services.http import UpstreamServiceError, request_with_retries

_WEATHER_PARAMS: dict[str, str | int] = {
    "current": (
        "temperature_2m,relative_humidity_2m,apparent_temperature,"
        "weather_code,precipitation,wind_speed_10m,wind_direction_10m"
    ),
    # UTC makes forecast-time matching deterministic across the corridor.
    "timezone": "UTC",
    "hourly": (
        "temperature_2m,apparent_temperature,relative_humidity_2m,"
        "precipitation,weather_code,wind_speed_10m,wind_direction_10m"
    ),
    "forecast_days": 2,
}

# Raw provider payloads are cached, not the selected snapshots: the same
# payload can answer different arrival times for the same coordinates.
_CACHE_MAX_ENTRIES = 128
_CacheKey = tuple[tuple[float, float], ...]
_cache: OrderedDict[_CacheKey, tuple[float, list[dict[str, Any]]]] = OrderedDict()
_cache_lock = threading.Lock()


def _cache_get(key: _CacheKey) -> list[dict[str, Any]] | None:
    with _cache_lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        expires_at, payload = entry
        if monotonic() >= expires_at:
            del _cache[key]
            return None
        _cache.move_to_end(key)
        return payload


def _cache_set(key: _CacheKey, payload: list[dict[str, Any]]) -> None:
    if WEATHER_CACHE_TTL_SECONDS <= 0:
        return
    with _cache_lock:
        _cache[key] = (monotonic() + WEATHER_CACHE_TTL_SECONDS, payload)
        _cache.move_to_end(key)
        while len(_cache) > _CACHE_MAX_ENTRIES:
            _cache.popitem(last=False)


def _context(data: dict, target_time: datetime | None = None) -> dict:
    current = data.get("current", {})
    keys = (
        "temperature_2m",
        "apparent_temperature",
        "relative_humidity_2m",
        "precipitation",
        "weather_code",
        "wind_speed_10m",
        "wind_direction_10m",
        "time",
    )
    if target_time is None:
        return {key: current.get(key) for key in keys}
    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    if not times:
        return {key: current.get(key) for key in keys}
    target = target_time.astimezone(timezone.utc).replace(tzinfo=None)
    index = min(
        range(len(times)),
        key=lambda i: abs(datetime.fromisoformat(times[i]) - target).total_seconds(),
    )

    def hourly_value(key: str):
        if key == "time":
            return times[index]
        values = hourly.get(key, [])
        return values[index] if index < len(values) else None

    return {key: hourly_value(key) for key in keys}


def fetch_weather_batch(
    points: Sequence[tuple[float, float, datetime | None]],
) -> list[dict]:
    """Fetch every corridor point with one Open-Meteo request.

    Open-Meteo accepts comma-separated coordinates and returns a JSON list.
    One request per analysis avoids the burst of parallel calls that triggers
    HTTP 429 on the free, IP-shared tier.
    """
    if not points:
        return []

    coordinates = tuple((float(lat), float(lon)) for lat, lon, _ in points)
    payload = _cache_get(coordinates)
    if payload is None:
        params = {
            "latitude": ",".join(str(lat) for lat, _ in coordinates),
            "longitude": ",".join(str(lon) for _, lon in coordinates),
            **_WEATHER_PARAMS,
        }
        response = request_with_retries(
            "GET", OPEN_METEO_URL, params=params, timeout=WEATHER_TIMEOUT
        )
        data = response.json()
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list) or len(data) != len(points):
            raise UpstreamServiceError("Open-Meteo returned an unexpected number of forecasts")
        payload = data
        _cache_set(coordinates, payload)

    return [
        _context(data, target_time)
        for data, (_, _, target_time) in zip(payload, points, strict=True)
    ]


def fetch_weather(latitude: float, longitude: float, target_time: datetime | None = None) -> dict:
    """Fetch the forecast for a single coordinate (e.g. a place-name lookup)."""
    return fetch_weather_batch([(latitude, longitude, target_time)])[0]
