/* Pure catalog search for the simulator's evidence checker. */
(function (root) {
  'use strict';
  function search(catalog, baseId, input, includeOthers, limit) {
    const term=String(input || '').trim().toLowerCase();
    const cap=Number.isInteger(limit) && limit>0 ? limit : 100;
    if(term.length<2)return {items:[],total:0,matching:0,truncated:false};
    const equipment=new Map(catalog.filter(x=>['weapon','armor','power_armor'].includes(x.kind)).map(x=>[x.id,String(x.name || '')]));
    const matches=[];
    for(const m of catalog){
      if(!['mod','legendary'].includes(m.kind))continue;
      const targets=Array.isArray(m.targets)?m.targets:[];
      const isMatch=targets.includes(baseId);
      if(!includeOthers && !isMatch)continue;
      const names=[...new Set(targets.map(id=>equipment.get(id)).filter(Boolean))].sort((a,b)=>a.localeCompare(b));
      const identity=m.source_form_id || m.id;
      const searchable=[m.name,m.slot_label,m.slot,identity,...names].filter(Boolean).join(' ').toLowerCase();
      if(!searchable.includes(term))continue;
      const targetText=isMatch ? (equipment.get(baseId)||baseId) : names.length ? names.slice(0,2).join(', ')+(names.length>2?' +'+(names.length-2)+' more':'') : 'targets unknown';
      const status=isMatch?'catalog match; unverified':'other / unknown';
      matches.push({id:m.id,isMatch,name:String(m.name || ''),label:(m.name||'Unnamed')+' · '+targetText+' · '+identity+' · '+status});
    }
    matches.sort((a,b)=>Number(b.isMatch)-Number(a.isMatch) || a.name.localeCompare(b.name) || String(a.id).localeCompare(String(b.id)));
    const matching=matches.filter(x=>x.isMatch).length;
    return {items:matches.slice(0,cap),total:matches.length,matching,truncated:matches.length>cap};
  }
  const api={search};
  if(typeof module!=='undefined' && module.exports)module.exports=api;
  root.ModSearch=api;
})(typeof globalThis!=='undefined'?globalThis:this);
