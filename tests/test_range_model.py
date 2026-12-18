import json
import struct
import unittest
from fallout_manager import db, range_model, game_catalog

def entry(sig, fid, fields, **kwargs):
    return {"signature":sig,"form_id":fid,"editor_id":str(fid),"name":str(fid),"flags":0,"form_version":211,
            "fields":[{"tag":tag,"hex":data.hex()} for tag,data in fields],**kwargs}

def weapon(fid, raw, roots, weapon_type=9):
    dnam=bytearray(170)
    struct.pack_into("<f",dnam,28,raw)
    dnam[68]=weapon_type
    obts=struct.pack("<II",len(roots),0)+bytes(4)+struct.pack("<hBB", -1,1,0)+bytes(2)
    obts+=b"".join(struct.pack("<I",x)+b"\0\0\1" for x in roots)
    return entry("WEAP",fid,[("DNAM",dnam),("OBTS",obts)])

def mod(fid,slot,children=(),ops=(),extra=()):
    b=bytearray(20)
    struct.pack_into("<II",b,0,len(children),len(ops))
    b[10:14]=b"WEAP"
    struct.pack_into("<I",b,16,slot)
    b+=struct.pack("<II",0,0)
    for child in children: b+=struct.pack("<I",child)+b"\0\0\1"
    for function,value in ops:
        prop=bytearray(24)
        prop[0]=1
        prop[4]=function
        struct.pack_into("<H",prop,8,3)
        struct.pack_into("<f",prop,12,value)
        b+=prop
    return entry("OMOD",fid,[("DATA",b),*extra])

class RangeModelTests(unittest.TestCase):
    def setUp(self):
        self.conn=db.connect(":memory:")
    def tearDown(self): self.conn.close()
    def put(self,record):
        self.conn.execute("INSERT INTO raw_records VALUES (?,?,?,?)",("SeventySix.esm",record["form_id"],record["signature"],json.dumps(record)))
    def calculate(self,fid,mods=()):
        return range_model.estimate(self.conn,{"id":f"esm:{fid:08X}","kind":"weapon"},mods)

    def test_nine_baseline_values(self):
        rows=[(5500,.5,386),(3966,None,186),(5147,None,241),(5225,None,245),
              (2538,None,119),(5225,None,245),(2978,-.25,105),
              (2243,-.25,79),(5237,-.12,216)]
        for i,(raw,adjustment,expected) in enumerate(rows):
            fid,root,child=100+i,1000+i,2000+i
            self.put(weapon(fid,raw,[root]))
            self.put(mod(root,77,[child] if adjustment is not None else []))
            if adjustment is not None:self.put(mod(child,77,ops=[(1,adjustment)]))
            with self.subTest(fid=fid):
                result=self.calculate(fid)
                self.assertEqual(result["status"],"estimated")
                self.assertEqual(int(result["estimate"]+.5),expected)

    def test_replacement_and_unknown_combinations(self):
        self.put(weapon(1,2538,[2]))
        self.put(mod(2,77))
        self.put(mod(3,77,[4]))
        self.put(mod(4,77,ops=[(1,.5)]))
        selection={"kind":"mod","source_form_id":"00000003"}
        result=self.calculate(1,[selection])
        self.assertAlmostEqual(result["estimate"],178.1676)
        self.assertEqual(len(result["operations"]),1)
        self.put(mod(5,88))
        self.assertEqual(self.calculate(1,[{"kind":"mod","source_form_id":"00000005"}])["status"],"unsupported")
        self.assertEqual(self.calculate(1,[{"kind":"legendary","source_form_id":"00000005"}])["status"],"unsupported")
        self.put(weapon(10,1000,[11,12]))
        self.put(mod(11,1,ops=[(1,.1)]))
        self.put(mod(12,2,ops=[(1,.2)]))
        self.assertIn("Multiple range operations",self.calculate(10)["blockers"][0])

    def test_catalog_discovers_attachment_by_default_slot_and_keyword(self):
        base=weapon(1,2538,[2])
        base["name"]="Test"
        base["flags"]=0
        base["fields"].extend([{"tag":"FULL","hex":b"Test".hex()},
                               {"tag":"KWDA","hex":struct.pack("<I",123).hex()}])
        self.put(base)
        self.put(mod(2,77))
        candidate=mod(3,77,extra=[("MNAM",struct.pack("<I",123))])
        candidate["name"]="Long barrel"
        candidate["flags"]=0
        self.put(candidate)
        output=game_catalog.build(self.conn,"SeventySix.esm")["records"]
        modrow=next(r for r in output if r["kind"]=="mod")
        self.assertIn("esm:00000001",modrow["targets"])
        self.assertEqual(self.calculate(1,[modrow])["status"],"estimated")

    def test_missing_condition_and_melee(self):
        self.put(weapon(1,1000,[2]))
        self.assertEqual(self.calculate(1)["status"],"unsupported")
        self.put(mod(2,1,extra=[("ENAM",struct.pack("<I",4))]))
        self.assertEqual(self.calculate(1)["status"],"unsupported")
        self.put(weapon(3,1000,[],weapon_type=0))
        self.assertEqual(self.calculate(3)["status"],"unsupported")

if __name__=="__main__": unittest.main()
