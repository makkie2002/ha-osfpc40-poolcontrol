"""Binary sensors: pump running, filling valve (skimmer). No heater on this unit."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, entity_slug
from .coordinator import Pc40Coordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: Pc40Coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        Pc40Binary(coordinator, "pump", "pool", "Pump", BinarySensorDeviceClass.RUNNING),
        Pc40Binary(coordinator, "filling_valve", "fill", "Filling valve", BinarySensorDeviceClass.OPENING),
    ])


class Pc40Binary(CoordinatorEntity[Pc40Coordinator], BinarySensorEntity):
    def __init__(self, coordinator: Pc40Coordinator, slug: str, src: str, name: str,
                 device_class: BinarySensorDeviceClass) -> None:
        super().__init__(coordinator)
        self._slug = slug
        self._src = src
        self._attr_unique_id = entity_slug(slug)
        self.entity_id = f"binary_sensor.{entity_slug(slug)}"
        self._attr_name = name
        self._attr_device_class = device_class

    @property
    def device_info(self):
        return self.coordinator.device_info

    @property
    def is_on(self):
        snap = self.coordinator.data
        if snap is None:
            return None
        return {"pool": snap.pump_on, "fill": snap.fill_valve}[self._src]
