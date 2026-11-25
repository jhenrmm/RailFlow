import pytest

from app.schemas import WeatherSnapshot
from app.services import assessment


def snapshot(**values) -> WeatherSnapshot:
    return WeatherSnapshot(
        location=values.pop("location", "origin"),
        latitude=0.0,
        longitude=0.0,
        **values,
    )


@pytest.mark.parametrize(
    ("conditions", "expected"),
    [
        ({}, "none"),
        ({"weather_code": 0, "precipitation": 0, "wind_speed_10m": 0}, "none"),
        # Squalls, precipitation, and wind thresholds are boundaries.
        ({"weather_code": 51}, "minor"),
        ({"precipitation": 0.1}, "minor"),
        ({"precipitation": 1.99}, "minor"),
        ({"weather_code": 61}, "moderate"),
        ({"precipitation": 2.0}, "moderate"),
        ({"precipitation": 6.99}, "moderate"),
        ({"weather_code": 65}, "high"),
        ({"precipitation": 7.0}, "high"),
        ({"weather_code": 95}, "high"),
        ({"weather_code": 96}, "high"),
        ({"weather_code": 99}, "high"),
        ({"weather_code": 71}, "moderate"),
        ({"weather_code": 86}, "moderate"),
        ({"wind_speed_10m": 24.9}, "none"),
        ({"wind_speed_10m": 25}, "minor"),
        ({"wind_speed_10m": 39.9}, "minor"),
        ({"wind_speed_10m": 40}, "moderate"),
        ({"wind_speed_10m": 59.9}, "moderate"),
        ({"wind_speed_10m": 60}, "high"),
    ],
)
def test_weather_disruption_thresholds(conditions, expected):
    result = assessment.assess_weather([snapshot(**conditions)], "driving-car")

    assert result.weather_disruption == expected


def test_missing_weather_fields_are_treated_as_no_signal():
    result = assessment.assess_weather(
        [snapshot(temperature_2m=None, weather_code=None, precipitation=None)], "driving-car"
    )

    assert result.weather_disruption == "none"
    assert "No material weather disruption" in result.weather_impact


def test_exposed_profiles_escalate_rain_and_wind():
    rain = [snapshot(precipitation=2.0)]
    wind = [snapshot(wind_speed_10m=40)]

    assert assessment.assess_weather(rain, "driving-car").weather_disruption == "moderate"
    assert assessment.assess_weather(rain, "foot-walking").weather_disruption == "high"
    assert assessment.assess_weather(wind, "driving-car").weather_disruption == "moderate"
    assert assessment.assess_weather(wind, "cycling-regular").weather_disruption == "high"


def test_severity_is_capped_at_high_for_exposed_profiles():
    result = assessment.assess_weather([snapshot(weather_code=95)], "wheelchair")

    assert result.weather_disruption == "high"


def test_worst_point_in_the_corridor_sets_the_level_and_evidence():
    result = assessment.assess_weather(
        [
            snapshot(location="origin", weather_code=51),
            snapshot(location="corridor_2", weather_code=0),
            snapshot(location="destination", weather_code=82),
        ],
        "driving-car",
    )

    assert result.weather_disruption == "high"
    assert "destination: heavy rain" in result.weather_impact
    assert "origin: light precipitation" in result.weather_impact


def test_assessment_carries_provenance_and_limitations():
    result = assessment.assess_weather(
        [
            snapshot(location="origin", time="2026-01-01T10:00", weather_code=0),
            snapshot(location="destination", time="2026-01-01T11:00", weather_code=0),
        ],
        "driving-car",
    )

    assert result.source == "rules"
    assert result.version == assessment.ASSESSMENT_VERSION
    assert result.forecast_source == "open-meteo"
    assert result.forecast_times == ["2026-01-01T10:00", "2026-01-01T11:00"]
    assert "not a traffic-delay" in result.limitations


def test_requires_at_least_one_weather_point():
    with pytest.raises(ValueError):
        assessment.assess_weather([], "driving-car")
