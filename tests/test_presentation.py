"""Versioned optional-card presentation contract tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.noaa_nhc.const import (
    CONF_BASINS,
    CONF_IMAGE_TYPE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    DEFAULT_IMAGE_TYPE,
    DOMAIN,
)


async def test_websocket_contract_is_dynamic_bounded_and_private(
    hass, hass_ws_client, load_fixture
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=DOMAIN,
        data={
            CONF_BASINS: ["al", "ep", "cp"],
            CONF_LATITUDE: 28.0,
            CONF_LONGITUDE: -81.0,
            CONF_IMAGE_TYPE: DEFAULT_IMAGE_TYPE,
        },
        version=2,
        minor_version=1,
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.noaa_nhc.api.NHCClient.async_fetch_current_storms",
        return_value=load_fixture("mixed_basins.json"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    with patch(
        "custom_components.noaa_nhc.presentation.dt_util.now",
        return_value=datetime(2026, 8, 25, 10, 0, tzinfo=UTC),
    ):
        await client.send_json_auto_id({"type": f"{DOMAIN}/presentation"})
        # The handler may run after send_json_auto_id returns. Keep its clock
        # fixed until the season data has actually been generated.
        response = await client.receive_json()
    assert response["success"]
    result = response["result"]
    assert result["contract_version"] == 1
    assert [basin["id"] for basin in result["basins"]] == ["al", "cp", "ep"]
    assert result["basins"][0]["season"] == {
        "in_season": True,
        "start": "2026-06-01",
        "end": "2026-11-30",
        "next_transition": "2026-12-01",
        "next_transition_type": "out_of_season",
    }
    assert {storm["id"] for storm in result["storms"]} == {
        "al052026",
        "ep092026",
        "cp022026",
    }
    assert result["local_alerts"]["state"] == "clear"
    assert not result["semantics"]["basin_activity_is_local_alert"]
    assert not result["semantics"]["proximity_is_local_alert"]
    assert not result["semantics"]["potential_area_is_active_storm"]
    assert result["basins"][0]["outlook"]["area_count"] == 0
    assert result["basins"][0]["outlook"]["official_url"] == (
        "https://www.nhc.noaa.gov/gtwo.php?basin=atlc&fdays=7"
    )
    assert "authSig=" in result["basins"][0]["outlook"]["image"]["url"]
    assert all(
        storm["image"] is None or "authSig=" in storm["image"]["url"]
        for storm in result["storms"]
    )
    serialized = repr(result).lower()
    assert "entity_id" not in serialized
    assert "latitude" not in serialized
    assert "longitude" not in serialized
    assert "activestorms" not in serialized
