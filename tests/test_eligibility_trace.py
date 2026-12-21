import json
import struct
import unittest
from fallout_manager import db, eligibility_trace, esm
from test_range_model import entry, mod, weapon

def u32(n):return struct.pack('<I',n)

class EligibilityTraceTests(unittest.TestCase):
    def setUp(self):self.c=db.connect(':memory:')
    def tearDown(self):self.c.close()
    def put(self,r):self.c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
    def base(self):return {'id':'esm:00000001','kind':'weapon','source':'SeventySix.esm'}
    def choice(self,n=3):return {'id':'mod','kind':'legendary','source_form_id':f'{n:08X}'}
    def test_both_paths_filters_conditions_and_recipe_are_exposed(self):
        w=weapon(1,100,[]);w['fields'].append({'tag':'KWDA','hex':u32(55).hex()});self.put(w)
        chosen=mod(3,77,extra=[('ENAM',u32(30)),('MNAM',u32(55))]);self.put(chosen)
        self.put(mod(10,77,[3],extra=[('FNAM',u32(90))]))
        condition=bytearray(32);condition[0]=0x40;struct.pack_into('<H',condition,8,123);struct.pack_into('<I',condition,20,1)
        lst=entry('LVLI',20,[('LVLF',b'\x03\x00'),('LVLO',u32(1)),('CTDA',condition)]);self.put(lst)
        lgdi=entry('LGDI',21,[('ANAM',u32(20)),('BNAM',struct.pack('<II',0,10)),('CNAM',struct.pack('<III',0,0,55)),('ENAM',u32(22))]);self.put(lgdi)
        recipe=entry('COBJ',23,[('CNAM',u32(3)),('RCND',u32(30)),('CTDA',b'recipe-condition')]);self.put(recipe)
        cond=entry('CNDF',30,[('CTDA',b'condition-form')]);self.put(cond)
        result=eligibility_trace.inspect(self.c,self.base(),self.choice());self.assertEqual(result['status'],'unknown')
        m=result['matches'][0];self.assertEqual(m['lgdi_form_id'],'00000015')
        observed=m['item_list_evidence']['paths'][0][0]['edge']['conditions'][0]
        self.assertEqual(observed['raw_hex'],condition.hex());self.assertEqual(observed['layout']['function_id'],123)
        self.assertEqual(observed['layout']['run_on'],1);self.assertEqual(observed['layout']['status'],'raw_layout_only')
        self.assertEqual(m['mod_collection_evidence'][0]['paths'][0][-1]['form_id'],'00000003')
        self.assertEqual(m['filters'][0]['referenced_mod'],'0000000A');self.assertTrue(m['filters'][0]['keyword_present_in_raw_base'])
        self.assertTrue(m['filters'][0]['references_a_matching_mod_root'])
        self.assertEqual(m['filters'][0]['interpretation'],'unresolved')
        self.assertEqual(result['recipes'][0]['condition_form_links'][0]['conditions'][0]['raw_hex'],b'condition-form'.hex())
        self.assertEqual(result['mod_record']['condition_form_links'][0]['status'],'indexed')
        self.assertIn(b'CNDF',esm.INTEREST)
    def test_missing_lists_and_conditions_are_not_negative_evidence(self):
        self.put(weapon(1,100,[]));self.put(mod(3,77,extra=[('ENAM',u32(99))]));self.put(mod(10,77,[3]))
        self.put(entry('LGDI',21,[('ANAM',u32(999)),('BNAM',struct.pack('<II',0,10)),('DNAM',b'bad')]))
        result=eligibility_trace.inspect(self.c,self.base(),self.choice())
        self.assertTrue(result['incomplete_scan']);self.assertEqual(result['status'],'unknown')
        self.assertFalse(result['matches'][0]['item_list_evidence']['paths'])
        self.assertTrue(result['matches'][0]['filter_issues'])
        self.assertEqual(result['mod_record']['condition_form_links'][0]['status'],'missing_or_wrong_type')
    def test_cycle_and_unsupported_list_version_are_reported(self):
        self.put(weapon(1,100,[]));self.put(mod(3,77));self.put(mod(10,77,[3]))
        lst=entry('LVLI',20,[('LVLO',u32(20))]);self.put(lst)
        self.put(entry('LGDI',21,[('ANAM',u32(20)),('BNAM',struct.pack('<II',0,10))]))
        result=eligibility_trace.inspect(self.c,self.base(),self.choice());evidence=result['matches'][0]['item_list_evidence']
        self.assertFalse(evidence['complete']);self.assertIn('Cycle detected',evidence['issues'])
        self.assertEqual(result['status'],'unknown')
    def test_old_list_layout_and_relative_filter_index(self):
        self.put(weapon(1,100,[]));self.put(mod(3,77));self.put(mod(10,77,[3]));self.put(mod(11,77))
        lst=entry('LVLI',20,[('LVLO',u32(1))]);lst['form_version']=173;self.put(lst)
        self.put(entry('LGDI',21,[('ANAM',u32(20)),('BNAM',struct.pack('<IIIIII',1,11,0,10,0,3)),('CNAM',struct.pack('<III',0,1,55))]))
        result=eligibility_trace.inspect(self.c,self.base(),self.choice());m=result['matches'][0]
        self.assertEqual(m['filters'][0]['referenced_mod'],'00000003')
        self.assertIn('LVLI form version below 174 is not decoded',m['item_list_evidence']['issues'])
        self.assertEqual(result['status'],'unknown')
    def test_ordinary_mod_recipe_without_legendary_path(self):
        self.put(weapon(1,100,[]));self.put(mod(3,77));self.put(entry('COBJ',9,[('CNAM',u32(3)),('CTDA',b'raw')]))
        result=eligibility_trace.inspect(self.c,self.base(),self.choice());self.assertEqual(result['status'],'unknown')
        self.assertEqual(result['matches'],[]);self.assertEqual(result['recipes'][0]['form_id'],'00000009')
        self.assertTrue(any('does not establish incompatibility' in x for x in result['issues']))

    def test_vmad_stays_record_scoped_and_unindexed_cndf_is_disclosed(self):
        self.put(weapon(1,100,[]));self.put(mod(3,77));self.put(mod(10,77,[3]))
        self.put(entry('LVLI',20,[('LVLO',u32(1)),('VMAD',b'script')]))
        self.put(entry('LGDI',21,[('ANAM',u32(20)),('BNAM',struct.pack('<II',0,10))]))
        r=eligibility_trace.inspect(self.c,self.base(),self.choice());node=r['matches'][0]['item_list_evidence']['paths'][0][0]
        self.assertEqual(node['conditions'][0]['tag'],'VMAD');self.assertEqual(node['edge']['conditions'],[])
        self.assertFalse(r['index_coverage']['condition_forms_indexed'])

    def test_ordinary_mod_uses_recipe_learning_source_without_legendary_scan(self):
        self.put(weapon(1,100,[]));self.put(mod(3,77))
        self.put(entry('COBJ',9,[('CNAM',u32(3)),('GNAM',u32(1)),('FVPA',b'materials')]))
        choice={'id':'mod','kind':'mod','source_form_id':'00000003'}
        r=eligibility_trace.inspect(self.c,self.base(),choice)
        self.assertEqual(r['scan_summary']['distribution_scan'],'not_searched_ordinary_mod')
        self.assertIsNone(r['scan_summary']['distribution_count'])
        self.assertEqual(r['recipes'][0]['learn_recipe_from'][0]['form_id'],'00000001')
        self.assertTrue(r['recipes'][0]['learn_recipe_from'][0]['same_as_selected_base'])
        self.assertEqual(r['status'],'unknown')
        self.assertFalse(any('No linked distribution path' in i for i in r['issues']))

    def test_legendary_flag_is_not_skipped_even_if_catalog_kind_says_mod(self):
        self.put(weapon(1,100,[]));x=mod(3,77);x['flags']=0x10;self.put(x)
        r=eligibility_trace.inspect(self.c,self.base(),{'id':'x','kind':'mod','source_form_id':'00000003'})
        self.assertEqual(r['scan_summary']['distribution_scan'],'searched')

if __name__=='__main__':unittest.main()
