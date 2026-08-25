# NOAA NHC Sensor Suite

An independent Home Assistant custom integration for official NOAA/NHC active
tropical-cyclone data, with configurable Atlantic, Eastern Pacific, and Central
Pacific basin coverage.

> [!WARNING]
> This is an unofficial community project. It is not affiliated with, endorsed
> by, or operated by NOAA, NHC, CPHC, NWS, or the United States government. Do
> not rely on Home Assistant or this integration for life-safety decisions.
> Always consult official forecasts and instructions from local authorities.

## Current development status

This repository is an early local implementation and has not been published.
The initial core provides:

- Non-empty multi-select basin configuration for Atlantic, Eastern Pacific,
  and Central Pacific.
- Basin selection and location changes through an options flow.
- Coordinates defaulting to the Home Assistant location with an explicit
  override.
- One efficient coordinator polling NHC CurrentStorms JSON every 30 minutes.
- Tolerant, typed normalization of upstream strings, numbers, nulls, and nested
  product links.
- Per-basin active count, activity, nearest-storm, and official seven-day
  potential-development-area count entities.
- Stable per-storm devices and scalar entities keyed by official storm ID.
- Compact coordinates remain available as `storm_latitude` and
  `storm_longitude` attributes. They deliberately avoid Home Assistant's
  reserved `latitude`/`longitude` pair so storm sensors do not appear as
  movable locations on the default Map dashboard.
- Proper upstream failure/unavailability behavior without false all-clear
  states.
- Privacy-filtered diagnostics and dynamic entity-registry cleanup.
- A compact authenticated presentation contract (`noaa_nhc/presentation`,
  contract version 1) for optional cards without entity-ID discovery.
- Point-filtered official NWS tropical watch/warning state with distinct
  `clear`, `active`, `stale`, and `unavailable` semantics.
- On-demand, bounded in-memory caching of a selected official per-storm graphic:
  forecast cone, cone with watches/warnings, or current wind field where the
  current NHC graphics page provides it.
- Compact NHC Graphical Tropical Weather Outlook risk/location summaries and
  authenticated on-demand cached basin outlook graphics, without retaining raw
  geometry or image bytes in Recorder.

Potential development areas are not active named storms and are not
location-specific watches or warnings. Basin activity and storm proximity also
do not imply a location-specific watch, warning, or threat.

## Reference location and local alerts

The initial reference location defaults to Home Assistant's configured home
location. If the integration options contain an override, that override wins
for distance, bearing, and the official NWS point-alert request. Coordinates are
sent to `api.weather.gov` only to request alerts active at that point; they are
never sent to NHC, included in the presentation contract, or exposed by
diagnostics.

The local alert allowlist is limited to the authoritative NWS alert types for
hurricane, tropical storm, storm surge, typhoon, hurricane-force wind, and
extreme wind watches/warnings. Source failure never becomes a false clear state.

## Optional Lovelace card

The backend does not require a custom card. The independent optional companion
is developed locally at
`C:\Users\ryane\Documents\Codex\lovelace-noaa-nhc-card` and requires integration
version 0.3.0 or newer. When publication is separately authorized, both project
READMEs must link to the final public repositories and include real screenshots
and HACS installation examples.

The presentation contract contains configured basin summaries, every active
official storm ID, compact facts and official links, source freshness, local
alert semantics, and short-lived signed image URLs. It intentionally omits
private coordinates, entity IDs, raw source JSON, image bytes, and GIS payloads.

## Official storm imagery

`CurrentStorms.json` supplies each storm's current `forecastGraphics.url`.
That slot-based page is used only for discovery; identity always remains the
official storm ID. On demand, the integration follows the page's current
timestamped refresh link and accepts only HTTPS images hosted by
`www.nhc.noaa.gov` whose path embeds that official storm ID. Images are capped
at 6 MiB, cached in memory for 30 minutes, never recorded as attributes, and
served through a signed authenticated endpoint. An expired cache is refreshed;
if refresh fails, a last-good image is served as explicitly stale. If no product
exists, the optional card hides the image and continues rendering the storm.

## Data source

The primary contract is the National Hurricane Center's public
[`CurrentStorms.json`](https://www.nhc.noaa.gov/CurrentStorms.json) product.
Storm identity is based on official IDs such as `al052026`, never temporary
display slots such as `AT1`.

## Development

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\ruff check .
```

The local Home Assistant lab must use the exact production Core version and is
only used after coordinating access with the main Home Assistant workstream.

## License

[MIT](LICENSE)
