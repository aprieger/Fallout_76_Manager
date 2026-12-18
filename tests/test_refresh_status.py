import json
import tempfile
import time
import unittest
from pathlib import Path
from fallout_manager import db

class RefreshStatusTests(unittest.TestCase):
    def test_cached_settings_do_not_touch_locked_database(self):
        from fallout_manager.refresh import RefreshManager
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'db.sqlite'
            conn=db.connect(str(path))
            conn.execute('INSERT INTO app_settings VALUES (?,?)',('refresh',json.dumps({'folder':'saved-folder'})))
            conn.commit()
            manager=RefreshManager(path)
            conn.execute('BEGIN EXCLUSIVE')
            conn.execute('UPDATE app_settings SET value=? WHERE key=?',('{}','refresh'))
            try:
                start=time.monotonic()
                response=manager.response()
                self.assertLess(time.monotonic()-start,1)
                self.assertEqual(response['settings']['folder'],'saved-folder')
            finally:
                conn.rollback()
                conn.close()

if __name__=='__main__': unittest.main()
