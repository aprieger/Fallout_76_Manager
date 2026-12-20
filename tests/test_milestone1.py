import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from fallout_manager import db, refresh
from test_refresh import game_files

LEGACY = '''
CREATE TABLE app_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE curve_tables (path TEXT PRIMARY KEY,source TEXT NOT NULL,source_sha256 TEXT NOT NULL,file_sha256 TEXT NOT NULL,points TEXT NOT NULL);
CREATE TABLE inventory (id INTEGER PRIMARY KEY,data TEXT NOT NULL);
CREATE TABLE catalog (id TEXT PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL,version TEXT NOT NULL);
CREATE TABLE raw_records (source TEXT NOT NULL,form_id INTEGER NOT NULL,signature TEXT NOT NULL,data TEXT NOT NULL,PRIMARY KEY(source,form_id));
'''

class ProvenanceTests(unittest.TestCase):
    def test_legacy_upgrade_and_import_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp)/'legacy.sqlite')
            old = sqlite3.connect(path)
            old.executescript(LEGACY)
            old.execute('INSERT INTO inventory VALUES (?,?)', (7, json.dumps({'name':'Legacy'})))
            old.execute('INSERT INTO catalog VALUES (?,?,?,?)', ('a','weapon','{"name":"A"}','old'))
            old.execute('INSERT INTO raw_records VALUES (?,?,?,?)', ('game',1,'WEAP','{}'))
            old.execute('INSERT INTO curve_tables VALUES (?,?,?,?,?)', ('curve','archive','abc','def','[]'))
            old.commit(); old.close()
            c = db.connect(path)
            p = db.provenance(c)
            self.assertIsNone(p['inventory_import']['imported_at'])
            self.assertEqual(p['catalog_snapshot']['origin'], 'legacy')
            for table in ('snapshot_catalog','snapshot_raw_records','snapshot_curves'):
                self.assertEqual(c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0], 1)
            first = db.save_inventory(c, [{'name':'First'}], 'first source')
            second = db.save_inventory(c, [{'name':'Second'}], 'second source')
            self.assertNotEqual(first, second)
            self.assertEqual(db.provenance(c)['inventory_import']['source_sha256'],hashlib.sha256(b'second source').hexdigest())
            self.assertEqual(c.execute('SELECT COUNT(*) FROM inventory_imports').fetchone()[0],3)
            self.assertEqual(c.execute('SELECT data FROM inventory_observations WHERE import_id=?',(first,)).fetchone()[0],json.dumps({'name':'First'}))
            self.assertEqual(db.inventory(c)[0]['name'],'Second')
            c.close()
            c = db.connect(path)
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],db.SCHEMA_VERSION)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM inventory_imports').fetchone()[0],3)
            c.close()

    def test_migration_failure_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp)/'broken.sqlite')
            c=sqlite3.connect(path); c.executescript(LEGACY)
            c.execute('INSERT INTO inventory VALUES (1,?)', ('{"name":"Safe"}',))
            c.execute('CREATE TABLE inventory_imports (unrelated TEXT)')
            c.commit();c.close()
            with self.assertRaises(sqlite3.OperationalError): db.connect(path)
            c=sqlite3.connect(path)
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],0)
            self.assertEqual(c.execute('SELECT data FROM inventory').fetchone()[0],'{"name":"Safe"}')
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='inventory_observations'").fetchone())
            c.close()

    def test_refresh_snapshots_history_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); game=root/'Data';game.mkdir();game_files(game)
            path=str(root/'live.sqlite');c=db.connect(path)
            db.save_inventory(c,[{'name':'Owned'}],'source'); before=db.provenance(c)['inventory_import'];c.close()
            a=refresh.refresh(path,game); b=refresh.refresh(path,game)
            self.assertNotEqual(a['snapshot_id'],b['snapshot_id'])
            c=db.connect(path); self.assertEqual(db.provenance(c)['inventory_import'],before)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM catalog_snapshots').fetchone()[0],2)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM snapshot_raw_records WHERE snapshot_id=?',(a['snapshot_id'],)).fetchone()[0],3)
            c.close(); (game/'SeventySix - Startup.ba2').write_bytes(b'broken')
            with self.assertRaises(Exception): refresh.refresh(path,game)
            c=db.connect(path);self.assertEqual(db.provenance(c)['catalog_snapshot']['id'],b['snapshot_id'])
            self.assertEqual(c.execute('SELECT COUNT(*) FROM catalog_snapshots').fetchone()[0],2);c.close()

    def test_future_schema_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'future.sqlite');c=sqlite3.connect(path)
            c.execute('PRAGMA user_version=999');c.close()
            with self.assertRaisesRegex(ValueError,'newer'): db.connect(path)

if __name__ == '__main__': unittest.main()
