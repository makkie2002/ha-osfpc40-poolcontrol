"""Coordinator: 15s poll, fast greyed-out confirm burst after toggles."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Pc40Api, Pc40Snapshot
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN, FAST_BURST_SCHEDULE

_LOGGER = logging.getLogger(__name__)


class Pc40Coordinator(DataUpdateCoordinator[Pc40Snapshot]):
    def __init__(self, hass: HomeAssistant, host: str, pin: str, scan_interval: int = DEFAULT_SCAN_INTERVAL) -> None:
        super().__init__(
            hass, _LOGGER, name=f"{DOMAIN} {host}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.host = host
        self.pin = pin
        self.scan_interval = scan_interval
        self._pending: set[str] = set()  # switch unique_ids greyed-out
        self._api: Pc40Api | None = None

    def _api_for_session(self, session: aiohttp.ClientSession) -> Pc40Api:
        if self._api is None or self._api.session.closed:
            self._api = Pc40Api(self.host, self.pin, session)
        return self._api

    async def _async_update_data(self) -> Pc40Snapshot:
        session = async_get_clientsession(self.hass)
        api = self._api_for_session(session)
        try:
            return await api.fetch()
        except Exception as err:
            raise UpdateFailed(str(err)) from err

    def is_pending(self, key: str) -> bool:
        return key in self._pending

    @property
    def device_info(self):
        """Single shared device for all entities, enriched with about.htm identity."""
        from homeassistant.helpers.entity import DeviceInfo

        snap = self.data
        serial = (snap.serial if snap else "") or ""
        sw = (snap.fw_version if snap and snap.fw_version else "")
        if snap and snap.fw_date:
            sw = f"{sw} ({snap.fw_date})" if sw else snap.fw_date
        connections = set()
        if snap and snap.mac:
            connections.add(("mac", snap.mac))
        return DeviceInfo(
            identifiers={(DOMAIN, self.host)},
            name=f"Pool-Control 40 ({serial})" if serial else "Pool-Control 40",
            manufacturer="osf",
            model="POOL-Control-40",
            sw_version=sw or None,
            serial_number=serial or None,
            connections=connections,
            configuration_url=f"http://{self.host}",
        )

    async def async_toggle_and_confirm(self, key: str, code: str, expect_on: bool) -> bool:
        """Toggle 0025/0027, grey out via _pending, burst-poll until match or timeout."""
        session = async_get_clientsession(self.hass)
        api = self._api_for_session(session)
        self._pending.add(key)
        self.async_update_listeners()
        try:
            await api.authenticate()
            await api.toggle(code)
            # absolute poll times after toggle: +2s, +5s, +10s
            elapsed = 0
            for target in FAST_BURST_SCHEDULE:
                await asyncio.sleep(target - elapsed)
                elapsed = target
                try:
                    snap = await api.fast_poll()
                except Exception:
                    continue
                self.data = self._merge_fast(snap)
                self.async_update_listeners()
                if self._matches(snap, key, expect_on):
                    return True
            # final full refresh before giving up
            try:
                full = await api.fetch()
                self.data = full
                self.async_update_listeners()
                return self._matches(full, key, expect_on)
            except Exception:
                return False
        finally:
            self._pending.discard(key)
            self.async_update_listeners()

    def _merge_fast(self, fast: Pc40Snapshot) -> Pc40Snapshot:
        base = self.data
        if base is None:
            return fast
        # fast poll lacks io/infos: keep last fill valve + serial, update rest
        fast.fill_valve = base.fill_valve if fast.fill_valve is None else fast.fill_valve
        fast.serial = fast.serial or base.serial
        fast.device = fast.device or base.device
        if fast.pool_temp is None:
            fast.pool_temp = base.pool_temp
        if fast.air_temp is None:
            fast.air_temp = base.air_temp
        if fast.solar_temp is None:
            fast.solar_temp = base.solar_temp
        if fast.setpoint is None:
            fast.setpoint = base.setpoint
        for attr in ("fill_valve", "serial", "device", "device_id", "mac", "ip",
                     "fw_version", "fw_date", "pool_level"):
            if getattr(fast, attr, None) in (None, "") and getattr(base, attr, None) not in (None, ""):
                setattr(fast, attr, getattr(base, attr))
        return fast

    @staticmethod
    def _matches(snap: Pc40Snapshot, key: str, expect_on: bool) -> bool:
        if key == "pump_manual":
            return snap.pump_manual is expect_on or (snap.pump_manual is None and snap.pump_on is expect_on)
        if key == "eco_manual":
            # eco = pump runs in eco mode: manual flag set, ideally pump_mode 2
            if snap.eco_manual is expect_on:
                return True
            if snap.eco_manual is None and snap.pump_mode is not None:
                return (snap.pump_mode == 2) is expect_on
            return False
        if key == "aux":
            return snap.aux_on is expect_on
        return False
