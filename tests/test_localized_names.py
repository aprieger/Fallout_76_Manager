import io
import struct
import tempfile
from pathlib import Path
from fallout_manager import db, refresh
from test_refresh import game_files, rec, write_localization_archive
import unittest
from fallout_manager import esm

def sub(tag, value):
    return tag+struct.pack('<H',len(value))+value

def weapon(*parts):
    data=b''.join(sub(tag,value) for tag,value in parts)
    return struct.pack('<4sIII',b'WEAP',len(data),0,0x4822)+bytes(8)+data

class LocalizedNamesTests(unittest.TestCase):
    def test_nested_template_names_do_not_replace_base(self):
        data=weapon((b'EDID',b'GaussRifle\0'),(b'FULL',struct.pack('<I',123)),
                    (b'OBTS',b'ignored'),(b'FULL',struct.pack('<I',456)))
        result=list(esm.records(io.BytesIO(data),{123:'Gauss Rifle',456:'Strike Breaker'}))[0]
        self.assertEqual(result['name'],'Gauss Rifle')
        self.assertEqual(len([x for x in result['fields'] if x['tag']=='FULL']),2)

    def test_missing_base_never_falls_through_to_template(self):
        data=weapon((b'EDID',b'TeslaCannon\0'),(b'FULL',struct.pack('<I',123)),
                    (b'FULL',struct.pack('<I',456)))
        result=list(esm.records(io.BytesIO(data),{456:'Default'}))[0]
        self.assertEqual(result['name'],'TeslaCannon')

    def test_full_refresh_uses_base_name(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            game=root/'Data'
            game.mkdir()
            game_files(game)
            fields=[(b'EDID',b'GaussRifle\0'),(b'FULL',struct.pack('<I',123)),
                    (b'OBTS',b'template'),(b'FULL',struct.pack('<I',456))]
            (game/'SeventySix.esm').write_bytes(
                rec(b'WEAP',1,fields)+
                rec(b'ARMO',2,[(b'EDID',b'Armor\0'),(b'FULL',struct.pack('<I',789))])+
                rec(b'CURV',3,[(b'JASF',b'curve.json\0')]))
            write_localization_archive(game/'SeventySix - Localization.ba2',
                                       {123:'Gauss Rifle',456:'Strike Breaker',789:'Armor'})
            path=root/'live.sqlite'
            refresh.refresh(path,game)
            conn=db.connect(str(path))
            item=next(x for x in db.catalog(conn) if x['id']=='esm:00000001')
            self.assertEqual(item['name'],'Gauss Rifle')
            conn.close()

    def test_inline_and_single_name_still_work(self):
        data=weapon((b'EDID',b'base\0'),(b'FULL',b'Laser Gun\0'),(b'FULL',b'Default\0'))
        self.assertEqual(list(esm.records(io.BytesIO(data)))[0]['name'],'Laser Gun')

if __name__=='__main__': unittest.main()
