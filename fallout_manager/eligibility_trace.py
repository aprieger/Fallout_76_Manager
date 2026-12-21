"""Trace equipment/list/legendary-mod relationships; never certify eligibility.

Layouts follow the FO76 xEdit definitions. This describes indexed source records,
not effective load order, distribution execution, crafting rules or game behavior.
"""
import json
import struct
from . import condition_details

MAX_NODES = 3000
MAX_PATHS = 12
MAX_DISTRIBUTIONS = 100
CONDITION_TAGS = ('CTDA', 'CIS1', 'CIS2', 'VMAD', 'LVOV', 'LVOC', 'LVOT', 'LVIV', 'LVIG', 'LVIT', 'LVLV', 'LVOG', 'LVLT', 'COED')
OMOD_RESTRICTION_TAGS = ('MNAM', 'FNAM', 'DNAM', 'ENAM', 'XNAM', 'VMAD', 'CTDA', 'CIS1', 'CIS2')


def _id(n): return f'{n:08X}'
def _fields(rec, tag): return [f for f in rec.get('fields', []) if f.get('tag') == tag]

def _field(f):
    result={'tag':f['tag'],'raw_hex':f['hex']}
    if f['tag']=='CTDA':
        try:b=bytes.fromhex(f['hex'])
        except ValueError:b=b''
        if len(b)==32:
            result['layout']={'type_byte':b[0], 'comparison_raw_hex':b[4:8].hex(),
                'function_id':struct.unpack_from('<H',b,8)[0], 'parameter1_raw_hex':b[12:16].hex(),
                'parameter2_raw_hex':b[16:20].hex(), 'run_on':struct.unpack_from('<I',b,20)[0],
                'reference_raw_hex':b[24:28].hex(), 'parameter3_raw_hex':b[28:32].hex(),
                'status':'raw_layout_only'}
        else:result['layout']={'status':'unsupported_length'}
    return result

def _raw(rec, tags): return [_field(f) for f in rec.get('fields', []) if f.get('tag') in tags]


def _list_edges(rec):
    """Return xEdit-supported list edges and raw per-entry condition fields."""
    sig=rec.get('signature');result=[];global_fields=[];current=None;issues=[]
    if sig=='FLST':
        for f in _fields(rec,'LNAM'):
            try: data=bytes.fromhex(f['hex'])
            except ValueError: issues.append('Malformed FLST LNAM hex');continue
            if len(data)%4:issues.append('Malformed FLST LNAM length');continue
            result.extend({'target':n[0], 'entry_raw_hex':f['hex'], 'conditions':[]} for n in struct.iter_unpack('<I',data) if n[0])
        return result,_raw(rec,CONDITION_TAGS),issues
    if sig!='LVLI':return [],[],['Record is not a supported item list']
    if rec.get('form_version',0)<174:return [],_raw(rec,CONDITION_TAGS),['LVLI form version below 174 is not decoded']
    for f in rec.get('fields',[]):
        tag=f.get('tag')
        if tag=='LVLO':
            try: data=bytes.fromhex(f['hex'])
            except ValueError: data=b''
            if len(data)!=4:
                issues.append('Unsupported LVLO layout');current=None;continue
            fid=struct.unpack('<I',data)[0]
            current={'target':fid, 'entry_raw_hex':f['hex'], 'conditions':[]}
            if fid:result.append(current)
            else:issues.append('Null LVLO reference');current=None
        elif tag in CONDITION_TAGS:
            value=_field(f)
            if current is None or tag=='VMAD':global_fields.append(value)
            else:current['conditions'].append(value)
        elif tag in ('LVLD','LVLF','LVLG','LVLM','LLCT','LLKC','LVSG','LVCV','LVCT'):
            global_fields.append({'tag':tag,'raw_hex':f['hex']})
    return result,global_fields,issues


def _omod_edges(rec):
    """Read OMOD include entries, preserving flags and raw bytes."""
    fs=_fields(rec,'DATA')
    if rec.get('signature')!='OMOD' or rec.get('form_version',0)<192 or len(fs)!=1:
        return [],['Unsupported OMOD record or version']
    try:
        b=bytes.fromhex(fs[0]['hex'])
        if len(b)<28:raise ValueError()
        count,props=struct.unpack_from('<II',b);pos=20
        if count>MAX_NODES or props>1000:raise ValueError()
        parents=struct.unpack_from('<I',b,pos)[0];pos+=4+parents*4
        items=struct.unpack_from('<I',b,pos)[0];pos+=4+items*8
        if pos+count*7+props*24!=len(b):raise ValueError()
        result=[]
        for i in range(count):
            raw=b[pos+i*7:pos+(i+1)*7];fid,minimum,optional,dont_use_all=struct.unpack('<IBBB',raw)
            if fid:result.append({'target':fid,'minimum_level':minimum,'optional':optional,
                                  'dont_use_all':dont_use_all,'entry_raw_hex':raw.hex()})
        issues=[]
        if parents or items:issues.append('OMOD parent slots/items retained in DATA; semantics unresolved')
        if props:issues.append('OMOD properties present; effect/condition semantics unresolved')
        return result,issues
    except (ValueError,struct.error):return [],['Unsupported or malformed OMOD DATA layout']


def _paths(raw, start, target, graph):
    stack=[(start,[],frozenset())];matches=[];issues=[];visited=0
    while stack:
        fid,path,ancestors=stack.pop()
        if fid==target:
            matches.append(path+[{'form_id':_id(fid),'role':'target'}])
            if len(matches)>=MAX_PATHS:
                issues.append('Path limit reached; additional paths may exist');break
            continue
        if fid in ancestors:
            issues.append('Cycle detected');continue
        visited+=1
        if visited>MAX_NODES:
            issues.append('Traversal limit reached');break
        rec=raw.get(fid)
        if not rec:
            issues.append('One or more referenced records are not indexed');continue
        sig=rec.get('signature')
        if graph=='items':
            if sig not in ('LVLI','FLST'):
                # A different terminal item is not a failed list traversal.
                continue
            edges,conditions,problems=_list_edges(rec)
        else:
            if sig!='OMOD':issues.append('Mod collection references a non-OMOD');continue
            edges,problems=_omod_edges(rec);conditions=_raw(rec,OMOD_RESTRICTION_TAGS)
        issues.extend(problems)
        for edge in reversed(edges):
            item={'form_id':_id(fid),'signature':sig,'editor_id':rec.get('editor_id'),
                  'form_version':rec.get('form_version'),'conditions':conditions,
                  'edge':{k:v for k,v in edge.items() if k!='target'}}
            stack.append((edge['target'],path+[item],ancestors|{fid}))
    return {'paths':matches,'complete':not issues,'issues':list(dict.fromkeys(issues))}


def _filters(rec, entries, keywords, keyword_complete):
    output=[];issues=[]
    for tag in ('CNAM','DNAM'):
        for f in _fields(rec,tag):
            try: b=bytes.fromhex(f['hex'])
            except ValueError: issues.append(f'{tag} malformed hex');continue
            if len(b)%12:issues.append(f'{tag} malformed length');continue
            for slot,index,keyword in struct.iter_unpack('<III',b):
                first=next((i for i,(s,_) in enumerate(entries) if s==slot),None)
                absolute=first+index if first is not None else None
                referenced=entries[absolute][1] if absolute is not None and absolute<len(entries) else None
                if referenced is None:issues.append(f'{tag} has an unresolved referenced mod index')
                output.append({'tag':tag,'slot_raw':slot,'index_relative_to_first_slot_entry':index,
                    'referenced_mod':_id(referenced) if referenced is not None else None,
                    'referenced_entry_index':absolute if referenced is not None else None,
                    'referenced_entry_slot_raw':entries[absolute][0] if referenced is not None else None,
                    'keyword':_id(keyword),'keyword_present_in_raw_base':(keyword in keywords) if keyword_complete else None,
                    'interpretation':'unresolved'})
    return output,issues


def inspect(conn,base,mod):
    result={'status':'unknown','base_id':base.get('id'),'mod_id':mod.get('id'), 'source':base.get('source'),
            'matches':[],'incomplete_scan':False,'issues':[],
            'limitations':['Record relationships and keyword presence do not establish in-game crafting eligibility.',
                           'LVLI conditions, filters, templates, collection choices and runtime rules are not evaluated.',
                           'Only indexed source records are examined; archive and plugin override order are unresolved.']}
    source=base.get('source')
    try:
        if source!='SeventySix.esm' or not base.get('id','').startswith('esm:'):raise ValueError()
        base_id=int(base['id'][4:],16);mod_id=int(mod['source_form_id'],16)
    except (KeyError,ValueError,TypeError):
        result['issues'].append('Base or mod lacks an indexed ESM identity');result['incomplete_scan']=True;return result
    raw={}
    for row in conn.execute("SELECT data FROM raw_records WHERE source=? AND signature IN ('LGDI','LVLI','FLST','OMOD','WEAP','ARMO','COBJ','CNDF','ENTM','GLOB','KYWD')",(source,)):
        r=json.loads(row[0]);raw[r['form_id']]=r
    result['index_coverage']={'condition_forms_indexed':any(r.get('signature')=='CNDF' for r in raw.values())}
    if not result['index_coverage']['condition_forms_indexed']:
        result['issues'].append('No CNDF condition forms found in this index; a game-data refresh with the updated extractor may be needed.')
    brec=raw.get(base_id);mrec=raw.get(mod_id)
    if not brec or not mrec or mrec.get('signature')!='OMOD':
        result['issues'].append('Selected base or OMOD is missing from the source index');result['incomplete_scan']=True;return result
    keywords=set();keyword_complete=True
    for f in _fields(brec,'KWDA'):
        try: data=bytes.fromhex(f['hex'])
        except ValueError:keyword_complete=False;continue
        if len(data)%4:keyword_complete=False;continue
        keywords.update(n[0] for n in struct.iter_unpack('<I',data))
    if not keyword_complete:result['issues'].append('Base keyword array malformed')
    result['base_record']={'form_id':_id(base_id),'signature':brec.get('signature'),'editor_id':brec.get('editor_id'),
                           'form_version':brec.get('form_version'),'keyword_fields':_raw(brec,('KWDA',))}
    def condition_links(rec,tag):
        entries=[]
        for field in _fields(rec,tag):
            try: b=bytes.fromhex(field['hex'])
            except ValueError:b=b''
            if len(b)!=4:
                entries.append({'field':tag,'raw_hex':field['hex'],'status':'unsupported_layout'});continue
            fid=struct.unpack('<I',b)[0]
            if not fid:continue
            linked=raw.get(fid)
            valid=linked is not None and linked.get('signature')=='CNDF'
            entries.append({'field':tag,'form_id':_id(fid),'status':'indexed' if valid else 'missing_or_wrong_type',
                'editor_id':linked.get('editor_id') if valid else None,
                'conditions':_raw(linked,('CTDA','CIS1','CIS2','VMAD')) if valid else [],
                'interpretation':'unresolved'})
        return entries
    result['mod_record']={'form_id':_id(mod_id),'editor_id':mrec.get('editor_id'),'form_version':mrec.get('form_version'),
                          'raw_constraints':_raw(mrec,OMOD_RESTRICTION_TAGS),
                          'condition_form_links':condition_links(mrec,'ENAM')}
    if any(x['status']!='indexed' for x in result['mod_record']['condition_form_links']):
        result['incomplete_scan']=True
    # COBJ CNAM is the created object. A matching recipe is context, not proof
    # that this equipment can accept the mod or that its conditions pass.
    result['recipes']=[]
    for rec in raw.values():
        if rec.get('signature')!='COBJ':continue
        for field in _fields(rec,'CNAM'):
            try:b=bytes.fromhex(field['hex'])
            except ValueError:continue
            if len(b)!=4 or struct.unpack('<I',b)[0]!=mod_id:continue
            links=condition_links(rec,'RCND')
            learning_sources=[]
            for gnam in _fields(rec,'GNAM'):
                try: gb=bytes.fromhex(gnam['hex'])
                except ValueError: gb=b''
                if len(gb)!=4:
                    learning_sources.append({'raw_hex':gnam['hex'],'status':'unsupported_layout'});continue
                learned_from=struct.unpack('<I',gb)[0]
                if not learned_from:continue
                target=raw.get(learned_from)
                learning_sources.append({'form_id':_id(learned_from),
                    'signature':target.get('signature') if target else None,
                    'editor_id':target.get('editor_id') if target else None,
                    'same_as_selected_base':learned_from==base_id,
                    'status':'indexed' if target else 'not_indexed',
                    'meaning':'recipe learning source; attachment eligibility not established'})
            result['recipes'].append({'form_id':_id(rec['form_id']),'editor_id':rec.get('editor_id'),
                'form_version':rec.get('form_version'),'created_object':_id(mod_id),
                'raw_conditions_and_requirements':_raw(rec,('CTDA','CIS1','CIS2','VMAD','RCND','BNAM','LRNM','GNAM','FVPA','RECF','CIFK')),
                'condition_form_links':links,'learn_recipe_from':learning_sources,'status':'structural_relationship_only'})
            if any(x['status']!='indexed' for x in links):result['incomplete_scan']=True
    result['scan_summary']={'distribution_scan':'searched','distribution_count':0,'malformed_distributions':0,'unresolved_mod_roots':0,
                            'incomplete_item_lists':0}
    if mod.get('kind')=='mod' and type(mrec.get('flags')) is int and not (mrec['flags'] & 0x10):
        result['scan_summary']['distribution_scan']='not_searched_ordinary_mod'
        for key in ('distribution_count','malformed_distributions','unresolved_mod_roots','incomplete_item_lists'):
            result['scan_summary'][key]=None
        result['issues'].append('Legendary distribution lists were not searched for this ordinary mod. Recipe and OMOD conditions remain unevaluated.')
        result['incomplete_scan']=True
        condition_details.annotate(result,raw)
        return result
    for rec in raw.values():
        if rec.get('signature')!='LGDI':continue
        result['scan_summary']['distribution_count']+=1
        bnams=_fields(rec,'BNAM');anams=_fields(rec,'ANAM')
        if len(bnams)!=1 or len(anams)!=1:
            result['incomplete_scan']=True;result['scan_summary']['malformed_distributions']+=1;continue
        try: b=bytes.fromhex(bnams[0]['hex']);a=bytes.fromhex(anams[0]['hex'])
        except ValueError:result['incomplete_scan']=True;result['scan_summary']['malformed_distributions']+=1;continue
        if len(b)%8 or len(a)!=4:result['incomplete_scan']=True;result['scan_summary']['malformed_distributions']+=1;continue
        entries=list(struct.iter_unpack('<II',b));matching=[]
        for i,(slot,root) in enumerate(entries):
            found=_paths(raw,root,mod_id,'mods')
            if found['paths']:matching.append({'entry_index':i,'slot_raw':slot,'root_form_id':_id(root),**found})
            if not found['complete']:
                result['incomplete_scan']=True;result['scan_summary']['unresolved_mod_roots']+=1
        if not matching:continue
        list_id=struct.unpack('<I',a)[0]
        item_paths=_paths(raw,list_id,base_id,'items')
        filters,filter_issues=_filters(rec,entries,keywords,keyword_complete)
        matching_indexes={m['entry_index'] for m in matching}
        for f in filters:
            f['references_a_matching_mod_root']=(f['referenced_entry_index'] in matching_indexes
                if f['referenced_entry_index'] is not None else None)
        result['matches'].append({'lgdi_form_id':_id(rec['form_id']),'lgdi_editor_id':rec.get('editor_id'),
            'item_list_form_id':_id(list_id),'item_list_evidence':item_paths,'mod_collection_evidence':matching,
            'filters':filters,'filter_issues':filter_issues,
            'raw_conditions_and_template':_raw(rec,('CNAM','DNAM','ENAM','CTDA','CIS1','CIS2','VMAD')),
            'status':'structural_relationship_only'})
        if not item_paths['complete']:
            result['scan_summary']['incomplete_item_lists']+=1;result['incomplete_scan']=True
        if filter_issues:result['incomplete_scan']=True
        if len(result['matches'])>=MAX_DISTRIBUTIONS:
            result['incomplete_scan']=True;result['issues'].append('Distribution result limit reached');break
    if not result['matches']:
        result['issues'].append('No linked distribution path was found; this does not establish incompatibility.')
    result['incomplete_scan'] |= not keyword_complete
    condition_details.annotate(result,raw)
    return result
