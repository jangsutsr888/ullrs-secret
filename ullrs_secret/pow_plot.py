"""Read standard weather JSON, compute effective temperatures, plot and export powder snow preservation forecast."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional, Sequence

import matplotlib.figure
import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from ullrs_secret.plot_utils import (
    format_weather_time_axis,
    weather_provenance_title,
    compute_segment_integral,
    find_crossings_and_segments,
)


def _cardinal_aspect(angle: float, points: int) -> str:
    labels = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
              "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")
    labels = labels[::16 // points]
    return labels[int((angle % 360 + 180 / points) // (360 / points)) % points]


POWDER_REFERENCE = (
    f"Effective Temperature Reference Manual (Universal Radiative Model)\n"
    f"----------------------------------------------------------------------------------------------------------------------\n"
    f"  Effective Temp = Wet Bulb + Shortwave Radiative Equiv (+T) + Longwave Radiative Equiv (-T)\n"
    f"  * NOTE: This model explicitly calculates slope/aspect. Thresholds below apply universally to ANY slope.\n"
    f"----------------------------------------------------------------------------------------------------------------------\n"
    f"[Powder Preservation (Dry Snow)]\n"
    f" * Pristine Powder: Single Melt ETDH < 15 F-hrs. (Minimal energy to maintain crystal structure)\n"
    f" * Powder Recovery Check (Nightly): \n"
    f"    - Must meet EFDH > 30 F-hrs AND EFDH > 0.8 * Prev_Melt_ETDH to prevent settlement.\n"
    f" * Settlement / Getting Heavy: Single Melt ETDH >= 15 F-hrs or failed recovery. (Irreversible degradation)\n"
    f" * IMPORTANT: New snowfall acts as a 'Hard Reset'. Even if previous days had high melt integrals (e.g. 20-40 F-hrs),\n"
    f"   fresh accumulation overrides past heat debt. The 15 F-hrs timer starts fresh on the new surface layer.\n"
    f"----------------------------------------------------------------------------------------------------------------------\n"
    f"Note: ETDH = Melt Integral (T_eff > 32 F)  |  EFDH = Freeze Integral (T_eff < 32 F, absolute value)\n"
)


@dataclass(frozen=True)
class PowderPanel:
    name: str
    times: Sequence[datetime]
    effective_temps: Sequence[Optional[float]]
    elevation_ft: float
    slope_deg: float
    aspect_deg: float


def plot_pow_forecast(times: List[datetime], effective_temps: List[Optional[float]], elevation_ft: float, lat: float, lon: float,
                           slope_deg: float = 0.0, aspect_deg: float = 180.0, *,
                           weather_source: Optional[str] = None) -> matplotlib.figure.Figure:
    """
    Generate the effective temperature forecast chart with melt/freeze integral annotations for powder preservation.

    :param times: List of datetime objects for the x-axis.
    :type times: List[datetime]
    :param effective_temps: List of calculated effective temperatures.
    :type effective_temps: List[Optional[float]]
    :param elevation_ft: Target elevation in feet.
    :type elevation_ft: float
    :param lat: Latitude in degrees.
    :type lat: float
    :param lon: Longitude in degrees.
    :type lon: float
    :param slope_deg: Slope angle in degrees (0 = flat).
    :type slope_deg: float
    :param aspect_deg: Slope aspect in degrees.
    :type aspect_deg: float
    :return: A matplotlib figure object.
    :rtype: matplotlib.figure.Figure
    """
    fig, ax = plt.subplots(figsize=(20, 7))

    _draw_powder_panel(ax, times, effective_temps)
    format_weather_time_axis(ax, times)
    aspect_label = _cardinal_aspect(aspect_deg, 8)
    lat_str = f"{abs(lat):.4f}°{'N' if lat >= 0 else 'S'}" if lat is not None else "N/A"
    lon_str = f"{abs(lon):.4f}°{'W' if lon < 0 else 'E'}" if lon is not None else "N/A"

    ax.set_title(
        f"Powder Preservation Forecast - Elev: {elevation_ft} ft\n"
        f"Location: {lat_str}, {lon_str} | Slope: {slope_deg:.0f}° {aspect_label} aspect"
        f"{weather_provenance_title(times, weather_source=weather_source)}",
        fontsize=18,
    )
    plt.xticks(rotation=45, ha="right", fontsize=12)
    plt.yticks(fontsize=12)

    # Avoid duplicate labels in legend
    handles, labels = ax.get_legend_handles_labels()
    by_label = dict(zip(labels, handles))
    plt.legend(by_label.values(), by_label.keys(), fontsize=14, loc="upper left")

    plt.tight_layout()

    current_size = fig.get_size_inches()
    fig.set_size_inches(current_size[0], current_size[1] + 4)
    plt.subplots_adjust(bottom=0.45)
    ax.legend(by_label.values(), by_label.keys(), loc="upper left", bbox_to_anchor=(0, -0.2), fontsize=12, frameon=True)

    fig.text(
        0.5, 0.01, POWDER_REFERENCE, ha="center", va="bottom", fontsize=11,
        family="monospace", linespacing=1.6,
        bbox=dict(facecolor="ghostwhite", alpha=0.9, edgecolor="lightgray", boxstyle="round,pad=1"),
    )

    return fig





def _draw_powder_panel(ax: Axes, times: Sequence[datetime],
                       effective_temps: Sequence[Optional[float]]) -> None:
    """Draw the existing powder model and its first degradation marker."""
    valid_data = [(t, e) for t, e in zip(times, effective_temps) if e is not None]

    if valid_data:
        v_times = [d[0] for d in valid_data]
        v_eff = [d[1] for d in valid_data]

        segments, crossing_times = find_crossings_and_segments(v_times, v_eff)

        trans = ax.get_xaxis_transform()

        powder_degraded = False
        prev_day_etdh = None

        for seg in segments:
            if len(seg) < 2:
                continue
            seg_times = [p[0] for p in seg]
            seg_vals = [p[1] for p in seg]

            integral = compute_segment_integral(seg_times, seg_vals)

            mid_idx = len(seg) // 2
            is_melt = seg_vals[mid_idx] > 32.0
            mid_time = seg_times[0] + (seg_times[-1] - seg_times[0]) / 2

            if integral > 0.5:
                if is_melt:
                    ax.fill_between(
                        seg_times, seg_vals, 32, color="red", alpha=0.15, zorder=1
                    )
                    ax.text(
                        mid_time, 0.96, f"melting\n+{integral:.1f} F-hrs",
                        transform=trans, color="darkred", ha="center", va="top",
                        fontsize=12, fontweight="bold",
                        bbox=dict(facecolor="white", alpha=0.6, edgecolor="none", pad=2),
                        zorder=6,
                    )
                    prev_day_etdh = integral

                    if not powder_degraded:
                        cumulative_melt = 0.0
                        for i in range(len(seg_times) - 1):
                            dt_hours = (seg_times[i + 1] - seg_times[i]).total_seconds() / 3600.0
                            incr = 0.5 * ((seg_vals[i] - 32.0) + (seg_vals[i + 1] - 32.0)) * dt_hours
                            prev_cum = cumulative_melt
                            cumulative_melt += incr
                            if cumulative_melt >= 15.0:
                                frac = (15.0 - prev_cum) / incr if incr > 0 else 0
                                t_cross = seg_times[i] + (seg_times[i + 1] - seg_times[i]) * frac
                                ax.axvline(x=t_cross, color="purple", linestyle="--", linewidth=2, zorder=5, label="Powder Degraded (15 F-hrs)")
                                ax.text(t_cross, 0.5, " Powder\n Degraded", transform=ax.get_xaxis_text1_transform(0)[0], rotation=90, va='center', ha='right', color='purple', fontsize=12, fontweight='bold')
                                powder_degraded = True
                                break

                else:
                    ax.fill_between(
                        seg_times, seg_vals, 32, color="dodgerblue", alpha=0.15, zorder=1
                    )
                    ax.text(
                        mid_time, 0.04, f"freezing\n-{integral:.1f} F-hrs",
                        transform=trans, color="darkblue", ha="center", va="bottom",
                        fontsize=12, fontweight="bold",
                        bbox=dict(facecolor="white", alpha=0.6, edgecolor="none", pad=2),
                        zorder=6,
                    )

                    if not powder_degraded and prev_day_etdh is not None:
                        if integral <= 30.0 or integral <= 0.8 * prev_day_etdh:
                            # Failed recovery, mark at end of segment
                            t_cross = seg_times[-1]
                            ax.axvline(x=t_cross, color="purple", linestyle="--", linewidth=2, zorder=5, label="Powder Settled (Recovery Failed)")
                            powder_degraded = True

        for ct in crossing_times:
            ax.axvline(x=ct, color="gray", linestyle="-.", alpha=0.8, linewidth=1.5, zorder=2)

    ax.plot(times, effective_temps, marker="o", markersize=5, linestyle="-", color="teal",
            label="Effective Temperature", zorder=4)
    ax.axhline(y=32, color="red", linestyle="--", linewidth=2,
               label="Freezing Point (32°F)", zorder=5)

    ax.set_ylabel("Temperature (°F)", fontsize=14)

    ax.grid(True, which="major", axis="x", color="gray", linestyle="-", alpha=0.6)
    ax.grid(True, which="minor", axis="x", color="gray", linestyle=":", alpha=0.4)
    ax.grid(True, which="major", axis="y", color="gray", linestyle="--", alpha=0.5)

    if valid_data:
        all_vals = v_eff
        ax.set_ylim(
            bottom=min(all_vals) - 4,
            top=max(all_vals) + 4,
        )


def plot_bulk_pow_forecast(panels: Sequence[PowderPanel], *,
                           timezone_label: Optional[str] = None,
                           weather_source: Optional[str] = None) -> matplotlib.figure.Figure:
    """Stack aligned powder panels; the importer label is for the title only."""
    if not panels or any(not panel.times for panel in panels):
        raise ValueError("Each powder panel needs weather timestamps.")

    header_height = 1.1 if weather_source else .8
    figure_height = 3.1 * len(panels) + 3.0 + header_height
    fig, rows = plt.subplots(len(panels), 1, squeeze=False, figsize=(15, figure_height))
    fig.subplots_adjust(left=.085, right=.965, top=1 - header_height / figure_height,
                        bottom=3.3 / figure_height, hspace=.45)
    window_start = min(min(panel.times) for panel in panels)
    window_end = max(max(panel.times) for panel in panels)
    padding = max(timedelta(minutes=15), (window_end - window_start) * .012)
    offset_changes = len({time.utcoffset() for panel in panels for time in panel.times}) > 1
    starts_differ = len({panel.times[0] for panel in panels}) > 1
    legend = {}
    for ax, panel in zip(rows[:, 0], panels):
        _draw_powder_panel(ax, panel.times, panel.effective_temps)
        ax.set_title(f"{panel.name} | {panel.elevation_ft:,.0f} ft · "
                     f"{panel.slope_deg:.0f}° · {_cardinal_aspect(panel.aspect_deg, 16)}", fontweight="bold")
        ax.set_xlim(window_start - padding, window_end + padding)
        format_weather_time_axis(ax, panel.times, show_offset=offset_changes)
        ax.tick_params(axis="x", labelsize=9)
        for text in ax.texts:
            text.set_fontsize(9)
        handles, labels = ax.get_legend_handles_labels()
        legend.update(zip(labels, handles))

    heading = "Powder preservation comparison"
    if starts_differ:
        heading += " — site start times differ"
    heading += weather_provenance_title(
        panels[0].times, timezone_label=timezone_label, varying_offsets=offset_changes,
        weather_source=weather_source, separator="\n",
    )
    fig.suptitle(heading, y=1 - .12 / figure_height, fontsize=16)
    fig.legend(legend.values(), legend.keys(), loc="center", ncol=min(4, len(legend)),
               bbox_to_anchor=(.5, 2.75 / figure_height), fontsize=9)
    fig.text(.5, .20 / figure_height, POWDER_REFERENCE, ha="center", va="bottom",
             fontsize=8, family="monospace", linespacing=1.25,
             bbox=dict(facecolor="ghostwhite", edgecolor="lightgray", boxstyle="round,pad=.6"))
    return fig
