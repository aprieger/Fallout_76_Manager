"""Find structural LGDI applicable-list paths without deciding eligibility."""
import json
import struct

MAX_LISTS = 2000
MAX_MATCHES = 50

def find(conn, source, target):
    raw = {}
    for row in conn.execute("SELECT data FROM raw_records WHERE source=? AND signature IN ('LGDI','LVLI','FLST')", (source,)):
        r=json.loads(row[0]);raw[r['form_id']]=r
    def fields(r,tag):return [bytes.fromhex(f['hex']) for f in r.get('fields',[]) if f['tag']==tag]
    def path(start):
        stack=[(start,[])];seen=set();unsupported=False
        while stack:
            fid,prior=stack.pop()
            if fid==target:return prior+[fid],unsupported
            if fid in seen:continue
            if len(seen)>=MAX_LISTS:return None,True
            seen.add(fid);r=raw.get(fid)
            if not r:continue
            sig=r.get('signature')
            if sig=='LVLI':
                if r.get('form_version',0)<174:
                    unsupported=True;continue
                blobs=fields(r,'LVLO')
                if any(len(b)!=4 for b in blobs): unsupported=True;continue
            elif sig=='FLST':
                blobs=fields(r,'LNAM')
                if any(len(b)%4 for b in blobs): unsupported=True;continue
            else:continue
            if any(fields(r,tag) for tag in ('CTDA','VMAD','LVOV','LVOC','LVOT')):unsupported=True
            for blob in blobs:
                for (child,) in struct.iter_unpack('<I',blob):
                    if child and child not in seen:stack.append((child,prior+[fid]))
        return None,unsupported
    matches=[];unresolved=False
    for r in raw.values():
        if r.get('signature')!='LGDI':continue
        anams=fields(r,'ANAM')
        if len(anams)!=1 or len(anams[0])!=4:
            unresolved=True;continue
        start=struct.unpack('<I',anams[0])[0]
        chain,unknown=path(start);unresolved |= unknown
        if chain is None:continue
        matches.append({'form_id':f"{r['form_id']:08X}",'editor_id':r.get('editor_id'),
            'path':[{'form_id':f'{i:08X}','signature':raw[i]['signature'] if i in raw else 'target',
                     'editor_id':raw[i].get('editor_id') if i in raw else None} for i in chain],
            'conditions_or_templates_present':bool(fields(r,'ENAM') or fields(r,'CNAM') or fields(r,'DNAM')),
            'status':'structural_match_only'})
        if len(matches)>=MAX_MATCHES:
            unresolved=True;break
    return {'matches':matches,'status':'partial',
            'limitations':['List membership is not proof of craftable eligibility or drop probability.',
                           'LVLI conditions, filters, templates, archive overrides and nested non-list records are not resolved.'],
            'incomplete_scan':unresolved}
