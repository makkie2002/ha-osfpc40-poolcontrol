"""Config flow: host + user PIN + poll interval. Old sensor.pc40 untouched."""
from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_SCAN_INTERVAL

from .const import CONF_HOST, CONF_PIN, DEFAULT_HOST, DEFAULT_PIN, DEFAULT_SCAN_INTERVAL, DOMAIN


class Pc40ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}
        if user_input is not None:
            host = (user_input.get(CONF_HOST) or "").strip()
            if not host:
                errors[CONF_HOST] = "required"
            else:
                await self.async_set_unique_id(f"{DOMAIN}-{host}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Pool-Control 40 ({host})",
                    data={CONF_HOST: host, CONF_PIN: str(user_input.get(CONF_PIN, "")),
                          "scan_interval": int(user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))},
                )
        schema = vol.Schema({
            vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
            vol.Optional(CONF_PIN, default=DEFAULT_PIN): str,
            vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(int, vol.Range(min=10, max=300)),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
