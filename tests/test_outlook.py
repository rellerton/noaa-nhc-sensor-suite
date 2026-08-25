"""Official NHC basin-outlook normalization tests."""

from custom_components.noaa_nhc.models import Basin, SourceStatus
from custom_components.noaa_nhc.outlook import (
    MAX_OUTLOOK_AREAS,
    NHCOutlookParseError,
    parse_basin_outlook,
)


def test_parse_two_seven_day_development_areas() -> None:
    payload = {
        "metadata": {"two_issue_date_time_str": "202608251200"},
        "disturbances": {
            "7d": [
                {
                    "id": "1",
                    "probability": 40,
                    "risk_level": "Medium",
                    "details_en": {"location": "Central Subtropical Atlantic"},
                    "shapes": [{"type": "polygon", "points": "not retained"}],
                },
                {
                    "id": "2",
                    "probability": 70,
                    "risk_level": "High",
                    "details_en": {"location": "Eastern Tropical Atlantic"},
                },
            ]
        },
    }
    outlook = parse_basin_outlook(payload, Basin.ATLANTIC)
    assert outlook.source_status is SourceStatus.FRESH
    assert len(outlook.areas) == 2
    assert outlook.areas[1].probability == 70
    assert outlook.image_url == "https://www.nhc.noaa.gov/xgtwo/xgtwo_atl_7d0.png"
    assert outlook.issued_at.isoformat() == "2026-08-25T12:00:00+00:00"
    assert not hasattr(outlook.areas[0], "shapes")


def test_outlook_is_bounded_and_tolerates_partial_fields() -> None:
    payload = {
        "metadata": {},
        "disturbances": {
            "7d": [{"id": str(index)} for index in range(MAX_OUTLOOK_AREAS + 5)]
        },
    }
    outlook = parse_basin_outlook(payload, Basin.EASTERN_PACIFIC)
    assert len(outlook.areas) == MAX_OUTLOOK_AREAS
    assert outlook.areas[0].probability is None


def test_outlook_requires_seven_day_list() -> None:
    try:
        parse_basin_outlook({"metadata": {}, "disturbances": {}}, Basin.ATLANTIC)
    except NHCOutlookParseError:
        pass
    else:
        raise AssertionError("Expected NHCOutlookParseError")
