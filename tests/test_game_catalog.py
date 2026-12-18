import json
import sqlite3
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from fallout_manager import ba2, db, game_catalog

def record(fid, sig, fields=(), flags=0, version=201):
    return {"form_id":fid,"signature":sig,"name":f"{sig} {fid}",
            "editor_id":f"{sig}{fid}","flags":flags,"form_version":version,
            "fields":[{"tag":tag,"hex":data.hex()} for tag,data in fields]}

def u32(n): return struct.pack("<I",n)

class CatalogTests(unittest.TestCase):
    def test_graph_and_filters(self):
        c=db.connect(":memory:")
        dnam=bytearray(130)
        struct.pack_into("<H",dnam,81,20)
        weapon=record(1,"WEAP",[("FULL",b"Test\0"),("DNAM",dnam),("APPR",u32(50)),("KWDA",u32(60))])
        armor=record(2,"ARMO",[("FULL",b"Armor\0")])
        moddata=bytearray(44)
        moddata[10:14]=b"WEAP"
        struct.pack_into("<I",moddata,16,50)
        regular=record(3,"OMOD",[("DATA",moddata)])
        legendary=record(4,"OMOD",[("DATA",moddata)],flags=16)
        flst=record(5,"FLST",[("LNAM",u32(1)+u32(2))])
        lgdi=record(6,"LGDI",[("ANAM",u32(5)),("BNAM",struct.pack("<II",0,4)),
                              ("CNAM",struct.pack("<III",0,0,60))])
        for r in [weapon,armor,regular,legendary,flst,lgdi]:
            c.execute("INSERT INTO raw_records VALUES (?,?,?,?)",("SeventySix.esm",r["form_id"],r["signature"],json.dumps(r)))
        doc=game_catalog.build(c,"SeventySix.esm")
        byid={r["id"]:r for r in doc["records"]}
        self.assertEqual(byid["esm:00000001"]["stats"]["damage"],20)
        self.assertEqual(byid["esm:00000003:mod:point:00000032"]["targets"],["esm:00000001"])
        self.assertEqual(byid["esm:00000004:legendary:1"]["targets"],["esm:00000001"])
        db.import_catalog(c,doc)
        c.close()

    def test_unknown_mod_rules_excluded(self):
        c=db.connect(":memory:")
        w=record(1,"WEAP",[("FULL",b"Test\0"),("APPR",u32(50))])
        data=bytearray(20);data[10:14]=b"WEAP";struct.pack_into("<I",data,16,50)
        m=record(2,"OMOD",[("DATA",data),("FNAM",u32(99))])
        for r in [w,m]:
            c.execute("INSERT INTO raw_records VALUES (?,?,?,?)",("a",r["form_id"],r["signature"],json.dumps(r)))
        self.assertEqual(len(game_catalog.build(c,"a")["records"]),1)
        c.close()

    def test_ba2(self):
        payload=b"hello"
        packed=zlib.compress(payload)
        name=b"strings/test.strings"
        header=struct.pack("<4sI4sIQ",b"BTDX",1,b"GNRL",1,60+len(packed))
        entry=struct.pack("<I4sIIQIII",0,b"txt\0",0,0,60,len(packed),len(payload),0)
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"a.ba2"
            path.write_bytes(header+entry+packed+struct.pack("<H",len(name))+name)
            self.assertEqual(ba2.read_entry(path,"strings/test.strings"),payload)
            with self.assertRaises(ValueError): ba2.read_entry(path,"missing")

if __name__ == "__main__": unittest.main()
