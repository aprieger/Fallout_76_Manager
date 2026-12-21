"""Evidence-only names and references for selected FO76 CTDA functions.

Function IDs and parameter kinds follow the vendored xEdit FO76 definitions.
No condition, operator, OR group, or player-owned state is evaluated here.
"""
import struct

FUNCTIONS={
    74:('GetGlobalValue','GLOB','global_state'),
    77:('GetRandomPercent',None,'random_runtime_state'),
    80:('GetLevel',None,'runtime_subject_level'),
    359:('GetInCurrentLocation','LCTN','runtime_location'),
    543:('GetQuestCompleted','QUST','quest_state'),
    682:('WornHasKeyword','KYWD','runtime_equipment_state'),
    849:('GetIsInRegion','REGN','runtime_region'),
    853:('HasLearnedRecipe','COBJ','player_recipe_state'),
    857:('GetNumTimesCompletedQuest','QUST','quest_state'),
    859:('HasEntitlement','ENTM','player_entitlement_state'),
    875:('IsTrueForConditionForm','CNDF','condition_form_state'),
    8007:('LocationHierarchyHasKeyword','KYWD','runtime_location'),
}
MAX_DEPTH=8
MAX_NESTED=100

def annotate(tree, records):
    """Annotate CTDA layout objects in-place; preserve all raw fields."""
    budget=[0]
    def decode(field, ancestry, depth):
        layout=field.get('layout',{})
        spec=FUNCTIONS.get(layout.get('function_id'))
        if not spec:return
        name,expected,state=spec
        item={'function_name':name,'parameter1_expected_signature':expected,
              'required_context':state,'evaluation':'unknown',
              'reason':'Player state, condition logic and runtime behavior are not evaluated.'}
        try: raw=bytes.fromhex(layout['parameter1_raw_hex'])
        except (KeyError,ValueError,TypeError):raw=b''
        if expected and len(raw)==4:
            fid=struct.unpack('<I',raw)[0]
            if fid:
                record=records.get(fid)
                status='missing_from_index' if not record else ('indexed' if record.get('signature')==expected else 'unexpected_type')
                item['parameter1']={'form_id':f'{fid:08X}','status':status,'expected_signature':expected,
                    'actual_signature':record.get('signature') if record else None,
                    'editor_id':record.get('editor_id') if record else None}
                if expected=='CNDF' and status=='indexed':
                    if fid in ancestry:item['parameter1']['nested_status']='cycle'
                    elif depth>=MAX_DEPTH or budget[0]>=MAX_NESTED:item['parameter1']['nested_status']='limit_reached'
                    else:
                        budget[0]+=1;nested=[]
                        for f in record.get('fields',[]):
                            if f.get('tag') in ('CTDA','CIS1','CIS2','VMAD'):
                                # Imported lazily to share the single CTDA layout decoder.
                                from .eligibility_trace import _field
                                value=_field(f)
                                if f['tag']=='CTDA':decode(value,ancestry|{fid},depth+1)
                                nested.append(value)
                        item['parameter1']['nested_status']='traced_not_evaluated'
                        item['parameter1']['fields']=nested
        field['condition_details']=item
    def walk(value):
        if isinstance(value,dict):
            if value.get('tag')=='CTDA' and isinstance(value.get('layout'),dict):
                decode(value,set(),0)
            # Do not revisit the annotations just inserted; recursion is bounded in decode.
            for k,v in list(value.items()):
                if k!='condition_details':walk(v)
        elif isinstance(value,list):
            for v in value:walk(v)
    walk(tree)
