"""Shared helpers for forecast and consolidation plot modules."""
import math
import logging
from bisect import bisect_right
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Sequence, Tuple

import click
import matplotlib.dates as mdates
from matplotlib.axes import Axes
from matplotlib.ticker import FuncFormatter

from ullrs_secret.core import (
    effective_temperature_f,
    get_dew_point_from_rh,
    get_rh_from_dew_point,
    pressure_at_elevation,
    wet_bulb_f,
)
from ullrs_secret.models import WeatherData

logger = logging.getLogger(__name__)

def weather_time_title(times: Sequence[datetime], *, timezone_label: Optional[str] = None,
                       varying_offsets: bool = False) -> str:
    """Return a title suffix without inferring a named zone from an offset."""
    if timezone_label:
        return f" — {timezone_label}"
    if not times or times[0].utcoffset() is None:
        return ""
    offset = times[0].strftime("%z")
    varying_offsets = varying_offsets or any(t.utcoffset() != times[0].utcoffset() for t in times)
    return f" — {'first sample: ' if varying_offsets else ''}UTC{offset[:3]}:{offset[3:]}"


def weather_provenance_title(times: Sequence[datetime], *, weather_source: Optional[str] = None,
                             timezone_label: Optional[str] = None, varying_offsets: bool = False,
                             separator: str = " — ") -> str:
    time_title = weather_time_title(times, timezone_label=timezone_label, varying_offsets=varying_offsets)
    if weather_source and weather_source != "unknown":
        return separator + weather_source + time_title
    return time_title


def format_weather_time_axis(ax: Axes, times: Sequence[datetime], *, show_offset: bool = False) -> None:
    """Locate ticks by instant and label them with offsets recorded by the importer."""
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=(0, 6, 12, 18), tz=timezone.utc))
    ax.xaxis.set_minor_locator(mdates.HourLocator(tz=timezone.utc))
    if not times:
        return

    recorded = sorted(times, key=mdates.date2num)
    positions = mdates.date2num(recorded)
    offsets = [t.utcoffset() for t in recorded]
    label_format = "%m/%d %H:%M %z" if show_offset or len(set(offsets)) > 1 else "%m/%d %H:%M"

    def label(position, _index):
        i = max(0, bisect_right(positions, position) - 1)
        offset = offsets[i]
        zone = timezone(offset) if offset is not None else timezone.utc
        return mdates.num2date(position, tz=zone).strftime(label_format)

    ax.xaxis.set_major_formatter(FuncFormatter(label))


def calculate_distance_miles(lat1, lon1, lat2, lon2):
    """Calculate the straight-line distance between two points on Earth in miles."""
    R = 3958.8  # Earth average radius in miles
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * \
        math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c


def calculate_bearing(lat1, lon1, lat2, lon2):
    """Calculate the compass bearing from point 1 to point 2."""
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    diff_lon_rad = math.radians(lon2 - lon1)
    
    x = math.sin(diff_lon_rad) * math.cos(lat2_rad)
    y = math.cos(lat1_rad) * math.sin(lat2_rad) - (math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(diff_lon_rad))
    
    initial_bearing = math.atan2(x, y)
    initial_bearing = math.degrees(initial_bearing)
    compass_bearing = (initial_bearing + 360) % 360
    
    # Convert to cardinal direction
    dirs = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']
    ix = round(compass_bearing / (360. / 16.))
    return dirs[ix % 16]


def load_weather_data(weather_data: dict):
    """Load standard weather JSON dict into a dict of parsed arrays."""
    data = weather_data

    times, temps_f, rh_values, dew_points_f, cloud_cover_pct = [], [], [], [], []
    for obs in data.get("observations", []):
        dt_obj = datetime.fromisoformat(obs["time_iso"])
        times.append(dt_obj)
        temps_f.append(obs["air_temp_f"])
        rh_values.append(obs["relative_humidity_pct"])
        dew_points_f.append(obs.get("dew_point_f"))
        cloud_cover_pct.append(obs.get("cloud_cover_pct"))

    return {
        "elevation_ft": data.get("elevation_ft", 0.0),
        "latitude": data.get("latitude"),
        "longitude": data.get("longitude"),
        "times": times,
        "temps_f": temps_f,
        "rh_values": rh_values,
        "dew_points_f": dew_points_f,
        "cloud_cover_pct": cloud_cover_pct,
    }


def find_crossings_and_segments(v_times, v_wbs, threshold=32.0):
    """Split a time series into segments at threshold crossings.

    Returns (segments, crossing_times) where each segment is a list of
    (time, value) tuples.
    """
    segments = []
    current_segment = [(v_times[0], v_wbs[0])]
    crossing_times = []

    for i in range(len(v_wbs) - 1):
        t1, w1 = v_times[i], v_wbs[i]
        t2, w2 = v_times[i + 1], v_wbs[i + 1]

        if (w1 - threshold) * (w2 - threshold) < 0:
            ratio = (threshold - w1) / (w2 - w1)
            t_cross = t1 + (t2 - t1) * ratio
            crossing_times.append(t_cross)
            current_segment.append((t_cross, threshold))
            segments.append(current_segment)
            current_segment = [(t_cross, threshold), (t2, w2)]
        else:
            current_segment.append((t2, w2))
    segments.append(current_segment)

    return segments, crossing_times


def compute_segment_integral(seg_times, seg_wbs, threshold=32.0):
    """Compute the trapezoidal integral of |value - threshold| over a segment."""
    integral = 0.0
    for i in range(len(seg_times) - 1):
        dt_hours = (seg_times[i + 1] - seg_times[i]).total_seconds() / 3600.0
        integral += 0.5 * abs((seg_wbs[i] - threshold) + (seg_wbs[i + 1] - threshold)) * dt_hours
    return integral


# ==========================================
# Helper Functions: Data Preparation
# ==========================================

def prepare_effective_temp_data(weather_data: WeatherData, start_days: Optional[float] = None, end_days: Optional[float] = None, slope_deg: float = 0.0, aspect_deg: float = 180.0, target_elevation_ft: Optional[float] = None) -> Tuple[float, float, float, List[datetime], List[Optional[float]], List[Optional[float]]]:
    """
    Load weather dataclass, optionally adjust to a new elevation, and compute temperatures.

    Returns (elevation_ft, lat, lon, f_times, effective_temps).

    :param weather_data: WeatherData object.
    :param start_days: Start day offset.
    :param end_days: End day offset.
    :param slope_deg: Slope angle.
    :param aspect_deg: Slope aspect.
    :param target_elevation_ft: Target elevation in feet.
    :return: A tuple of computed parameters and time series.
    """
    base_elevation_ft = weather_data.elevation_ft
    times, temps_f, rh_values, dew_points_f, cloud_cover_pct = weather_data.to_timeseries()
    lat = weather_data.latitude
    lon = weather_data.longitude

    if not times:
        raise click.ClickException("No valid time series data found in JSON.")

    start_date = times[0]
    if start_days is not None:
        start_date += timedelta(days=start_days)

    end_date = times[-1]
    if end_days is not None:
        end_date = times[0] + timedelta(days=end_days)

    # 1. Filter by time window
    f_times, f_temps, f_rhs, f_dew, f_cloud = [], [], [], [], []
    for t, temp, rh, dew, cloud in zip(times, temps_f, rh_values, dew_points_f, cloud_cover_pct):
        if start_date <= t <= end_date:
            f_times.append(t)
            f_temps.append(temp)
            f_rhs.append(rh)
            f_dew.append(dew)
            f_cloud.append(cloud)

    # 2. Elevation Adjustment Logic
    current_elevation_ft = base_elevation_ft
    
    if target_elevation_ft is not None and target_elevation_ft != base_elevation_ft:
        delta_h = target_elevation_ft - base_elevation_ft
        t_lapse = 3.56 / 1000.0  # Temp lapse rate: F per 1000 ft
        td_lapse = 1.0 / 1000.0  # Dew point lapse rate: F per 1000 ft
        
        for i in range(len(f_temps)):
            t_f = f_temps[i]
            rh = f_rhs[i]
            
            # Fallback: compute initial dew point if missing from JSON
            dew = f_dew[i] if f_dew[i] is not None else get_dew_point_from_rh(t_f, rh)
            
            if t_f is not None and dew is not None:
                # Linearly adjust air temp and dew point
                t1 = t_f - (t_lapse * delta_h)
                td1 = dew - (td_lapse * delta_h)
                
                # Lifting Condensation Level (LCL) cap: dew point cannot exceed air temp
                if td1 >= t1:
                    td1 = t1
                    
                # Update arrays in place
                f_temps[i] = t1
                f_dew[i] = td1
                
                # Recalculate non-linear RH based on adjusted temp and dew point
                f_rhs[i] = get_rh_from_dew_point(t1, td1)
                
        current_elevation_ft = target_elevation_ft
        logger.info(f"Data adjusted from {base_elevation_ft} ft to target elevation: {current_elevation_ft} ft.")

    # 3. Calculate local pressure at the working elevation
    p_hpa = pressure_at_elevation(current_elevation_ft)
    logger.info(f"Working Elevation: {current_elevation_ft} ft. Local pressure: {p_hpa:.2f} hPa")

    # 4. Compute wet bulb temperatures using updated temps, RH, and pressure
    adjusted_wbs = []
    for t_f, rh in zip(f_temps, f_rhs):
        if t_f is not None and rh is not None:
            t_c = (t_f - 32) * 5.0 / 9.0
            adjusted_wbs.append(wet_bulb_f(t_c, rh, p_hpa))
        else:
            adjusted_wbs.append(None)

    # 5. Compute effective temperatures with all adjusted arrays
    effective_temps = []
    for wb, t_f, dew, cloud, t in zip(adjusted_wbs, f_temps, f_dew, f_cloud, f_times):
        if wb is not None and t_f is not None and dew is not None and cloud is not None:
            effective_temps.append(
                effective_temperature_f(wb, t_f, dew, cloud, lat, lon, t,
                                        slope_deg=slope_deg, aspect_deg=aspect_deg)
            )
        else:
            effective_temps.append(None)

    return current_elevation_ft, lat, lon, f_times, effective_temps
