# Release notes

This file records user-visible changes to Ullr's Secret. Add entries under
**Unreleased** during development, then move them to a dated version section
when publishing a release.

## [Unreleased]

No changes yet.

## [1.1.0] - 2026-12-04

- Add `bulk-pow-plot` to compare multiple locations from one YAML file. It
  fetches weather and terrain for each location and saves one PNG with stacked,
  time-aligned powder preservation panels and a shared legend.
- Snow charts preserve importer-provided local times rather than forcing US
  Pacific Time. Titles show the weather source and available import settings
  alongside the time zone or UTC offset.
- Document bulk comparison, its Python plotting API, and the release workflow.

## [1.0.1] - 2026-08-28

- Updated the documentation quick example to install from PyPI and added a
  dedicated feedback and issue-reporting page.

## [1.0.0] - 2026-08-28

Initial public release.

[Unreleased]: https://github.com/jangsutsr888/ullrs-secret/compare/v1.1.0...develop
[1.1.0]: https://github.com/jangsutsr888/ullrs-secret/compare/v1.0.1...v1.1.0
[1.0.1]: https://github.com/jangsutsr888/ullrs-secret/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/jangsutsr888/ullrs-secret/tree/v1.0.0
