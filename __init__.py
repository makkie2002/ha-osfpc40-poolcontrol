"""OSF Pool-Control 40 integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Pc40Api
from .const import CONF_HOST, CONF_PIN, DOMAIN
from .coordinator import Pc40Coordinator

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    host = entry.data[CONF_HOST]
    pin = entry.data.get(CONF_PIN, "")
    scan = entry.options.get("scan_interval", entry.data.get("scan_interval", 15))
    coordinator = Pc40Coordinator(hass, host, pin, scan)
    session = async_get_clientsession(hass)
    await Pc40Api(host, pin, session).authenticate()
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return ok
