from datetime import datetime, timedelta

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pytest

from ullrs_secret.consolidation_plot import plot_d_total_curve
from ullrs_secret.corn_plot import plot_corn_forecast
from ullrs_secret.models import Observation
from ullrs_secret.pow_plot import plot_pow_forecast


def test_observation_keeps_imported_offset():
    obs = Observation("2026-03-14T12:00:00+01:00", 30, 80, 25, 50)
    assert obs.time.isoformat() == obs.time_iso


@pytest.mark.parametrize("plot", [plot_pow_forecast, plot_corn_forecast, plot_d_total_curve])
def test_chart_labels_imported_clock_time(plot):
    first = datetime.fromisoformat("2026-03-14T12:00:00+01:00")
    times = [first + timedelta(hours=i) for i in range(12)]
    fig = plot(times, [27.0] * len(times), 4500, lat=46, lon=-121, weather_source="nws")
    try:
        assert fig.axes[0].xaxis.get_major_formatter()(mdates.date2num(first)) == "03/14 12:00"
        assert "nws — UTC+01:00" in fig.axes[0].get_title()
    finally:
        plt.close(fig)


def test_repeated_clock_hour_has_distinct_labels():
    times = [datetime.fromisoformat(t) for t in (
        "2026-11-01T01:00:00-07:00", "2026-11-01T01:00:00-08:00",
    )]
    fig = plot_pow_forecast(times, [27.0, 28.0], 4500, 46, -121)
    try:
        assert "first sample: UTC-07:00" in fig.axes[0].get_title()
        formatter = fig.axes[0].xaxis.get_major_formatter()
        assert [formatter(mdates.date2num(t)) for t in times] == [
            "11/01 01:00 -0700", "11/01 01:00 -0800",
        ]
    finally:
        plt.close(fig)
