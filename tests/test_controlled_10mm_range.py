"""Controlled card/export observations; these do not prove a universal formula."""
import json
import unittest
from fallout_manager import db, range_model
from test_range_model import weapon, mod

class Controlled10mmRangeTests(unittest.TestCase):
    def test_known_10mm_baseline_and_long_barrel_observations(self):
        c=db.connect(':memory:')
        # Synthetic records encode the raw fields independently traced in the
        # user's data; expected values below are their actual inventory export.
        for r in (weapon(0x4822,2538,[2]),mod(2,77),mod(3,77,[4]),mod(4,77,ops=[(1,.5)])):
            c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
        base={'id':'esm:00004822','kind':'weapon'}
        for selection,observed,card in [([],118.7783966064453,119),
                                       ([{'kind':'mod','source_form_id':'00000003'}],178.1676025390625,178)]:
            result=range_model.estimate(c,base,selection)
            self.assertEqual(result['status'],'estimated')
            self.assertAlmostEqual(result['estimate'],observed,delta=.00002)
            self.assertEqual(int(result['estimate']+.5),card)
        c.close()

if __name__=='__main__': unittest.main()
