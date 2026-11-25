"""Deterministic weather-impact assessment for trip analysis.

What this module does
---------------------
Classify how forecast weather may disrupt a trip on a four-level scale
(``none``, ``minor``, ``moderate``, ``high``). The result is a pure function of
the sampled Open-Meteo forecast points and the travel profile.

What this module deliberately does *not* do
-------------------------------------------
It does not estimate traffic delay. The application has no traffic observations
or validated delay model, so a delay claim would be unsupported. Weather also
says nothing authoritative about road closures, emergency conditions, or
personal safety; the response states these limits explicitly.

Scoring
-------
Each sampled forecast point receives a 0-3 severity score from precipitation /
weather code and wind, with a +1 exposure adjustment for non-motorised travel.
The trip level is the highest point score, because a single hazardous point on
a corridor is enough to disrupt the trip. The threshold constants below are the
published contract for ``ASSESSMENT_VERSION``; changing a threshold requires a
new version so stored results stay interpretable.
"""

from collections.abc import Iterable

from app.schemas import DeterministicAssessment, WeatherDisruption, WeatherSnapshot

ASSESSMENT_VERSION = "weather-rules-v1"

# WMO weather interpretation codes returned by Open-Meteo.
THUNDERSTORM_CODES = frozenset({95, 96, 99})
SNOW_CODES = frozenset({71, 73, 75, 77, 85, 86})
HEAVY_RAIN_CODES = frozenset({65, 82})
RAIN_CODES = frozenset({61, 63, 80, 81})
DRIZZLE_CODES = frozenset({51, 53, 55, 56, 57})

# Millimetres of precipitation in the sampled forecast hour.
HEAVY_RAIN_MM = 7.0
RAIN_MM = 2.0

# Wind speed in km/h (Open-Meteo default unit).
STRONG_WIND_KMH = 40.0
VERY_STRONG_WIND_KMH = 60.0
GUSTY_WIND_KMH = 25.0

# Travel modes with greater exposure to precipitation and wind.
EXPOSED_PROFILES = frozenset(
    {
        "foot-walking",
        "foot-hiking",
        "wheelchair",
        "cycling-regular",
        "cycling-road",
        "cycling-mountain",
        "cycling-electric",
    }
)

DISRUPTION_LEVELS: tuple[WeatherDisruption, ...] = ("none", "minor", "moderate", "high")

LIMITATIONS = (
    "Based on one forecast per sampled corridor point. Weather can change and "
    "local road conditions are not observed, so this is not a traffic-delay or "
    "authoritative safety assessment."
)


def _weather_severity(snapshot: WeatherSnapshot, profile: str) -> tuple[int, list[str]]:
    """Return a 0-3 disruption score and evidence for one forecast point."""
    score = 0
    evidence: list[str] = []
    code = snapshot.weather_code
    precipitation = snapshot.precipitation or 0.0
    wind = snapshot.wind_speed_10m or 0.0

    if code in THUNDERSTORM_CODES:
        score = max(score, 3)
        evidence.append("thunderstorm conditions")
    elif code in HEAVY_RAIN_CODES or precipitation >= HEAVY_RAIN_MM:
        score = max(score, 3)
        evidence.append("heavy rain")
    elif code in SNOW_CODES:
        score = max(score, 2)
        evidence.append("snow or icy-condition risk")
    elif precipitation >= RAIN_MM or code in RAIN_CODES:
        score = max(score, 2)
        evidence.append("rain")
    elif precipitation > 0 or code in DRIZZLE_CODES:
        score = max(score, 1)
        evidence.append("light precipitation")

    if wind >= VERY_STRONG_WIND_KMH:
        score = max(score, 3)
        evidence.append("very strong wind")
    elif wind >= STRONG_WIND_KMH:
        score = max(score, 2)
        evidence.append("strong wind")
    elif wind >= GUSTY_WIND_KMH:
        score = max(score, 1)
        evidence.append("gusty wind")

    if profile in EXPOSED_PROFILES:
        if (
            precipitation >= RAIN_MM
            or wind >= STRONG_WIND_KMH
            or code in (THUNDERSTORM_CODES | SNOW_CODES)
        ):
            score = min(3, score + 1)
            evidence.append("higher exposure for this travel mode")
    return score, evidence


def assess_weather(snapshots: Iterable[WeatherSnapshot], profile: str) -> DeterministicAssessment:
    """Create an explainable, stable assessment from weather observations."""
    observations = list(snapshots)
    if not observations:
        raise ValueError("At least one weather observation is required")

    score = 0
    evidence: list[str] = []
    times: list[str] = []
    for snapshot in observations:
        point_score, point_evidence = _weather_severity(snapshot, profile)
        score = max(score, point_score)
        evidence.extend(f"{snapshot.location}: {item}" for item in point_evidence)
        if snapshot.time:
            times.append(snapshot.time)

    level = DISRUPTION_LEVELS[score]
    unique_evidence = list(dict.fromkeys(evidence))
    if level == "none":
        impact = "No material weather disruption is indicated at the sampled forecast points."
        recommendation = "Check conditions again before departure, especially for longer trips."
    else:
        impact = "; ".join(unique_evidence) + "."
        recommendation = {
            "minor": "Allow a little extra time and travel with normal weather precautions.",
            "moderate": (
                "Consider allowing extra time and use caution at exposed parts of the route."
            ),
            "high": "Consider postponing or choosing a safer travel option if conditions worsen.",
        }[level]

    return DeterministicAssessment(
        summary=f"Weather disruption is classified as {level}.",
        weather_impact=impact,
        weather_disruption=level,
        recommendation=recommendation,
        version=ASSESSMENT_VERSION,
        forecast_times=times,
        limitations=LIMITATIONS,
    )
