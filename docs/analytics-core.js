'use strict';
/* Pure catalogue analytics; no external libraries or services. */
const AYLAnalytics = (() => {
  const labels = {article:'Articles',book:'Books',chapter:'Book chapters'};
  const fullName = p => [p[1],p[0]].filter(Boolean).join(' ');
  const unique = x => [...new Set(x || [])];
  const doi = p => /^10\.\d{4,9}\/\S+$/i.test(String(p.doi||'').trim().replace(/^https?:\/\/(dx\.)?doi\.org\//i,''));
  const date = p => (p.publicationDate || [p.year,0,0]).reduce((a,n)=>a*100+Number(n||0),0);
  function summarize(records, people, filters={}) {
    const keys=Object.keys(people);
    const dedup=[...new Map(records.map(p=>[p.id,p])).values()];
    const rows=dedup.filter(p=>(!filters.author || unique(p.lab).includes(filters.author)) && (!filters.type || p.type===filters.type) && (!filters.from || p.year>=Number(filters.from)) && (!filters.to || p.year<=Number(filters.to)));
    const count=Object.fromEntries(keys.map(k=>[k,{key:k,name:fullName(people[k]),n:0,doi:0,shared:0}]));
    const edges=new Map(), years=new Map(), venues=new Map(), types=new Map();
    let doiCount=0,shared=0;
    for(const p of rows){
      const members=unique(p.lab).filter(k=>Object.hasOwn(count,k)).sort();
      const has=doi(p),joint=members.length>=2;
      doiCount+=Number(has); shared+=Number(joint);
      years.set(p.year,(years.get(p.year)||0)+1);types.set(p.type,(types.get(p.type)||0)+1);
      if(p.type==='article' && String(p.venue||'').trim()){
        const name=p.venue.trim().replace(/\s+/g,' ');const key=name.normalize('NFC').toLocaleLowerCase('en');
        if(!venues.has(key))venues.set(key,{name,n:0});venues.get(key).n++;
      }
      for(const k of members){count[k].n++;count[k].doi+=Number(has);count[k].shared+=Number(joint);}
      members.forEach((a,i)=>members.slice(i+1).forEach(b=>{const key=a+'|'+b;if(!edges.has(key))edges.set(key,{a,b,n:0,works:[]});const e=edges.get(key);e.n++;e.works.push(p);}));
    }
    const allYears=dedup.map(p=>p.year).filter(Number.isInteger);
    const start=Number(filters.from)||Math.min(...allYears),end=Number(filters.to)||Math.max(...allYears);
    const annual=Number.isFinite(start)&&Number.isFinite(end)&&start<=end?Array.from({length:end-start+1},(_,i)=>({year:start+i,n:years.get(start+i)||0})):[];
    return {rows, total:rows.length,doiCount,shared,annual,people:Object.values(count),pairs:[...edges.values()].sort((a,b)=>b.n-a.n||a.a.localeCompare(b.a)||a.b.localeCompare(b.b)),venues:[...venues.values()].sort((a,b)=>b.n-a.n||a.name.localeCompare(b.name)),types:[...types.entries()].map(([key,n])=>({key,name:labels[key]||key,n})).sort((a,b)=>b.n-a.n||a.name.localeCompare(b.name))};
  }
  const csvCell=x=>'"'+String(x??'').replace(/^[\s]*[=+\-@\t\r]/,m=>"'"+m).replaceAll('"','""')+'"';
  function csv(summary,people){
    const header=['Catalogue ID','Title','Year','Type','Outlet','DOI','WoS Accession Number','Registered researchers','Source'];
    const rows=summary.rows.slice().sort((a,b)=>date(b)-date(a)||a.id-b.id).map(p=>[p.id,p.title,p.year,p.type,p.venue,p.doi,p.wos||'',unique(p.lab).filter(k=>people[k]).map(k=>fullName(people[k])).join('; '),p.source||'Original catalogue']);
    return '\uFEFF'+[header,...rows].map(r=>r.map(csvCell).join(',')).join('\r\n');
  }
  return {summarize,fullName,csv,date};
})();
if(typeof module!=='undefined' && module.exports)module.exports=AYLAnalytics;
