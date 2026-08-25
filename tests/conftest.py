"""Shared test fixtures."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest


@pytest.fixture
def load_fixture():
    """Load a JSON fixture by name."""

    def _load(name: str):
        path = Path(__file__).parent / "fixtures" / name
        return json.loads(path.read_text(encoding="utf-8"))

    return _load


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow loading the integration from this repository."""
    yield


@pytest.fixture(autouse=True)
def mock_nws_point_alerts():
    """Prevent tests from transmitting fixture coordinates to NWS."""
    with patch(
        "custom_components.noaa_nhc.api.NHCClient.async_fetch_point_alerts",
        new=AsyncMock(return_value={"type": "FeatureCollection", "features": []}),
    ):
        yield


@pytest.fixture(autouse=True)
def mock_nhc_outlooks():
    """Prevent tests from polling live NHC basin outlook endpoints."""
    with patch(
        "custom_components.noaa_nhc.api.NHCClient.async_fetch_outlook",
        new=AsyncMock(
            return_value={
                "metadata": {"two_issue_date_time_str": "202608251200"},
                "disturbances": {"7d": []},
            }
        ),
    ):
        yield
