# Local EMS

Local, vendor-neutral Home Energy Management System for Home Assistant. Monitor quarter-hour grid import demand, monthly peak demand, energy flows and flexible devices without a separate consumption database.

**Status:** 0.5.0b9 beta; read-only device integration. This is the prepared standalone Marketplace migration candidate, not an announced release. Original source: [riederch/ha-apps @ dfb18e7c8a48](https://github.com/riederch/ha-apps/tree/dfb18e7c8a487aa0b668a44e7c5d7cfec3cd244e).

## Features

- 15-minute actual, committed and forecast import demand; remaining energy and average power budget.
- Native monthly peak demand sensor with Recorder recovery, RestoreSensor checkpoint and data-quality coverage.
- Opt-in economic demand target from exact observed monthly peaks, capped by the configured fixed demand limit (advisory only).
- Energy-flow and peak gauge Lovelace cards, local frontend assets.
- Registry of flexible consumers and wallboxes, grid/EPS safety observations and fail-closed control permission. No real device control in this version.

## Installation

Once the new repository is published and tested, add `riederch/local-ems` in Settings → Marketplace → Add from link (HA 2026.11+). For earlier HA versions use HACS custom repositories. Configure under Settings → Devices & services → Add integration → Local EMS. Use a cumulative import-only Wh/kWh sensor. Do not remove an existing Local EMS integration or its config entry to change repositories. See [migration and rollback](docs/marketplace-migration.md) before switching an existing installation.

## Documentation

- [Architecture, quarter-hour and monthly peak](docs/local-ems.md)
- [Devices and grid safety](docs/local-ems-devices.md)
- [Energy-flow card](docs/local-ems-flow.md)
- [Peak gauge](docs/local-ems-peak-gauge.md)
- [Historical decisions and evidence](custom_components/local_ems/decisions/README.md)
- [Migration / rollback](docs/marketplace-migration.md)

## License

Original local code: GPL-3.0-or-later. Embedded Power Flow Card Plus retains MIT. See [LICENSE](LICENSE), [LICENSE_SCOPE.md](LICENSE_SCOPE.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
