from app.config import OPENROUTE_API_KEY, OPENROUTE_ROUTING_URL, OPENROUTE_TIMEOUT
from app.services.http import UpstreamResponseError, UpstreamServiceError, request_with_retries

PROFILES = (
    "driving-car",
    "driving-hgv",
    "cycling-regular",
    "cycling-road",
    "cycling-mountain",
    "cycling-electric",
    "foot-walking",
    "foot-hiking",
    "wheelchair",
)


def _extract(data: dict) -> dict:
    if "features" in data:
        feature = data["features"][0]
        summary = feature["properties"]["summary"]
        coords = feature["geometry"]["coordinates"]
    else:
        route = data["routes"][0]
        summary = route["summary"]
        geometry = route.get("geometry")
        if isinstance(geometry, dict) and geometry.get("coordinates"):
            coords = geometry["coordinates"]
        else:
            raise ValueError("OpenRoute returned an unknown geometry format")

    return {
        "distance_m": summary["distance"],
        "duration_s": summary["duration"],
        "coordinates": [{"lat": lat, "lon": lon} for lon, lat in coords],
    }


def fetch_route(origin, destination, profile: str) -> dict:
    if not OPENROUTE_API_KEY:
        raise ValueError("OPENROUTE_API_KEY is not configured in .env")
    if profile not in PROFILES:
        raise ValueError(f"Unsupported profile '{profile}'")
    start = f"{origin.lon},{origin.lat}"
    end = f"{destination.lon},{destination.lat}"
    url = (
        f"{OPENROUTE_ROUTING_URL}/{profile}"
        f"?api_key={OPENROUTE_API_KEY}"
        f"&start={start}&end={end}&format=geojson"
    )
    try:
        response = request_with_retries("GET", url, timeout=OPENROUTE_TIMEOUT)
    except UpstreamResponseError as exc:
        if exc.status_code == 404:
            raise ValueError("No route found between the given coordinates") from exc
        raise

    try:
        return _extract(response.json())
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise UpstreamServiceError("OpenRoute returned an unusable route") from exc
