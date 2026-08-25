"""NWS point-alert normalization tests."""

from __future__ import annotations

import pytest

from custom_components.noaa_nhc.alerts import (
    TROPICAL_ALERT_TYPES,
    NWSAlertParseError,
    parse_tropical_alerts,
)


def _feature(event: str, identifier: str = "urn:oid:test") -> dict:
    return {
        "id": "https://api.weather.gov/alerts/test",
        "properties": {
            "id": identifier,
            "event": event,
            "severity": "Severe",
            "effective": "2026-08-25T09:00:00Z",
            "expires": "2026-08-25T15:00:00Z",
            "web": "https://alerts.weather.gov/test",
            "areaDesc": "Synthetic public test area",
        },
    }


def test_authoritative_tropical_allowlist() -> None:
    expected = {
        "Extreme Wind Warning",
        "Hurricane Force Wind Warning",
        "Hurricane Force Wind Watch",
        "Hurricane Warning",
        "Hurricane Watch",
        "Storm Surge Warning",
        "Storm Surge Watch",
        "Tropical Storm Warning",
        "Tropical Storm Watch",
        "Typhoon Warning",
        "Typhoon Watch",
    }
    assert expected == TROPICAL_ALERT_TYPES
    payload = {"features": [_feature(event, event) for event in expected]}
    assert {alert.event for alert in parse_tropical_alerts(payload)} == expected


def test_non_tropical_and_partial_features_are_ignored() -> None:
    payload = {
        "features": [
            _feature("Flood Warning"),
            {"properties": {"event": "Hurricane Warning"}},
            None,
        ]
    }
    assert parse_tropical_alerts(payload) == ()


def test_alert_fields_are_compact_and_typed() -> None:
    alert = parse_tropical_alerts(
        {"features": [_feature("Storm Surge Warning")]}
    )[0]
    assert alert.event == "Storm Surge Warning"
    assert alert.effective is not None
    assert alert.expires is not None
    assert alert.url == "https://alerts.weather.gov/test"


@pytest.mark.parametrize("payload", [None, {}, {"features": None}])
def test_malformed_alert_root_fails(payload) -> None:
    with pytest.raises(NWSAlertParseError):
        parse_tropical_alerts(payload)
