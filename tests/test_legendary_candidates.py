import json
import struct
import unittest
from fallout_manager import db, game_catalog
from test_game_catalog import record, u32


def moddata(kind, point, children=()):
    data = bytearray(28)
    struct.pack_into('<I', data, 0, len(children))
    data[10:14] = kind
    struct.pack_into('<I', data, 16, point)
    return bytes(data) + b''.join(struct.pack('<IBBB', fid, 0, 0, 1) for fid in children)

class LegendaryCandidateTests(unittest.TestCase):
    def test_collection_candidates_require_matching_kind_slot_and_all_keywords(self):
        c = db.connect(':memory:')
        w = record(1, 'WEAP', [('FULL',b'Pistol\0'),('APPR',u32(50)),('KWDA',u32(60)+u32(61))])
        no_keyword = record(2, 'WEAP', [('FULL',b'Other\0'),('APPR',u32(50)),('KWDA',u32(60))])
        melee = record(3, 'WEAP', [('FULL',b'Melee\0'),('APPR',u32(50)),('KWDA',u32(62))])
        wrong_slot = record(4, 'WEAP', [('FULL',b'Other\0'),('APPR',u32(51)),('KWDA',u32(60)+u32(61))])
        good = record(10, 'OMOD', [('DATA',moddata(b'WEAP',50)),('MNAM',u32(60)+u32(61))], flags=16)
        unfiltered = record(11, 'OMOD', [('DATA',moddata(b'WEAP',50))], flags=16)
        conditional = record(12, 'OMOD', [('DATA',moddata(b'WEAP',50)),('MNAM',u32(60)),('ENAM',u32(99))], flags=16)
        collection = record(20, 'OMOD', [('DATA',moddata(b'NONE',50,[10,11,12]))], flags=0x90)
        collection['editor_id'] = 'modcol_Legendary_Crafting_Weapon1'
        lgdi = record(21, 'LGDI', [('ANAM',u32(999)),('BNAM',struct.pack('<II',0,20))])
        for r in (w,no_keyword,melee,wrong_slot,good,unfiltered,conditional,collection,lgdi):
            c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('game',r['form_id'],r['signature'],json.dumps(r)))
        out=game_catalog.build(c,'game')['records']
        candidates=[x for x in out if x['kind']=='legendary']
        self.assertEqual(len(candidates),1)
        m=candidates[0]
        self.assertEqual(m['targets'],['esm:00000001'])
        self.assertEqual(m['slot'],'1')
        self.assertEqual(m['compatibility_status'],'unverified_candidate')
        self.assertTrue(m['effects_unresolved'])
        self.assertEqual(m['effects'],[])
        c.close()

    def test_unsupported_layout_is_rejected(self):
        r=record(1,'OMOD',[('DATA',moddata(b'NONE',50,[10])+b'extra')],flags=0x90)
        with self.assertRaises(ValueError): game_catalog.collection_children(r)
        r['form_version']=100
        with self.assertRaises(ValueError): game_catalog.collection_children(r)

if __name__=='__main__': unittest.main()
