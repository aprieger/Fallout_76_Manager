"""Evidence-scoped record tracing. Raw operations are not simulated."""
import json
import math
import struct
from . import curves, range_model, distribution_trace, attachment_evidence

SOURCE = 'SeventySix.esm'
MAX_NODES = 250

def _fields(record, tag):
    return [bytes.fromhex(f['hex']) for f in record.get('fields', []) if f['tag'] == tag]

def _id(n):
    return f'{n:08X}'

def build(conn, base, mods, level):
    result = {'status':'partial', 'base':None, 'level':level, 'configuration':{
        'selected_mod_ids':[m['id'] for m in mods], 'selection':'user_selected',
        'default_replacement':'unresolved', 'inventory_mapping':'not established'},
        'records':[], 'links':[], 'operations':[], 'curves':[], 'effects':[], 'unassociated_effect_fields':[], 'blockers':[],
        'provenance':None, 'range':{}, 'observed_card':None}
    from . import db
    result['provenance'] = db.provenance(conn)
    result['blockers'].append('Archive override order and game build are not verified.')
    result['blockers'].append('Selected mods are catalog selections; default replacement and runtime operation order are not established.')
    source = base.get('source')
    if source != SOURCE or not str(base.get('id','')).startswith('esm:'):
        result['blockers'].append('Trace requires an ESM catalog base and its indexed source records.')
        return result
    try:
        base_id = int(base['id'][4:],16)
    except ValueError:
        result['blockers'].append('Base Form ID is invalid.')
        return result
    cache = {}
    def get(fid):
        if fid not in cache:
            row = conn.execute('SELECT data FROM raw_records WHERE source=? AND form_id=?',(source,fid)).fetchone()
            cache[fid] = json.loads(row[0]) if row else None
            if row:
                r=cache[fid]
                result['records'].append({'form_id':_id(fid), 'signature':r.get('signature'),
                    'editor_id':r.get('editor_id'), 'name':r.get('name'), 'form_version':r.get('form_version'), 'source':source})
        return cache[fid]
    def link(origin, target, kind, expected=None, detail=None):
        entry={'from':_id(origin),'to':_id(target),'kind':kind,'expected':expected}
        if detail is not None: entry['detail']=detail
        target_record=get(target)
        entry['status'] = 'indexed' if target_record else 'missing'
        if target_record and expected and target_record.get('signature') != expected:
            entry['status']='unexpected_type'
        if entry['status'] != 'indexed':
            result['blockers'].append(f'{kind} {_id(target)}: {entry["status"]}; refresh after updating the extractor or check source/load order.')
        result['links'].append(entry)
        return target_record
    weapon=get(base_id)
    if not weapon:
        result['blockers'].append('Base record is missing from the active index.')
        return result
    result['base']={'form_id':_id(base_id),'signature':weapon.get('signature'),'name':base.get('name'),
                    'raw_stats':base.get('stats',{}),'kind':base.get('kind')}
    visited_enchantments = set()
    def trace_enchantment(fid, effect):
        if fid in visited_enchantments:return
        visited_enchantments.add(fid)
        current=None
        for field in effect.get('fields',[]):
            tag=field.get('tag')
            if tag=='EFID':
                blob=bytes.fromhex(field['hex'])
                if len(blob)!=4:
                    result['blockers'].append(f'ENCH {_id(fid)} EFID has an unsupported layout.');current=None;continue
                target=struct.unpack('<I',blob)[0]
                current={'enchantment_id':_id(fid),'magic_effect_id':_id(target),
                         'effect_data':[], 'conditions':[], 'status':'unresolved'}
                result['effects'].append(current)
                if target:
                    magic=link(fid,target,'ENCH effect','MGEF')
                    if magic and magic.get('signature')=='MGEF':
                        current['magic_effect_editor_id']=magic.get('editor_id')
                        current['magic_effect_fields']=[{'tag':f['tag'],'raw_hex':f['hex']} for f in magic.get('fields',[])
                            if f.get('tag') in ('DATA','DNAM','CTDA','CIS1','CIS2','VMAD')]
                        mdata=_fields(magic,'DATA')
                        if magic.get('form_version',0)>=164 and len(mdata)==1 and len(mdata[0])>=144:
                            perk_id=struct.unpack_from('<I',mdata[0],140)[0]
                            if perk_id:
                                perk=link(target,perk_id,'MGEF.DATA perk to apply','PERK',{'offset':140,'form_version_min':164})
                                if perk and perk.get('signature')=='PERK':
                                    current['linked_perk']={'form_id':_id(perk_id),'editor_id':perk.get('editor_id'),
                                        'fields':[{'tag':f['tag'],'raw_hex':f['hex']} for f in perk.get('fields',[])
                                                  if f.get('tag') in ('DATA','PRKE','PRKF','EPFT','EPFB','EPFD','CTDA','CIS1','CIS2')]}
                                    result['blockers'].append(f'Linked PERK {_id(perk_id)} effect and conditions are not interpreted.')
                        else:
                            result['blockers'].append(f'MGEF {_id(target)} DATA version/layout not supported for perk link.')
                result['blockers'].append(f'ENCH {_id(fid)} effect magnitudes, conditions and runtime effects are not interpreted.')
            elif tag in ('EFIT','CTDA','CIS1','CIS2','CVT0','MAGA','MAGF'):
                if current is None:
                    result['unassociated_effect_fields'].append({'enchantment_id':_id(fid),'tag':tag,'raw_hex':field['hex']})
                    result['blockers'].append(f'ENCH {_id(fid)} has unassociated {tag} data.');continue
                bucket='conditions' if tag in ('CTDA','CIS1','CIS2') else 'effect_data'
                current[bucket].append({'tag':tag,'raw_hex':field['hex']})
                blob=bytes.fromhex(field['hex'])
                if tag=='EFIT' and effect.get('form_version',0)>=183 and len(blob)==16:
                    effect_id,magnitude,area,duration=struct.unpack('<IfII',blob)
                    if math.isfinite(magnitude):
                        current['decoded_efit']={'effect_id':effect_id,'magnitude':magnitude,'area':area,'duration':duration,'status':'raw_interpreted'}
                elif tag in ('CVT0','MAGA'):
                    if len(blob)!=4:
                        result['blockers'].append(f'ENCH {_id(fid)} {tag} link has unsupported layout.');continue
                    ref=struct.unpack('<I',blob)[0]
                    if not ref:continue
                    expected='CURV' if tag=='CVT0' else 'AVIF'
                    linked=link(fid,ref,'ENCH effect '+tag,expected,{'magic_effect_id':current['magic_effect_id']})
                    current.setdefault('effect_links',[]).append({'field':tag,'form_id':_id(ref),'expected':expected,
                        'status':'indexed' if linked and linked.get('signature')==expected else 'unresolved'})
                    if tag=='CVT0' and linked and linked.get('signature')=='CURV':
                        paths=[]
                        for curve_tag in ('JASF','CRVE'):
                            for data in _fields(linked,curve_tag):
                                try:paths.append(curves.key(data.rstrip(b'\0').decode('ascii')))
                                except (UnicodeError,ValueError):pass
                        matches=[]
                        for path in set(paths):
                            row=conn.execute('SELECT source_sha256,file_sha256,points FROM curve_tables WHERE path=?',(path,)).fetchone()
                            if row:matches.append((path,row))
                        if len(matches)==1:
                            path,row=matches[0]
                            current['effect_curve']={'form_id':_id(ref),'path':path,'source_sha256':row[0],
                                'sha256':row[1],'points':json.loads(row[2]),'input_semantics':'unresolved'}
                        else:
                            result['blockers'].append(f'ENCH {_id(fid)} curve {_id(ref)} has no unique indexed archive entry.')
    def enchantment(origin, rec):
        for value in _fields(rec, 'EITM'):
            if len(value) != 4:
                result['blockers'].append(f'{_id(origin)} EITM has an unsupported layout.');continue
            fid=struct.unpack('<I',value)[0]
            if not fid: continue
            effect=link(origin,fid,'EITM enchantment','ENCH')
            if effect and effect.get('signature')=='ENCH':
                trace_enchantment(fid,effect)
    enchantment(base_id, weapon)
    if weapon.get('signature') == 'WEAP':
        ds=_fields(weapon,'DNAM')
        if len(ds)==1 and weapon.get('form_version',0)>=201 and len(ds[0])>=130:
            b=ds[0]
            values=struct.unpack_from('<fff',b,16)[0],struct.unpack_from('<f',b,24)[0],struct.unpack_from('<f',b,28)[0]
            if all(math.isfinite(x) for x in values):
                result['range']={'raw_reach':values[0], 'raw_min_range':values[1], 'raw_max_range':values[2],
                                 'source':'WEAP DNAM, version >=201', 'units':'unverified engine values',
                                 'projectile_range':None,'exported_display_range':None}
            ammo=struct.unpack_from('<I',b,0)[0]
            if ammo:
                a=link(base_id,ammo,'WEAP.DNAM ammo','AMMO')
                if a and a.get('signature')=='AMMO':
                    ad=_fields(a,'DNAM')
                    if len(ad)==1 and len(ad[0])>=4:
                        projectile=struct.unpack_from('<I',ad[0])[0]
                        if projectile:
                            pr=link(ammo,projectile,'AMMO.DNAM projectile','PROJ')
                            if pr and pr.get('signature')=='PROJ':
                                pd=_fields(pr,'DNAM')
                                if len(pd)==1 and len(pd[0])>=36:
                                    distance=struct.unpack_from('<f',pd[0],12)[0]
                                    if math.isfinite(distance): result['range']['projectile_range']=distance
                                    expl=struct.unpack_from('<I',pd[0],32)[0]
                                    if expl:
                                        explosion=link(projectile,expl,'PROJ.DNAM explosion','EXPL')
                                        if explosion and explosion.get('signature')=='EXPL': enchantment(expl,explosion)
                                else: result['blockers'].append('Projectile DNAM is missing or truncated.')
                    else: result['blockers'].append('Ammo DNAM is missing or truncated.')
        else: result['blockers'].append('WEAP DNAM layout is missing, truncated, or an unsupported version.')
    for tag in ('CVT0','CVT1','CVT2','CVT3','CVT4','CVT5'):
        fields=_fields(weapon,tag)
        if not fields: continue
        if len(fields)!=1 or len(fields[0])!=4:
            result['blockers'].append(f'{tag} curve link has an unsupported layout.');continue
        fid=struct.unpack('<I',fields[0])[0]
        if not fid: continue
        r=link(base_id,fid,tag,'CURV')
        linked=base.get('curve_links',{}).get(tag)
        entry={'field':tag,'form_id':_id(fid),'status':'resolved' if linked else 'unresolved'}
        if linked:
            entry.update(path=linked.get('path'),sha256=linked.get('sha256'),
                         source_sha256=linked.get('source_sha256'),point=curves.exact(linked.get('points',[]),level))
            if entry['point'] is None: result['blockers'].append(f'{tag}: no unique curve point for the selected level.')
        else: result['blockers'].append(f'{tag}: curve record or matching archive entry is missing or ambiguous.')
        result['curves'].append(entry)
    visited = set()
    def walk(fid, ancestry):
        if fid in ancestry:
            result['blockers'].append(f'Attachment cycle at {_id(fid)}.');return
        if fid in visited:
            result['blockers'].append(f'OMOD {_id(fid)} appears more than once; stacking is unresolved.');return
        if len(cache)>=MAX_NODES:
            result['blockers'].append('Trace node limit reached.');return
        r=get(fid)
        if not r or r.get('signature')!='OMOD': return
        visited.add(fid)
        for tag in ('ENAM','DNAM','FNAM','XNAM','VMAD','MNAM'):
            for blob in _fields(r,tag):
                result['operations'].append({'form_id':_id(fid),'kind':'condition_or_filter','tag':tag,'raw_hex':blob.hex(),'interpretation':'unresolved'})
                result['blockers'].append(f'OMOD {_id(fid)} {tag} filter/dependency semantics are not resolved.')
        data=_fields(r,'DATA')
        if len(data)!=1 or len(data[0])<28 or r.get('form_version',0)<192:
            result['blockers'].append(f'OMOD {_id(fid)} DATA layout/version unsupported.');return
        b=data[0]
        try:
            count,nprops=struct.unpack_from('<II',b);pos=20
            parents=struct.unpack_from('<I',b,pos)[0];pos+=4+parents*4
            items=struct.unpack_from('<I',b,pos)[0];pos+=4+items*8
            if count>MAX_NODES or nprops>1000 or pos+count*7+nprops*24!=len(b): raise ValueError()
            if parents or items: result['blockers'].append(f'OMOD {_id(fid)} has parent slots or items with unresolved semantics.')
            for i in range(count):
                child, minimum, optional, select=struct.unpack_from('<IBBB',b,pos+i*7)
                rec=link(fid,child,'OMOD include','OMOD',{'minimum_level':minimum,'optional':optional,'dont_use_all':select})
                if minimum or optional or select not in (0,1): result['blockers'].append(f'OMOD {_id(fid)} include flags require runtime interpretation.')
                if rec and rec.get('signature')=='OMOD': walk(child,ancestry|{fid})
            pos+=count*7
            for i in range(nprops):
                raw=b[pos+i*24:pos+(i+1)*24]
                prop=struct.unpack_from('<H',raw,8)[0]
                value=None
                if raw[0]==0: value=struct.unpack_from('<i',raw,12)[0]
                if raw[0]==1:
                    number=struct.unpack_from('<f',raw,12)[0]
                    if math.isfinite(number): value=number
                result['operations'].append({'form_id':_id(fid),'kind':'property','value_type':raw[0],
                    'function':raw[4],'property':prop,
                    'property_name':({1:'Reach',2:'MinRange',3:'MaxRange',4:'AttackDelaySeconds',12:'Capacity',28:'Damage',30:'Weight',79:'AttackActionPointCost'}.get(prop) if b[10:14]==b'WEAP' else None),
                    'value1_decoded':value,
                    'value1_hex':raw[12:16].hex(),'value2_hex':raw[16:20].hex(),
                    'step_or_curve_hex':raw[20:24].hex(),'interpretation':'unresolved'})
                if raw[0] in (4, 6):
                    ref=struct.unpack_from('<I',raw,12)[0]
                    if ref:
                        referenced=link(fid,ref,'OMOD property FormID',None,{'property':prop})
                        if referenced and referenced.get('signature')=='ENCH':trace_enchantment(ref,referenced)
                ref=struct.unpack_from('<I',raw,20)[0]
                if ref: link(fid,ref,'OMOD property curve','CURV')
                result['blockers'].append(f'OMOD {_id(fid)} property semantics/order are not fully resolved.')
        except (struct.error,ValueError,OverflowError):
            result['blockers'].append(f'OMOD {_id(fid)} DATA fields do not match the supported layout.')
    try:
        roots=range_model.default_roots(weapon)
        for fid in roots:
            r=link(base_id,fid,'default template include','OMOD')
            if r and r.get('signature')=='OMOD':walk(fid,set())
    except (range_model.Unsupported,struct.error) as exc:
        result['blockers'].append('Default template: '+str(exc))
    for mod in mods:
        try: fid=int(mod['source_form_id'],16)
        except (KeyError,ValueError,TypeError):
            result['blockers'].append('Selected mod has no native Form ID.');continue
        result['links'].append({'from':_id(base_id),'to':_id(fid),'kind':'user-selected catalog mod',
            'status':mod.get('compatibility_status','catalog_candidate_unverified'),
            'detail':'Catalog selection is not proof of in-game compatibility.'})
        rec=get(fid)
        if rec and rec.get('signature')=='OMOD':walk(fid,set())
        else:result['blockers'].append(f'Selected mod {_id(fid)} is missing or is not OMOD.')
    result['attachment_evidence'] = attachment_evidence.inspect(conn, base, mods)
    result['legendary_distributions'] = distribution_trace.find(conn, source, base_id)
    result['blockers']=list(dict.fromkeys(result['blockers']))
    return result
