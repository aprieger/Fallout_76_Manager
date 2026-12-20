import json
import struct
import unittest
from fallout_manager import db, distribution_trace
from test_range_model import entry

def u(n):return struct.pack('<I',n)

class DistributionTraceTests(unittest.TestCase):
    def test_nested_list_is_structural_evidence_not_eligibility(self):
        c=db.connect(':memory:')
        records=[entry('LGDI',1,[('ANAM',u(2)),('CNAM',bytes(12))]),
                 entry('LVLI',2,[('LVLO',u(3))]),entry('FLST',3,[('LNAM',u(4))])]
        for r in records:c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
        result=distribution_trace.find(c,'SeventySix.esm',4)
        self.assertEqual(len(result['matches']),1)
        match=result['matches'][0]
        self.assertEqual([x['form_id'] for x in match['path']],['00000002','00000003','00000004'])
        self.assertTrue(match['conditions_or_templates_present'])
        self.assertEqual(match['status'],'structural_match_only')
        self.assertEqual(result['status'],'partial')
        self.assertEqual(distribution_trace.find(c,'SeventySix.esm',5)['matches'],[])
        c.close()
    def test_unsupported_version_and_cycle_do_not_grant_match(self):
        c=db.connect(':memory:');a=entry('LGDI',1,[('ANAM',u(2))]);b=entry('LVLI',2,[('LVLO',u(2))]);b['form_version']=173
        for r in (a,b):c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('a',r['form_id'],r['signature'],json.dumps(r)))
        result=distribution_trace.find(c,'a',4)
        self.assertEqual(result['matches'],[]);self.assertTrue(result['incomplete_scan']);c.close()
if __name__=='__main__': unittest.main()
