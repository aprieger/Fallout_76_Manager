import json
import struct
import unittest
from fallout_manager import db, trace, inventory, esm
from test_range_model import weapon, mod, entry

class TraceTests(unittest.TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
    def tearDown(self): self.c.close()
    def put(self,r):
        self.c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
    def test_traces_base_curve_default_variant_and_projectile(self):
        w=weapon(0x4822,2538,[2]); d=bytearray.fromhex(w['fields'][0]['hex']);struct.pack_into('<I',d,0,30);struct.pack_into('<f',d,16,1);struct.pack_into('<f',d,24,1270);w['fields'][0]['hex']=d.hex();w['fields'].append({'tag':'CVT0','hex':struct.pack('<I',40).hex()})
        self.put(w);self.put(mod(2,77,[3]));self.put(mod(3,77,ops=[(2,10)]));self.put(mod(4,77,ops=[(1,.5)]))
        self.put(entry('CURV',40,[('JASF',b'player/damage/test.json\0')]))
        self.put(entry('AMMO',30,[('DNAM',struct.pack('<I',31))]));pd=bytearray(36);struct.pack_into('<f',pd,12,22000);struct.pack_into('<I',pd,32,32);self.put(entry('PROJ',31,[('DNAM',pd)]));self.put(entry('EXPL',32,[]))
        base={'id':'esm:00004822','kind':'weapon','name':'10mm','source':'SeventySix.esm','stats':{'damage':18},'curve_links':{'CVT0':{'path':'player/damage/test.json','sha256':'hash','points':[{'x':45,'y':77}]}}}
        selected={'id':'esm:00000004:mod:point:0000004D','kind':'mod','source_form_id':'00000004'}
        result=trace.build(self.c,base,[selected],45)
        self.assertEqual(result['status'],'partial');self.assertEqual(result['base']['raw_stats']['damage'],18)
        self.assertEqual(result['curves'][0]['point'],77)
        self.assertEqual(result['range']['raw_max_range'],2538);self.assertEqual(result['range']['projectile_range'],22000)
        self.assertIsNone(result['range']['exported_display_range']);self.assertIsNone(result['observed_card'])
        self.assertTrue(any(x['kind']=='OMOD include' and x['to']=='00000003' for x in result['links']))
        self.assertTrue(any(x['kind']=='PROJ.DNAM explosion' and x['to']=='00000020' for x in result['links']))
        self.assertTrue(any(x['form_id']=='00000004' and x['interpretation']=='unresolved' for x in result['operations']))
        self.assertEqual(result['configuration']['default_replacement'],'unresolved')
    def test_missing_version_and_cycle_are_reported(self):
        w=weapon(1,100,[2]);w['form_version']=100;self.put(w);self.put(mod(2,77,[2]))
        base={'id':'esm:00000001','kind':'weapon','source':'SeventySix.esm','stats':{}}
        result=trace.build(self.c,base,[],45)
        self.assertTrue(any('unsupported version' in x for x in result['blockers']))
        self.assertTrue(any('cycle' in x for x in result['blockers']))
        self.assertEqual(result['range'],{})
    def test_missing_archive_entry_is_not_zero(self):
        w=weapon(1,100,[]);w['fields'].append({'tag':'CVT0','hex':struct.pack('<I',40).hex()});self.put(w)
        base={'id':'esm:00000001','kind':'weapon','source':'SeventySix.esm','stats':{}}
        result=trace.build(self.c,base,[],45)
        self.assertEqual(result['curves'][0]['status'],'unresolved')
        self.assertTrue(any('missing or ambiguous' in x for x in result['blockers']))

    def test_exported_display_range_remains_separate(self):
        raw=json.dumps({'characterInventories':{'test':{'stashInventory':[
            {'text':'Test', 'filterFlag':4, 'weaponDisplayRange':118.7783966,
             'ItemCardEntries':[{'text':'$rng','value':119}]}]}}})
        item=inventory.parse_inventory(raw)[0]
        self.assertAlmostEqual(item['stats']['display_range_exported'],118.7783966)
        self.assertEqual(item['stats']['$rng'],119)
        self.assertNotIn('range',item['stats'])
        for sig in (b'AMMO', b'PROJ', b'EXPL', b'ENCH', b'MGEF', b'PERK', b'LVLI'):
            self.assertIn(sig,esm.INTEREST)

if __name__=='__main__':unittest.main()
