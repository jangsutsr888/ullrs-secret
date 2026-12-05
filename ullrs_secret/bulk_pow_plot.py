"""Read bulk powder settings and prepare panels from registered weather data."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Callable

import yaml

from ullrs_secret.models import WeatherData
from ullrs_secret.plot_utils import prepare_effective_temp_data
from ullrs_secret.pow_plot import PowderPanel
from ullrs_secret.terrain import get_terrain_data


@dataclass(frozen=True)
class Site:
    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class BulkPowConfig:
    source: str
    options: dict
    start: float | None
    end: float | None
    output: Path
    no_show: bool
    sites: tuple[Site, ...]


def _mapping(value, label, keys=None):
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ValueError(f"{label} must be a mapping with string keys.")
    if keys is not None and (unknown := value.keys() - keys):
        raise ValueError(f"Unknown {label} field(s): {', '.join(sorted(unknown))}.")
    return value


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string.")
    return value.strip()


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{label} must be a finite number.")
    return float(value)


def load_bulk_config(path: Path) -> BulkPowConfig:
    """Validate plot settings without fetching weather or terrain."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML: {exc}") from exc
    config = _mapping(raw, "configuration", {"importer", "start", "end", "output", "no_show", "sites"})
    importer = _mapping(config.get("importer"), "importer", {"source", "options"})
    source = _text(importer.get("source"), "importer.source")
    options = _mapping(importer.get("options", {}), "importer.options")
    start = _number(config["start"], "start") if "start" in config else None
    end = _number(config["end"], "end") if "end" in config else None
    if start is not None and end is not None and end < start:
        raise ValueError("end must not be earlier than start.")
    output = path.absolute().parent / _text(config.get("output", "bulk_pow_forecast.png"), "output")
    no_show = config.get("no_show", False)
    if not isinstance(no_show, bool):
        raise ValueError("no_show must be a boolean.")

    raw_sites = config.get("sites")
    if not isinstance(raw_sites, list) or not raw_sites:
        raise ValueError("sites must be a nonempty list.")
    sites = []
    names = set()
    for i, raw_site in enumerate(raw_sites, 1):
        label = f"sites[{i}]"
        site = _mapping(raw_site, label, {"name", "lat", "lon"})
        name = _text(site.get("name"), f"{label}.name")
        if name in names:
            raise ValueError(f"Duplicate site name: {name!r}.")
        lat = _number(site.get("lat"), f"{label}.lat")
        lon = _number(site.get("lon"), f"{label}.lon")
        if not -90 <= lat <= 90:
            raise ValueError(f"{label}.lat must be between -90 and 90.")
        if not -180 <= lon <= 180:
            raise ValueError(f"{label}.lon must be between -180 and 180.")
        sites.append(Site(name, lat, lon))
        names.add(name)
    return BulkPowConfig(source, options, start, end, output, no_show, tuple(sites))


def build_powder_panels(config: BulkPowConfig, fetch_site: Callable[[Site], WeatherData]) -> list[PowderPanel]:
    panels = []
    for site in config.sites:
        try:
            weather = fetch_site(site)
            terrain = get_terrain_data(site.lat, site.lon)
            elevation, _, _, times, temps = prepare_effective_temp_data(
                weather, start_days=config.start, end_days=config.end,
                target_elevation_ft=terrain["elevation_ft"], slope_deg=terrain["slope_deg"],
                aspect_deg=terrain["aspect_deg"],
            )
            if sum(t is not None and isfinite(t) for t in temps) < 2:
                raise ValueError("Fewer than two valid effective-temperature samples in the selected window.")
            panels.append(PowderPanel(site.name, times, temps, elevation,
                                      terrain["slope_deg"], terrain["aspect_deg"]))
        except Exception as exc:
            raise ValueError(f"{site.name}: {exc}") from exc
    return panels
