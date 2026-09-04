"""Recurring official hurricane-season calendar definitions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .const import HURRICANE_SEASON_SOURCE_URL
from .models import Basin


@dataclass(frozen=True, slots=True)
class RecurringSeason:
    """Month/day boundaries for an annually recurring official season."""

    start_month: int
    start_day: int
    end_month: int
    end_day: int


@dataclass(frozen=True, slots=True)
class SeasonStatus:
    """One basin's current or next official season."""

    in_season: bool
    start: date
    end: date
    next_transition: date
    next_transition_type: str


SEASONS: dict[Basin, RecurringSeason] = {
    Basin.ATLANTIC: RecurringSeason(6, 1, 11, 30),
    Basin.EASTERN_PACIFIC: RecurringSeason(5, 15, 11, 30),
    Basin.CENTRAL_PACIFIC: RecurringSeason(6, 1, 11, 30),
}


def season_status(basin: Basin, today: date) -> SeasonStatus:
    """Return the active season or the next upcoming season for a basin.

    Candidate years make this work for both same-calendar-year seasons and
    future basin definitions whose official season crosses New Year.
    """
    definition = SEASONS[basin]
    candidates: list[tuple[date, date]] = []
    for start_year in range(today.year - 1, today.year + 2):
        start = date(start_year, definition.start_month, definition.start_day)
        end_year = start_year
        if (definition.end_month, definition.end_day) < (
            definition.start_month,
            definition.start_day,
        ):
            end_year += 1
        end = date(end_year, definition.end_month, definition.end_day)
        candidates.append((start, end))

    for start, end in candidates:
        if start <= today <= end:
            return SeasonStatus(
                True, start, end, end + timedelta(days=1), "out_of_season"
            )

    start, end = min(
        ((start, end) for start, end in candidates if start > today),
        key=lambda values: values[0],
    )
    return SeasonStatus(False, start, end, start, "in_season")


def season_attributes(status: SeasonStatus, today: date) -> dict[str, str | int]:
    """Return compact entity/presentation attributes for a season status."""
    return {
        "season_start": status.start.isoformat(),
        "season_end": status.end.isoformat(),
        "next_transition": status.next_transition.isoformat(),
        "next_transition_type": status.next_transition_type,
        "days_until_transition": max(0, (status.next_transition - today).days),
        "official_source": HURRICANE_SEASON_SOURCE_URL,
    }
