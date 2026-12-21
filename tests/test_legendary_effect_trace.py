import json
import struct
import unittest
from fallout_manager import db, trace, sim
from test_range_model import weapon, mod, entry

class LegendaryEffectTraceTests(unittest.TestCase):
    def test_omod_enchantment_effects_keep_conditions_and_do_not_change_stats(self):
        c=db.connect(':memory:')
        base_record=weapon(1,2538,[2]);root=mod(2,77);chosen=mod(3,77)
        data=bytearray.fromhex(chosen['fields'][0]['hex']);struct.pack_into('<I',data,4,1)
        prop=bytearray(24);prop[0]=4;prop[4]=2;struct.pack_into('<H',prop,8,65);struct.pack_into('<I',prop,12,10);data+=prop;chosen['fields'][0]['hex']=data.hex()
        enchant=entry('ENCH',10,[('EFID',struct.pack('<I',11)),('EFIT',bytes(range(16))),('CTDA',b'condition-a'),('EFID',struct.pack('<I',12)),('EFIT',bytes(16)),('CTDA',b'condition-b')])
        data1=bytearray(160);struct.pack_into('<I',data1,140,13)
        effect1=entry('MGEF',11,[('DATA',data1),('CTDA',b'inner-condition')]);effect2=entry('MGEF',12,[('DATA',b'effect-two')]);perk=entry('PERK',13,[('EPFD',b'raw-perk')])
        for r in (base_record,root,chosen,enchant,effect1,effect2,perk):c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
        base={'id':'esm:00000001','kind':'weapon','source':'SeventySix.esm','stats':{'damage':18}}
        choice={'id':'candidate','kind':'legendary','source_form_id':'00000003','effects':[],'compatibility_status':'unverified_candidate'}
        result=trace.build(c,base,[choice],45)
        self.assertEqual([x['magic_effect_id'] for x in result['effects']],['0000000B','0000000C'])
        self.assertEqual(result['effects'][0]['conditions'][0]['raw_hex'],b'condition-a'.hex())
        self.assertEqual(result['effects'][1]['conditions'][0]['raw_hex'],b'condition-b'.hex())
        self.assertTrue(any(f['tag']=='CTDA' for f in result['effects'][0]['magic_effect_fields']))
        self.assertEqual(result['effects'][0]['linked_perk']['form_id'],'0000000D')
        self.assertEqual(result['effects'][0]['linked_perk']['fields'][0]['raw_hex'],b'raw-perk'.hex())
        self.assertTrue(all(e['status']=='unresolved' for e in result['effects']))
        self.assertEqual(sim.calculate(base,[choice])['damage'],18)
        c.close()

    def test_old_magic_effect_layout_does_not_infer_perk(self):
        c=db.connect(':memory:');base_record=weapon(1,100,[])
        base_record['fields'].append({'tag':'EITM','hex':struct.pack('<I',10).hex()})
        enchant=entry('ENCH',10,[('EFID',struct.pack('<I',11))])
        data=bytearray(160);struct.pack_into('<I',data,140,13)
        effect=entry('MGEF',11,[('DATA',data)]);effect['form_version']=163
        perk=entry('PERK',13,[])
        for r in (base_record,enchant,effect,perk):
            c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
        result=trace.build(c,{'id':'esm:00000001','kind':'weapon','source':'SeventySix.esm','stats':{}},[],45)
        self.assertNotIn('linked_perk',result['effects'][0])
        self.assertTrue(any('version/layout' in x for x in result['blockers']))
        c.close()

    def test_effect_curve_is_traced_without_assuming_input_or_applying_it(self):
        c=db.connect(':memory:');base_record=weapon(1,100,[])
        base_record['fields'].append({'tag':'EITM','hex':struct.pack('<I',10).hex()})
        enchant=entry('ENCH',10,[('EFID',struct.pack('<I',11)),('EFIT',struct.pack('<IfII',7,2.5,3,4)),('CVT0',struct.pack('<I',14)),('MAGA',struct.pack('<I',15))])
        effect=entry('MGEF',11,[('DATA',bytes(160))]);curve=entry('CURV',14,[('JASF',b'legendary/test.json\0')]);av=entry('AVIF',15,[])
        for r in (base_record,enchant,effect,curve,av):
            c.execute('INSERT INTO raw_records VALUES (?,?,?,?)',('SeventySix.esm',r['form_id'],r['signature'],json.dumps(r)))
        points=[{'x':0,'y':0},{'x':10,'y':50}]
        c.execute('INSERT INTO curve_tables VALUES (?,?,?,?,?)',('legendary/test.json','archive','sourcehash','entryhash',json.dumps(points)))
        base={'id':'esm:00000001','kind':'weapon','source':'SeventySix.esm','stats':{'damage':18}}
        result=trace.build(c,base,[],45);effect=result['effects'][0]
        self.assertEqual(effect['decoded_efit']['effect_id'],7)
        self.assertEqual(effect['decoded_efit']['magnitude'],2.5)
        self.assertEqual(effect['effect_curve']['points'],points)
        self.assertEqual(effect['effect_curve']['input_semantics'],'unresolved')
        self.assertEqual(sim.calculate(base)['damage'],18)
        c.close()

if __name__=='__main__':unittest.main()
