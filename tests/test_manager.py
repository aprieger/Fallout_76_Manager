import io
import json
import sqlite3
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from fallout_manager import db, esm, inventory, sim

class InventoryTests(unittest.TestCase):
    def test_import(self):
        raw = json.dumps({"characterInventories":{"A":{"stashInventory":[
            {"text":"Test","filterFlag":4,"damage":30,"weaponDisplayRateOfFire":120,
             "ItemCardEntries":[{"text":"$CAPACITY","value":"20"}]},
            {"text":"T-45 Left Arm","filterFlag":8,"ItemCardEntries":[{"text":"$dr","value":"25","damageType":1}]},
            {"text":"Plan: Test","filterFlag":3072}]}}})
        items = inventory.parse_inventory(raw)
        self.assertEqual([i["kind"] for i in items], ["weapon","power_armor"])
        self.assertEqual(sim.calculate(items[0])["dps"],360)
        self.assertEqual(sim.calculate(items[1])["dr"],25)
    def test_invalid(self):
        with self.assertRaises(ValueError): inventory.parse_inventory('{}')
    def test_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=db.connect(str(Path(tmp)/"test.sqlite"))
            db.save_inventory(c,[{"name":"A"}])
            self.assertEqual(db.inventory(c)[0]["name"],"A")
            doc={"schema":1,"version":"test","records":[{"id":"a","kind":"weapon","name":"A","stats":{"damage":10,"attacks_per_second":2}}]}
            db.import_catalog(c,doc)
            db.import_catalog(c,doc)
            self.assertEqual(len(db.catalog(c)),1)
            c.close()
    def test_mods(self):
        base={"kind":"weapon","stats":{"damage":10,"attacks_per_second":2}}
        mods=[{"effects":[{"stat":"damage","op":"multiply","value":1.5}]}]
        self.assertEqual(sim.calculate(base,mods)["dps"],30)
        self.assertEqual(base["stats"]["damage"],10)
    def test_esm_compressed(self):
        sub=b"EDID"+struct.pack("<H",5)+b"Test\0"
        body=struct.pack("<I",len(sub))+zlib.compress(sub)
        header=struct.pack("<4sIII",b"WEAP",len(body),0x40000,123)+bytes(8)
        records=list(esm.records(io.BytesIO(header+body)))
        self.assertEqual(records[0]["editor_id"],"Test")
        self.assertEqual(records[0]["form_id"],123)
    def test_truncation(self):
        with self.assertRaises(ValueError): list(esm.records(io.BytesIO(b"WEAP")))

if __name__ == "__main__": unittest.main()
