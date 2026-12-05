``bulk-pow-plot``
=================

Compare several locations in one powder-preservation PNG. The
command looks up the weather and terrain for each coordinate, with no
intermediate weather JSON. The panels use the same model as :doc:`pow-plot`.

.. code-block:: console

   $ ullrs-secret bulk-pow-plot sites.yaml

.. code-block:: yaml

   importer:
     source: openmeteo
   start: 0
   end: 3
   output: bulk_pow_forecast.png
   no_show: true
   sites:
     - name: Rainier North
       lat: 46.90972
       lon: -121.49308
     - name: Heather Meadows
       lat: 48.85868
       lon: -121.69884

Each site needs a unique name and coordinates. Elevation, slope, and aspect
are looked up automatically. Use ``importer.options`` for options specific to
:doc:`../importers/index` (for example, ``model: ecmwf`` or
``timezone: Europe/Zurich`` for Open-Meteo). Use underscores in option names
in YAML, such as ``start_date`` and ``end_date`` for ERA5. If omitted,
importer options use the defaults of the corresponding ``import`` command.
Do not include ``lat``, ``lon``, or ``output`` in ``importer.options``.

Plot ``start`` and ``end`` are offsets in days, possibly fractional, from each
site's first observation. Omit either to use that end of the available data.
Relative ``output`` paths are relative to the YAML file. The default output
is ``bulk_pow_forecast.png``; set ``no_show: true`` to save without opening a
plot window.

Reading the comparison
----------------------

The figure heading shows the importer, its effective options, and the time
zone. For example, ``openmeteo (model=best_match) — America/Los_Angeles``
shows the default Open-Meteo settings. Site coordinates are not repeated in
the heading.

The rows are aligned by actual time, with date and time labels on every row.
Labels follow the timestamp offsets supplied by the importer. If start times
are unequal, later degradation does not necessarily mean longer preservation.
A purple line marks the first modeled degradation; no line means the model
did not mark degradation within the available window. The model assumes new
powder at the start of each window and does not detect new snowfall. These
charts describe estimated snow quality, not route or avalanche safety.

.. figure:: ../_generated/examples/integration-bulk-pow-forecast.png
   :alt: Ten aligned powder preservation panels with local time labels and one shared legend.
   :width: 100%

   Offline integration output. All ten panels reuse the Heather Meadows
   weather and terrain fixture to check alignment and layout; they do not
   represent ten distinct forecasts.
