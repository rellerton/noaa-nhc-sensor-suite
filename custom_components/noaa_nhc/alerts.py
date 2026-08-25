"""Normalize point-filtered NWS tropical alerts."""

from __future__ import annotations

from typing import Any

from .models import AlertRecord
from .parser import _datetime, _https_url

TROPICAL_ALERT_TYPES = frozenset(
    {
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
)


class NWSAlertParseError(ValueError):
    """Raised when the root NWS alert product is not usable."""


def parse_tropical_alerts(payload: Any) -> tuple[AlertRecord, ...]:
    """Return allowlisted alerts already point-filtered by NWS."""
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        raise NWSAlertParseError("NWS response does not contain a features array")

    alerts: dict[str, AlertRecord] = {}
    for feature in payload["features"]:
        if not isinstance(feature, dict):
            continue
        properties = feature.get("properties")
        if not isinstance(properties, dict):
            continue
        event = properties.get("event")
        if event not in TROPICAL_ALERT_TYPES:
            continue
        identifier = properties.get("id") or feature.get("id")
        if not isinstance(identifier, str) or not identifier.strip():
            continue
        feature_url = feature.get("id") if isinstance(feature.get("id"), str) else None
        alerts[identifier] = AlertRecord(
            identifier=identifier,
            event=event,
            severity=(
                str(properties["severity"])
                if properties.get("severity") is not None
                else None
            ),
            effective=_datetime(properties.get("effective")),
            expires=_datetime(properties.get("expires") or properties.get("ends")),
            url=_https_url(properties.get("web")) or _https_url(feature_url),
            area=(
                str(properties["areaDesc"]).strip()
                if properties.get("areaDesc")
                else None
            ),
        )
    return tuple(
        sorted(
            alerts.values(),
            key=lambda alert: (alert.event, alert.identifier),
        )
    )
