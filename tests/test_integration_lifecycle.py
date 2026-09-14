"""End-to-end config-entry lifecycle tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

from homeassistant.components.diagnostics import REDACTED
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.noaa_nhc import async_migrate_entry
from custom_components.noaa_nhc.const import (
    CONF_BASINS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    DOMAIN,
)
from custom_components.noaa_nhc.diagnostics import async_get_config_entry_diagnostics


def _entry(*, basins: list[str] | None = None) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=DOMAIN,
        data={
            CONF_BASINS: basins or ["al", "ep", "cp"],
            CONF_LATITUDE: 28.0,
            CONF_LONGITUDE: -81.0,
        },
        version=2,
        minor_version=1,
    )


async def test_setup_unload_reload_without_duplicates(hass, load_fixture) -> None:
    """Set up all basins, unload, and reload without duplicate registry rows."""
    entry = _entry()
    entry.add_to_hass(hass)
    payload = load_fixture("mixed_basins.json")

    with (
        patch(
            "custom_components.noaa_nhc.api.NHCClient.async_fetch_current_storms",
            return_value=payload,
        ),
        patch(
            "custom_components.noaa_nhc.binary_sensor.dt_util.now",
            return_value=datetime(2026, 8, 25, 10, 0, tzinfo=UTC),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        registry = er.async_get(hass)
        original_ids = {
            item.unique_id
            for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        }
        assert len(original_ids) == 42
        assert "noaa_nhc_basin_al_active_count" in original_ids
        assert "noaa_nhc_basin_ep_active_count" in original_ids
        assert "noaa_nhc_basin_cp_active_count" in original_ids
        assert "noaa_nhc_basin_al_official_season" in original_ids
        assert "noaa_nhc_basin_ep_official_season" in original_ids
        assert "noaa_nhc_basin_cp_official_season" in original_ids
        assert "noaa_nhc_basin_al_potential_areas" in original_ids
        assert "noaa_nhc_basin_al_outlook_issued" in original_ids
        assert "noaa_nhc_storm_al052026_status" in original_ids
        assert "noaa_nhc_storm_ep092026_status" in original_ids
        assert "noaa_nhc_storm_cp022026_status" in original_ids

        status_entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, "noaa_nhc_storm_al052026_status"
        )
        assert status_entity_id is not None
        status = hass.states.get(status_entity_id)
        assert status is not None
        assert "latitude" not in status.attributes
        assert "longitude" not in status.attributes
        assert status.attributes["storm_latitude"] == 25.0
        assert status.attributes["storm_longitude"] == -70.0

        season_entity_id = registry.async_get_entity_id(
            "binary_sensor", DOMAIN, "noaa_nhc_basin_al_official_season"
        )
        assert season_entity_id is not None
        season = hass.states.get(season_entity_id)
        assert season is not None
        assert season.state == "on"
        assert season.attributes["season_start"] == "2026-06-01"
        assert season.attributes["season_end"] == "2026-11-30"
        assert season.attributes["next_transition"] == "2026-12-01"
        assert season.attributes["next_transition_type"] == "out_of_season"

        outlook_issued_entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, "noaa_nhc_basin_al_outlook_issued"
        )
        assert outlook_issued_entity_id is not None
        outlook_issued = hass.states.get(outlook_issued_entity_id)
        assert outlook_issued is not None
        assert outlook_issued.state == "2026-08-25T12:00:00+00:00"
        assert outlook_issued.attributes["source_status"] == "fresh"

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    reloaded_ids = {
        item.unique_id
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert reloaded_ids == original_ids


async def test_options_reload_removes_deselected_basins(hass, load_fixture) -> None:
    """Reloading Atlantic-only options removes Pacific entities and storms."""
    entry = _entry()
    entry.add_to_hass(hass)
    payload = load_fixture("mixed_basins.json")

    with patch(
        "custom_components.noaa_nhc.api.NHCClient.async_fetch_current_storms",
        return_value=payload,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        hass.config_entries.async_update_entry(
            entry,
            options={
                CONF_BASINS: ["al"],
                CONF_LATITUDE: 28.0,
                CONF_LONGITUDE: -81.0,
            },
        )
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    unique_ids = {
        item.unique_id
        for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    }
    assert "noaa_nhc_basin_al_active_count" in unique_ids
    assert "noaa_nhc_storm_al052026_status" in unique_ids
    assert not any("noaa_nhc_basin_ep_" in item for item in unique_ids)
    assert not any("noaa_nhc_basin_cp_" in item for item in unique_ids)
    assert not any("noaa_nhc_storm_ep" in item for item in unique_ids)
    assert not any("noaa_nhc_storm_cp" in item for item in unique_ids)


async def test_migrate_single_basin_and_location(hass) -> None:
    """Migrate the pre-release v1 single-basin entry shape."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "basin": "ep",
            "location": {"latitude": 20.0, "longitude": -120.0},
        },
        version=1,
    )
    entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, entry)
    assert entry.version == 2
    assert entry.minor_version == 1
    assert entry.data == {
        CONF_BASINS: ["ep"],
        CONF_LATITUDE: 20.0,
        CONF_LONGITUDE: -120.0,
    }


async def test_diagnostics_redact_location_and_omit_raw_payload(
    hass, load_fixture
) -> None:
    """Diagnostics expose freshness and IDs without private coordinates or JSON."""
    entry = _entry(basins=["al"])
    entry.add_to_hass(hass)
    with patch(
        "custom_components.noaa_nhc.api.NHCClient.async_fetch_current_storms",
        return_value=load_fixture("mixed_basins.json"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["entry"]["data"][CONF_LATITUDE] == REDACTED
    assert diagnostics["entry"]["data"][CONF_LONGITUDE] == REDACTED
    assert diagnostics["data"]["storm_ids"] == ["al052026"]
    assert "activeStorms" not in repr(diagnostics)
