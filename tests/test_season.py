"""Official recurring hurricane-season calendar tests."""

from datetime import date

import pytest

from custom_components.noaa_nhc.const import HURRICANE_SEASON_SOURCE_URL
from custom_components.noaa_nhc.models import Basin
from custom_components.noaa_nhc.season import season_attributes, season_status


@pytest.mark.parametrize(
    ("basin", "today", "expected", "start", "end", "transition_type"),
    [
        (
            Basin.ATLANTIC,
            date(2026, 5, 31),
            False,
            "2026-06-01",
            "2026-11-30",
            "in_season",
        ),
        (
            Basin.ATLANTIC,
            date(2026, 6, 1),
            True,
            "2026-06-01",
            "2026-11-30",
            "out_of_season",
        ),
        (
            Basin.ATLANTIC,
            date(2026, 11, 30),
            True,
            "2026-06-01",
            "2026-11-30",
            "out_of_season",
        ),
        (
            Basin.ATLANTIC,
            date(2026, 12, 1),
            False,
            "2027-06-01",
            "2027-11-30",
            "in_season",
        ),
        (
            Basin.EASTERN_PACIFIC,
            date(2026, 5, 14),
            False,
            "2026-05-15",
            "2026-11-30",
            "in_season",
        ),
        (
            Basin.EASTERN_PACIFIC,
            date(2026, 5, 15),
            True,
            "2026-05-15",
            "2026-11-30",
            "out_of_season",
        ),
        (
            Basin.CENTRAL_PACIFIC,
            date(2026, 6, 1),
            True,
            "2026-06-01",
            "2026-11-30",
            "out_of_season",
        ),
    ],
)
def test_recurring_season_boundaries(
    basin: Basin,
    today: date,
    expected: bool,
    start: str,
    end: str,
    transition_type: str,
) -> None:
    status = season_status(basin, today)
    assert status.in_season is expected
    assert status.start.isoformat() == start
    assert status.end.isoformat() == end
    assert status.next_transition_type == transition_type


def test_season_attributes_are_compact_and_sourced() -> None:
    today = date(2026, 4, 1)
    attributes = season_attributes(season_status(Basin.EASTERN_PACIFIC, today), today)
    assert attributes == {
        "season_start": "2026-05-15",
        "season_end": "2026-11-30",
        "next_transition": "2026-05-15",
        "next_transition_type": "in_season",
        "days_until_transition": 44,
        "official_source": HURRICANE_SEASON_SOURCE_URL,
    }
