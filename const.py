"""Constants for OSF Pool-Control 40."""
DOMAIN = "osf_pc40"
DEFAULT_HOST = "192.168.42.80"
DEFAULT_PIN = "1234"
DEFAULT_SCAN_INTERVAL = 15
FAST_BURST_SCHEDULE = (2, 5, 10)

CONF_HOST = "host"
CONF_PIN = "pin"

# Entity prefix as shown in HA: sensor.osfpc40_pool_temperature, etc.
ENTITY_ID_PREFIX = "osfpc40"
def entity_slug(key: str) -> str:
    """HA entity slug for a sensor/binary/switch key, e.g. pool_temperature."""
    return f"{ENTITY_ID_PREFIX}_{key}"


# firmware modify codes (verified live 2026-10-17, Dutch UI, ver.2.7):
# menhand.htm: 0025=Filtratiepomp, 0027=ECO modus, 0026=Terugspoelen (NOT exposed)
# index.htm modest: 0088=AUX output toggle (pool lights, aux-0/aux-1.gif, auxval 0/1)
PUMP_MANUAL_CODE = "0025"
ECO_MANUAL_CODE = "0027"
AUX_CODE = "0088"
AUTH_CODE = "0003"
