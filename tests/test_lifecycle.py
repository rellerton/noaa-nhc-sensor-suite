"""Tests for options-driven entity lifecycle decisions."""

from __future__ import annotations

from custom_components.noaa_nhc.lifecycle import _entity_is_desired
from custom_components.noaa_nhc.models import Basin
from custom_components.noaa_nhc.parser import parse_current_storms


def _data(load_fixture, basins):
    return parse_current_storms(
        load_fixture("mixed_basins.json"), frozenset(basins), 28.0, -81.0
    )


def test_atlantic_to_pacific_cleanup(load_fixture) -> None:
    data = _data(load_fixture, {Basin.EASTERN_PACIFIC})
    assert not _entity_is_desired("noaa_nhc_basin_al_active_count", data)
    assert _entity_is_desired("noaa_nhc_basin_ep_active_count", data)
    assert not _entity_is_desired("noaa_nhc_storm_al052026_status", data)
    assert _entity_is_desired("noaa_nhc_storm_ep092026_status", data)


def test_multi_basin_keeps_each_selected_summary(load_fixture) -> None:
    data = _data(load_fixture, {Basin.ATLANTIC, Basin.CENTRAL_PACIFIC})
    assert _entity_is_desired("noaa_nhc_basin_al_activity", data)
    assert _entity_is_desired("noaa_nhc_basin_cp_nearest_storm", data)
    assert not _entity_is_desired("noaa_nhc_basin_ep_activity", data)


def test_unrelated_unique_ids_are_not_removed(load_fixture) -> None:
    data = _data(load_fixture, {Basin.ATLANTIC})
    assert _entity_is_desired("another_integration_entity", data)

