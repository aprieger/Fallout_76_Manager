"""Trace structural slot evidence without asserting gameplay compatibility."""
import json
import struct
from . import range_model


def _hex(fid):
    return f'{fid:08X}'


def inspect(conn, base, mods):
    result={'status':'partial','base_id':base.get('id'),'default_slots':[],
            'selected':[],'blockers':[]}
    source=base.get('source')
    if source!='SeventySix.esm' or not str(base.get('id','')).startswith('esm:'):
        result['blockers'].append('Structural slot evidence requires an indexed ESM base.')
        return result
    try: base_id=int(base['id'][4:],16)
    except ValueError:
        result['blockers'].append('Invalid base Form ID.');return result
    cache={}
    def get(fid):
        if fid not in cache:
            row=conn.execute('SELECT data FROM raw_records WHERE source=? AND form_id=?',(source,fid)).fetchone()
            cache[fid]=json.loads(row[0]) if row else None
        return cache[fid]
    def header(r):
        if not r or r.get('signature')!='OMOD' or r.get('form_version',0)<107:return None
        fields=[bytes.fromhex(x['hex']) for x in r.get('fields',[]) if x['tag']=='DATA']
        if len(fields)!=1 or len(fields[0])<20:return None
        data=fields[0]
        try: typ=data[10:14].decode('ascii')
        except UnicodeDecodeError:return None
        return {'form_type':typ,'attach_point':_hex(struct.unpack_from('<I',data,16)[0])}
    record=get(base_id)
    if not record:
        result['blockers'].append('Base record missing from index.');return result
    base_keywords=set()
    keyword_layout_ok=True
    for f in record.get('fields',[]):
        if f.get('tag')!='KWDA':continue
        blob=bytes.fromhex(f['hex'])
        if len(blob)%4:keyword_layout_ok=False;continue
        base_keywords.update(n[0] for n in struct.iter_unpack('<I',blob))
    roots=[]; defaults_known=False
    try:
        roots=range_model.default_roots(record);defaults_known=True
        for fid in roots:
            r=get(fid);h=header(r)
            entry={'form_id':_hex(fid),'editor_id':r.get('editor_id') if r else None,
                   'header':h,'status':'indexed' if h else 'missing_or_unsupported'}
            result['default_slots'].append(entry)
            if not h:defaults_known=False
    except (range_model.Unsupported,struct.error,ValueError) as exc:
        result['blockers'].append('Default template unresolved: '+str(exc))
    for mod in mods:
        info={'catalog_id':mod.get('id'),'name':mod.get('name'),
              'catalog_status':mod.get('compatibility_status','catalog_candidate_unverified'),
              'game_eligibility':'unknown','same_slot_defaults':[],
              'slot_relation':'unknown', 'runtime_replacement':'unknown'}
        try: fid=int(mod['source_form_id'],16)
        except (KeyError,TypeError,ValueError):
            result['selected'].append(info);continue
        r=get(fid);h=header(r);info['form_id']=_hex(fid);info['header']=h
        if not h:
            info['reason']='Selected OMOD is missing or uses an unsupported header.'
            result['selected'].append(info);continue
        info['raw_constraints']=[{'tag':f['tag'],'raw_hex':f['hex']} for f in r.get('fields',[])
                                 if f.get('tag') in ('MNAM','FNAM','ENAM','DNAM','XNAM','VMAD')]
        keywords=[]; keyword_valid=True
        for f in r.get('fields',[]):
            if f.get('tag')!='MNAM':continue
            blob=bytes.fromhex(f['hex'])
            if len(blob)%4:keyword_valid=False;continue
            keywords.extend(n[0] for n in struct.iter_unpack('<I',blob))
        info['keyword_evidence']=[{'form_id':_hex(n),'present_on_base':(n in base_keywords) if keyword_layout_ok else None} for n in keywords]
        info['keyword_layout_valid']=keyword_valid and keyword_layout_ok
        signature=record.get('signature')
        if signature in ('WEAP','ARMO') and h['form_type'] in ('WEAP','ARMO') and h['form_type']!=signature:
            info['slot_relation']='different_record_type'
            info['reason']='OMOD target record type differs from base record type.'
        elif h['form_type'] not in ('WEAP','ARMO') or h['attach_point']=='00000000':
            info['reason']='Mod type or attachment point is unsupported.'
        else:
            same=[x for x in result['default_slots'] if x['header'] and
                  x['header']['form_type']==h['form_type'] and x['header']['attach_point']==h['attach_point']]
            info['same_slot_defaults']=[x['form_id'] for x in same]
            if len(same)==1 and defaults_known: info['slot_relation']='one_matching_default_root'
            elif len(same)>1: info['slot_relation']='ambiguous_multiple_default_roots'
            elif defaults_known: info['slot_relation']='no_matching_default_root'
            info['reason']='Attachment-point comparison only; dependencies, conditions and crafting rules are not evaluated.'
        result['selected'].append(info)
    result['blockers'].append('Slot matches do not prove in-game eligibility or replacement order.')
    return result
