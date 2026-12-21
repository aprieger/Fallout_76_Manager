"""Summarize indexed condition function IDs; no user state or eligibility decisions."""
import argparse
import collections
import json
import sqlite3
import struct
from pathlib import Path
from .condition_details import FUNCTIONS


def inventory(conn, source='SeventySix.esm'):
    catalog_ids=set()
    for (text,) in conn.execute("SELECT data FROM catalog WHERE kind IN ('mod','legendary')"):
        try:
            value=json.loads(text).get('source_form_id')
            if value:catalog_ids.add(int(value,16))
        except (ValueError,TypeError,AttributeError):
            continue
    stats={name:{'records':0,'records_with_conditions':0,'condition_fields':0,
                 'unsupported_layouts':0,'functions':collections.Counter()}
           for name in ('catalog_mod_recipes','catalog_mods','item_lists','condition_forms')}
    for (text,) in conn.execute("SELECT data FROM raw_records WHERE source=? AND signature IN ('COBJ','OMOD','LVLI','CNDF')",(source,)):
        rec=json.loads(text);sig=rec.get('signature');fields=rec.get('fields',[])
        if sig=='COBJ':
            refs=[]
            for field in fields:
                if field.get('tag')=='CNAM':
                    try:b=bytes.fromhex(field['hex'])
                    except (ValueError,KeyError):continue
                    if len(b)==4:refs.append(struct.unpack('<I',b)[0])
            if not any(x in catalog_ids for x in refs):continue
            group='catalog_mod_recipes'
        elif sig=='OMOD':
            if rec.get('form_id') not in catalog_ids:continue
            group='catalog_mods'
        else:group='item_lists' if sig=='LVLI' else 'condition_forms'
        bucket=stats[group];bucket['records']+=1
        conditions=[f for f in fields if f.get('tag')=='CTDA']
        if conditions:bucket['records_with_conditions']+=1
        for field in conditions:
            bucket['condition_fields']+=1
            try:b=bytes.fromhex(field['hex'])
            except (ValueError,KeyError):b=b''
            if len(b)!=32:bucket['unsupported_layouts']+=1;continue
            bucket['functions'][struct.unpack_from('<H',b,8)[0]]+=1
    for bucket in stats.values():
        bucket['functions']=[{'function_id':k,'name':FUNCTIONS.get(k,(None,))[0],'count':v}
                             for k,v in bucket['functions'].most_common()]
    return {'source':source,'catalog_mod_form_ids':len(catalog_ids),'scopes':stats,
            'limitations':['Counts refer to indexed records, not all effective game files or all crafting restrictions.',
                           'Conditions are not evaluated; record counts are not counts of eligible mods.',
                           'Game build, archive overrides, player state and unseen condition forms may be unknown.']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',default='fallout.sqlite')
    parser.add_argument('--source',default='SeventySix.esm')
    args=parser.parse_args()
    conn=sqlite3.connect(Path(args.db).resolve().as_uri()+'?mode=ro',uri=True)
    try:print(json.dumps(inventory(conn,args.source),indent=2))
    finally:conn.close()

if __name__=='__main__':main()
