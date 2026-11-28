"""HTTP client + parsers for OSF PC-40. No writes except explicit toggle()."""
from __future__ import annotations

import html as ihtml
import json
import re
from dataclasses import dataclass, field

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import aiohttp

from .const import AUTH_CODE, AUX_CODE, ECO_MANUAL_CODE, PUMP_MANUAL_CODE


def _num(text: str | None) -> float | None:
    if text is None:
        return None
    t = text.strip().replace(",", ".")
    if t in ("", "--", "--.-", "&nbsp;", "–"):
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    return float(m.group(0)) if m else None


def parse_index_jsn(payload: str) -> dict:
    d = json.loads(payload)
    modest = d.get("modest", "")
    return {
        "pool_temp": _num(d.get("wtival")),
        "setpoint": _num(d.get("wtsval")),
        "solar_temp_jsn": None if d.get("stival") in (None, "&nbsp;") else _num(d.get("stival")),
        "air_temp": _num(d.get("atival")),
        "filter_text": (d.get("flstat") or "").strip(),
        "heater_text": (d.get("hzstat") or "").strip(),
        "mode_icon": modest,
        "aux_on": True if "aux-1" in modest else (False if "aux-0" in modest else None),
        "filter_icon": d.get("fbld", ""),
        "heater_icon": d.get("hbld", ""),
        "solar_icon": d.get("sbld", ""),
    }


def parse_infos_jsn(payload: str) -> dict:
    d = json.loads(payload)
    return {
        "device": d.get("device", "PC-40.net"),
        "serial": str(d.get("devnum", "")),
        "pool_temp": _num(d.get("wtival")),
        "setpoint": _num(d.get("wtsval")),
        "air_temp": _num(d.get("atival")),
        "filter_text": (d.get("fltrst") or "").strip(),
        "heater_text": (d.get("heizst") or "").strip(),
        "auxval": str(d.get("auxval", "")),
        "aux_on": True if str(d.get("auxval", "")) == "1" else (
            False if str(d.get("auxval", "")) == "0" else None),
        "mvstat": str(d.get("mvstat", "")),
        "clock": d.get("actime", ""),
        "date": d.get("acdate", ""),
        "isodat": d.get("isodat", ""),
    }


def parse_menhand(html_text: str) -> dict:
    """Manual states from menhand.htm images. Verified live:
    0025 Filtratiepomp t-hand-0/1.gif, 0027 ECO modus eco40-0/1.gif."""
    lower = html_text.lower()
    def img_on(base: str) -> bool | None:
        if f"{base}-1.gif" in lower:
            return True
        if f"{base}-0.gif" in lower:
            return False
        return None
    return {
        "pump_manual": img_on("t-hand"),
        "eco_manual": img_on("eco40"),
        "backwash_manual": img_on("t-rck"),
    }


def parse_testindx(html_text: str) -> dict:
    """Factory I/O table (German labels, stable). Returns pump/fill/level."""
    rows = re.findall(r'<p class="menu-[lr]"[^>]*>(.*?)</p>', html_text, re.S)
    texts = [ihtml.unescape(re.sub(r"<[^>]+>", "", r)).strip() for r in rows]
    pairs = {texts[i]: texts[i + 1] for i in range(0, len(texts) - 1, 2)}
    def ein(key_sub: str) -> bool | None:
        for k, v in pairs.items():
            if key_sub.lower() in k.lower():
                if v == "EIN":
                    return True
                if v == "AUS":
                    return False
                return None
        return None
    u1 = ein("Filterpumpe U1")
    v1 = ein("Filterpumpe V1")
    w1 = ein("Filterpumpe W1")
    pump_vals = [x for x in (u1, v1, w1) if x is not None]
    return {
        "pump_u1": u1, "pump_v1": v1, "pump_w1": w1,
        "pump_on": any(pump_vals) if pump_vals else None,
        "fill_valve": ein("Magnetventil"),
        "level_min": ein("Minimum (35-37)"),
        "level_max": ein("Maximum (35-38)"),
        "dry_run": ein("Trockenlaufschutz"),
        "heater_out": ein("Heizung 230V"),
        "backwash_valve": ein("Rückspülventil"),
        "rinse_valve": ein("Klarspülventil"),
        "eco_speed": ein("ECO-Drehzahl"),
        "water_temp": _num(pairs.get("Wassertemperatur")),
        "air_temp": _num(pairs.get("Lufttemperatur")),
        "raw_pairs": pairs,
    }


def parse_about(html_text: str) -> dict:
    """Static device identity from about.htm (ver.2.7 Jul 24 2026 layout)."""
    txt = re.sub(r"\s+", " ", html_text)
    def find(pat: str) -> str:
        m = re.search(pat, txt)
        return m.group(1).strip() if m else ""
    return {
        "serial": find(r"Nr\.(\d+)"),
        "device_id": find(r"Device-ID=([A-Za-z0-9]+)"),
        "ip": find(r"(\d{1,3}(?:\.\d{1,3}){3})"),
        "mac": find(r"MAC=([0-9a-fA-F:]{17})").lower(),
        "fw_version": find(r"ver\.([\d.]+)"),
        "fw_date": find(r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2}\s+\d{4})"),
    }


@dataclass
class Pc40Snapshot:
    pool_temp: float | None = None
    air_temp: float | None = None
    solar_temp: float | None = None
    setpoint: float | None = None
    pump_on: bool | None = None
    eco_manual: bool | None = None
    heater_on: bool | None = None
    fill_valve: bool | None = None
    # AUX output (pool lights): infos.jsn auxval 1/0, fallback index.jsn modest aux-1/aux-0
    aux_on: bool | None = None
    # Skimmer level status: ok/low/high/dry run
    pool_level: str | None = None
    # Static identity from about.htm
    device_id: str = ""
    mac: str = ""
    ip: str = ""
    fw_version: str = ""
    fw_date: str = ""
    # pump mode like the old implementation: 0=off, 1=normal, 2=eco (pump in eco speed)
    pump_mode: int | None = None
    filter_text: str = ""
    heater_text: str = ""
    pump_manual: bool | None = None
    eco_manual: bool | None = None
    serial: str = ""
    device: str = "PC-40.net"
    clock: str = ""
    raw: dict = field(default_factory=dict)


def merge_snapshot(index: dict, infos: dict, menhand: dict, io: dict, about: dict | None = None) -> Pc40Snapshot:
    s = Pc40Snapshot()
    about = about or {}
    s.pool_temp = index.get("pool_temp", infos.get("pool_temp"))
    if s.pool_temp is None:
        s.pool_temp = io.get("water_temp")
    s.air_temp = index.get("air_temp", infos.get("air_temp"))
    if s.air_temp is None:
        s.air_temp = io.get("air_temp")
    s.solar_temp = index.get("solar_temp_jsn")
    s.setpoint = index.get("setpoint", infos.get("setpoint"))
    s.filter_text = infos.get("filter_text") or index.get("filter_text", "")
    s.heater_text = infos.get("heater_text") or index.get("heater_text", "")
    s.serial = infos.get("serial", "") or about.get("serial", "")
    s.device_id = about.get("device_id", "")
    s.mac = about.get("mac", "")
    s.ip = about.get("ip", "")
    s.fw_version = about.get("fw_version", "")
    s.fw_date = about.get("fw_date", "")
    s.device = infos.get("device", "PC-40.net")
    s.clock = infos.get("clock", "")
    flt = s.filter_text.lower()
    pump_by_text = True if "filtratie" in flt or "filter" in flt and "standby" not in flt else (
        False if "standby" in flt else None)
    # Dutch: Filtratiemodus=on, Standby=off
    if "filtratiemodus" in flt:
        pump_by_text = True
    elif "standby" in flt:
        pump_by_text = False
    s.pump_on = io.get("pump_on") if io.get("pump_on") is not None else pump_by_text
    s.pump_manual = menhand.get("pump_manual")
    s.eco_manual = menhand.get("eco_manual")
    # ECO is pump running in eco speed: ECO-Drehzahl (Kl.6/7) EIN -> 2,
    # running normally -> 1, else 0. Mirrors old pumpmode 0/1/2.
    eco_speed = io.get("eco_speed")
    if eco_speed:
        s.pump_mode = 2
    elif s.pump_on:
        s.pump_mode = 1
    elif s.pump_on is False:
        s.pump_mode = 0
    else:
        s.pump_mode = None
    hz = s.heater_text.lower()
    s.heater_on = True if "aan" in hz or "ein" in hz or "on" in hz else (
        False if "uit" in hz or "aus" in hz or "off" in hz else None)
    s.fill_valve = io.get("fill_valve")
    aux = infos.get("aux_on")
    if aux is None:
        aux = index.get("aux_on")
    s.aux_on = aux
    dry_run = io.get("dry_run")
    if dry_run:
        s.pool_level = "dry run"
    elif io.get("level_min"):
        s.pool_level = "low"
    elif io.get("level_max"):
        s.pool_level = "high"
    elif dry_run is False or io.get("level_min") is False or io.get("level_max") is False:
        s.pool_level = "ok"
    else:
        s.pool_level = None
    s.raw = {"index": index, "infos": infos, "menhand": menhand, "io": io.get("raw_pairs", {})}
    return s


class Pc40Api:
    def __init__(self, host: str, pin: str, session) -> None:
        self.host = host
        self.pin = pin
        self.session = session
        self._about: dict | None = None  # static identity, fetched once

    def _url(self, path: str) -> str:
        return f"http://{self.host}/{path.lstrip('/')}"

    async def _get(self, path: str) -> str:
        import aiohttp

        async with self.session.get(self._url(path), timeout=aiohttp.ClientTimeout(total=8)) as r:
            r.raise_for_status()
            return await r.text()

    async def authenticate(self) -> None:
        # IP-based user session, same as appstart.htm: GET modify?0003=PIN
        if self.pin:
            try:
                await self._get(f"modify?{AUTH_CODE}={self.pin}")
            except Exception:
                pass  # reads work even if auth endpoint changes; writes will surface errors

    async def fetch(self) -> Pc40Snapshot:
        index = parse_index_jsn(await self._get("index.jsn"))
        infos = parse_infos_jsn(await self._get("infos.jsn"))
        menhand = parse_menhand(await self._get("menhand.htm"))
        io = parse_testindx(await self._get("testindx.htm"))
        if self._about is None:
            try:
                self._about = parse_about(await self._get("about.htm"))
            except Exception:
                self._about = {}
        return merge_snapshot(index, infos, menhand, io, self._about)

    async def fast_poll(self) -> Pc40Snapshot:
        """Light burst poll after a toggle: index.jsn + menhand.htm only."""
        index = parse_index_jsn(await self._get("index.jsn"))
        menhand = parse_menhand(await self._get("menhand.htm"))
        infos: dict = {}
        io: dict = {"pump_on": None, "fill_valve": None, "eco_speed": None,
                    "water_temp": None, "air_temp": None, "raw_pairs": {}}
        return merge_snapshot(index, infos, menhand, io)

    async def toggle(self, code: str) -> None:
        import aiohttp

        if code not in (PUMP_MANUAL_CODE, ECO_MANUAL_CODE, AUX_CODE):
            raise ValueError(f"refusing unknown write code {code}")
        async with self.session.get(
            self._url(f"modify?{code}=i"), timeout=aiohttp.ClientTimeout(total=8)) as r:
            r.raise_for_status()
            await r.read()
