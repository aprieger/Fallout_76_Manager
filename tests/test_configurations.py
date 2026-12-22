import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from fallout_manager import db, inventory

class ConfigurationTests(unittest.TestCase):
    def test_exported_weight_fields_remain_distinct(self):
        raw=json.dumps({'characterInventories':{'test':{'stashInventory':[
            {'text':'Item','filterFlag':4,'weight':2.4,'weightInStash':3.0,
             'weaponDisplayRange':118.7783966,'weaponDisplayAccuracy':60.03,'itemValue':32}]}}})
        stats=inventory.parse_inventory(raw)[0]['stats']
        self.assertEqual(stats['weight'],2.4)
        self.assertEqual(stats['weight_in_stash_exported'],3.0)
        self.assertEqual(stats['display_accuracy_exported'],60.03)
        self.assertEqual(stats['item_value_exported'],32)
    def setup_data(self,c):
        item={'name':'Item','kind':'weapon'};iid=db.save_inventory(c,[item],'source')
        doc={'schema':1,'version':'test','records':[
            {'id':'base','kind':'weapon','name':'Base','stats':{}},
            {'id':'mod1','kind':'mod','name':'Mod','slot':'barrel','targets':['base'],'effects':[]},
            {'id':'mod2','kind':'mod','name':'Other','slot':'barrel','targets':['base'],'effects':[]},
            {'id':'wrong','kind':'mod','name':'Wrong','slot':'sight','targets':['elsewhere'],'effects':[]}]}
        db.import_catalog(c,doc,{'origin':'test'})
        snap=db.provenance(c)['catalog_snapshot']['id']
        return {'item_id':1,'import_id':iid,'catalog_snapshot_id':snap,'base_id':'base','level':45,'mod_ids':['mod1'],'confirmed':True}
    def test_save_reimport_isolation_and_snapshot_staleness(self):
        c=db.connect(':memory:');args=self.setup_data(c);db.save_configuration(c,args)
        self.assertEqual(db.configurations(c)[0]['mod_ids'],['mod1'])
        with c:db.snapshot_catalog(c,{'origin':'refresh'})
        saved=db.configurations(c)[0]
        self.assertNotEqual(saved['catalog_snapshot_id'],db.provenance(c)['catalog_snapshot']['id'])
        with self.assertRaisesRegex(ValueError,'changed'):db.save_configuration(c,args)
        db.save_inventory(c,[{'name':'Another item','kind':'weapon'}],'second')
        self.assertEqual(db.configurations(c),[])
        self.assertEqual(c.execute('select count(*) from inventory_configurations').fetchone()[0],1)
        c.close()
    def test_reject_invalid_and_preserve_previous(self):
        c=db.connect(':memory:');args=self.setup_data(c);db.save_configuration(c,args)
        for changes in ({'confirmed':False},{'mod_ids':['mod1','mod2']},{'mod_ids':['wrong']},{'level':0},{'item_id':999}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):db.save_configuration(c,{**args,**changes})
        self.assertEqual(db.configurations(c)[0]['mod_ids'],['mod1']);c.close()
    def test_version_one_database_migrates_transactionally(self):
        with tempfile.TemporaryDirectory() as t:
            path=str(Path(t)/'db.sqlite');c=db.connect(path);args=self.setup_data(c);c.execute('DROP TABLE inventory_configurations')
            for table in ('snapshot_equipment','snapshot_mods','compatibility_evidence','compatibility_observations'):c.execute('DROP TABLE '+table)
            c.execute('PRAGMA user_version=1');c.commit();c.close()
            c=db.connect(path);self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],db.SCHEMA_VERSION)
            self.assertEqual(db.inventory(c)[0]['name'],'Item');db.save_configuration(c,args)
            self.assertEqual(len(db.configurations(c)),1);c.close()

if __name__=='__main__':unittest.main()
