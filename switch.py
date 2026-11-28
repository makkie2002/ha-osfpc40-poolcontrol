"""Switches: pump manual (0025) + ECO manual (0027), latched forever, greyed-out confirm."""
from __future__ import annotations

import logging

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import AUX_CODE, DOMAIN, ECO_MANUAL_CODE, PUMP_MANUAL_CODE, entity_slug
from .coordinator import Pc40Coordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: Pc40Coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        Pc40ManualSwitch(coordinator, "pump_manual", "pump_manual",
                         "Pump manual", PUMP_MANUAL_CODE),
        Pc40ManualSwitch(coordinator, "eco_manual", "eco_manual",
                         "ECO manual", ECO_MANUAL_CODE),
        Pc40ManualSwitch(coordinator, "aux", "pool_lights",
                         "Pool lights", AUX_CODE),
    ])


class Pc40ManualSwitch(CoordinatorEntity[Pc40Coordinator], SwitchEntity):
    """Greyed-out (unavailable) while the 2/5/10s burst confirms the PC-40."""

    def __init__(self, coordinator: Pc40Coordinator, key: str, slug: str, name: str, code: str) -> None:
        super().__init__(coordinator)
        self._key = key  # coordinator pending/match key (not visible in HA)
        self._code = code
        self._attr_unique_id = entity_slug(slug)
        self.entity_id = f"switch.{entity_slug(slug)}"
        self._attr_name = name

    @property
    def device_info(self):
        return self.coordinator.device_info

    @property
    def available(self) -> bool:
        # greyed-out during confirm burst; base availability from coordinator
        if self.coordinator.is_pending(self._key):
            return False
        return self.coordinator.last_update_success

    @property
    def is_on(self):
        snap = self.coordinator.data
        if snap is None:
            return None
        if self._key == "pump_manual":
            return snap.pump_manual
        if self._key == "eco_manual":
            return snap.eco_manual
        return snap.aux_on

    async def async_turn_on(self, **kwargs) -> None:
        await self._run(expect_on=True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._run(expect_on=False)

    async def _run(self, expect_on: bool) -> None:
        current = self.is_on
        # manual codes toggle (modify?0025=i): only send if change needed/unknown
        if current is expect_on:
            return
        ok = await self.coordinator.async_toggle_and_confirm(self._key, self._code, expect_on)
        if not ok:
            _LOGGER.warning("PC-40 %s did not confirm %s; keeping last confirmed state",
                            self._key, "on" if expect_on else "off")
