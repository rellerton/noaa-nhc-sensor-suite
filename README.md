# NOAA NHC Sensor Suite

[![Tests](https://github.com/rellerton/noaa-nhc-sensor-suite/actions/workflows/tests.yml/badge.svg)](https://github.com/rellerton/noaa-nhc-sensor-suite/actions/workflows/tests.yml)
[![Hassfest](https://github.com/rellerton/noaa-nhc-sensor-suite/actions/workflows/hassfest.yml/badge.svg)](https://github.com/rellerton/noaa-nhc-sensor-suite/actions/workflows/hassfest.yml)
[![HACS](https://github.com/rellerton/noaa-nhc-sensor-suite/actions/workflows/hacs.yml/badge.svg)](https://github.com/rellerton/noaa-nhc-sensor-suite/actions/workflows/hacs.yml)
[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A comprehensive, automation-friendly Home Assistant custom integration for
official NOAA/NHC tropical-cyclone data. Select Atlantic, Eastern Pacific,
Central Pacific, or any combination, and receive stable basin summaries,
dynamic per-storm entities, official outlooks and imagery, distance/bearing,
source freshness, and point-filtered local tropical alerts.

The bundled NOAA NHC Card renders the integration dynamically without
hard-coded entity IDs. The backend integration remains fully useful without
adding the card to a dashboard.

> [!WARNING]
> This is an unofficial community project. It is not affiliated with, endorsed
> by, or operated by NOAA, NHC, CPHC, NWS, or the United States government. Do
> not rely on Home Assistant, this integration, or its optional card for
> life-safety decisions. Always consult official forecasts and instructions
> from local authorities.

## Why another hurricane integration?

The Home Assistant community already has several hurricane and NOAA projects,
and this project was created with full awareness of that ecosystem. Existing
approaches include `unclvito/nhc`, `dawg-io/noaa_it_all`, and
`aaronmayeux/ha-hurricane-tracker`, among others. They demonstrate useful ideas,
but their goals, basin models, entity structures, or maturity levels differ.

This implementation was written independently to pursue a specific combination:

- a true multi-select basin model instead of a global count or one temporary
  storm slot;
- options-flow basin changes with clean entity/device lifecycle management;
- stable official storm IDs rather than temporary NHC `binNumber` slots;
- broad scalar sensor coverage suitable for automations and Recorder;
- official NHC outlooks and graphics without storing large payloads in entity
  attributes;
- authoritative point-filtered NWS local alerts, kept separate from basin
  activity and storm proximity; and
- conservative polling, typed normalization, last-good recovery, privacy-safe
  diagnostics, and an extensive automated test matrix.

No source code was copied from those projects. In particular, the GPL-3.0
`unclvito/nhc` project was treated only as a behavioral reference.

## Highlights

- Configure one or more basins: Atlantic (`al`), Eastern Pacific (`ep`), and
  Central Pacific (`cp`).
- Add or remove basins later through the integration's options flow.
- Default distance calculations and local alerts to Home Assistant's configured
  location, with a supported coordinate override.
- Poll official sources conservatively through one coordinator every 30 minutes.
- Dynamically add and remove per-storm devices using stable official IDs.
- Retain stale last-good data on recoverable upstream failures instead of
  falsely reporting a quiet basin or safe location.
- Cache official storm and basin outlook graphics on demand; never put image
  bytes or raw GIS/JSON payloads in Recorder attributes.
- Keep storm sensors off Home Assistant's default Map while retaining compact
  `storm_latitude` and `storm_longitude` metadata.
- Expose a compact authenticated presentation contract for the optional card.
- Publish NOAA's recurring official season dates as calendar-derived basin
  metadata without adding an HTML scrape or another network request.
- Expose each basin outlook's authoritative NOAA/NHC publication time as a
  native timestamp sensor for dashboard and automation use.

## Screenshots

The bundled card can display all configured basins and every active storm:

![All-basin NOAA NHC Card](docs/screenshots/all-basins-desktop.png)

It also works as an Atlantic-only mobile card or alongside ordinary Home
Assistant cards:

![Atlantic-only mobile card](docs/screenshots/atlantic-single-card.png)

![Atlantic dashboard](docs/screenshots/atlantic-dashboard.png)

## Installation with HACS

This repository is available in the default HACS integration catalog.

Home Assistant 2026.8.0 or newer is required. The current release is fully
validated on Home Assistant 2026.10.1, with targeted compatibility coverage on
the minimum supported Home Assistant 2026.8.0 release.

1. Open HACS in Home Assistant.
2. Search for **NOAA NHC Sensor Suite** and download it.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration**, search for
   **NOAA NHC Sensor Suite**, and complete the config flow.
5. Add `custom:noaa-nhc-card` to any dashboard where the visual card is wanted.

For normal storage-mode dashboards, the integration automatically registers
and updates its bundled JavaScript resource. Users upgrading from the former
standalone card repository are migrated from its HACS resource URL without
loading two copies of the card.

[![Open your Home Assistant instance and add this repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=rellerton&repository=noaa-nhc-sensor-suite&category=integration)

### Manual installation

Copy `custom_components/noaa_nhc` into your Home Assistant configuration at
`custom_components/noaa_nhc`, restart Home Assistant, then add the integration
through **Settings → Devices & services**. YAML-mode dashboard resources must
manually register `/api/noaa_nhc/frontend/noaa-nhc-card.js` as a JavaScript
module; add or change a query string after upgrades if a browser cache needs to
be refreshed.

## Integration configuration

The initial config flow asks for:

- one or more basins;
- the reference location, defaulting to Home Assistant's configured location;
  and
- the preferred official storm graphic type.

All three settings can be changed later from **Settings → Devices & services →
NOAA NHC Sensor Suite → Configure**. Changing basin selections reloads the entry
and reconciles removed basin/storm entities without leaving duplicates or
orphans.

Supported image modes are forecast cone, cone/track with coastal watches and
warnings, and current wind field. The latter two appear only when NHC publishes
them for that storm. An unavailable optional product never hides the storm.
The cone-with-watches/warnings option uses NHC's operational static
Warnings/Cone surface and falls back to the standard operational cone asset
when NHC does not publish a separately named warning-overlay image.

## Entities provided

Entity IDs can be renamed by Home Assistant or the user. Automations should use
the actual entity IDs shown by the instance; the table describes logical
entities and stable unique-ID behavior.

### Integration-level entities

| Entity | Domain | Purpose |
| --- | --- | --- |
| Last successful update | Sensor | Diagnostic timestamp plus compact storm/alert source freshness attributes. |
| Local tropical alert status | Enum sensor | `clear`, `active`, `stale`, or `unavailable` for authoritative point-filtered alerts. |
| Local tropical watch or warning | Binary sensor | On only when at least one matching official NWS tropical alert affects the configured reference point. |

### Per configured basin

| Entity | Domain | Purpose |
| --- | --- | --- |
| Tropical activity | Binary sensor | Whether the basin currently has one or more official active storms. |
| Official hurricane season | Binary sensor | On during the basin's recurring official season, with the relevant start/end dates, next boundary, days until that boundary, and NOAA source in compact attributes. |
| Active storms | Sensor | Basin-specific active-storm count; never a global all-basin count. |
| Potential development areas | Sensor | Count of official NHC seven-day formation areas with compact probability, risk, location, issuance, and source-status attributes. |
| Outlook issued | Timestamp sensor | Official NOAA/NHC publication time for the basin's current seven-day outlook. Home Assistant renders it in each user's configured local time. |
| Nearest storm | Sensor | Name of the nearest active storm in that basin, with official ID, classification, distance, and bearing attributes. |

### Per active official storm

Each storm gets its own device keyed by the official ID, such as `al052026`.

| Entity | Unit/type | Purpose |
| --- | --- | --- |
| Status | Text sensor | Name/classification plus official ID, advisory number, compact coordinates, movement direction, and official advisory/discussion/graphics links. |
| Maximum sustained wind | Knots | HA wind-speed sensor; Home Assistant can convert it for display. |
| Central pressure | hPa | Current reported minimum central pressure. |
| Distance | km | Great-circle distance from the configured reference location. |
| Bearing | degrees | Initial bearing from the configured reference location. |
| Movement speed | mph | Current forward movement speed. |
| Advisory time | Timestamp | Current advisory issuance/validity time. |

Newly active storm devices appear automatically. Dissipated storms are removed
only after a fresh authoritative response; a failed fetch never triggers entity
cleanup.

## Local alerts and location semantics

Three ideas are deliberately separate:

1. **Basin activity** means an official storm exists somewhere in that basin.
2. **Proximity** describes distance and bearing from the configured reference
   location.
3. **Local alert** means the official NWS active-alert endpoint returned a
   matching tropical product for that exact point.

The local alert allowlist covers tropical storm, hurricane, storm surge,
typhoon, hurricane-force wind, and extreme wind watches/warnings. Source
unavailable and stale last-good results are distinct from a verified clear
result, so an upstream error never becomes a false all-clear.

Testing limitation: active, stale, unavailable, and recovery behavior is
covered with synthetic fixtures, but no live matching tropical watch or warning
was available at the configured test point during validation. A live active
local-alert case has therefore not yet been observed end to end.

An integration coordinate override wins over Home Assistant's configured home
coordinates for distance, bearing, and the NWS point request. Exact configured
coordinates are redacted from diagnostics and omitted from the presentation
contract.

## Official imagery and outlooks

Storm identity always comes from the official storm ID. Temporary NHC product
slots such as `AT1` or `EP4` are used only to discover the current product page.
When a current NHC page advertises only an official thumbnail, the integration
derives the corresponding full-size product path and still validates and
fetches it through the same bounded NOAA/NHC-only image proxy.
The integration accepts only supported HTTPS graphics hosted by
`www.nhc.noaa.gov`, caps image size at 6 MiB, caches them in memory for 30
minutes, and serves them through authenticated signed URLs.

Seven-day basin development areas come from the official NHC Graphical Tropical
Weather Outlook JSON products. Only a bounded compact summary is retained; raw
geometry, narratives, satellite payloads, and image bytes are not stored in
Recorder or diagnostics.

The per-basin **Outlook issued** timestamp comes from the publication metadata
in that same official product. It is not the time Home Assistant fetched or
cached the data, and therefore changes only when NHC publishes a new outlook.
Home Assistant stores the timestamp with its timezone and presents it in the
viewing user's local date and time. During a temporary source failure, the last
known publication time remains available with `source_status: stale`.

## Official hurricane-season calendar

The integration uses NOAA/NHC's published recurring definitions: June 1 through
November 30 for the Atlantic and Central Pacific, and May 15 through November
30 for the Eastern Pacific. These are annual month/day boundaries, so the year
is calculated automatically in Home Assistant's configured timezone. No yearly
software update or extra network request is required.

The season sensor is informational. Storms, outlooks, and alerts continue to be
processed year-round because tropical cyclones can occur outside the official
season. The definitions are sourced from the
[NHC hurricane-season glossary](https://www.nhc.noaa.gov/aboutgloss.shtml).

## Bundled Lovelace card

The responsive bundled card discovers configured basins and storms through a
versioned authenticated WebSocket contract, not entity IDs. It automatically
follows storms as they form or dissipate. The integration does not require a
dashboard card, and all automation-oriented entities remain available without
one.

Show every basin selected in the integration:

```yaml
type: custom:noaa-nhc-card
title: Tropical Cyclones
```

Show only the Atlantic while the integration continues collecting other
configured basins:

```yaml
type: custom:noaa-nhc-card
title: Atlantic Basin
basins:
  - al
wind_speed_unit: mph
distance_unit: miles
storm_image_position: bottom
```

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `type` | string | required | Must be `custom:noaa-nhc-card`. |
| `title` | string | `Tropical Cyclones` | Card heading. |
| `basins` | list | all configured basins | Non-empty subset of `al`, `ep`, and `cp`. |
| `show_images` | boolean | `true` | Show available official per-storm graphics. |
| `show_outlook_images` | boolean | `true` | Show official seven-day basin outlook graphics, including zero-potential outlooks. |
| `show_local_alerts` | boolean | `true` | Show point-filtered local tropical alert status. |
| `storm_image_position` | string | `bottom` | Place storm graphics at `top` or `bottom`. |
| `wind_speed_unit` | string | `knots` | Display wind as `knots` or `mph`. |
| `distance_unit` | string | `km` | Display distance as `km` or `miles`. |
| `refresh_seconds` | integer | `60` | Presentation refresh interval; values below 15 are clamped. |

The card shows official season status, basin outlooks and publication time,
potential-development areas, every active official storm, source freshness,
point-filtered local alerts, and optional authenticated NHC graphics. Basin
activity, proximity, and an alert affecting the configured point remain
separate concepts.

## Diagnostics and privacy

Downloaded diagnostics include source status, timestamps, configured basin IDs,
storm IDs, and compact counts. They exclude exact configured coordinates,
credentials, raw NOAA/NWS responses, alert bodies, GIS geometry, and images.

The integration sends the configured point only to the official NWS point-alert
endpoint. NHC storm and outlook requests do not receive the user's coordinates.

## Troubleshooting

- **Integration does not appear after HACS download:** restart Home Assistant,
  clear the browser cache if needed, and verify the directory is
  `custom_components/noaa_nhc`.
- **Custom element does not exist:** restart Home Assistant after installation,
  verify the dashboard resource points to `/api/noaa_nhc/frontend/`, then
  hard-refresh the browser.
- **Data is stale:** inspect the Last successful update and source-status
  attributes. Stale data is retained intentionally during a recoverable outage.
- **Image is missing:** NHC does not publish every graphic mode for every storm
  or advisory. Change the image option or use the official links on the status
  sensor.
- **No local alert while a basin is active:** basin activity is not a local
  warning. The binary sensor uses only alerts affecting the configured point.
- **Storms do not appear on Map:** this is intentional. Coordinates use
  `storm_latitude`/`storm_longitude` to avoid turning ordinary sensors into map
  markers.

## Removal

Remove every `custom:noaa-nhc-card` instance from dashboards, remove the
integration entry from **Settings → Devices & services**, then remove the
repository through HACS. Restart Home Assistant after HACS removes the custom
component. The automatically registered card resource is harmless while the
integration is installed; a stale manual resource may be removed from
**Settings → Dashboards → Resources** after uninstalling.

## Official data sources

- [NHC CurrentStorms JSON](https://www.nhc.noaa.gov/CurrentStorms.json)
- [NHC GIS products](https://www.nhc.noaa.gov/gis/)
- [NHC Graphical Tropical Weather Outlook](https://www.nhc.noaa.gov/gtwo.php)
- [NHC hurricane-season definitions](https://www.nhc.noaa.gov/aboutgloss.shtml)
- [NWS active alerts API](https://api.weather.gov/alerts/active)

## Development

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
.\.venv\Scripts\ruff check .
.\.venv\Scripts\python -m pytest
```

The automated suite covers quiet/single/multi-basin states, simultaneous
storms, partial fields, classifications, source failures and recovery,
configuration/options migration, dynamic entity cleanup, local alerts,
presentation privacy, image caching, and reload/unload behavior.

The bundled frontend is built and tested separately:

```powershell
cd frontend
npm ci
npm run check
npm test
npm run build
npm audit
```

The reproducible Vite build writes the minified card directly to
`custom_components/noaa_nhc/www/noaa-nhc-card.js` without a source map.

## License

[MIT](LICENSE)

The integration icon includes the Apache-2.0-licensed Material Design Icons
`weather-hurricane` glyph; see [third-party notices](docs/THIRD_PARTY_NOTICES.md).
