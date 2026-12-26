const $ = id => document.getElementById(id);
const kinds = {weapon:'Weapons', armor:'Armor', power_armor:'Power armor'};
let state = {inventory:[], catalog:[]}, kind = 'weapon', selected = null, request = 0;
let referenceInventoryId = null;
const fmt = n => n !== null && n !== undefined && n !== '' && Number.isFinite(Number(n)) ? Number(n).toLocaleString(undefined,{maximumFractionDigits:1}) : '—';
const labels = {'$CAPACITY':'Magazine', '$APCost':'AP cost', '$rng':'Range', '$acc':'Accuracy', '$ROF':'Displayed fire rate', '$ATTACKMODE':'Attack mode', damage:'Damage / attack', fire_rate:'Displayed fire rate', attacks_per_second:'Attacks / second', dps:'Estimated DPS', dr:'Physical resistance', weight:'Weight', physical_resistance:'Physical resistance', legendary_description:'Legendary effects', curve_point:'Curve point at selected level', damage_curve_estimate:'Damage estimate with supported mods', raw_max_range:'Raw maximum range (game units)', range_estimate:'Estimated displayed range', display_range_exported:'Exported display range (unrounded)', display_accuracy_exported:'Exported display accuracy', weight_in_stash_exported:'Exported stash weight', item_value_exported:'Exported item value'};
function el(tag, text, cls) {const n=document.createElement(tag); if(text!==undefined)n.textContent=text; if(cls)n.className=cls;return n}
function statRows(target, stats, catalog = false) {
  target.replaceChildren();
  for (const [key,value] of Object.entries(stats)) {
    if (value===null || value==='' || key==='dps_estimated' || key==='DESC' || key==='legendaryMods' || key==='$wt' || key==='$WeightInStash' || key==='$val') continue;
    if (key==='resistances' || key==='damage_types') {
      const types={1:'Physical'};
      for(const [type,v] of Object.entries(value)) {
        const row=el('div',undefined,'stat');row.append(el('span',(key==='resistances'?'Resistance ':'Damage ')+(types[type]||'type '+type)),el('b',fmt(v)));target.append(row);
      }
      continue;
    }
    if(typeof value==='object')continue;
    const row=el('div',undefined,'stat');row.append(el('span',catalog && key==='damage'?'Raw base damage':!catalog && key==='weight'?'Exported weight':labels[key]||key),el('b',typeof value==='number'?(key==='range_estimate'?Math.round(value).toString():fmt(value)):String(value).replace(/^\$/,'')));target.append(row);
  }
}
function resultRows(target, values, fields) {
  target.replaceChildren();
  const keys=[...new Set([...Object.keys(fields||{}),...Object.keys(values||{})])];
  for(const key of keys){
    const field=fields?.[key]||{status:values?.[key] == null?'missing':'supported',reason:values?.[key] == null?'No value is available.':'Catalog value is available.'};
    const row=el('div',undefined,'result-stat');
    const title=el('strong',labels[key]||key);
    let display='Unavailable';
    if(values && Object.prototype.hasOwnProperty.call(values,key) && field.status!=='missing' && field.status!=='unsupported'){
      const raw=values[key];
      display=raw && typeof raw==='object' ? Object.entries(raw).map(([part,n])=>`${part==='1'?'Physical':'type '+part}: ${fmt(n)}`).join(' · ') : typeof raw==='number' ? fmt(raw) : String(raw);
    }
    const value=display;
    row.append(title,el('b',value,'result-value'),el('span',field.status,'result-badge '+field.status));
    if(field.reason)row.append(el('p',field.reason,'result-reason'));
    target.append(row);
  }
  if(!keys.length)target.append(el('p','No fields are available for this result.','empty'));
}
function resultSection(title, values, fields){
  const section=el('section',undefined,'result-section');section.append(el('h4',title));
  const rows=el('div');resultRows(rows,values,fields);section.append(rows);return section;
}
function observed(item) {
  const s={...item.stats};
  if(item.kind==='weapon' && s.damage != null && Number.isFinite(Number(s.damage)) && Number(s.fire_rate)>0) {s.dps=Number(s.damage)*Number(s.fire_rate)/10;s.dps_estimated=true}
  if(item.kind!=='weapon' && s.resistances?.['1'] != null && Number.isFinite(Number(s.resistances['1'])))s.dr=Number(s.resistances['1']);
  return s;
}
function rank(item) {const s=observed(item);return item.kind==='weapon'?s.dps:s.dr}
function options(select, values, all) {
  const previous=select.value;select.replaceChildren(new Option(all,''));
  for(const v of values)select.add(new Option(v,v));
  if(values.includes(previous))select.value=previous;
}
function refresh() {
  options($('container'),[...new Set(state.inventory.map(i=>i.container))].sort(),'All containers');
  options($('character'),[...new Set(state.inventory.map(i=>i.character))].sort(),'All characters');
  render();
  populateBases();
  updateMods();
}
function populateBases(){
  const old=$('base').value;
  const term=$('baseSearch').value.toLowerCase();
  $('base').replaceChildren(new Option('Select equipment',''));
  for(const i of state.catalog.filter(x=>x.kind===$('simKind').value && x.name.toLowerCase().includes(term)).sort((a,b)=>a.name.localeCompare(b.name)))$('base').add(new Option(i.name+' · catalog', 'catalog:'+i.id));
  if([...$('base').options].some(o=>o.value===old))$('base').value=old;
}
function render() {
  $('tabs').replaceChildren();
  for(const [k,label] of Object.entries(kinds)){
    const b=el('button',label+'  '+state.inventory.filter(i=>i.kind===k).length,k===kind?'active':'');
    b.onclick=()=>{kind=k;selected=null;render();$('detailTitle').textContent='Select an item';$('detailBody').textContent='Choose equipment to inspect its recorded stats.'};$('tabs').append(b);
  }
  $('rankHead').textContent=kind==='weapon'?'DPS ~':'Physical DR';
  const term=$('search').value.toLowerCase(), container=$('container').value, character=$('character').value;
  const items=state.inventory.filter(i=>i.kind===kind && i.name.toLowerCase().includes(term) && (!container||i.container===container) && (!character||i.character===character)).sort((a,b)=>{
    const x=rank(a), y=rank(b); if(x==null && y!=null)return 1;if(y==null && x!=null)return -1;
    return (x==null?0:y-x)||a.name.localeCompare(b.name);
  });
  $('rows').replaceChildren();
  for(const i of items){
    const tr=el('tr',undefined,selected===i.id?'selected':'');
    tr.tabIndex=0;tr.append(el('td',i.name),el('td',i.level||'—'),el('td',rank(i)==null?'—':fmt(rank(i))),el('td',i.container.replace('Inventory','')));
    tr.onclick=()=>inspect(i);tr.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();inspect(i)}};$('rows').append(tr);
  }
  $('count').textContent=items.length+' items · ranked by '+(kind==='weapon'?'estimated firing DPS (reload excluded)':'physical resistance');
}
function inspect(i){
  selected=i.id;render();$('detailTitle').textContent=i.name;
  const body=$('detailBody');body.replaceChildren(el('p',i.character+' · '+i.container+' · Level '+i.level+' · '+i.stars+' stars'));
  const imp=state.provenance?.inventory_import;
  body.append(el('p','Imported item card · '+(imp?.imported_at ? new Date(imp.imported_at).toLocaleString() : 'import date unknown')+(imp ? ' · import #'+imp.id : '')));
  body.append(el('p','DPS is a firing-only approximation; reloads, target and conditional effects are not modeled.'));
  const stats=el('div');statRows(stats,observed(i));body.append(stats);
  const use=el('button','Compare with this item in simulator');use.onclick=()=>{referenceInventoryId=i.id;$('simKind').value=i.kind;$('baseSearch').value=i.name;populateBases();updateMods();notice('Select the base and installed mods manually. This item is a comparison reference, not a confirmed match.');document.querySelector('.simulator').scrollIntoView({behavior:'smooth'})};body.append(use);
  const saved=(state.configurations||[]).find(c=>c.item_id===i.id);
  if(saved){
    const stale=saved.catalog_snapshot_id!==state.provenance?.catalog_snapshot?.id;
    body.append(el('p','Saved manual selection · '+(stale?'catalog changed; review required':'catalog snapshot #'+saved.catalog_snapshot_id)+' · unspecified slots are unknown.'));
    const loadButton=el('button','Load saved selection');loadButton.disabled=stale;
    loadButton.onclick=()=>{
      const base=state.catalog.find(x=>x.id===saved.base_id && x.kind===i.kind);
      const mods=saved.mod_ids.map(id=>state.catalog.find(m=>m.id===id && m.targets?.includes(saved.base_id)));
      if(!base || mods.some(m=>!m)){notice('Saved selection is no longer available. Select the base and mods again.');return}
      referenceInventoryId=i.id;$('simKind').value=i.kind;$('baseSearch').value='';populateBases();$('base').value='catalog:'+base.id;$('simLevel').value=saved.level;updateMods();
      const selects=[...document.querySelectorAll('.modSelect')];
      if(mods.some(m=>!selects.some(s=>[...s.options].some(o=>o.value===m.id)))){notice('Some saved mods cannot be restored; review the selection.');return}
      for(const m of mods){const sel=selects.find(s=>[...s.options].some(o=>o.value===m.id));sel.value=m.id}
      project();notice('Loaded your manual selection; it has not been validated against the game.');document.querySelector('.simulator').scrollIntoView({behavior:'smooth'});
    };body.append(loadButton);
  }
  const label=el('label','Equipment category '), select=el('select');
  for(const [k,v] of Object.entries(kinds))select.add(new Option(v,k));select.value=i.kind;
  select.onchange=async()=>{try{await post('/api/kind',{id:i.id,kind:select.value});await load();inspect(state.inventory.find(x=>x.id===i.id))}catch(e){notice(e.message)}};
  label.append(select);body.append(label);
}
function baseRecord(){
  const value=$('base').value;
  if(value.startsWith('catalog:'))return state.catalog.find(i=>i.id===value.slice(8));
}
function updateMods(){
  $('modFields').replaceChildren();
  const base=baseRecord();
  if(base && $('base').value.startsWith('catalog:')){
    const slots=new Map();
    for(const m of state.catalog.filter(m=>['mod','legendary'].includes(m.kind)&&m.targets?.includes(base.id))){
      const key=m.kind+' / '+m.slot;if(!slots.has(key))slots.set(key,[]);slots.get(key).push(m);
    }
    for(const [slot,mods] of slots){
      const label=el('label',mods[0].slot_label || slot), sel=el('select');sel.className='modSelect';sel.add(new Option('Default',''));
      for(const m of mods)sel.add(new Option(m.name+(m.compatibility_status==='unverified_candidate'?' · eligibility unverified; effects not applied':m.source==='SeventySix.esm'?' · eligibility unverified'+(m.effects_unresolved?'; partial effects':''):m.effects_unresolved?' · partial effects':''),m.id));sel.onchange=project;label.append(sel);$('modFields').append(label);
    }
  }
  project();
}
async function project(){
  const seq=++request, value=$('base').value, base=baseRecord(), out=$('projection');
  if(!base){out.textContent='Select a base to view its available base stats and projection.';return}
  out.replaceChildren(el('p','Updating result…','empty'));
  try{
    const res=await post('/api/simulate',{base:value.startsWith('catalog:')?value.slice(8):value,mods:[...document.querySelectorAll('.modSelect')].map(x=>x.value).filter(Boolean),level:Number($('simLevel').value)});
    if(seq!==request)return;
    out.replaceChildren(el('h3',res.base.name+' · catalog result'));
    const snap=res.provenance?.catalog_snapshot;
    out.append(el('p','Catalog-derived values · '+(snap ? 'snapshot #'+snap.id+' ('+(snap.created_at ? new Date(snap.created_at).toLocaleString() : 'date unknown')+')' : 'snapshot unavailable')+' · game build and archive load order are not verified.'));
    out.append(resultSection('Base values',res.base.values,res.base.fields));
    const effectSection=el('section',undefined,'result-section');effectSection.append(el('h4','Selected effects and contributions'));
    if(!res.effects?.length)effectSection.append(el('p','No mods selected; no selected effect contributed.','empty'));
    for(const effect of res.effects||[]){
      const item=el('article',undefined,'effect-result');
      item.append(el('h5',effect.name+' · '+(effect.contributed?'contributed':'not applied')),el('p','Compatibility: '+effect.compatibility_status+' · '+effect.status),el('p',effect.compatibility_reason),el('p',effect.reason));
      for(const detail of effect.effects||[])item.append(el('p',(detail.stat ? (labels[detail.stat]||detail.stat)+': ' : '')+detail.status+' · '+detail.reason));
      effectSection.append(item);
    }
    out.append(effectSection);
    out.append(resultSection('Projected values',res.projected.values,res.projected.fields));
    const curve=res.projected.evidence?.curve;
    if(curve){const evidence=el('section',undefined,'result-section');evidence.append(el('h4','Curve evidence'),el('p','Curve point · '+curve.status+' · '+curve.reason));
      if(curve.point!==null&&curve.point!==undefined)evidence.append(el('p','Level '+curve.level+' point: '+fmt(curve.point)+' · '+(curve.path||'path unavailable')+' · source '+(curve.source||'unknown')+' · file SHA-256 '+(curve.file_sha256||'unknown')));
      if(curve.damage_estimate!==undefined)evidence.append(el('p','Damage estimate from this curve point: '+fmt(curve.damage_estimate)+' · partial estimate; not a confirmed final stat.'));
      out.append(evidence)}
    const range=res.projected.evidence?.range;
    if(range?.status==='estimated')out.append(el('p','Range estimate · raw maximum '+fmt(range.raw_max)+' × attachment adjustments → '+fmt(range.adjusted_max)+' × '+range.factor+'. Estimate is provisional.'));
    else if(range)out.append(el('p','Range estimate unavailable. '+(range.blockers||[]).join(' ')));
    const selectedItem=state.inventory.find(i=>i.id===referenceInventoryId && i.kind===base.kind);
    if(selectedItem){
      const observation=el('section',undefined,'result-section');observation.append(el('h4','Imported item-card observation · comparison only'),el('p',selectedItem.name+' · item identity and installed mods are not verified.'));
      const observedStats=el('div');statRows(observedStats,observed(selectedItem));observation.append(observedStats);out.append(observation);
      const box=el('label');const confirm=el('input');confirm.type='checkbox';
      box.append(confirm,document.createTextNode(' I selected this base and these mods for '+selectedItem.name+'. Unspecified slots remain unknown.'));
      const save=el('button','Save manual selection');save.type='button';
      save.onclick=async()=>{
        if(!confirm.checked){notice('Check the confirmation before saving.');return}
        const imp=state.provenance?.inventory_import, snapshot=state.provenance?.catalog_snapshot;
        if(!imp || !snapshot){notice('An active inventory import and catalog snapshot are required.');return}
        save.disabled=true;
        try{
          const payload={item_id:selectedItem.id,import_id:imp.id,catalog_snapshot_id:snapshot.id,base_id:base.id,level:Number($('simLevel').value),mod_ids:[...document.querySelectorAll('.modSelect')].map(x=>x.value).filter(Boolean),confirmed:true};
          const result=await post('/api/configuration',payload);
          state.configurations=[...(state.configurations||[]).filter(c=>c.item_id!==selectedItem.id),{...payload,confirmed_at:result.confirmed_at}];
          save.disabled=false;notice('Manual selection saved for this inventory import; game compatibility is not confirmed.');
        }
        catch(e){notice(e.message);save.disabled=false}
      };out.append(box,save);
    }
    const check=el('details');check.append(el('summary','Check another mod’s compatibility evidence'));
    check.append(el('p','Search catalog matches for this base, or include other and unknown targets. This checks evidence; it does not attach a mod or confirm in-game crafting.'));
    const search=el('input');search.placeholder='Enter at least two characters';const choices=el('select');
    const scope=el('label');const includeOthers=el('input');includeOthers.type='checkbox';scope.append(includeOthers,document.createTextNode(' Include other / unknown targets'));
    const count=el('p');const checkButton=el('button','Check mod');checkButton.type='button';const answer=el('p');const evidence=el('div');let checkRevision=0;
    const invalidate=()=>{checkRevision++;answer.textContent='';evidence.replaceChildren()};
    const updateChoices=()=>{invalidate();choices.replaceChildren(new Option('Select a mod',''));const result=ModSearch.search(state.catalog,base.id,search.value,includeOthers.checked,100);
      for(const item of result.items)choices.add(new Option(item.label,item.id));
      count.textContent=search.value.trim().length<2?'Enter at least two characters.':result.total===0?'No results in this scope; check other / unknown targets if needed.':
        'Showing '+result.items.length+' of '+result.total+' results'+(result.truncated?' (refine the search)':'')+'. Catalog matches are unverified.';};
    search.oninput=updateChoices;includeOthers.onchange=updateChoices;choices.onchange=invalidate;
    checkButton.onclick=async()=>{if(!choices.value){answer.textContent='Select a mod first.';return}invalidate();const revision=checkRevision, selectedId=choices.value, selectedLabel=choices.selectedOptions[0].text;checkButton.disabled=true;
      try{const result=await post('/api/compatibility',{base:base.id,mod:selectedId});if(revision!==checkRevision || seq!==request)return;const m=result.evidence.selected[0];
        const keywords=m?.keyword_evidence||[], present=keywords.filter(x=>x.present_on_base===true).length, absent=keywords.filter(x=>x.present_on_base===false).length;
        answer.textContent='Checked: '+selectedLabel+' · Status: '+result.status.replaceAll('_',' ')+' · attachment point: '+(m?.header?.attach_point||'unknown')+' · default match: '+(m?.same_slot_defaults?.join(', ')||'none established')+(keywords.length?' · raw target-keyword evidence: '+present+' present, '+absent+' absent':'')+'. Keyword presence is not a full compatibility rule; game eligibility remains unknown.';
        if(result.evidence_storage) evidence.append(el('p',result.evidence_storage.saved?'Evidence saved for this game-data snapshot.':'Evidence was not saved: no active snapshot, or game data changed during the check. Run the check again after refresh.'));
        const observed=el('details');observed.append(el('summary','In-game attachment observations ('+(result.observations||[]).length+')'));
        observed.append(el('p','A successful attachment is evidence for the recorded build and configuration. This is a user report; it does not prove general compatibility or evaluate other conditions.'));
        for(const o of result.observations||[])observed.append(el('p','Reported attached · build '+o.game_build+' · configuration: '+o.configuration+(o.notes?' · '+o.notes:'')));
        const build=el('input');build.placeholder='Game build (for example, 1.7.28.16)';
        const config=el('textarea');config.placeholder='Exact observed item and installed configuration, including level, defaults and other mods; describe anything unknown';
        const notes=el('textarea');notes.placeholder='Optional notes or evidence reference';
        const confirmLabel=el('label'), confirmObserved=el('input');confirmObserved.type='checkbox';
        confirmLabel.append(confirmObserved,document.createTextNode(' I personally observed this exact mod attached to this item in game, and identified both records.'));
        const saveObservation=el('button','Record observed attachment');saveObservation.type='button';
        saveObservation.onclick=async()=>{if(!confirmObserved.checked){notice('Confirm the exact item and mod before recording.');return}
          saveObservation.disabled=true;
          try{await post('/api/compatibility/observation',{snapshot_id:result.provenance?.catalog_snapshot?.id,base_id:base.id,mod_id:selectedId,game_build:build.value,configuration:config.value,notes:notes.value,confirmed:true});
            notice('Observation recorded for this snapshot. Run Check mod to see it.');saveObservation.disabled=false;}
          catch(err){notice(err.message);saveObservation.disabled=false}};
        if(result.evidence_storage?.saved)observed.append(build,config,notes,confirmLabel,saveObservation);
        evidence.append(observed);
        const trace=result.item_list_and_condition_trace;
        if(trace){const ordinary=trace.scan_summary?.distribution_scan==='not_searched_ordinary_mod';const detail=el('details');detail.append(el('summary',ordinary?trace.recipes.length+' related crafting recipe(s)':trace.matches.length+' distribution records · '+trace.recipes.length+' related recipes'));
          detail.append(el('p','These are indexed record relationships. List, recipe, and mod conditions are not evaluated; a match does not confirm eligibility.'));
          const list=el('ul');for(const d of trace.matches){const n=d.item_list_evidence.paths.length;list.append(el('li',(d.lgdi_editor_id||d.lgdi_form_id)+' · '+n+' item-list path(s) · '+d.mod_collection_evidence.length+' linked mod root(s) · '+d.filters.length+' filter(s)'));}detail.append(list);
          for(const r of trace.recipes){detail.append(el('p','Recipe '+(r.editor_id||r.form_id)+' · '+r.raw_conditions_and_requirements.length+' raw requirement field(s)'));
            for(const field of r.raw_conditions_and_requirements){if(field.tag!=='CTDA')continue;const c=field.condition_details, structure=field.condition_structure;
              const compare=structure?.comparison?.status==='literal'?structure.comparison.value:structure?.comparison?.status==='global_reference'?'global '+structure.comparison.form_id:'unresolved';
              detail.append(el('p','Condition '+(c?.function_name||('function '+(field.layout?.function_id??'unknown')))+' · '+(structure?.operator||'operator unknown')+' '+compare+' · run on '+(structure?.run_on||'unknown')+(structure?.flags?.or_flag?' · OR flag set':'')+' · not evaluated'));}
            for(const source of r.learn_recipe_from||[])detail.append(el('p','Recipe learning source: '+(source.editor_id||source.form_id||'unresolved')+(source.same_as_selected_base?' · references selected base':'')+'. This does not establish attachment eligibility.'));}
          if(ordinary)detail.append(el('p','Legendary distribution lists were not searched for this ordinary mod. Recipe and mod conditions are not evaluated.'));
          else if(trace.incomplete_scan)detail.append(el('p','The legendary distribution scan is incomplete; missing paths do not establish incompatibility.'));
          if(trace.index_coverage && !trace.index_coverage.condition_forms_indexed)detail.append(el('p','No condition forms are indexed. Refresh game data with the updated app to attempt to index them.'));
          const raw=el('details');raw.append(el('summary','View paths and raw conditions'));const pre=el('pre',JSON.stringify(trace,null,2));pre.style.whiteSpace='pre-wrap';pre.style.overflowWrap='anywhere';raw.append(pre);detail.append(raw);evidence.append(detail);}
      }catch(e){if(revision===checkRevision && seq===request)answer.textContent=e.message}finally{checkButton.disabled=false}};
    check.append(search,scope,count,choices,checkButton,answer,evidence);out.append(check);
    const button=el('button','Inspect game-data trace');button.type='button';
    button.onclick=async()=>{
      button.disabled=true;
      try {
        const reference=state.inventory.find(i=>i.id===referenceInventoryId && i.kind===base.kind);
        const data=await post('/api/trace',{base:base.id,mods:[...document.querySelectorAll('.modSelect')].map(x=>x.value).filter(Boolean),level:Number($('simLevel').value),inventory_reference_id:reference?.id??null});
        if(seq!==request)return;
        const details=el('details');details.open=true;details.append(el('summary','Record trace · partial'));
        details.append(el('p','Selected configuration is manual; indexed links and raw operations do not prove in-game compatibility or final stats.'));
        if(data.base)details.append(el('p','Base: '+data.base.name+' · '+data.base.signature+' '+data.base.form_id+' · level '+data.level+' · raw base damage '+fmt(data.base.raw_stats?.damage)));
        if(data.observed_card)details.append(el('p','Manually selected inventory reference: '+data.observed_card.name+' · exported damage '+fmt(data.observed_card.stats?.damage)+' · exported display range '+fmt(data.observed_card.stats?.display_range_exported)+'; matching base and installed mods unverified.'));
        for(const curve of data.curves)details.append(el('p',curve.field+' → '+curve.form_id+' · '+(curve.path||'archive entry unresolved')+' · selected level point '+fmt(curve.point)));
        for(const link of data.links.filter(x=>x.kind==='default template include'||x.kind==='user-selected catalog mod'))details.append(el('p',link.kind+' → '+link.to+' · '+link.status));
        for(const a of data.attachment_evidence?.selected||[]){
          details.append(el('p',(a.name||a.form_id)+' · selected attachment point '+(a.header?.attach_point||'unknown')+' · matching default roots '+(a.same_slot_defaults.join(', ')||'none established')+' · game eligibility and replacement unknown.'));
        }
        if(data.effects?.length){
          const effects=el('details');effects.append(el('summary',data.effects.length+' enchantment effect records · not applied'));
          effects.append(el('p','These are linked source records. Effect values, conditions and runtime behavior are unresolved.'));
          const list=el('ul');for(const e of data.effects)list.append(el('li','ENCH '+e.enchantment_id+' → MGEF '+e.magic_effect_id+' '+(e.magic_effect_editor_id||'')+(e.linked_perk?' → PERK '+e.linked_perk.form_id+' '+(e.linked_perk.editor_id||''):'')+(e.effect_curve?' · curve '+e.effect_curve.path+' (input unresolved)':'')+' · '+e.conditions.length+' condition field(s)'));effects.append(list);details.append(effects);
        }
        if(data.legendary_distributions){
          const dist=el('details');dist.append(el('summary',data.legendary_distributions.matches.length+' legendary distribution paths · structural evidence only'));
          dist.append(el('p','These records reference lists containing the base. They do not confirm crafting eligibility, drop probability, or mod compatibility. Conditions and templates remain unresolved.'));
          const list=el('ul');for(const m of data.legendary_distributions.matches)list.append(el('li',(m.editor_id||m.form_id)+' → '+m.path.map(n=>n.editor_id||n.form_id).join(' → ')));dist.append(list);details.append(dist);
        }
        if(data.range?.raw_max_range!=null)details.append(el('p','Raw reach '+fmt(data.range.raw_reach)+' · min range '+fmt(data.range.raw_min_range)+' · max range '+fmt(data.range.raw_max_range)+' · projectile range '+fmt(data.range.projectile_range)+' (raw units; no card conversion established)'));
        const blockers=el('details');blockers.append(el('summary',data.blockers.length+' unresolved items'));const list=el('ul');for(const b of data.blockers)list.append(el('li',b));blockers.append(list);details.append(blockers);
        const raw=el('details');raw.append(el('summary','Full record links, operations and provenance'));const pre=el('pre',JSON.stringify(data,null,2));pre.style.whiteSpace='pre-wrap';pre.style.overflowWrap='anywhere';raw.append(pre);details.append(raw);out.append(details);button.remove();
      }catch(e){notice(e.message);button.disabled=false}
    };out.append(button);
  }catch(e){if(seq===request){out.replaceChildren(el('p',e.message,'error'));}}
}
async function post(url,data){
  const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const j=await r.json();if(!r.ok)throw Error(j.error||'Request failed');return j;
}
function notice(s){$('notice').textContent=s}
async function load(){state=await (await fetch('/api/state')).json();refresh()}
$('inventoryFile').onchange=async e=>{const f=e.target.files[0];if(!f)return;try{const r=await post('/api/inventory',{text:await f.text()});referenceInventoryId=null;await load();notice('Imported '+r.count+' equipment entries. Previous inventory replaced.')}catch(err){notice(err.message)}e.target.value=''};
$('catalogFile').onchange=async e=>{const f=e.target.files[0];if(!f)return;try{const r=await post('/api/catalog',JSON.parse(await f.text()));await load();notice('Upserted '+r.count+' catalog records.')}catch(err){notice(err.message)}e.target.value=''};
for(const id of ['search','container','character'])$(id).oninput=render;
$('base').onchange=updateMods;
$('simLevel').oninput=project;
$('simKind').onchange=()=>{populateBases();updateMods()};
$('baseSearch').oninput=()=>{populateBases();updateMods()};
load().catch(e=>notice(e.message));

let pollTimer = null;
async function refreshStatus(){
  const r=await fetch('/api/refresh'); const data=await r.json();
  const st=data.state, config=data.settings;
  if(config.folder && !$('gameFolder').value)$('gameFolder').value=config.folder;
  if(config.strings && !$('stringsPath').value)$('stringsPath').value=config.strings;
  $('refreshGame').disabled=st.status==='running';
  $('saveRefresh').disabled=st.status==='running';
  if(st.status==='running'){
    notice(st.message+'…');
    pollTimer=setTimeout(pollRefreshStatus,2000);
  }else if(st.status==='complete'){
    notice('Game data refreshed. '+st.equipment+' equipment records and '+st.curves+' curves. '+st.warnings.join(' '));
    await load();
  }else if(st.status==='error') notice('Refresh failed. '+st.message+' Previous data was preserved.');
}
async function pollRefreshStatus(){
  try { await refreshStatus(); }
  catch(e) {
    notice('Waiting for refresh status. '+e.message);
    pollTimer=setTimeout(pollRefreshStatus,3000);
  }
}
async function startRefresh(){
  try{
    if(!$('gameFolder').value.trim()){
      $('refreshSettings').hidden=false;
      notice('Enter your Fallout 76 game folder to set up refresh.');
      return;
    }
    await post('/api/refresh',{folder:$('gameFolder').value,strings:$('stringsPath').value});
    $('refreshSettings').hidden=true;
    if(pollTimer)clearTimeout(pollTimer);
    await refreshStatus();
  }catch(e){notice(e.message)}
}
$('refreshSetup').onclick=()=>{$('refreshSettings').hidden=!$('refreshSettings').hidden};
$('refreshGame').onclick=startRefresh;
$('saveRefresh').onclick=startRefresh;
pollRefreshStatus();
