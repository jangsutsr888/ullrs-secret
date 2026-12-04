"""Run the YAML-to-PNG workflow against the existing powder weather fixture."""

from pathlib import Path

import yaml
from click.testing import CliRunner
from PIL import Image

from ullrs_secret import bulk_pow_plot
from ullrs_secret.cli import cli
from ullrs_secret.importers import get_importer
from ullrs_secret.models import WeatherData


def test_bulk_pow_workflow(monkeypatch, tmp_path):
    weather = WeatherData.from_json_file(Path(__file__).with_name("pow_weather_data.json"))
    lat, lon = 48.85868, -121.69884
    terrain = {"elevation_ft": 4904.9, "slope_deg": 35.2, "aspect_deg": 194.4}
    weather_points, terrain_points = [], []

    def fetch(lat, lon, model, timezone):
        weather_points.append((lat, lon))
        return weather

    def get_terrain(lat, lon):
        terrain_points.append((lat, lon))
        return terrain

    monkeypatch.setitem(get_importer("openmeteo"), "fetch", fetch)
    monkeypatch.setattr(bulk_pow_plot, "get_terrain_data", get_terrain)
    config = tmp_path / "bulk_pow.yaml"
    config.write_text(yaml.safe_dump({
        "importer": {"source": "openmeteo"}, "start": 2, "no_show": True,
        "sites": [{"name": f"Heather Meadows {i + 1}", "lat": lat, "lon": lon} for i in range(10)],
    }), encoding="utf-8")

    result = CliRunner().invoke(cli, ["bulk-pow-plot", str(config)])
    assert result.exit_code == 0, result.output
    assert weather_points == terrain_points == [(lat, lon)] * 10
    with Image.open(tmp_path / "bulk_pow_forecast.png") as chart:
        assert chart.format == "PNG" and chart.height > 2 * chart.width
        chart.verify()
