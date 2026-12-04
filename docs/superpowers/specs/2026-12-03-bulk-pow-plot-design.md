# Bulk powder comparison

`ullrs-secret bulk-pow-plot sites.yaml` compares modeled powder preservation for multiple locations in one PNG. See the [command guide](../../charts/bulk-pow-plot.rst) for the YAML example and option reference.

## Inputs and workflow

- List unique site names and coordinates in YAML. One registered importer serves the run; its own options and defaults apply. The command fetches weather and terrain per site, reuses the effective-temperature calculation, and does not write intermediate weather JSON.
- `start` and `end` are day offsets from each site's first observation. If omitted, the corresponding end of the available series is used. Relative output paths resolve from the YAML directory. If any site fails, the command reports its name and does not save a partial comparison.

## Chart and time labels

- Each site gets one panel in YAML order, using the single-site powder renderer. Each panel has date/time ticks and a terrain title. The figure shares one legend and model reference. It grows with the site count; ten rows are tested, not enforced as a limit.
- Horizontal positions align by actual timestamp. Tick labels use the offsets in the weather data and include those offsets when they differ. The figure title shows the importer timezone name when available, otherwise the first sample's UTC offset. JSON-based single-site charts display an offset rather than guessing a named zone.
- Compare the purple first-degradation markers. If start times differ, the chart flags that a later marker does not necessarily mean longer preservation. The model assumes fresh powder at each selected start and does not detect snowfall resets. The chart is not a route or avalanche assessment.

## Verification

Run `make test`, `make docs-check`, and `venv/bin/python -m pytest integration_test/test_bulk_pow.py`. The offline bulk test repeats the existing Heather Meadows fixture across ten rows and exercises YAML-to-PNG without live requests. The broader `ULLRS_SECRET_NO_SHOW=1 make integration_test` also runs the single-site charts with live terrain. The [checked-in bulk artifact](../../../example/integration-bulk-pow-forecast.png) illustrates the resulting layout.
