"""Coordinator success, failure, and recovery tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, Mock

from custom_components.noaa_nhc.api import NHCClientError
from custom_components.noaa_nhc.const import DEFAULT_IMAGE_TYPE
from custom_components.noaa_nhc.coordinator import NHCDataUpdateCoordinator
from custom_components.noaa_nhc.models import Basin, SourceStatus
from custom_components.noaa_nhc.sensor import NHCOutlookIssuedSensor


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
    client.async_fetch_point_alerts = AsyncMock(
        return_value={"type": "FeatureCollection", "features": []}
    )
    client.async_fetch_outlook = AsyncMock(
        return_value={"metadata": {}, "disturbances": {"7d": []}}
    )
    coordinator = NHCDataUpdateCoordinator(
        hass,
        entry,
        client,
        frozenset({Basin.ATLANTIC}),
        28.0,
        -81.0,
        DEFAULT_IMAGE_TYPE,
    )

    await coordinator.async_refresh()
    first_data = coordinator.data
    assert coordinator.last_update_success
    assert first_data.storm_ids == frozenset({"al052026"})

    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data.storm_ids == first_data.storm_ids
    assert coordinator.data.storm_source_status is SourceStatus.STALE

    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data.storms == ()
    assert coordinator.last_success is not None


async def test_malformed_response_is_update_failure(hass) -> None:
    entry = Mock(entry_id="test-entry")
    client = Mock()
    client.async_fetch_current_storms = AsyncMock(return_value={"wrong": []})
    client.async_fetch_point_alerts = AsyncMock(
        return_value={"type": "FeatureCollection", "features": []}
    )
    client.async_fetch_outlook = AsyncMock(
        return_value={"metadata": {}, "disturbances": {"7d": []}}
    )
    coordinator = NHCDataUpdateCoordinator(
        hass,
        entry,
        client,
        frozenset({Basin.ATLANTIC}),
        0,
        DEFAULT_IMAGE_TYPE,
        0,
    )
    await coordinator.async_refresh()
    assert not coordinator.last_update_success


async def test_alert_unavailable_active_then_stale(hass) -> None:
    entry = Mock(entry_id="test-entry")
    client = Mock()
    client.async_fetch_current_storms = AsyncMock(
        return_value={"activeStorms": []}
    )
    alert = {
        "id": "https://api.weather.gov/alerts/test",
        "properties": {
            "id": "urn:oid:test",
            "event": "Hurricane Warning",
            "severity": "Extreme",
            "effective": "2026-08-25T09:00:00Z",
            "expires": "2026-08-25T15:00:00Z",
            "areaDesc": "Synthetic test area",
        },
    }
    client.async_fetch_point_alerts = AsyncMock(
        side_effect=[
            NHCClientError("offline"),
            {"features": [alert]},
            NHCClientError("offline"),
        ]
    )
    client.async_fetch_outlook = AsyncMock(
        return_value={"metadata": {}, "disturbances": {"7d": []}}
    )
    coordinator = NHCDataUpdateCoordinator(
        hass,
        entry,
        client,
        frozenset({Basin.ATLANTIC}),
        28,
        -81,
        DEFAULT_IMAGE_TYPE,
    )

    await coordinator.async_refresh()
    assert coordinator.data.alert_source_status is SourceStatus.UNAVAILABLE
    assert coordinator.data.alerts == ()

    await coordinator.async_refresh()
    assert coordinator.data.alert_source_status is SourceStatus.FRESH
    assert coordinator.data.alerts[0].event == "Hurricane Warning"

    await coordinator.async_refresh()
    assert coordinator.data.alert_source_status is SourceStatus.STALE
    assert coordinator.data.alerts[0].event == "Hurricane Warning"


async def test_outlook_failure_retains_last_good_per_basin(hass) -> None:
    entry = Mock(entry_id="test-entry")
    client = Mock()
    client.async_fetch_current_storms = AsyncMock(return_value={"activeStorms": []})
    client.async_fetch_point_alerts = AsyncMock(return_value={"features": []})
    client.async_fetch_outlook = AsyncMock(
        side_effect=[
            {
                "metadata": {"two_issue_date_time_str": "202608251200"},
                "disturbances": {
                    "7d": [
                        {
                            "id": "1",
                            "probability": 70,
                            "risk_level": "High",
                            "details_en": {"location": "Synthetic Atlantic"},
                        }
                    ]
                },
            },
            NHCClientError("offline"),
        ]
    )
    coordinator = NHCDataUpdateCoordinator(
        hass,
        entry,
        client,
        frozenset({Basin.ATLANTIC}),
        28,
        -81,
        DEFAULT_IMAGE_TYPE,
    )

    await coordinator.async_refresh()
    assert len(coordinator.data.outlook_for(Basin.ATLANTIC).areas) == 1
    assert (
        coordinator.data.outlook_for(Basin.ATLANTIC).source_status
        is SourceStatus.FRESH
    )
    issued_sensor = NHCOutlookIssuedSensor(coordinator, Basin.ATLANTIC)
    issued_at = issued_sensor.native_value
    assert issued_at is not None
    assert issued_sensor.available

    await coordinator.async_refresh()
    outlook = coordinator.data.outlook_for(Basin.ATLANTIC)
    assert len(outlook.areas) == 1
    assert outlook.source_status is SourceStatus.STALE
    assert issued_sensor.native_value == issued_at
    assert issued_sensor.available
    assert issued_sensor.extra_state_attributes["source_status"] == "stale"
