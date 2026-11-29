"""Unit tests for osf_pc40 parsers (no HA, no network writes).

Run from workspace root:
  python3 -m unittest discover -s custom_components/osf_pc40/tests -v
"""
import sys
import types
import unittest
from pathlib import Path

COMP = Path(__file__).resolve().parents[1]
LIVE = Path.home() / "opencode-projects/temp/reverse-engineer/pc40_live_2026-10-17"


def _load_api():
    const_src = (COMP / "const.py").read_text()
    const_mod = types.ModuleType("const")
    const_mod.__dict__["__name__"] = "const"
    sys.modules["const"] = const_mod
    exec(compile(const_src, str(COMP / "const.py"), "exec"), const_mod.__dict__)
    api_src = (COMP / "api.py").read_text().replace("from .const import", "from const import")
    api_mod = types.ModuleType("pc40api")
    api_mod.__dict__["__name__"] = "pc40api"
    sys.modules["pc40api"] = api_mod
    exec(compile(api_src, str(COMP / "api.py"), "exec"), api_mod.__dict__)
    return api_mod


api = _load_api()
parse_index_jsn = api.parse_index_jsn
parse_infos_jsn = api.parse_infos_jsn
parse_menhand = api.parse_menhand
parse_testindx = api.parse_testindx
merge_snapshot = api.merge_snapshot


def _read(name: str) -> str:
    p = LIVE / name
    if p.is_file():
        return p.read_text(encoding="utf-8", errors="replace")
    q = Path("/tmp/pc40_live") / name
    if q.is_file():
        return q.read_text(encoding="utf-8", errors="replace")
    raise unittest.SkipTest(f"live fixture {name} not present (private, not in repo)")


class TestLiveSnapshot(unittest.TestCase):
    def test_index_jsn_pool_air(self):
        d = parse_index_jsn(_read("index.jsn"))
        self.assertAlmostEqual(d["pool_temp"], 17.1, places=1)
        self.assertAlmostEqual(d["air_temp"], 16.6, places=1)
        self.assertEqual(d["filter_text"], "Standby")
        # live fixture has no solar: stival=&nbsp; -> None
        self.assertIsNone(d["solar_temp_jsn"])

    def test_index_jsn_solar_temp(self):
        import json

        payload = json.dumps({"wtival": "17.1", "wtsval": "2.0", "stival": "23,5",
                              "atival": "16.6", "flstat": "Standby", "hzstat": "x",
                              "modest": "", "fbld": "", "hbld": "", "sbld": ""})
        d = parse_index_jsn(payload)
        self.assertAlmostEqual(d["solar_temp_jsn"], 23.5, places=1)
        menhand = {"pump_manual": False, "eco_manual": False, "backwash_manual": False}
        io = {"pump_on": False, "fill_valve": False, "eco_speed": False,
              "water_temp": 17.1, "air_temp": 16.6, "raw_pairs": {}}
        infos = {"device": "PC-40.net", "serial": "123", "pool_temp": 17.1,
                 "setpoint": 2.0, "air_temp": 16.6, "filter_text": "Standby",
                 "heater_text": "x", "auxval": "0", "mvstat": "0",
                 "clock": "", "date": "", "isodat": ""}
        s = merge_snapshot(d, infos, menhand, io)
        self.assertAlmostEqual(s.solar_temp, 23.5, places=1)

    def test_infos_jsn_device(self):
        d = parse_infos_jsn(_read("infos.jsn"))
        self.assertEqual(d["device"], "PC-40.net")
        # serial comes from the private live fixture; only assert shape, not value
        self.assertTrue(d["serial"] and d["serial"].isdigit())
        self.assertAlmostEqual(d["pool_temp"], 17.1, places=1)

    def test_menhand_manual_codes(self):
        m = parse_menhand(_read("menhand.htm"))
        # live 2026-10-17 Dutch UI: 0025 pump t-hand-0, 0027 eco eco40-0 (both off)
        self.assertIs(m["pump_manual"], False)
        self.assertIs(m["eco_manual"], False)
        self.assertIs(m["backwash_manual"], False)

    def test_testindx_io(self):
        io = parse_testindx(_read("testindx.htm"))
        self.assertIs(io["pump_on"], False)
        self.assertIs(io["fill_valve"], False)  # device reports Magnetventil AUS (= off)
        self.assertAlmostEqual(io["water_temp"], 17.0, places=1)
        self.assertAlmostEqual(io["air_temp"], 16.6, places=1)

    def test_merge_snapshot(self):
        index = parse_index_jsn(_read("index.jsn"))
        infos = parse_infos_jsn(_read("infos.jsn"))
        menhand = parse_menhand(_read("menhand.htm"))
        io = parse_testindx(_read("testindx.htm"))
        s = merge_snapshot(index, infos, menhand, io)
        self.assertAlmostEqual(s.pool_temp, 17.1)
        self.assertAlmostEqual(s.air_temp, 16.6)
        self.assertIs(s.pump_on, False)
        self.assertEqual(s.pump_mode, 0)
        self.assertIs(s.pump_manual, False)
        self.assertIs(s.eco_manual, False)
        self.assertIs(s.fill_valve, False)
        self.assertIs(s.heater_on, False)
        self.assertEqual(s.pool_level, "ok")

    def test_pool_level_states(self):
        base = {"pool_temp": 17.0, "air_temp": 16.6, "setpoint": 2.0,
                "solar_temp_jsn": None, "filter_text": "Standby", "heater_text": "x",
                "mode_icon": "", "filter_icon": "", "heater_icon": "", "solar_icon": ""}
        infos = {"device": "PC-40.net", "serial": "123", "pool_temp": 17.0,
                 "setpoint": 2.0, "air_temp": 16.6, "filter_text": "Standby",
                 "heater_text": "x", "auxval": "0", "mvstat": "0",
                 "clock": "", "date": "", "isodat": ""}
        menhand = {"pump_manual": False, "eco_manual": False, "backwash_manual": False}

        def level_of(dry, mn, mx):
            io = {"pump_on": False, "fill_valve": False, "eco_speed": False,
                  "water_temp": 17.0, "air_temp": 16.6, "raw_pairs": {},
                  "dry_run": dry, "level_min": mn, "level_max": mx}
            return merge_snapshot(base, infos, menhand, io).pool_level

        self.assertEqual(level_of(False, False, False), "ok")
        self.assertEqual(level_of(False, True, False), "low")
        self.assertEqual(level_of(False, False, True), "high")
        self.assertEqual(level_of(True, True, False), "dry run")
        self.assertIsNone(level_of(None, None, None))

    def test_pump_mode_eco(self):
        index = {"pool_temp": 17.0, "air_temp": 16.6, "setpoint": 2.0,
                 "solar_temp_jsn": None, "filter_text": "Filtratiemodus (ECO)", "heater_text": "x",
                 "mode_icon": "", "filter_icon": "", "heater_icon": "", "solar_icon": ""}
        infos = {"device": "PC-40.net", "serial": "123", "pool_temp": 17.0,
                 "setpoint": 2.0, "air_temp": 16.6, "filter_text": "Filtratiemodus (ECO)",
                 "heater_text": "x", "auxval": "0", "mvstat": "0",
                 "clock": "", "date": "", "isodat": ""}
        menhand = {"pump_manual": True, "eco_manual": True, "backwash_manual": False}
        io = {"pump_on": True, "fill_valve": False, "eco_speed": True,
              "water_temp": 17.0, "air_temp": 16.6, "raw_pairs": {}}
        s = merge_snapshot(index, infos, menhand, io)
        self.assertEqual(s.pump_mode, 2)
        self.assertIs(s.pump_on, True)

    def test_about_device_identity(self):
        from const import entity_slug

        api = self._api()
        # synthetic about.htm (same layout as firmware ver.2.7); fake IDs
        about_html = (
            '<div class="halb">Nr.123</div><div class="halb">Device-ID=a1b2c3</div>'
            '<div class="halb">IP=<a href="http://192.168.1.80/">192.168.1.80</a></div>'
            '<div class="halb">MAC=02:00:5E:AA:BB:CC</div>'
            '<div class="halb">ver.2.7</div><div class="halb">Jul 24 2026</div>'
        )
        about = api.parse_about(about_html)
        self.assertEqual(about["serial"], "123")
        self.assertEqual(about["mac"], "02:00:5e:aa:bb:cc")
        self.assertEqual(about["ip"], "192.168.1.80")
        self.assertEqual(about["fw_version"], "2.7")
        self.assertIn("2026", about["fw_date"])
        s = api.merge_snapshot(api.parse_index_jsn(_read("index.jsn")),
                               api.parse_infos_jsn(_read("infos.jsn")),
                               api.parse_menhand(_read("menhand.htm")),
                               api.parse_testindx(_read("testindx.htm")), about)
        self.assertEqual(s.fw_version, "2.7")
        self.assertEqual(s.mac, "02:00:5e:aa:bb:cc")
        # note: s.serial comes from infos.jsn (live fixture), not about.htm
        self.assertEqual(entity_slug("device_info"), "osfpc40_device_info")

    def _api(self):
        import sys
        return sys.modules["pc40api"]

    def test_toggle_allowlist(self):
        import const as const_mod

        self.assertEqual(const_mod.PUMP_MANUAL_CODE, "0025")
        self.assertEqual(const_mod.ECO_MANUAL_CODE, "0027")
        self.assertEqual(const_mod.AUX_CODE, "0088")

    def test_aux_parsing(self):
        index = parse_index_jsn(_read("index.jsn"))
        infos = parse_infos_jsn(_read("infos.jsn"))
        self.assertIs(index["aux_on"], False)
        self.assertIs(infos["aux_on"], False)
        menhand = {"pump_manual": False, "eco_manual": False, "backwash_manual": False}
        io = {"pump_on": False, "fill_valve": False, "eco_speed": False,
              "water_temp": 17.1, "air_temp": 16.6, "raw_pairs": {}}
        s = merge_snapshot(index, infos, menhand, io)
        self.assertIs(s.aux_on, False)

    def test_entity_slugs_prefixed(self):
        import const as const_mod

        for key in ("pool_temperature", "air_temperature", "solar_temperature", "pump_mode", "pool_level", "device_info",
                    "pump", "filling_valve", "pump_manual", "eco_manual", "pool_lights"):
            slug = const_mod.entity_slug(key)
            self.assertTrue(slug.startswith("osfpc40_"), slug)
            self.assertNotIn("-", slug)
        self.assertEqual(const_mod.entity_slug("pool_temperature"), "osfpc40_pool_temperature")
        self.assertEqual(const_mod.entity_slug("pump_manual"), "osfpc40_pump_manual")


if __name__ == "__main__":
    unittest.main()
