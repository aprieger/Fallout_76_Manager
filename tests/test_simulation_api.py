"""Integration checks for the MVP-01 result contract and UI labels."""
import json
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from fallout_manager import db

ROOT = Path(__file__).resolve().parents[1]
SERVER = [sys.executable, "-m", "fallout_manager.server"]


def record(signature, form_id, fields, form_version=211):
    return {"signature": signature, "form_id": form_id, "flags": 0,
            "form_version": form_version,
            "fields": [{"tag": tag, "hex": data.hex()} for tag, data in fields]}


def http_json(url, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data,
        headers={"Content-Type": "application/json"} if data is not None else {})
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


class SimulationApiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.database = str(Path(cls.temp.name) / "synthetic.sqlite")
        cls.base_id = "esm:00000001"
        cls.missing_id = "missing-weapon"
        cls.unsupported_id = "unsupported-weapon"
        cls.zero_id = "zero-weapon"
        records = [
            {"id": cls.base_id, "kind": "weapon", "name": "Synthetic weapon",
             "source": "SeventySix.esm", "source_form_id": "00000001",
             "stats": {"damage": 10, "attacks_per_second": 2, "weight": 3},
             "curve_links": {"CVT0": {"form_id": "00000003", "path": "player/damage/test.json",
                 "source": "Startup.ba2", "source_sha256": "archive-hash", "sha256": "file-hash",
                 "points": [{"x": 45, "y": 77}]}}},
            {"id": cls.missing_id, "kind": "weapon", "name": "Missing inputs",
             "stats": {"damage": 10}},
            {"id": cls.unsupported_id, "kind": "weapon", "name": "No range record",
             "stats": {"damage": 9, "attacks_per_second": 1}},
            {"id": cls.zero_id, "kind": "weapon", "name": "Explicit zero",
             "stats": {"damage": 0, "attacks_per_second": 2, "weight": 0}},
            {"id": "armor", "kind": "armor", "name": "Synthetic armor",
             "stats": {"physical_resistance": 20, "weight": 4}},
            {"id": "power-armor", "kind": "power_armor", "name": "Synthetic power armor",
             "stats": {"resistances": {"1": 30, "2": 10}, "weight": 5}},
            {"id": "add-damage", "kind": "mod", "name": "Damage add", "slot": "barrel",
             "targets": [cls.base_id], "effects": [{"stat": "damage", "op": "add", "value": 5}]},
            {"id": "missing-effect", "kind": "mod", "name": "Missing input effect", "slot": "underbarrel",
             "targets": [cls.base_id], "effects": [{"stat": "unknown_stat", "op": "add", "value": 2}]},
            {"id": "multiply-damage", "kind": "mod", "name": "Damage multiplier", "slot": "receiver",
             "targets": [cls.base_id], "effects": [{"stat": "damage", "op": "multiply", "value": 2}]},
            {"id": "set-zero", "kind": "mod", "name": "Set damage to zero", "slot": "zero-slot",
             "targets": [cls.zero_id], "effects": [{"stat": "damage", "op": "set", "value": 0}]},
            {"id": "unverified", "kind": "legendary", "name": "Unverified candidate", "slot": "star1",
             "targets": [cls.base_id], "compatibility_status": "unverified_candidate",
             "effects": [{"stat": "damage", "op": "set", "value": 99}]},
            {"id": "unresolved", "kind": "legendary", "name": "Unresolved effect", "slot": "star2",
             "targets": [cls.base_id], "effects": [], "effects_unresolved": True},
            {"id": "duplicate-slot", "kind": "mod", "name": "Another barrel", "slot": "barrel",
             "targets": [cls.base_id], "effects": [{"stat": "damage", "op": "set", "value": 40}]},
        ]
        conn = db.connect(cls.database)
        db.import_catalog(conn, {"schema": 1, "version": "synthetic", "records": records},
                          {"origin": "test", "game_build": None, "load_order": None,
                           "extractor_revision": None})
        # Synthetic native records make the range estimator produce its explicit partial estimate.
        dnam = bytearray(130)
        import struct
        struct.pack_into("<f", dnam, 28, 100.0)
        dnam[68] = 9
        obts = (struct.pack("<II", 1, 0) + bytes(4) + struct.pack("<hBB", -1, 1, 0) + bytes(2)
                + struct.pack("<I", 2) + b"\0\0\1")
        weapon = record("WEAP", 1, [("DNAM", dnam), ("OBTS", obts)])
        omod_data = bytearray(28)
        omod_data[10:14] = b"WEAP"
        struct.pack_into("<I", omod_data, 16, 77)
        struct.pack_into("<I", omod_data, 20, 0)
        struct.pack_into("<I", omod_data, 24, 0)
        root = record("OMOD", 2, [("DATA", omod_data)])
        for item in (weapon, root):
            conn.execute("INSERT INTO raw_records VALUES (?,?,?,?)",
                         ("SeventySix.esm", item["form_id"], item["signature"], json.dumps(item)))
        conn.commit()
        conn.close()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cls.port = sock.getsockname()[1]
        cls.process = subprocess.Popen(SERVER + ["--db", cls.database, "--host", "127.0.0.1",
                                                  "--port", str(cls.port)], cwd=ROOT,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        cls.url = f"http://127.0.0.1:{cls.port}/api/simulate"
        deadline = time.time() + 10
        while time.time() < deadline:
            if cls.process.poll() is not None:
                raise RuntimeError("Local API process exited before it became ready")
            try:
                http_json(f"http://127.0.0.1:{cls.port}/api/state")
                break
            except (OSError, urllib.error.URLError):
                time.sleep(0.05)
        else:
            raise RuntimeError("Local API process did not become ready")

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "process", None) and cls.process.poll() is None:
            cls.process.terminate()
            try:
                cls.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.process.kill()
                cls.process.wait(timeout=5)
        if getattr(cls, "temp", None):
            cls.temp.cleanup()

    def simulate(self, base=None, mods=None, level=45):
        return http_json(self.url, {"base": base or self.base_id, "mods": mods or [], "level": level})

    def test_contract_has_supported_missing_partial_and_unsupported_field_states(self):
        status, supported = self.simulate()
        self.assertEqual(status, 200)
        self.assertEqual(supported["contract_version"], "result-1")
        self.assertEqual(supported["base"]["fields"]["damage"]["status"], "supported")
        self.assertEqual(supported["projected"]["fields"]["range_estimate"]["status"], "partial")
        self.assertIn("reason", supported["projected"]["fields"]["range_estimate"])
        self.assertEqual(supported["projected"]["evidence"]["curve"]["path"], "player/damage/test.json")
        self.assertEqual(supported["projected"]["evidence"]["curve"]["file_sha256"], "file-hash")

        _, missing = self.simulate(self.missing_id)
        self.assertEqual(missing["projected"]["fields"]["dps"]["status"], "missing")
        self.assertNotIn("dps", missing["projected"]["values"])
        self.assertEqual(missing["base"]["fields"]["weight"]["status"], "missing")
        self.assertNotIn("weight", missing["base"]["values"])

        _, unsupported = self.simulate(self.unsupported_id)
        self.assertEqual(unsupported["projected"]["fields"]["range_estimate"]["status"], "unsupported")
        self.assertTrue(unsupported["projected"]["fields"]["range_estimate"]["reason"])
        self.assertEqual(unsupported["projected"]["evidence"]["curve"]["status"], "missing")
        _, absent_point = self.simulate(level=40)
        self.assertEqual(absent_point["projected"]["evidence"]["curve"]["status"], "missing")

    def test_no_mod_and_supported_mod_separate_base_effect_and_projection(self):
        _, plain = self.simulate()
        self.assertEqual(plain["base"]["values"]["damage"], 10)
        self.assertEqual(plain["projected"]["values"]["damage"], 10)
        self.assertEqual(plain["effects"], [])
        self.assertEqual(plain["provenance"]["catalog_snapshot"]["id"], 1)

        _, applied = self.simulate(mods=["add-damage"])
        self.assertEqual(applied["base"]["values"]["damage"], 10)
        self.assertEqual(applied["effects"][0]["status"], "supported")
        self.assertTrue(applied["effects"][0]["contributed"])
        self.assertEqual(applied["projected"]["values"]["damage"], 15)
        self.assertEqual(applied["projected"]["fields"]["damage"]["status"], "supported")

        _, multiplied = self.simulate(mods=["multiply-damage"])
        self.assertEqual(multiplied["projected"]["values"]["damage"], 20)
        _, zero = self.simulate(self.zero_id)
        self.assertEqual(zero["projected"]["values"]["damage"], 0)
        self.assertEqual(zero["projected"]["values"]["dps"], 0)
        self.assertEqual(zero["projected"]["fields"]["damage"]["status"], "supported")
        _, set_zero = self.simulate(self.zero_id, ["set-zero"])
        self.assertEqual(set_zero["effects"][0]["status"], "supported")
        self.assertTrue(set_zero["effects"][0]["contributed"])
        self.assertEqual(set_zero["projected"]["values"]["damage"], 0)

    def test_unverified_unresolved_and_missing_input_effects_are_not_claimed_as_applied(self):
        _, candidate = self.simulate(mods=["unverified"])
        self.assertFalse(candidate["effects"][0]["contributed"])
        self.assertEqual(candidate["effects"][0]["status"], "unsupported")
        self.assertEqual(candidate["projected"]["values"]["damage"], 10)

        _, unresolved = self.simulate(mods=["unresolved"])
        self.assertFalse(unresolved["effects"][0]["contributed"])
        self.assertEqual(unresolved["effects"][0]["status"], "partial")
        self.assertTrue(unresolved["effects"][0]["reason"])

        _, missing_input = self.simulate(mods=["missing-effect"])
        detail = missing_input["effects"][0]["effects"][0]
        self.assertEqual(detail["status"], "missing")
        self.assertFalse(detail["contributed"])
        self.assertNotIn("unknown_stat", missing_input["projected"]["values"])
        self.assertTrue(detail["reason"])

    def test_validation_errors_remain_errors(self):
        status, body = self.simulate(base="not-a-base")
        self.assertEqual(status, 400)
        self.assertIn("error", body)
        self.assertEqual(self.simulate(mods=["add-damage", "duplicate-slot"])[0], 400)
        self.assertEqual(self.simulate(mods=["unknown-mod"])[0], 400)
        self.assertEqual(self.simulate(level=0)[0], 400)

    def test_all_equipment_kinds_keep_their_available_catalog_fields(self):
        _, armor = self.simulate("armor")
        _, power = self.simulate("power-armor")
        self.assertEqual(armor["base"]["values"]["physical_resistance"], 20)
        self.assertEqual(power["base"]["values"]["resistances"]["1"], 30)
        self.assertEqual(power["projected"]["fields"]["dr"]["status"], "supported")


class ResultUiContractTests(unittest.TestCase):
    def test_renderer_has_distinct_sections_status_reasons_and_source_labels(self):
        source = (ROOT / "static" / "app.js").read_text(encoding="utf-8-sig")
        style = (ROOT / "static" / "style.css").read_text(encoding="utf-8-sig")
        self.assertIn("resultSection('Base values'", source)
        self.assertIn("Selected effects and contributions", source)
        self.assertIn("resultSection('Projected values'", source)
        self.assertIn("Imported item-card observation", source)
        self.assertIn("field.reason", source)
        self.assertIn("field.status!=='missing' && field.status!=='unsupported'", source)
        self.assertIn("result-badge.unsupported", style)
        self.assertIn("result-badge.missing", style)


if __name__ == "__main__":
    unittest.main()
