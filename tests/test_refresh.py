import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from fallout_manager import db, refresh

def sub(tag, payload):
    return tag + struct.pack("<H",len(payload)) + payload

def rec(sig, fid, fields):
    data=b"".join(sub(k,v) for k,v in fields)
    return struct.pack("<4sIII",sig,len(data),0,fid)+bytes(4)+struct.pack("<HH",211,0)+data

def game_files(root):
    data=bytearray(170)
    struct.pack_into("<H",data,81,18)
    struct.pack_into("<H",data,64,12)
    struct.pack_into("<f",data,126,15)
    records=(rec(b"WEAP",0x4822,[(b"EDID",b"10mm\0"),(b"FULL",b"10mm Pistol\0"),
             (b"DNAM",data),(b"CVT0",struct.pack("<I",2))])+
             rec(b"ARMO",3,[(b"EDID",b"Armor\0"),(b"FULL",b"Test armor\0")])+
             rec(b"CURV",2,[(b"JASF",b"player/damage/test.json\0")]))
    (root/"SeventySix.esm").write_bytes(records)
    payload=b'{"curve":[{"x":45,"y":77}]}'
    packed=zlib.compress(payload)
    name=b"misc/curvetables/json/player/damage/test.json"
    (root/"SeventySix - Startup.ba2").write_bytes(
        struct.pack("<4sI4sIQ",b"BTDX",1,b"GNRL",1,60+len(packed))+
        struct.pack("<I4sIIQIII",0,b"json",0,0,60,len(packed),len(payload),0)+
        packed+struct.pack("<H",len(name))+name)

class RefreshTests(unittest.TestCase):
    def test_refresh_is_atomic_and_preserves_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            game=root/"Data"
            game.mkdir()
            game_files(game)
            path=root/"live.sqlite"
            c=db.connect(str(path))
            db.save_inventory(c,[{"name":"Owned","kind":"weapon"}])
            c.close()
            result=refresh.refresh(path,root)
            self.assertEqual(result["equipment"],2)
            c=db.connect(str(path))
            items=db.catalog(c)
            pistol=next(x for x in items if x["id"]=="esm:00004822")
            self.assertEqual(pistol["stats"]["$APCost"],15)
            self.assertEqual(pistol["curve_links"]["CVT0"]["points"][0]["y"],77)
            self.assertEqual(db.inventory(c)[0]["name"],"Owned")
            before=items
            c.close()
            (game/"SeventySix - Startup.ba2").write_bytes(b"broken")
            with self.assertRaises(Exception):
                refresh.refresh(path,root)
            c=db.connect(str(path))
            self.assertEqual(db.catalog(c),before)
            self.assertEqual(db.inventory(c)[0]["name"],"Owned")
            c.close()

if __name__=="__main__": unittest.main()
