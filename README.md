# OSF Pool-Control 40 (HACS)

Local-polling Home Assistant integration for OSF `PC-40.net` pool controllers
(firmware ver. 2.7).

## Entities

| Entity | Description |
|---|---|
| `sensor.osfpc40_pool_temperature` | Pool water temperature (°C) |
| `sensor.osfpc40_air_temperature` | Air temperature (°C) |
| `sensor.osfpc40_solar_temperature` | Solar absorber temperature (°C; unavailable when the controller reports none) |
| `sensor.osfpc40_pump_mode` | `0` = off, `1` = normal, `2` = eco |
| `sensor.osfpc40_pool_level` | Skimmer level: `ok` / `low` / `high` / `dry run` |
| `sensor.osfpc40_device_info` | Firmware version; serial, MAC and IP as attributes |
| `binary_sensor.osfpc40_pump` | Pump running |
| `binary_sensor.osfpc40_filling_valve` | Skimmer fill valve open |
| `switch.osfpc40_pump_manual` | Pump manual override (latching) |
| `switch.osfpc40_eco_manual` | ECO speed override (latching) |
| `switch.osfpc40_pool_lights` | AUX output (pool lights) |

Device notes:

- The controller's web UI uses Dutch/German labels; the integration matches
  those internally while all entity names are English.
- The manual switches latch on the controller. After each toggle the switch
  briefly reports `unavailable` while a confirm burst (at 2/5/10 s) verifies
  the new state — no optimistic flipping.
- Backwash (code `0026`) is intentionally never triggered.

## Installation

HACS → Integrations → ⋮ → Custom repositories → add
`https://github.com/makkie2002/ha-osfpc40-poolcontrol` (category Integration)
→ Install → restart Home Assistant → Settings → Devices & Services →
Add integration → Pool-Control 40 (host, PIN, poll interval).

Manual: copy this directory to `config/custom_components/osf_pc40/` and restart.

## Configuration

- Host: controller IP (default `192.168.1.80`)
- PIN: user PIN (default `1234`)
- Scan interval: 10–300 s (default `15`)

## Development

`python3 -m unittest discover -s tests -v` — offline, no network writes.
Live-device fixtures are private and not in the repo; those cases skip
automatically.
