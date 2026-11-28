# OSF Pool-Control 40 (HACS)

Local-polling integration for `PC-40.net` ver.2.7. Old manual `sensor.pc40` is untouched; this runs side by side.

## Entities
- Sensors: pool temperature (`index.jsn wtival`), air temperature (`atival`), solar temperature (`stival`, unavailable when `&nbsp;`/no solar).
- Binary: pump on (`testindx Filterpumpe U1/V1/W1` or `flstat Filtratiemodus/Standby`), ECO pump (`menhand eco40-1.gif` or `ECO-Drehzahl`), filling valve skimmer (`Magnetventil EIN/AUS`), heater.
- Switches: pump manual `modify?0025=i` (`Filtratiepomp`), ECO manual `modify?0027=i` (`ECO modus`). `0026` backwash is never sent. Switches latch forever on the PC-40; toggles grey out (`unavailable`) during a 2/5/10s confirm burst, no optimistic flip.

## Setup
HACS custom repository → `osf_pc40`, or copy `custom_components/osf_pc40` to HA `custom_components/`. Add integration: host `192.168.42.80`, PIN `1234`, interval `15`.

## Verify
`python3 -m unittest discover -s custom_components/osf_pc40/tests -v` (no network writes).
