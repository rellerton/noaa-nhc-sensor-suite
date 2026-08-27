"""Official NHC static-graphic discovery and cache tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.noaa_nhc.api import NHCClientError
from custom_components.noaa_nhc.const import (
    IMAGE_CACHE_TTL,
    IMAGE_TYPE_CONE_WATCHES_WARNINGS,
    IMAGE_TYPE_FORECAST_CONE,
    IMAGE_TYPE_WIND_FIELD,
)
from custom_components.noaa_nhc.imagery import (
    NHCImageCache,
    NHCImageError,
    NHCOutlookImageCache,
    discover_image_url,
    discover_refresh_url,
)
from custom_components.noaa_nhc.models import (
    Basin,
    BasinOutlook,
    ProductLinks,
    SourceStatus,
    StormRecord,
)

GRAPHICS_PAGE = "https://www.nhc.noaa.gov/graphics_ep4.shtml"
REFRESH_PAGE = (
    "https://www.nhc.noaa.gov/refresh/graphics_ep4+shtml/250842.shtml?cone"
)
IMAGE_URL = (
    "https://www.nhc.noaa.gov/storm_graphics/EP09/refresh/"
    "EP092026_5day_cone+png/250842.png"
)


def _storm(
    storm_id: str = "ep092026", graphics_page: str | None = GRAPHICS_PAGE
) -> StormRecord:
    return StormRecord(
        storm_id=storm_id,
        basin=Basin.EASTERN_PACIFIC,
        name="Synthetic",
        classification="TS",
        classification_name="Tropical Storm",
        wind_kt=45,
        pressure_hpa=998,
        latitude=20,
        longitude=-120,
        movement_direction=300,
        movement_speed_mph=10,
        advisory_time=datetime(2026, 8, 25, 9, tzinfo=UTC),
        advisory_number="008",
        distance_km=100,
        bearing_degrees=250,
        links=ProductLinks(forecast_graphics=graphics_page),
    )


def test_discovery_uses_stable_storm_id_not_bin_slot() -> None:
    main = f'<a href="{REFRESH_PAGE}">cone</a>'
    refresh = f'<img src="{IMAGE_URL}">'
    assert (
        discover_refresh_url(main, GRAPHICS_PAGE, IMAGE_TYPE_FORECAST_CONE)
        == REFRESH_PAGE
    )
    assert (
        discover_image_url(
            refresh, REFRESH_PAGE, "ep092026", IMAGE_TYPE_FORECAST_CONE
        )
        == IMAGE_URL
    )


def test_discovery_promotes_current_official_cone_thumbnail_to_full_image() -> None:
    thumbnail = (
        "https://www.nhc.noaa.gov/storm_graphics/AT04/refresh/"
        "AL042026_5day_cone_sm+png/271447_5day_cone_sm.png"
    )
    assert discover_image_url(
        f'<img src="{thumbnail}">',
        "https://www.nhc.noaa.gov/refresh/graphics_at4+shtml/271447.shtml?cone",
        "al042026",
        IMAGE_TYPE_FORECAST_CONE,
    ) == (
        "https://www.nhc.noaa.gov/storm_graphics/AT04/refresh/"
        "AL042026_5day_cone+png/271447_5day_cone.png"
    )


@pytest.mark.parametrize(
    ("image_type", "mode", "path"),
    [
        (
            IMAGE_TYPE_CONE_WATCHES_WARNINGS,
            "cone",
            "EP092026_5day_ww_cone+png/250842.png",
        ),
        (
            IMAGE_TYPE_WIND_FIELD,
            "radii",
            "EP092026_current_wind+png/250842_current_wind.png",
        ),
    ],
)
def test_optional_graphic_modes(image_type, mode, path) -> None:
    refresh_url = (
        f"https://www.nhc.noaa.gov/refresh/graphics_ep4+shtml/test.shtml?{mode}"
    )
    main = f'<a href="{refresh_url}">mode</a>'
    image_url = f"https://www.nhc.noaa.gov/storm_graphics/EP09/{path}"
    assert discover_refresh_url(main, GRAPHICS_PAGE, image_type) == refresh_url
    assert (
        discover_image_url(
            f'<img src="{image_url}">', refresh_url, "ep092026", image_type
        )
        == image_url
    )


def test_cone_watch_warning_mode_falls_back_to_operational_static_cone() -> None:
    thumbnail = (
        "https://www.nhc.noaa.gov/storm_graphics/AT04/refresh/"
        "AL042026_5day_cone_sm+png/271447_5day_cone_sm.png"
    )
    assert discover_image_url(
        f'<img src="{thumbnail}">',
        "https://www.nhc.noaa.gov/refresh/graphics_at4+shtml/271447.shtml?cone",
        "al042026",
        IMAGE_TYPE_CONE_WATCHES_WARNINGS,
    ) == (
        "https://www.nhc.noaa.gov/storm_graphics/AT04/refresh/"
        "AL042026_5day_cone+png/271447_5day_cone.png"
    )


async def test_cache_expiry_and_changed_bin_slot() -> None:
    client = Mock()
    client.async_fetch_text = AsyncMock(
        side_effect=[
            f'<a href="{REFRESH_PAGE}">cone</a>',
            f'<img src="{IMAGE_URL}">',
            '<a href="/refresh/graphics_ep1+shtml/new.shtml?cone">cone</a>',
            (
                '<img src="/storm_graphics/EP09/refresh/'
                'EP092026_5day_cone+png/new.png">'
            ),
        ]
    )
    client.async_fetch_image = AsyncMock(
        side_effect=[(b"old", "image/png"), (b"new", "image/png")]
    )
    cache = NHCImageCache(client, IMAGE_TYPE_FORECAST_CONE)

    first = await cache.async_get(_storm())
    assert first.content == b"old"
    first.fetched_at -= IMAGE_CACHE_TTL + timedelta(seconds=1)

    changed_slot = replace(
        _storm(),
        links=ProductLinks(
            forecast_graphics="https://www.nhc.noaa.gov/graphics_ep1.shtml"
        ),
    )
    second = await cache.async_get(changed_slot)
    assert second.content == b"new"
    assert client.async_fetch_image.await_count == 2


async def test_fetch_failure_returns_explicit_stale_last_good() -> None:
    client = Mock()
    client.async_fetch_text = AsyncMock(
        side_effect=[
            f'<a href="{REFRESH_PAGE}">cone</a>',
            f'<img src="{IMAGE_URL}">',
            NHCClientError("timeout"),
        ]
    )
    client.async_fetch_image = AsyncMock(return_value=(b"good", "image/png"))
    cache = NHCImageCache(client, IMAGE_TYPE_FORECAST_CONE)
    first = await cache.async_get(_storm())
    first.fetched_at -= IMAGE_CACHE_TTL + timedelta(seconds=1)

    stale = await cache.async_get(_storm())
    assert stale.content == b"good"
    assert stale.stale


async def test_missing_graphics_link_does_not_hide_storm() -> None:
    cache = NHCImageCache(Mock(), IMAGE_TYPE_FORECAST_CONE)
    with pytest.raises(NHCImageError):
        await cache.async_get(_storm(graphics_page=None))


async def test_multiple_storms_have_independent_cache_entries() -> None:
    client = Mock()
    client.async_fetch_text = AsyncMock(
        side_effect=[
            f'<a href="{REFRESH_PAGE}">cone</a>',
            f'<img src="{IMAGE_URL}">',
            '<a href="/refresh/graphics_ep5+shtml/now.shtml?cone">cone</a>',
            (
                '<img src="/storm_graphics/EP10/refresh/'
                'EP102026_5day_cone+png/now.png">'
            ),
        ]
    )
    client.async_fetch_image = AsyncMock(
        side_effect=[(b"nine", "image/png"), (b"ten", "image/png")]
    )
    cache = NHCImageCache(client, IMAGE_TYPE_FORECAST_CONE)
    await cache.async_get(_storm("ep092026"))
    await cache.async_get(
        _storm("ep102026", "https://www.nhc.noaa.gov/graphics_ep5.shtml")
    )
    assert cache.info("ep092026").content == b"nine"
    assert cache.info("ep102026").content == b"ten"


async def test_outlook_image_cache_expiry_and_last_good() -> None:
    client = Mock()
    client.async_fetch_image = AsyncMock(
        side_effect=[(b"outlook", "image/png"), NHCClientError("timeout")]
    )
    cache = NHCOutlookImageCache(client)
    outlook = BasinOutlook(
        image_url="https://www.nhc.noaa.gov/xgtwo/xgtwo_atl_7d0.png",
        source_status=SourceStatus.FRESH,
    )
    first = await cache.async_get(Basin.ATLANTIC, outlook)
    first.fetched_at -= IMAGE_CACHE_TTL + timedelta(seconds=1)
    stale = await cache.async_get(Basin.ATLANTIC, outlook)
    assert stale.content == b"outlook"
    assert stale.stale
