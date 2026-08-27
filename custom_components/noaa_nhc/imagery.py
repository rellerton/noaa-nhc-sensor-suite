"""On-demand discovery and bounded caching for official NHC storm graphics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlparse

from .api import NHCClient, NHCClientError
from .const import (
    IMAGE_CACHE_TTL,
    IMAGE_TYPE_CONE_WATCHES_WARNINGS,
    IMAGE_TYPE_FORECAST_CONE,
    IMAGE_TYPE_WIND_FIELD,
    MAX_IMAGE_BYTES,
)
from .models import Basin, BasinOutlook, StormRecord


class NHCImageError(ValueError):
    """Raised when an official graphic is unavailable or unsafe."""


class _AssetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        for name, value in attrs:
            if name in {"href", "src"} and isinstance(value, str):
                self.urls.append(value)


def _is_official_nhc_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname == "www.nhc.noaa.gov"


def _assets(html: str, base_url: str) -> tuple[str, ...]:
    parser = _AssetParser()
    parser.feed(html)
    return tuple(urljoin(base_url, value) for value in parser.urls)


_MODE_QUERY = {
    IMAGE_TYPE_FORECAST_CONE: "cone",
    IMAGE_TYPE_CONE_WATCHES_WARNINGS: "cone",
    IMAGE_TYPE_WIND_FIELD: "radii",
}


def discover_refresh_url(html: str, page_url: str, image_type: str) -> str:
    """Find the current timestamped refresh page from the slot graphics page."""
    expected_mode = _MODE_QUERY[image_type]
    for candidate in _assets(html, page_url):
        parsed = urlparse(candidate)
        query = parse_qs(parsed.query, keep_blank_values=True)
        if (
            parsed.path.startswith("/refresh/graphics_")
            and expected_mode in query
            and _is_official_nhc_url(candidate)
        ):
            return candidate
    raise NHCImageError(f"NHC graphics page has no {image_type} refresh link")


def discover_image_url(
    html: str, refresh_url: str, storm_id: str, image_type: str
) -> str:
    """Find a full static image tied to the stable official storm ID."""
    storm_marker = storm_id.upper()
    candidates = [
        candidate
        for candidate in _assets(html, refresh_url)
        if _is_official_nhc_url(candidate)
        and "/storm_graphics/" in urlparse(candidate).path
        and storm_marker in urlparse(candidate).path.upper()
    ]
    if image_type == IMAGE_TYPE_FORECAST_CONE:
        markers = ("_5DAY_CONE+PNG/", "_3DAY_CONE+PNG/")
        thumbnail_markers = ("_5DAY_CONE_SM+PNG/", "_3DAY_CONE_SM+PNG/")
    elif image_type == IMAGE_TYPE_CONE_WATCHES_WARNINGS:
        markers = (
            "_5DAY_WW_CONE+PNG/",
            "_5DAY_CONE_WITH_LINE_AND_WIND+PNG/",
            "_5DAY_CONE_NO_LINE_AND_WIND+PNG/",
            "_5DAY_CONE+PNG/",
            "_3DAY_CONE+PNG/",
        )
        thumbnail_markers = (
            "_5DAY_WW_CONE_SM+PNG/",
            "_5DAY_CONE_WITH_LINE_AND_WIND_SM+PNG/",
            "_5DAY_CONE_NO_LINE_AND_WIND_SM+PNG/",
            "_5DAY_CONE_SM+PNG/",
            "_3DAY_CONE_SM+PNG/",
        )
    else:
        markers = ("_CURRENT_WIND+PNG/",)
        thumbnail_markers = ("_CURRENT_WIND_SM+PNG/",)
    for marker in markers:
        for candidate in candidates:
            if marker in urlparse(candidate).path.upper():
                return candidate
    for marker in thumbnail_markers:
        for candidate in candidates:
            parsed = urlparse(candidate)
            if marker not in parsed.path.upper():
                continue
            path = parsed.path.replace("_sm+png/", "+png/")
            if path.lower().endswith("_sm.png"):
                path = f"{path[:-7]}.png"
            return parsed._replace(path=path).geturl()
    raise NHCImageError(f"NHC refresh page has no {image_type} image")


@dataclass(slots=True)
class CachedImage:
    """One bounded in-memory image cache entry."""

    content: bytes
    content_type: str
    source_page: str
    advisory_number: str | None
    fetched_at: datetime
    stale: bool = False


class NHCImageCache:
    """Resolve current official graphics lazily and retain a last-good image."""

    def __init__(self, client: NHCClient, image_type: str) -> None:
        self._client = client
        self.image_type = image_type
        self._cache: dict[str, CachedImage] = {}

    def info(self, storm_id: str) -> CachedImage | None:
        """Return cache metadata for presentation without exposing bytes."""
        return self._cache.get(storm_id)

    def prune(self, active_storm_ids: frozenset[str]) -> None:
        """Bound cache lifetime to currently active official IDs."""
        for storm_id in set(self._cache) - active_storm_ids:
            self._cache.pop(storm_id, None)

    async def async_get(self, storm: StormRecord) -> CachedImage:
        """Return a fresh image or an explicitly stale last-good image."""
        graphics_page = storm.links.forecast_graphics
        if not graphics_page or not _is_official_nhc_url(graphics_page):
            raise NHCImageError("Storm has no supported official graphics page")
        now = datetime.now(UTC)
        cached = self._cache.get(storm.storm_id)
        source_unchanged = (
            cached is not None
            and cached.source_page == graphics_page
            and cached.advisory_number == storm.advisory_number
        )
        if (
            cached is not None
            and source_unchanged
            and now - cached.fetched_at < IMAGE_CACHE_TTL
        ):
            cached.stale = False
            return cached

        try:
            graphics_html = await self._client.async_fetch_text(graphics_page)
            refresh_url = discover_refresh_url(
                graphics_html, graphics_page, self.image_type
            )
            refresh_html = await self._client.async_fetch_text(refresh_url)
            image_url = discover_image_url(
                refresh_html, refresh_url, storm.storm_id, self.image_type
            )
            content, content_type = await self._client.async_fetch_image(
                image_url, MAX_IMAGE_BYTES
            )
        except (NHCClientError, NHCImageError):
            if cached is None:
                raise
            cached.stale = True
            return cached

        result = CachedImage(
            content=content,
            content_type=content_type,
            source_page=graphics_page,
            advisory_number=storm.advisory_number,
            fetched_at=now,
        )
        self._cache[storm.storm_id] = result
        return result


class NHCOutlookImageCache:
    """Bounded per-basin cache for official seven-day outlook graphics."""

    def __init__(self, client: NHCClient) -> None:
        self._client = client
        self._cache: dict[Basin, CachedImage] = {}

    def info(self, basin: Basin) -> CachedImage | None:
        """Return cache metadata without exposing bytes."""
        return self._cache.get(basin)

    async def async_get(self, basin: Basin, outlook: BasinOutlook) -> CachedImage:
        """Return a fresh official outlook image or stale last-good content."""
        image_url = outlook.image_url
        if not image_url or not _is_official_nhc_url(image_url):
            raise NHCImageError("Basin has no supported official outlook image")
        now = datetime.now(UTC)
        cached = self._cache.get(basin)
        if (
            cached is not None
            and cached.source_page == image_url
            and now - cached.fetched_at < IMAGE_CACHE_TTL
        ):
            cached.stale = False
            return cached
        try:
            content, content_type = await self._client.async_fetch_image(
                image_url, MAX_IMAGE_BYTES
            )
        except NHCClientError:
            if cached is None:
                raise
            cached.stale = True
            return cached
        result = CachedImage(
            content=content,
            content_type=content_type,
            source_page=image_url,
            advisory_number=None,
            fetched_at=now,
        )
        self._cache[basin] = result
        return result
