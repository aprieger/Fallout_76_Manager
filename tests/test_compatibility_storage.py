import json
import struct
import unittest

from fallout_manager import attachment_evidence, db, eligibility_trace
from test_range_model import entry, mod, weapon


class CompatibilityStorageTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(':memory:')
        self.base = {'id':'esm:00004822', 'kind':'weapon', 'name':'10mm', 'source':'SeventySix.esm'}
        self.choice = {'id':'esm:0005E63F:mod:point:0002249D', 'kind':'mod',
                       'name':'True Short Barrel', 'slot':'barrel', 'source':'SeventySix.esm',
                       'source_form_id':'0005E63F', 'targets':[self.base['id']]}
        w = weapon(0x4822, 2538, [0x5e633])
        w['fields'].append({'tag':'KWDA','hex':struct.pack('<I',0x17e69).hex()})
        records = [w, mod(0x5e633,0x2249d),
                   mod(0x5e63f,0x2249d,extra=[('MNAM',struct.pack('<I',0x17e69))]),
                   entry('COBJ',0x11607b,[('CNAM',struct.pack('<I',0x5e63f)),
                                           ('GNAM',struct.pack('<I',0x4822))])]
        self.conn.executemany('INSERT INTO raw_records VALUES (?,?,?,?)',
            [('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)) for r in records])
        db.import_catalog(self.conn, {'schema':1,'version':'fixture','records':[self.base,self.choice]},
                          {'origin':'test','game_build':'fixture'})
        self.sid = db.provenance(self.conn)['catalog_snapshot']['id']

    def tearDown(self):
        self.conn.close()

    def test_10mm_candidate_evidence_is_snapshot_scoped_and_unknown(self):
        attachment = attachment_evidence.inspect(self.conn,self.base,[self.choice])
        trace = eligibility_trace.inspect(self.conn,self.base,self.choice)
        row = attachment['selected'][0]
        self.assertEqual(row['same_slot_defaults'],['0005E633'])
        self.assertEqual(row['keyword_evidence'],[{'form_id':'00017E69','present_on_base':True}])
        self.assertEqual(row['game_eligibility'],'unknown')
        self.assertEqual(trace['recipes'][0]['form_id'],'0011607B')
        self.assertEqual(trace['status'],'unknown')
        saved = db.save_compatibility_evidence(self.conn,self.sid,self.base['id'],self.choice['id'],
            'structural-trace-1','catalog_candidate_unverified',{'attachment':attachment,'eligibility':trace})
        self.assertTrue(saved)
        row = self.conn.execute('SELECT * FROM compatibility_evidence').fetchone()
        self.assertEqual(row['snapshot_id'],self.sid)
        self.assertEqual(json.loads(row['evidence'])['eligibility']['status'],'unknown')
        self.assertEqual(self.conn.execute('SELECT classification FROM snapshot_mods').fetchone()[0], 'mod')

    def test_refresh_rejects_stale_evidence_and_keeps_previous_snapshot(self):
        self.assertTrue(db.save_compatibility_evidence(self.conn,self.sid,self.base['id'],self.choice['id'],
                         'structural-trace-1','unknown',{}))
        with self.conn:
            new_id=db.snapshot_catalog(self.conn,{'origin':'new'})
        self.assertFalse(db.save_compatibility_evidence(self.conn,self.sid,self.base['id'],self.choice['id'],
                          'structural-trace-1','unknown',{'stale':True}))
        self.assertEqual(self.conn.execute('SELECT count(*) FROM compatibility_evidence').fetchone()[0],1)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM snapshot_equipment WHERE snapshot_id=?',(new_id,)).fetchone()[0],1)
        self.assertFalse(db.save_compatibility_evidence(self.conn,new_id,self.base['id'],'missing',
                          'structural-trace-1','unknown',{}))

    def test_legendary_and_regular_mods_share_index(self):
        with self.conn:
            self.conn.execute('INSERT INTO catalog VALUES (?,?,?,?)',('legend','legendary','{}','v'))
            sid=db.snapshot_catalog(self.conn,{'origin':'test'})
        kinds={row[0] for row in self.conn.execute('SELECT classification FROM snapshot_mods WHERE snapshot_id=?',(sid,))}
        self.assertEqual(kinds,{'mod','legendary'})

    def test_observation_is_user_reported_and_snapshot_scoped(self):
        data={'snapshot_id':self.sid,'base_id':self.base['id'],'mod_id':self.choice['id'],
              'game_build':'1.7.28.16','configuration':'Level 45; other mods unknown',
              'notes':'Attached at workbench','confirmed':True}
        observation_id=db.save_compatibility_observation(self.conn,data)
        found=db.compatibility_observations(self.conn,self.sid,self.base['id'],self.choice['id'])
        self.assertEqual(found[0]['id'],observation_id)
        self.assertEqual(found[0]['outcome'],'user_reported_attached')
        self.assertEqual(found[0]['configuration'],data['configuration'])
        for changes in ({'confirmed':False},{'game_build':''},{'configuration':''},{'mod_id':'missing'}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):db.save_compatibility_observation(self.conn,{**data,**changes})
        with self.conn:new_id=db.snapshot_catalog(self.conn,{'origin':'refresh'})
        self.assertEqual(db.compatibility_observations(self.conn,new_id,self.base['id'],self.choice['id']),[])
        with self.assertRaises(ValueError):db.save_compatibility_observation(self.conn,data)

if __name__=='__main__': unittest.main()
