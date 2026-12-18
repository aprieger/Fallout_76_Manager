import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from fallout_manager import ba2, curves, db, game_catalog

class CurveTests(unittest.TestCase):
    def test_archive_import_and_weapon_link(self):
        content = json.dumps({"curve":[{"x":1,"y":26},{"x":45,"y":77}]}).encode()
        compressed = zlib.compress(content)
        name = b"misc/curvetables/json/player/damage/example.json"
        header = struct.pack("<4sI4sIQ", b"BTDX",1,b"GNRL",1,60+len(compressed))
        entry = struct.pack("<I4sIIQIII",0,b"json",0,0,60,len(compressed),len(content),0)
        with tempfile.TemporaryDirectory() as temp:
            archive=Path(temp)/"startup.ba2"
            archive.write_bytes(header+entry+compressed+struct.pack("<H",len(name))+name)
            conn=db.connect(":memory:")
            self.assertEqual(curves.import_curves(conn,archive),1)
            def record(fid,sig,fields):
                return {"form_id":fid,"signature":sig,"name":"test","editor_id":"test",
                        "flags":0,"form_version":201,
                        "fields":[{"tag":k,"hex":v.hex()} for k,v in fields]}
            weapon=record(1,"WEAP",[("FULL",b"test\0"),("CVT0",struct.pack("<I",2))])
            curve=record(2,"CURV",[("JASF",b"player/damage/example.json\0")])
            for r in (weapon,curve):
                conn.execute("INSERT INTO raw_records VALUES (?,?,?,?)",("test.esm",r["form_id"],r["signature"],json.dumps(r)))
            item=game_catalog.build(conn,"test.esm")["records"][0]
            self.assertEqual(curves.exact(item["curve_links"]["CVT0"]["points"],45),77)
            self.assertIsNone(curves.exact(item["curve_links"]["CVT0"]["points"],40))
            conn.close()

    def test_failed_import_preserves_existing_curves(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/"good.json").write_text('{"curve":[{"x":1,"y":2}]}')
            conn=db.connect(":memory:")
            curves.import_curves(conn,root)
            (root/"bad.json").write_text('{"curve":[{"x":"bad","y":2}]}')
            with self.assertRaises(ValueError): curves.import_curves(conn,root)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM curve_tables").fetchone()[0],1)

if __name__=="__main__": unittest.main()
