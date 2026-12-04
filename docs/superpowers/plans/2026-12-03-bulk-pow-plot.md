# Bulk Powder Plot Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkboxes for tracking.

**Goal:** Run the existing weather → terrain → powder workflow for multiple locations from one YAML file and save one vertically stacked PNG.

**Architecture:** Extract an axes-level renderer from `pow-plot`. Add a small YAML and workflow module; use the existing Click importer options to validate importer arguments before calling the registered fetcher in memory.

**Tech stack:** Python 3.10+, Click, Matplotlib, PyYAML, pytest.

**Spec:** [Bulk powder plot design](../specs/2026-12-03-bulk-pow-plot-design.md).

## Global constraints

- Preserve single-site CLI options, powder thresholds, and the `WeatherData` JSON contract. Time zone is importer-owned; no plot command may select or force a zone.
- Keep one aligned row per site, with visible date/time labels on every row and one shared legend and explanation below.
- Use `integration_test/pow_weather_data.json` repeatedly in tests. Do not add fixture copies or require network access for the new tests. Keep scratch files and test PNGs in the system temporary directory.

## Review focus

- Layout at the expected high end (around ten sites, not a cap): PNG height grows; titles, ticks, and footer remain visible (task 1).
- Weather starts differ: retain real timestamps and warn about unequal starts (task 1).
- A site never degrades: do not invent a degradation marker (task 1).
- Importer defaults and required options: resolve and validate them the same way as `import` (task 2).
- Invalid YAML or a failed site: report the cause clearly and do not save a partial chart (task 2).

### Prerequisite: Preserve importer time in all charts

**Files:** `ullrs_secret/models.py`, `ullrs_secret/plot_utils.py`, the three existing chart modules, `tests/test_models.py`, `tests/test_plot_time.py`, `docs/getting-started.rst`, and `docs/reference/weather-format.rst`.

- [ ] Add regressions: reading `2026-03-14T12:00:00+01:00` preserves `12:00+01:00`; all three charts label that instant `12:00` rather than `04:00`; two observations at a repeated hour with different offsets get distinguishable labels. Run the focused tests before and after the change.
- [ ] Preserve offsets in `Observation.time` and the dict loader. Share a `format_weather_time_axis(ax: Axes, times: Sequence[datetime]) -> None` helper: locate ticks on the absolute timeline and format each using the offset of the latest observation at or before that tick (first recorded offset before coverage). Include the offset when offsets vary. Replace hard-coded Pacific tick formatters and title text in the three charts. Keep elapsed-time calculations based on actual instants and update the time behavior docs. Run `venv/bin/python -m pytest tests/test_models.py tests/test_plot_time.py -q` and commit this prerequisite separately.

### 1. Reuse the single-site plot

**Files:** Modify `ullrs_secret/pow_plot.py`; add `tests/test_pow_plot.py`.

**Interface:** Keep `plot_pow_forecast(...)` unchanged. Add `PowderPanel(name, times, effective_temps, elevation_ft, slope_deg, aspect_deg)` and `plot_bulk_pow_forecast(panels: Sequence[PowderPanel]) -> Figure`.

- [ ] Write offline tests using the existing fixture and terrain constants from `integration_test/run_pow.py` (no live lookup). Freeze the existing single-site degradation instant near **2026-03-14 19:02 UTC** and its legend label. Build ten panels from the same prepared series with distinct names; assert `len(fig.axes) == 10`, all x-limits and major ticks match, each row shows time tick labels, and there is one figure-level legend and one model reference. Check rendered title/tick bounds do not overlap adjacent rows or the footer. Reuse the series below freezing to assert no purple marker. Shift a duplicate by one hour to assert its first plotted timestamp stays shifted and the figure notes the mismatch. Re-express a duplicate's timestamps at a different offset without shifting the instants; assert identical tick positions but different clock labels.
- [ ] Run `venv/bin/python -m pytest tests/test_pow_plot.py -q`; new bulk tests should fail against the existing single-site API.
- [ ] Move the curve, shading, integrals, and degradation markers into a shared private axes renderer. Keep figure layout separate. Bulk uses common absolute x-limits and tick positions, with separate formatters per row so each uses its own weather timestamps. Show date/time labels on every row. Increase figure height per site, use titles like `Heather Meadows | 4,905 ft · 35° · SSW`, and reuse the existing legend labels and reference text once. Do not add markers for absent events or extend curves beyond observed data.
- [ ] Rerun the focused tests and inspect a ten-panel PNG in the system temporary directory. Commit the renderer and tests separately from the CLI.

### 2. Wire YAML to the existing workflow

**Files:** Add `ullrs_secret/bulk_pow_plot.py` and `tests/test_bulk_pow_plot.py`; modify `ullrs_secret/cli.py` and `setup.py`. Add `docs/charts/bulk-pow-plot.rst` and link it from `docs/charts/index.rst`.

**Interfaces:** `load_bulk_config(path: Path) -> BulkPowConfig`, with the fields in the spec; `build_powder_panels(config: BulkPowConfig, fetch_site: Callable[[Site], WeatherData]) -> list[PowderPanel]`. The CLI supplies `fetch_site`, saves the returned figure, and honors `no_show`.

- [ ] Write CLI tests with `CliRunner`, a mocked importer fetch and terrain lookup, and the same integration `WeatherData` fixture returned for every site. Assert `exit_code == 0`, the output is a PNG relative to the YAML, lookup receives each site's coordinates, and Open-Meteo receives the same default `model` and `timezone` as its existing command. Test `options: {model: ecmwf, timezone: Europe/Zurich}` reaches the importer unchanged, a top-level `timezone` is rejected, and missing ERA5 dates fail without contacting any service. Assert malformed YAML, unknown options (including importer `lat`, `lon`, or `output`), duplicate names, invalid coordinates, and reversed day bounds fail before any fetch. Assert a failed lookup or fewer than two valid effective-temperature samples reports the site name and saves no new output.
- [ ] Run `venv/bin/python -m pytest tests/test_bulk_pow_plot.py -q`; expect failure because the command is not registered yet.
- [ ] Parse YAML with `yaml.safe_load` and validate the schema. In the CLI, validate keys against the selected registered Click import command, excluding `lat`, `lon`, and `output`. Use its Click context with a `default_map` of YAML options plus site coordinates to apply the existing defaults, conversions, and required-option checks. Validate importer args before any network calls; call `fetch_weather()` with the resolved params minus `output`, without invoking the JSON-writing command. In the workflow module, call `get_terrain_data()` and `prepare_effective_temp_data()` per site. Pass the terrain values as target inputs without changing the importer's grid metadata or elevation. Wrap fetch/terrain/data failures with the site name and save only after all panels are ready.
- [ ] Document the YAML example, importer options, day offsets versus plotted timestamps, and how to read the markers. Keep the existing chart index's JSON-input description scoped to single-site commands.
- [ ] Rerun the focused tests, then `make test` and `make docs-check`. Commit the CLI, tests, and docs.

### 3. Integration test

**Files:** Add `integration_test/test_bulk_pow.py`; add it to the existing `make integration_test` target.

- [ ] Write `test_bulk_pow_workflow` using the real bulk CLI, YAML parser, effective-temperature calculation, and PNG renderer. Repeat the site setup from `integration_test/run_pow.py` under ten distinct names. Stub only weather and terrain lookups: load `integration_test/pow_weather_data.json` once and return the same fixture and terrain values for each site. Write the YAML and PNG to pytest's `tmp_path`.
- [ ] Assert the command succeeds, both lookups receive every site, and the output PNG is readable. Inspect the ten-row PNG for aligned time labels, visible degradation markers, and one shared footer. No new fixture files or live requests are needed for this test.
- [ ] Run `venv/bin/python -m pytest integration_test/test_bulk_pow.py -q` for the offline bulk check. Run `ULLRS_SECRET_NO_SHOW=1 make integration_test` to also check the existing charts; those runners use live terrain. Inspect the existing single-site powder output for regressions. Commit the integration test and Makefile change.
