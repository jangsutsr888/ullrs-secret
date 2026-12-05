from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import pytest

from ullrs_secret import pow_plot
from ullrs_secret.models import WeatherData
from ullrs_secret.plot_utils import prepare_effective_temp_data

FIXTURE = Path(__file__).resolve().parents[1] / "integration_test" / "pow_weather_data.json"


@pytest.fixture
def series():
    weather = WeatherData.from_json_file(FIXTURE)
    _, _, _, times, temps = prepare_effective_temp_data(
        weather, start_days=2, slope_deg=35.2, aspect_deg=194.4, target_elevation_ft=4904.9,
    )
    return times, temps


def test_single_site_powder_marker(series):
    fig = pow_plot.plot_pow_forecast(*series, 4904.9, 48.85868, -121.69884, 35.2, 194.4)
    try:
        marker, = [line for line in fig.axes[0].lines if line.get_label() == "Powder Degraded (15 F-hrs)"]
        expected = datetime(2026, 3, 14, 19, 2, tzinfo=timezone.utc)
        assert abs(marker.get_xdata()[0] - expected) < timedelta(minutes=1)
    finally:
        plt.close(fig)


def test_ten_aligned_powder_panels(series, tmp_path):
    assert hasattr(pow_plot, "plot_bulk_pow_forecast")
    times, temps = series
    panels = [pow_plot.PowderPanel(f"Point {i}", times, temps, 4904.9, 35.2, 194.4) for i in range(10)]
    fig = pow_plot.plot_bulk_pow_forecast(panels)
    try:
        assert len(fig.axes) == 10
        fig.set_dpi(150)
        fig.canvas.draw()
        assert len(fig.legends) == 1
        assert sum("Effective Temperature Reference Manual" in text.get_text() for text in fig.texts) == 1
        renderer = fig.canvas.get_renderer()
        for i, ax in enumerate(fig.axes):
            assert ax.get_title() == f"Point {i} | 4,905 ft · 35° · SSW"
            assert ax.get_xlim() == fig.axes[0].get_xlim()
            assert list(ax.get_xticks()) == list(fig.axes[0].get_xticks())
            assert all(label.get_visible() and label.get_text() for label in ax.get_xticklabels())
            assert ax.get_xticklabels()
            if i:
                assert ax.get_tightbbox(renderer).y1 < fig.axes[i - 1].get_tightbbox(renderer).y0
        footer = fig.legends[0].get_window_extent(renderer)
        assert footer.y1 < fig.axes[-1].get_tightbbox(renderer).y0
        reference, = [text for text in fig.texts if "Effective Temperature Reference Manual" in text.get_text()]
        assert reference.get_bbox_patch().get_window_extent(renderer).y1 + .12 * fig.dpi < footer.y0
        heading, = [text for text in fig.texts if text.get_text() == "Powder preservation comparison — UTC-07:00"]
        assert all(len(label.get_text().split()) == 2 for label in fig.axes[0].get_xticklabels())
        assert heading.get_window_extent(renderer).y0 > fig.axes[0].get_tightbbox(renderer).y1 + .12 * fig.dpi
        fig.savefig(tmp_path / "comparison.png")
    finally:
        plt.close(fig)


def test_bulk_keeps_instants_and_local_labels(series):
    assert hasattr(pow_plot, "plot_bulk_pow_forecast")
    times, temps = series
    local = timezone(timedelta(hours=1))
    panels = [
        pow_plot.PowderPanel("Original", times, temps, 4904.9, 35.2, 194.4),
        pow_plot.PowderPanel("Other offset", [t.astimezone(local) for t in times], [20] * len(times), 4904.9, 35.2, 194.4),
        pow_plot.PowderPanel("Later start", [t + timedelta(hours=1) for t in times], temps, 4904.9, 35.2, 194.4),
    ]
    fig = pow_plot.plot_bulk_pow_forecast(panels)
    try:
        a, b, c = fig.axes
        tick = a.get_xticks()[1]
        assert a.xaxis.get_major_formatter()(tick) != b.xaxis.get_major_formatter()(tick)
        assert a.xaxis.get_major_formatter()(tick).endswith("-0700")
        assert b.xaxis.get_major_formatter()(tick).endswith("+0100")
        assert not any("Powder" in line.get_label() for line in b.lines)
        line, = [line for line in c.lines if line.get_label() == "Effective Temperature"]
        assert line.get_xdata()[0] == times[0] + timedelta(hours=1)
        assert any("start times differ" in text.get_text().lower() for text in fig.texts)
    finally:
        plt.close(fig)
