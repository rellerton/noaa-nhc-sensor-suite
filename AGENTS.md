# NOAA NHC Sensor Suite repository rules

## Purpose

This repository contains an independent Home Assistant custom integration for
official NOAA/NHC tropical-cyclone data and is distributed through HACS.

## Boundaries

- Keep this repository and its history independent from Home Assistant
  configuration repositories. The NOAA NHC Card is bundled here because HACS
  requires a same-author, 1:1 companion card to ship with its integration; the
  former standalone card repository is retained only for migration history.
- Never deploy to or change a contributor's production Home Assistant instance
  as part of development or validation.
- Keep releases reproducible, versioned, and suitable for HACS installation.
- Keep the card source and tests under `frontend/`; commit the reproducible
  browser build to `custom_components/noaa_nhc/www/noaa-nhc-card.js`.

## Licensing and attribution

- This project is MIT licensed and implemented independently from official
  public data contracts.
- Do not copy GPL-3.0 code from `unclvito/nhc`.
- Other community integrations may be studied for behavior and gaps. Do not
  copy code blindly; preserve all required attribution if third-party material
  is ever incorporated.
- State clearly that this project is unofficial and is not affiliated with or
  endorsed by NOAA, NHC, CPHC, NWS, or the U.S. government. Do not use their
  logos or imply official branding.

## Data and privacy

- Never commit passwords, tokens, private device identifiers, raw private
  captures, exact user coordinates, or other secrets.
- Test fixtures must be synthetic or public and contain no private location.
- Diagnostics must redact configured latitude and longitude and must not expose
  huge raw JSON, GIS, image, advisory-body, or binary payloads.
- Basin activity, storm proximity, and a point-filtered local alert are distinct
  concepts. Never present a basin-wide watch or warning as applying to the
  configured location.

## Architecture invariants

- Use one `DataUpdateCoordinator` per config entry and one fetch of each
  configured source per update cycle.
- Normalize upstream responses into typed immutable records before entities
  consume them.
- Use official storm IDs such as `al052026` for storm identity. Never use the
  temporary NHC `binNumber` slot as an entity or device identity.
- Basin selection is a non-empty multi-select option supporting at least AL,
  EP, and CP. Options changes must reload cleanly and remove deselected-basin
  entities and devices rather than leaving orphaned or duplicated entries.
- Only a successful authoritative refresh may remove inactive-storm entities.
  Upstream errors must never be interpreted as a zero-storm state.
- Keep Recorder states and attributes compact. Large imagery and geometry must
  use dedicated entities or authenticated/on-demand delivery.
- Network and parsing errors must have bounded timeouts, useful diagnostics,
  last-good recovery behavior, and honest availability/staleness semantics.

## Quality gates

- Format and lint Python with Ruff.
- Cover parsing, no-storm, single-basin, multi-basin, simultaneous storms,
  missing/partial data, classifications, timeout/error recovery, options
  migration, entity lifecycle cleanup, reload, and unload.
- Run unit/HA tests before lab validation. Run HACS and hassfest-compatible
  validation locally where practical.
- Keep the README, translations, diagnostics, tests, and release metadata in
  sync with user-visible behavior.
