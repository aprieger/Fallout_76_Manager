import json
import struct
import unittest
from fallout_manager import condition_details, condition_inventory, db, eligibility_trace, esm
from test_range_model import entry, mod, weapon

def condition(function,ref=0):
    b=bytearray(32);struct.pack_into('<H',b,8,function);struct.pack_into('<I',b,12,ref);return bytes(b)
def field(raw):return eligibility_trace._field({'tag':'CTDA','hex':raw.hex()})

class ConditionDetailsTests(unittest.TestCase):
    def test_ctda_type_bits_and_literal_comparisons_are_structural_only(self):
        ops={0:'equal',32:'not_equal',64:'greater',96:'greater_or_equal',128:'less',160:'less_or_equal'}
        for bit,name in ops.items():
            with self.subTest(operator=name):
                b=bytearray(condition(853,8));b[0]=bit|1;struct.pack_into('<f',b,4,1.0);struct.pack_into('<I',b,20,1)
                item=field(bytes(b));condition_details.annotate(item,{})
                info=item['condition_structure'];self.assertEqual(info['operator'],name)
                self.assertTrue(info['flags']['or_flag']);self.assertEqual(info['run_on'],'target')
                self.assertEqual(info['comparison'],{'status':'literal','value':1.0})
                self.assertEqual(info['evaluation'],'unknown');self.assertEqual(item['condition_details']['evaluation'],'unknown')
    def test_global_and_unsupported_values_are_not_guessed(self):
        b=bytearray(condition(853,8));b[0]=4;struct.pack_into('<I',b,4,0x1234)
        item=field(bytes(b));condition_details.annotate(item,{})
        self.assertEqual(item['condition_structure']['comparison'],{'status':'global_reference','form_id':'00001234'})
        b[0]=192;item=field(bytes(b));condition_details.annotate(item,{})
        self.assertEqual(item['condition_structure']['status'],'unsupported_operator')
        self.assertIsNone(item['condition_structure']['operator'])
        b[0]=0;struct.pack_into('<f',b,4,float('nan'));item=field(bytes(b));condition_details.annotate(item,{})
        self.assertEqual(item['condition_structure']['comparison']['status'],'unsupported')
    def test_player_state_remains_unknown_even_when_record_is_indexed(self):
        rec=entry('COBJ',8,[]);item=field(condition(853,8));condition_details.annotate(item,{8:rec})
        info=item['condition_details'];self.assertEqual(info['function_name'],'HasLearnedRecipe')
        self.assertEqual(info['parameter1']['status'],'indexed');self.assertEqual(info['evaluation'],'unknown')
        other=field(condition(859,9));condition_details.annotate(other,{9:rec})
        self.assertEqual(other['condition_details']['parameter1']['status'],'unexpected_type')
        self.assertEqual(other['condition_details']['evaluation'],'unknown')
    def test_nested_cndf_and_cycles_are_bounded(self):
        r=entry('CNDF',10,[('CTDA',condition(875,11))]);s=entry('CNDF',11,[('CTDA',condition(875,10))])
        item=field(condition(875,10));condition_details.annotate(item,{10:r,11:s})
        nested=item['condition_details']['parameter1']['fields'][0]['condition_details']['parameter1']
        self.assertEqual(nested['nested_status'],'traced_not_evaluated')
        cycle=nested['fields'][0]['condition_details']['parameter1']
        self.assertEqual(cycle['nested_status'],'cycle')
        self.assertEqual(item['condition_details']['evaluation'],'unknown')
    def test_missing_and_unknown_functions_are_not_assumed_false(self):
        x=field(condition(875,99));y=field(condition(655,99));condition_details.annotate([x,y],{})
        self.assertEqual(x['condition_details']['parameter1']['status'],'missing_from_index')
        self.assertEqual(x['condition_details']['evaluation'],'unknown');self.assertNotIn('condition_details',y)
        self.assertIn(b'ENTM',esm.INTEREST)
    def test_inventory_counts_relevant_records_not_eligibility(self):
        c=db.connect(':memory:');chosen=mod(3,77);recipe=entry('COBJ',4,[('CNAM',struct.pack('<I',3)),('CTDA',condition(853,4)),('CTDA',condition(859,7))]);lst=entry('LVLI',5,[('CTDA',condition(77))])
        for r in (chosen,recipe,lst):c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
        db.import_catalog(c,{'schema':1,'records':[{'id':'mod','kind':'mod','name':'Mod','slot':'x','targets':[],'source_form_id':'00000003'}]})
        x=condition_inventory.inventory(c);scope=x['scopes']['catalog_mod_recipes']
        self.assertEqual(scope['records'],1);self.assertEqual(scope['condition_fields'],2)
        self.assertEqual({a['name'] for a in scope['functions']},{'HasLearnedRecipe','HasEntitlement'})
        self.assertEqual(x['scopes']['item_lists']['functions'][0]['name'],'GetRandomPercent');c.close()
    def test_end_to_end_ordinary_recipe_annotation(self):
        c=db.connect(':memory:');w=weapon(1,100,[]);m=mod(3,77)
        recipe=entry('COBJ',4,[('CNAM',struct.pack('<I',3)),('CTDA',condition(853,4))])
        for r in (w,m,recipe):c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
        result=eligibility_trace.inspect(c,{'id':'esm:00000001','source':'SeventySix.esm','kind':'weapon'}, {'id':'mod','source_form_id':'00000003','kind':'mod'})
        cond=next(f for f in result['recipes'][0]['raw_conditions_and_requirements'] if f['tag']=='CTDA')
        self.assertEqual(cond['condition_details']['evaluation'],'unknown')
        self.assertEqual(result['status'],'unknown');c.close()

if __name__=='__main__':unittest.main()
