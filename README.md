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
- Per-basin active count, activity, and nearest-storm entities.
- Stable per-storm devices and scalar entities keyed by official storm ID.
- Proper upstream failure/unavailability behavior without false all-clear
  states.
- Privacy-filtered diagnostics and dynamic entity-registry cleanup.

Location-specific NWS alerts, outlook image entities, and advanced official GIS
products are planned milestones. Basin activity is not a location-specific
watch, warning, or threat.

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
