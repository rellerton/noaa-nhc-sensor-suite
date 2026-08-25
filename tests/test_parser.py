"""Tests for tolerant CurrentStorms normalization."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from custom_components.noaa_nhc.models import Basin
from custom_components.noaa_nhc.parser import NHCParseError, parse_current_storms


def test_no_storm_state_is_authoritative_clear() -> None:
    data = parse_current_storms(
        {"activeStorms": []}, frozenset({Basin.ATLANTIC}), 28.0, -81.0
    )
    assert data.storms == ()
    assert data.storms_for(Basin.ATLANTIC) == ()
    assert data.storm_ids == frozenset()


def test_atlantic_only_filters_pacific(load_fixture) -> None:
    data = parse_current_storms(
        load_fixture("mixed_basins.json"),
        frozenset({Basin.ATLANTIC}),
        28.0,
        -81.0,
    )
    assert [storm.storm_id for storm in data.storms] == ["al052026"]
    assert len(data.storms_for(Basin.ATLANTIC)) == 1


def test_pacific_only_and_multi_basin_selection(load_fixture) -> None:
    payload = load_fixture("mixed_basins.json")
    pacific = parse_current_storms(
        payload,
        frozenset({Basin.EASTERN_PACIFIC, Basin.CENTRAL_PACIFIC}),
        21.3,
        -157.8,
    )
    assert pacific.storm_ids == frozenset({"ep092026", "cp022026"})
    assert len(pacific.storms_for(Basin.ATLANTIC)) == 0

    all_basins = parse_current_storms(
        payload,
        frozenset(Basin),
        21.3,
        -157.8,
    )
    assert all_basins.storm_ids == frozenset(
        {"al052026", "ep092026", "cp022026"}
    )


def test_numeric_strings_links_and_distance(load_fixture) -> None:
    data = parse_current_storms(
        load_fixture("mixed_basins.json"), frozenset(Basin), 28.0, -81.0
    )
    storm = data.storm("al052026")
    assert storm is not None
    assert storm.wind_kt == 90
    assert storm.pressure_hpa == 970
    assert storm.distance_km is not None and storm.distance_km > 1000
    assert 0 <= storm.bearing_degrees < 360
    assert storm.advisory_number == "012A"
    assert storm.links.public_advisory == (
        "https://www.nhc.noaa.gov/text/MIATCPAT2.shtml"
    )


def test_partial_fields_and_subtropical_classification(load_fixture) -> None:
    data = parse_current_storms(
        load_fixture("mixed_basins.json"), frozenset(Basin), 0, 0
    )
    storm = data.storm("ep092026")
    assert storm is not None
    assert storm.classification_name == "Subtropical Storm"
    assert storm.pressure_hpa is None
    assert storm.movement_direction is None
    assert storm.advisory_time == datetime(2026, 8, 25, 9, tzinfo=UTC)


def test_post_tropical_and_snake_case_coordinates(load_fixture) -> None:
    data = parse_current_storms(
        load_fixture("mixed_basins.json"), frozenset(Basin), 0, 0
    )
    storm = data.storm("cp022026")
    assert storm is not None
    assert storm.classification_name == "Post-Tropical Cyclone"
    assert storm.latitude == 16.3
    assert storm.longitude == -164.1
    assert storm.links.public_advisory is None
    assert storm.advisory_time == datetime(2026, 8, 25, 9, tzinfo=UTC)


@pytest.mark.parametrize(
    "payload",
    [None, [], {}, {"activeStorms": None}, {"activeStorms": {}}],
)
def test_invalid_root_contract_raises(payload) -> None:
    with pytest.raises(NHCParseError):
        parse_current_storms(payload, frozenset(Basin), 0, 0)


def test_unknown_classification_is_preserved() -> None:
    payload = {
        "activeStorms": [
            {
                "id": "al012026",
                "name": "Alpha",
                "classification": "NEW_TYPE",
            }
        ]
    }
    storm = parse_current_storms(payload, frozenset(Basin), 0, 0).storms[0]
    assert storm.classification == "NEW_TYPE"
    assert storm.classification_name == "New Type"


def test_duplicate_storm_id_does_not_duplicate_entities() -> None:
    payload = {
        "activeStorms": [
            {"id": "al012026", "name": "First"},
            {"id": "AL012026", "name": "Updated"},
        ]
    }
    data = parse_current_storms(payload, frozenset(Basin), 0, 0)
    assert len(data.storms) == 1
    assert data.storms[0].name == "Updated"

