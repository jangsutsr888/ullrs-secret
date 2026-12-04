# Bulk powder plot design

Run `ullrs-secret bulk-pow-plot sites.yaml` to compare powder degradation at several locations in one PNG. The YAML replaces the manual import → terrain → plot workflow:

```yaml
importer:
  source: openmeteo
  # options: {model: ecmwf}  # Optional importer-specific settings
start: 0
end: 3
output: bulk_pow_forecast.png
no_show: true
sites:
  - {name: Rainier North, lat: 46.90972, lon: -121.49308}
  - {name: Heather Meadows, lat: 48.85868, lon: -121.69884}
```

One registered importer serves all sites. It receives each site's coordinates and the supplied `options`, with its usual CLI defaults and validation. No intermediate weather JSON or manual terrain settings: query terrain at each requested point, then pass its slope, aspect, and elevation to the existing effective-temperature calculation. Resolve relative output paths against the YAML directory. If omitted, `start` and `end` use the full input range, `output` is `bulk_pow_forecast.png`, and `no_show` is `false`.

Keep `start` and `end` as possibly fractional day offsets from each input's first observation. Align panels by actual timestamps, not elapsed time. Keep the same tick-label time zone as `pow-plot` (currently US Pacific Time); this is a display convention, not a separate bulk setting or a restriction on site location. If plotted start times differ, note it on the figure: a later degradation timestamp does not necessarily mean longer preservation. The model assumes fresh powder at the start of each selected period and does not detect snowfall resets.

Stack the existing powder panels in YAML order. Increase the figure height with the site count; ten is a layout test case based on expected use, not a limit. Each panel shows its own date/time tick labels and a title containing only site name, elevation, slope, and aspect. Keep the temperature line, freezing line, melt/freeze shading and labels, and first-degradation marker. Include the shared legend and model explanation once at the bottom. Use the same renderer for single-site and bulk modes rather than overlaying curves or stitching rendered PNGs. Leave the existing single-site command, thresholds, and `WeatherData` JSON contract unchanged.
