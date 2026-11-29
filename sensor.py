"""Sensors: pool/air/solar temperature, pump mode, pool level, device info (read-only)."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, entity_slug
from .coordinator import Pc40Coordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: Pc40Coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        Pc40TempSensor(coordinator, "pool_temperature", "Pool temperature"),
        Pc40TempSensor(coordinator, "air_temperature", "Air temperature"),
        Pc40TempSensor(coordinator, "solar_temperature", "Solar temperature"),
        Pc40PumpModeSensor(coordinator),
        Pc40LevelSensor(coordinator),
        Pc40DeviceInfoSensor(coordinator),
    ])


class Pc40TempSensor(CoordinatorEntity[Pc40Coordinator], SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: Pc40Coordinator, slug: str, name: str) -> None:
        super().__init__(coordinator)
        self._slug = slug
        self._attr_unique_id = entity_slug(slug)
        self.entity_id = f"sensor.{entity_slug(slug)}"
        self._attr_name = name

    @property
    def device_info(self):
        return self.coordinator.device_info

    @property
    def native_value(self):
        snap = self.coordinator.data
        if snap is None:
            return None
        if self._slug == "pool_temperature":
            return snap.pool_temp
        if self._slug == "air_temperature":
            return snap.air_temp
        return snap.solar_temp

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self.native_value is not None


class Pc40PumpModeSensor(CoordinatorEntity[Pc40Coordinator], SensorEntity):
    """Pump mode like the old implementation: 0=off, 1=normal, 2=eco speed."""

    def __init__(self, coordinator: Pc40Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = entity_slug("pump_mode")
        self.entity_id = f"sensor.{entity_slug('pump_mode')}"
        self._attr_name = "Pump mode"
        self._attr_native_unit_of_measurement = None

    @property
    def device_info(self):
        return self.coordinator.device_info

    @property
    def native_value(self):
        snap = self.coordinator.data
        return snap.pump_mode if snap else None

    @property
    def extra_state_attributes(self):
        return {"0": "off", "1": "normal", "2": "eco"}


class Pc40LevelSensor(CoordinatorEntity[Pc40Coordinator], SensorEntity):
    """Skimmer level status: ok / low / high / dry run."""

    def __init__(self, coordinator: Pc40Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = entity_slug("pool_level")
        self.entity_id = f"sensor.{entity_slug('pool_level')}"
        self._attr_name = "Pool level"

    @property
    def device_info(self):
        return self.coordinator.device_info

    @property
    def native_value(self):
        snap = self.coordinator.data
        return snap.pool_level if snap else None


class Pc40DeviceInfoSensor(CoordinatorEntity[Pc40Coordinator], SensorEntity):
    """Static device identity: serial, firmware, MAC, IP. State = firmware version."""

    def __init__(self, coordinator: Pc40Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = entity_slug("device_info")
        self.entity_id = f"sensor.{entity_slug('device_info')}"
        self._attr_name = "Device info"

    @property
    def device_info(self):
        return self.coordinator.device_info

    @property
    def native_value(self):
        snap = self.coordinator.data
        if snap is None:
            return None
        return snap.fw_version or snap.serial or None

    @property
    def extra_state_attributes(self):
        snap = self.coordinator.data
        if snap is None:
            return {}
        return {
            "serial": snap.serial,
            "device_id": snap.device_id,
            "mac_address": snap.mac,
            "ip_address": snap.ip or self.coordinator.host,
            "fw_version": snap.fw_version,
            "fw_date": snap.fw_date,
            "manufacturer": "osf",
            "model": "POOL-Control-40",
        }
