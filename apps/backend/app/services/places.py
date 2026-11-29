"""Place-name geocoding used by the chat weather tool.

Only the compact fields needed to identify a place and fetch its forecast are
returned; the upstream response may contain many unrelated metadata fields.
"""

from typing import Any

from app.config import GEOCODING_TIMEOUT, GEOCODING_URL
from app.services.http import request_with_retries


def search_places(name: str, limit: int = 5) -> list[dict[str, Any]]:
    """Return geocoding candidates for a place name, best match first."""
    query = name.strip()
    if not query:
        raise ValueError("place name must not be empty")
    if limit < 1:
        raise ValueError("limit must be at least 1")

    response = request_with_retries(
        "GET",
        GEOCODING_URL,
        params={"name": query, "count": limit, "language": "en", "format": "json"},
        timeout=GEOCODING_TIMEOUT,
    )
    results = response.json().get("results") or []
    return [
        {
            "name": item["name"],
            "latitude": item["latitude"],
            "longitude": item["longitude"],
            "country": item.get("country"),
            "admin1": item.get("admin1"),
        }
        for item in results
        if "latitude" in item and "longitude" in item
    ]
