from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner
from PIL import Image

import ullrs_secret.cli as commands
from ullrs_secret.cli import cli
from ullrs_secret.importers import get_importer
from ullrs_secret.models import WeatherData

FIXTURE = Path(__file__).resolve().parents[1] / "integration_test" / "pow_weather_data.json"


@pytest.fixture
def inputs(tmp_path):
    config = {
        "importer": {"source": "openmeteo"}, "start": 2, "end": 4,
        "output": "comparison.png", "no_show": True,
        "sites": [{"name": "North", "lat": 46.91, "lon": -121.49},
                  {"name": "South", "lat": 48.86, "lon": -121.70}],
    }
    return config, tmp_path / "sites.yaml"


def run(config, path):
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return CliRunner().invoke(cli, ["bulk-pow-plot", str(path)])


@pytest.fixture
def services(monkeypatch):
    def install(*, terrain_error=False, weather=None):
        assert "bulk-pow-plot" in cli.commands
        from ullrs_secret import bulk_pow_plot
        if weather is None:
            weather = WeatherData.from_json_file(FIXTURE)
        fetches, lookups = [], []

        def fetch(**kwargs):
            fetches.append(kwargs)
            return weather

        def terrain(lat, lon):
            lookups.append((lat, lon))
            if terrain_error:
                raise ValueError("terrain unavailable")
            return {"elevation_ft": 4904.9, "slope_deg": 35.2, "aspect_deg": 194.4}

        for source in ("openmeteo", "era5"):
            monkeypatch.setitem(get_importer(source), "fetch", fetch)
        monkeypatch.setattr(bulk_pow_plot, "get_terrain_data", terrain)
        return fetches, lookups
    return install


@pytest.mark.parametrize("options, expected", [
    ({}, ("best_match", "America/Los_Angeles")),
    ({"model": "ecmwf", "timezone": "Europe/Zurich"}, ("ecmwf", "Europe/Zurich")),
])
def test_yml_importer_options_and_output(inputs, services, options, expected, monkeypatch):
    render = commands.plot_bulk_pow_forecast
    titles = []

    def capture_title(*args, **kwargs):
        fig = render(*args, **kwargs)
        titles.extend(text.get_text() for text in fig.texts)
        return fig

    monkeypatch.setattr(commands, "plot_bulk_pow_forecast", capture_title)
    config, path = inputs
    config["importer"]["options"] = options
    fetches, lookups = services()
    result = run(config, path)
    assert result.exit_code == 0, result.output
    assert lookups == [(46.91, -121.49), (48.86, -121.70)]
    assert [(d["lat"], d["lon"]) for d in fetches] == lookups
    assert [(d["model"], d["timezone"]) for d in fetches] == [expected, expected]
    assert (f"Powder preservation comparison\n"
            f"openmeteo (model={expected[0]}) — {expected[1]}") in titles
    with Image.open(path.parent / "comparison.png") as img:
        assert img.format == "PNG"
        img.verify()


@pytest.mark.parametrize("case, message", [
    ("era5", "start-date"), ("importer_lat", "lat"), ("importer_lon", "lon"),
    ("importer_output", "output"), ("unknown", "unknown"), ("timezone", "timezone"),
    ("duplicate", "duplicate"), ("coordinate", "lat"), ("bounds", "end"),
])
def test_invalid_config_fails_before_lookup(inputs, services, case, message):
    config, path = inputs
    fetches, lookups = services()
    if case == "era5":
        config["importer"]["source"] = "era5"
    elif case.startswith("importer_") or case == "unknown":
        config["importer"]["options"] = {case.removeprefix("importer_"): 1}
    elif case == "duplicate":
        config["sites"][1]["name"] = config["sites"][0]["name"]
    elif case == "coordinate":
        config["sites"][1]["lat"] = 91
    elif case == "bounds":
        config["end"] = 1
    else:
        config["timezone"] = "UTC"
    result = run(config, path)
    assert result.exit_code != 0 and message in result.output.lower()
    assert not fetches and not lookups
    assert not (path.parent / "comparison.png").exists()


def test_malformed_yaml_fails_before_lookup(inputs, services):
    _, path = inputs
    fetches, lookups = services()
    path.write_text("importer: [", encoding="utf-8")
    result = CliRunner().invoke(cli, ["bulk-pow-plot", str(path)])
    assert result.exit_code != 0 and "yaml" in result.output.lower()
    assert not fetches and not lookups


@pytest.mark.parametrize("failure", ["terrain", "weather"])
def test_site_errors_do_not_save_chart(inputs, services, failure):
    config, path = inputs
    weather = WeatherData.from_json_file(FIXTURE)
    if failure == "weather":
        config["end"] = 2
    services(terrain_error=failure == "terrain", weather=weather)
    result = run(config, path)
    assert result.exit_code != 0 and "North" in result.output
    assert not (path.parent / "comparison.png").exists()
