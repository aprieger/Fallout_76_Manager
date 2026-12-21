"""Checks ambiguous catalog names, targeting and truncation in the browser search."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

NODE=shutil.which('node')
SCRIPT=Path(__file__).resolve().parents[1]/'static'/'mod_search.js'

@unittest.skipUnless(NODE, 'Node.js is not installed')
class ModSearchTests(unittest.TestCase):
    def search(self,catalog,base='base',term='true long',others=False,limit=100):
        program="const f=require(process.argv[1]);let s='';process.stdin.on('data',d=>s+=d);process.stdin.on('end',()=>{const x=JSON.parse(s);process.stdout.write(JSON.stringify(f.search(x.catalog,x.base,x.term,x.others,x.limit)))})"
        r=subprocess.run([NODE,'-e',program,str(SCRIPT)],input=json.dumps(dict(catalog=catalog,base=base,term=term,others=others,limit=limit)),capture_output=True,text=True,check=True)
        return json.loads(r.stdout)
    def test_default_shows_only_the_selected_base_and_preserves_identity(self):
        catalog=[{'id':'base','kind':'weapon','name':'10mm'}, {'id':'laser','kind':'weapon','name':'Ultracite Laser Gun'},
                 {'id':'laser-mod','kind':'mod','name':'True Long Barrel','source_form_id':'00312A79','targets':['laser']},
                 {'id':'pistol-mod','kind':'mod','name':'True Long Barrel','source_form_id':'000046AE','targets':['base']}]
        result=self.search(catalog)
        self.assertEqual(result['total'],1);self.assertEqual(result['items'][0]['id'],'pistol-mod')
        self.assertIn('000046AE',result['items'][0]['label']);self.assertIn('unverified',result['items'][0]['label'])
        all_results=self.search(catalog,others=True)
        self.assertEqual([x['id'] for x in all_results['items']],['pistol-mod','laser-mod'])
        self.assertIn('Ultracite Laser Gun',all_results['items'][1]['label'])
        self.assertIn('00312A79',all_results['items'][1]['label'])
    def test_target_match_prioritized_before_100_result_limit(self):
        catalog=[{'id':'base','kind':'weapon','name':'10mm'}]
        catalog.extend({'id':f'other-{i}','kind':'mod','name':'True Long Barrel','targets':['other']} for i in range(150))
        catalog.append({'id':'correct','kind':'mod','name':'True Long Barrel','source_form_id':'000046AE','targets':['base']})
        result=self.search(catalog,others=True)
        self.assertEqual(result['total'],151);self.assertTrue(result['truncated']);self.assertEqual(result['items'][0]['id'],'correct')
    def test_unknown_target_and_form_id_search(self):
        catalog=[{'id':'m','kind':'mod','name':'Example','source_form_id':'00001234','targets':[]}]
        self.assertEqual(self.search(catalog,term='1234')['total'],0)
        result=self.search(catalog,term='1234',others=True)
        self.assertEqual(result['total'],1);self.assertIn('targets unknown',result['items'][0]['label'])
        self.assertEqual(self.search(catalog,term='e',others=True)['items'],[])

if __name__=='__main__':unittest.main()
