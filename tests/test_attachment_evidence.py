import json
import struct
import unittest
from fallout_manager import db, attachment_evidence
from test_range_model import weapon, mod

class AttachmentEvidenceTests(unittest.TestCase):
    def setUp(self): self.c=db.connect(':memory:')
    def tearDown(self): self.c.close()
    def put(self,r): self.c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
    def base(self): return {'id':'esm:00000001','kind':'weapon','source':'SeventySix.esm'}
    def selected(self,n): return {'id':f'esm:{n:08X}:mod','kind':'mod','source_form_id':f'{n:08X}','name':'selected'}
    def test_one_slot_match_is_not_a_compatibility_claim(self):
        w=weapon(1,2538,[2]);w['fields'].append({'tag':'KWDA','hex':struct.pack('<I',99).hex()});self.put(w)
        self.put(mod(2,77)); self.put(mod(3,77,extra=[('MNAM',struct.pack('<I',99)),('ENAM',struct.pack('<I',42))]))
        result=attachment_evidence.inspect(self.c,self.base(),[self.selected(3)])
        item=result['selected'][0]
        self.assertEqual(item['slot_relation'],'one_matching_default_root')
        self.assertEqual(item['same_slot_defaults'],['00000002'])
        self.assertEqual(item['game_eligibility'],'unknown')
        self.assertEqual(item['runtime_replacement'],'unknown')
        self.assertEqual(item['keyword_evidence'],[{'form_id':'00000063','present_on_base':True}])
        self.assertTrue(any(x['tag']=='ENAM' for x in item['raw_constraints']))
    def test_missing_duplicate_and_wrong_type_do_not_become_confirmed(self):
        self.put(weapon(1,100,[2,4]));self.put(mod(2,77));self.put(mod(4,77));self.put(mod(3,77))
        out=attachment_evidence.inspect(self.c,self.base(),[self.selected(3),self.selected(99)])['selected']
        self.assertEqual(out[0]['slot_relation'],'ambiguous_multiple_default_roots')
        self.assertEqual(out[1]['slot_relation'],'unknown')
        self.assertTrue(all(x['game_eligibility']=='unknown' for x in out))
    def test_no_shared_slot_is_not_automatically_incompatible(self):
        self.put(weapon(1,100,[2]));self.put(mod(2,77));self.put(mod(3,88))
        a=attachment_evidence.inspect(self.c,self.base(),[self.selected(3)])['selected'][0]
        self.assertEqual(a['slot_relation'],'no_matching_default_root');self.assertEqual(a['game_eligibility'],'unknown')

if __name__=='__main__':unittest.main()
