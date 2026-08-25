"""Coordinator success, failure, and recovery tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, Mock

from custom_components.noaa_nhc.api import NHCClientError
from custom_components.noaa_nhc.coordinator import NHCDataUpdateCoordinator
from custom_components.noaa_nhc.models import Basin


async def test_error_retains_last_good_data(hass, load_fixture) -> None:
    entry = Mock(entry_id="test-entry")
    client = Mock()
    client.async_fetch_current_storms = AsyncMock(
        side_effect=[
            load_fixture("mixed_basins.json"),
            NHCClientError("timeout"),
            {"activeStorms": []},
        ]
    )
    coordinator = NHCDataUpdateCoordinator(
        hass,
        entry,
        client,
        frozenset({Basin.ATLANTIC}),
        28.0,
        -81.0,
    )

    await coordinator.async_refresh()
    first_data = coordinator.data
    assert coordinator.last_update_success
    assert first_data.storm_ids == frozenset({"al052026"})

    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert coordinator.data is first_data

    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data.storms == ()
    assert coordinator.last_success is not None


async def test_malformed_response_is_update_failure(hass) -> None:
    entry = Mock(entry_id="test-entry")
    client = Mock()
    client.async_fetch_current_storms = AsyncMock(return_value={"wrong": []})
    coordinator = NHCDataUpdateCoordinator(
        hass,
        entry,
        client,
        frozenset({Basin.ATLANTIC}),
        0,
        0,
    )
    await coordinator.async_refresh()
    assert not coordinator.last_update_success

