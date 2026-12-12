'use strict';
const typeName = {article:'Article', chapter:'Book chapter', book:'Book'};
const fullName = ([family,given]) => [given,family].filter(Boolean).join(' ');
const compactName = ([family,given]) => given ? family + ', ' + given.split(/\s+/).map(s=>s[0]+'.').join(' ') : family;
const names = item => item.group ? [item.group] : item.authors.map(fullName);
const workCount = n => n+' '+(n===1?'publication':'publications');
const linkLabel = p => p.doi ? 'DOI' : p.id===18 ? 'Catalogue' : p.id===39 ? 'PDF' : p.id===15 ? 'Issue' : p.wos ? 'WoS record' : p.source?.startsWith('ORCID') ? 'Source' : 'Article';
const translit = Object.fromEntries(Array.from('абвгдђежзијклљмнњопрстћуфхцчџш', (c,i)=>[c,'a b v g d dj e z z i j k l lj m n nj o p r s t c u f h c c dz s'.split(' ')[i]]));
function normalise(x) {
  return String(x).toLowerCase().replace(/[а-яђјљњћџ]/g, c=>translit[c]||c)
    .normalize('NFD').replace(/\p{M}/gu,'').replaceAll('đ','dj').replaceAll('ı','i')
    .replace(/[^\p{L}\p{N}]+/gu,' ').trim();
}
function variants(value) {
  const clean=normalise(value);
  return clean.includes('dj') ? clean+' '+clean.replaceAll('dj','d') : clean;
}
const hasTerm=(text,term)=>text.startsWith(term)||text.includes(' '+term);
const meta = new Map(publications.map(p=>{
  const text=variants([p.title,p.alternate,p.venue,p.doi,p.wos,p.year,p.lang,p.publisher,names(p).join(' '),p.editors?.map(fullName).join(' '),p.note?.match(/ISBN ([-0-9]+)/)?.[1]].filter(Boolean).join(' '));
  const contributors=(collaborationIndex[p.id]||[]).map(raw=>({raw,flat:variants(raw)}));
  return [p.id,{text,contributors}];
}));
const firstAuthor = p => p.group || p.authors[0]?.[0] || p.title;
const alphabet = new Intl.Collator('en',{sensitivity:'base',numeric:true});
function filterWorks({q='',type='',author='',year='',sort=''}) {
  const query=q.trim().replace(/^https?:\/\/(dx\.)?doi\.org\//i,'').replace(/^doi\s*:\s*/i,'');
  const terms=normalise(query).split(' ').filter(Boolean);
  const doiSearch=/^10\.\d{4,9}\//.test(query);
  const wosSearch=/^WOS:\d+$/i.test(query);
  const visible=publications.filter(p=>{
    if((author && !p.lab.includes(author)) || (year && p.year!==Number(year)) || (type && p.type!==type))return false;
    if(doiSearch)return String(p.doi||'').toLowerCase().includes(query.replace(/[.,]$/,'').toLowerCase());
    if(wosSearch)return String(p.wos||'').toUpperCase()===query.toUpperCase();
    const m=meta.get(p.id);
    const remaining=terms.filter(word=>!hasTerm(m.text,word));
    return !remaining.length || m.contributors.some(c=>remaining.every(word=>hasTerm(c.flat,word)));
  });
  return visible.sort((a,b)=>{
    const titleOrder=alphabet.compare(a.title,b.title);
    if(sort==='title')return titleOrder;
    if(sort==='name')return alphabet.compare(firstAuthor(a),firstAuthor(b)) || b.year-a.year || titleOrder;
    const date=p=>(p.publicationDate||[p.year,0,0]).reduce((acc,n)=>acc*100+n,0);
    return (sort==='oldest'?date(a)-date(b):date(b)-date(a)) || titleOrder;
  });
}
function sourceLine(p) {
  if(p.type==='book')return p.venue;
  const at=p.volume ? p.volume+(p.issue ? '('+p.issue+')':'') : '';
  const pages=p.pages.replaceAll('-','–');
  return [p.venue,at,p.type==='chapter'?'pp. '+pages:pages].filter(Boolean).join(', ');
}
function reference(p) {
  const list=p.group?[p.group]:p.authors.map(compactName);
  let by=list.length>20 ? list.slice(0,19).join(', ')+', … '+list.at(-1) :
    list.length>1 ? list.slice(0,-1).join(', ')+', & '+list.at(-1) : list[0];
  const title=p.title+(/[.?!]$/.test(p.title)?'':'.');
  let outlet=sourceLine(p);
  if(p.type==='chapter')outlet=(p.editors?.length?'In '+p.editors.map(compactName).join(', ')+' (Eds.), ':'In ')+p.venue+(p.pages?' (pp. '+p.pages.replace('-','–')+')':'')+(p.publisher?'. '+p.publisher:'');
  if(p.type==='book')outlet=p.publisher;
  if(p.authorsIncomplete && p.orcidCitation && p.orcidCitationType?.toLowerCase()!=='bibtex')return p.orcidCitation+(p.wos?' [WoS: '+p.wos+']':'')+' [ORCID citation; author list not verified]';
  return (by||'[Author list unavailable]')+' ('+p.year+'). '+title+(outlet?' '+outlet+'.':'')+(p.url?' '+p.url:'')+(p.wos?' ['+p.wos+']':'')+(p.authorsIncomplete?' [Author list incomplete]':'');
}
function ris(p){
  const rows=[];
  function add(code,s){if(s)rows.push(code+'  - '+String(s).replace(/[\r\n]+/g,' '));}
  add('TY',{article:'JOUR',chapter:'CHAP',book:'BOOK'}[p.type]);
  add('TI',p.title);
  if(p.group)add('AU',p.group);else p.authors.forEach(a=>add('AU',a.filter(Boolean).join(', ')));
  p.editors?.forEach(a=>add('ED',a.filter(Boolean).join(', ')));
  add('PY',p.year);
  if(p.type!=='book')add(p.type==='chapter'?'T2':'JO',p.venue);
  add('VL',p.volume);add('IS',p.issue);
  const [from,to]=p.pages.split('-');add('SP',from);add('EP',to);
  add('PB',p.publisher);add('CY',p.place);add('DO',p.doi);add('UR',p.url);
  add('AN',p.wos);if(p.note)add('N1',p.note);if(p.authorsIncomplete)add('N1','ORCID author list incomplete; verify before citing.');if(p.orcidCitation)add('N1','ORCID source citation: '+p.orcidCitation);
  return rows.join('\r\n')+'\r\nER  -';
}
function bibtex(p){
  const key=normalise(firstAuthor(p)).replaceAll(' ','').slice(0,18)+p.year+'ayl'+p.id;
  const at={article:'article',chapter:'incollection',book:'book'}[p.type];
  const fields=[];
  const clean=v=>String(v).replace(/[{}]/g,'').replace(/[&$%#_]/g,ch=>'\\'+ch);
  function add(k,v,protect=false){
    if(v)fields.push('  '+k+' = {'+(protect?'{'+clean(v)+'}':clean(v))+'}');
  }
  add('author',p.group || p.authors.map(a=>a.filter(Boolean).join(', ')).join(' and '),!!p.group);
  add('title',p.title,true);add('year',p.year);
  if(p.type!=='book')add(p.type==='chapter'?'booktitle':'journal',p.venue);
  add('editor',p.editors?.map(a=>a.filter(Boolean).join(', ')).join(' and '));
  add('volume',p.volume);add('number',p.issue);add('pages',p.pages.replace('-','--'));
  add('publisher',p.publisher);add('address',p.place);
  if(p.doi)fields.push('  doi = {'+p.doi+'}');
  add('url',p.url);
  add('note',[p.note,p.wos,p.authorsIncomplete?'ORCID author list incomplete; verify before citing.':'',p.orcidCitation?'ORCID source citation available in catalogue':''].filter(Boolean).join('; '));
  return '@'+at+'{'+key+',\n'+fields.join(',\n')+'\n}';
}
function exportText(data,format) {
  if(format==='ris')return data.map(ris).join('\r\n\r\n')+'\r\n';
  if(format==='bib')return data.map(bibtex).join('\n\n')+'\n';
  if(format==='txt')return data.map(reference).join('\n\n');
  const header=['Year','Type','Title','Authors','Lab authors and contributors','Journal, book or publisher','Volume','Issue','Pages or article number','DOI','WoS Accession Number','URL','Note','Author list incomplete','ORCID source citation'];
  const lines=data.map(p=>[p.year,typeName[p.type],p.title,names(p).join('; '),p.lab.map(k=>fullName(labPeople[k])).join('; '),p.venue,p.volume,p.issue,p.pages,p.doi,p.wos||'',p.url,p.note||'',p.authorsIncomplete?'Yes':'No',p.orcidCitation||'']);
  return '\uFEFF'+[header,...lines].map(fields=>fields.map(x=>'"'+String(x??'').replace(/^[\s]*[=+\-@\t\r]/,m=>"'"+m).replaceAll('"','""')+'"').join(',')).join('\r\n')+'\r\n';
}
function saveData(rows,format){
  if(!rows.length)return;
  const blob=new Blob([exportText(rows,format)],{type:({ris:'application/x-research-info-systems',bib:'application/x-bibtex',csv:'text/csv',txt:'text/plain'})[format]+';charset=utf-8'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download='Active-Youth-Lab-'+(rows.length===1?rows[0].id:'publications')+'.'+format;
  document.body.append(a);
  a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}

function initCatalog(){
  const $=s=>document.getElementById(s);
  const query=$('query'),author=$('author'),year=$('year'),type=$('type'),sort=$('sort');
  const barFrame=$('histogram'),inspect=$('year-inspect');
  const modal=$('citation'),count=$('results-count'),results=$('results'),pages=$('pages');
  const menu=$('export-menu'),menuToggle=$('export');
  const size=8;
  const years=[...new Set(publications.map(p=>p.year))].sort((a,b)=>b-a);
  const minYear=years.at(-1), maxYear=years[0];
  let visible=[],page=1,selected=null,referenceStyle='txt';
  const quote='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 5H5a2 2 0 0 0-2 2v5a2 2 0 0 0 2 2h1l-2 5h3l3-6zm11 0h-5a2 2 0 0 0-2 2v5a2 2 0 0 0 2 2h1l-2 5h3l3-6z"/></svg>';
  const chain='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 15 6-6M8 10l-2 2a4.5 4.5 0 1 0 6 6l2-2M16 14l2-2a4.5 4.5 0 1 0-6-6l-2 2"/></svg>';
  const copy='<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 5V4q0-1-2-1H5Q3 3 3 5v9q0 2 2 2"/></svg>';
  const safe=s=>String(s).replace(/[&<>"']/g,v=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[v]));
  const state=()=>({q:query.value.trim(),author:author.value,year:year.value,type:type.value,sort:sort.value});
  function writeURL(){
    const url=new URL(location.href);
    url.search='';
    const args={...state(),page:page>1?page:'',work:selected?.id};
    for(const [k,v] of Object.entries(args))if(v)url.searchParams.set(k,v);
    // Some browsers restrict history updates when the directory is opened locally.
    if(location.protocol!=='file:')history.replaceState(null,'',url);
  }
  Object.entries(labPeople).forEach(([k,name])=>author.add(new Option(fullName(name),k)));
  years.forEach(n=>year.add(new Option(String(n),String(n))));
  barFrame.style.setProperty('--columns',maxYear-minYear+1);
  const bars=[];
  for(let y=minYear;y<=maxYear;y++){
    const b=document.createElement('button');
    b.type='button';b.dataset.year=y;
    const tick=y===minYear||y===maxYear||y%5===0&&maxYear-y>1;
    b.innerHTML='<span class="year-bar"></span><span class="year-tick">'+(tick?y:'')+'</span>';
    b.addEventListener('click',()=>{year.value=year.value===String(y)?'':String(y);refresh();});
    b.addEventListener('mouseenter',()=>inspect.textContent=b.getAttribute('aria-label'));
    b.addEventListener('focus',()=>inspect.textContent=b.getAttribute('aria-label'));
    b.addEventListener('mouseleave',chartLabel);
    b.addEventListener('blur',chartLabel);
    bars.push(b);
    barFrame.append(b);
  }
  function chartLabel(){
    inspect.textContent=year.value?year.value+' · '+workCount(visible.length):minYear+'–'+maxYear;
  }
  function chart(){
    const subset=filterWorks({...state(),year:''});
    const tally={};
    for(const p of subset)tally[p.year]=(tally[p.year]||0)+1;
    const peak=Math.max(1,...Object.values(tally));
    for(const b of bars){
      const n=tally[b.dataset.year]||0;
      const selected=year.value===b.dataset.year;
      b.classList.toggle('muted',!!year.value&&!selected);
      b.disabled=!n&&!selected;
      b.style.setProperty('--height',(n/peak)*100+'%');
      b.setAttribute('aria-label',b.dataset.year+' · '+workCount(n));
      b.setAttribute('aria-pressed',String(selected));
      b.querySelector('.year-bar').dataset.value=n?String(n):'';
    }
    chartLabel();
  }
  function brief(p){
    const list=names(p);
    if(!list.length)return 'Author list unavailable in ORCID';
    let shown=list.slice(0,3);
    if(list.length===4)shown=list;
    const terms=normalise(query.value).split(' ').filter(Boolean);
    const matching=name=>terms.length>0&&terms.every(t=>hasTerm(variants(name),t));
    let selectedAuthor='';
    if(author.value){
      const person=labPeople[author.value];
      selectedAuthor=list.find(n=>normalise(n).startsWith(normalise(person[1])+' ')&&normalise(n).endsWith(' '+normalise(person[0]))) || fullName(person);
    }
    const matched=selectedAuthor||list.find(matching)||meta.get(p.id).contributors.find(c=>matching(c.raw))?.raw;
    const extra=matched&&!shown.includes(matched)?' <span class="named-match">'+(p.group?'Contributor':p.authorsIncomplete?'Linked researcher':'Co-author')+' · '+safe(matched)+'</span>':'';
    return shown.map(n=>n===matched?'<strong>'+safe(n)+'</strong>':safe(n)).join(', ')+(list.length>shown.length?' et al.':'')+extra+(p.authorsIncomplete?' · Author list incomplete':'');
  }
  function row(p){
    return '<article class="entry"><div class="entry-meta"><span class="entry-year">'+p.year+'</span><span>'+typeName[p.type]+'</span></div>'+
     '<div class="entry-info"><h3><button type="button" class="paper-title" data-work="'+p.id+'" aria-haspopup="dialog" lang="'+(p.lang||'en')+'">'+safe(p.title)+'</button></h3>'+
     '<p class="byline">'+brief(p)+'</p><p class="venue">'+safe(sourceLine(p))+'</p></div>'+
     '<div class="entry-tools"><button type="button" class="cite" data-work="'+p.id+'" aria-label="Cite '+safe(p.title)+'" aria-haspopup="dialog">'+quote+'Cite</button>'+
     '<a class="paper-link" href="'+safe(p.url)+'" target="_blank" rel="noopener noreferrer" aria-label="Open '+linkLabel(p)+' for '+safe(p.title)+'">'+chain+linkLabel(p)+'</a></div></article>';
  }
  function render(){
    results.innerHTML=visible.slice((page-1)*size,page*size).map(row).join('') || '<div class="nothing"><h3>No matching publications</h3><p>Try another spelling or remove a filter.</p><button class="btn secondary" type="button" id="clear-all">Clear filters</button></div>';
    const total=Math.ceil(visible.length/size);
    count.textContent=workCount(visible.length);
    menuToggle.disabled=!visible.length;
    $('export-count').textContent=workCount(visible.length);
    $('reset').disabled=!Object.values(state()).some(Boolean)&&page===1;
    pages.innerHTML='';
    if(total>1){
      for(let i=0;i<=total+1;i++){
        const button=document.createElement('button');
        const n=i===0?page-1:i===total+1?page+1:i;
        button.type='button';button.disabled=n<1||n>total;
        button.textContent=i===0?'Previous':i===total+1?'Next':String(i);
        if(i>0&&i<=total)button.setAttribute('aria-label','Page '+i);
        if(i===page)button.setAttribute('aria-current','page');
        button.addEventListener('click',()=>{
          page=n;render();writeURL();count.focus({preventScroll:true});$('results-top').scrollIntoView({block:'start'});
        });
        pages.append(button);
      }
    }
  }
  function refresh(keepPage=false){
    if(!keepPage)page=1;
    visible=filterWorks(state());
    page=Math.max(1,Math.min(page,Math.ceil(visible.length/size)));
    chart();render();writeURL();toggleExport(false);
  }
  function toggleExport(open){
    menu.hidden=!open;
    menuToggle.setAttribute('aria-expanded',String(open));
  }
  function reset(){
    for(const control of [query,author,year,type,sort])control.value='';
    refresh();
  }
  $('filters').addEventListener('submit',e=>{e.preventDefault();query.blur();$('results-top').scrollIntoView({block:'start'});});
  $('filters').addEventListener('reset',e=>{e.preventDefault();reset();query.focus({preventScroll:true});});
  query.addEventListener('input',()=>refresh());
  for(const control of [author,year,type,sort])control.addEventListener('change',()=>refresh());
  results.addEventListener('click',e=>{
    if(e.target.closest('#clear-all')){reset();query.focus();return;}
    const btn=e.target.closest('[data-work]');
    if(btn)openPaper(Number(btn.dataset.work));
  });
  menuToggle.addEventListener('click',()=>toggleExport(menu.hidden));
  document.addEventListener('click',e=>{if(!e.target.closest('.download-tools'))toggleExport(false);});
  document.addEventListener('focusin',e=>{if(!e.target.closest('.download-tools'))toggleExport(false);});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!menu.hidden){toggleExport(false);menuToggle.focus();}});
  menu.addEventListener('click',e=>{
    const b=e.target.closest('[data-export]');
    if(b){saveData(visible,b.dataset.export);toggleExport(false);menuToggle.focus();}
  });
  function fillSource(style){
    referenceStyle=style;
    $('source-code').textContent=exportText([selected],style).trim();
    $('source-code').classList.toggle('plain-text',style==='txt');
    modal.querySelectorAll('[data-style]').forEach(el=>el.setAttribute('aria-pressed',String(style===el.dataset.style)));
    $('copy-result').textContent='';
  }
  function openPaper(n){
    const p=publications.find(x=>x.id===n);
    if(!p)return;
    selected=p;
    const title=safe(p.title);
    const list=names(p);
    const byline=list.length>12?'<details class="author-list"><summary>All '+list.length+' authors</summary><p>'+safe(list.join(', '))+'</p></details>':'<p class="all-authors">'+safe(list.join(', ')||'Author list unavailable in ORCID')+'</p>';
    $('cite-body').innerHTML='<span class="label green">'+typeName[p.type]+' · '+p.year+'</span><h2 id="cite-title" lang="'+(p.lang||'en')+'">'+title+'</h2>'+
     byline+'<p class="venue">'+safe(sourceLine(p))+'</p>'+
     '<a class="persistent-link" href="'+safe(p.url)+'" target="_blank" rel="noopener noreferrer">'+chain+safe(p.doi||p.wos||({15:'Journal issue',16:'Journal article',18:'Library catalogue (PDF)',39:'Publisher’s PDF'})[p.id]||'Source record')+'</a>'+
     '<div class="lab-line"><strong>'+(p.group?'Lab contributors':p.authorsIncomplete?'Linked ORCID researchers':'Lab authors')+'</strong><div>'+p.lab.map(k=>'<a href="publications.html?author='+k+'">'+safe(fullName(labPeople[k]))+'</a>').join('')+'</div></div>'+
     (p.note?'<p class="record-note">'+safe(p.note)+'</p>':'')+(p.wos?'<p class="record-note">Web of Science: '+safe(p.wos)+'</p>':'')+(p.authorsIncomplete?'<p class="record-note">Author list incomplete or unavailable in ORCID. Verify before citing.</p>':'')+(p.orcidCitation?'<details><summary>Original ORCID citation</summary><p>'+safe(p.orcidCitation)+'</p></details>':'')+
     '<div class="cite-options" role="group" aria-label="Citation format"><button type="button" data-style="txt">Reference</button><button type="button" data-style="bib">BibTeX</button><button type="button" data-style="ris">RIS</button></div>'+
     '<pre id="source-code" tabindex="0"></pre><div class="clip-row"><button id="copy-cite" class="btn primary" type="button">'+copy+'Copy citation</button><button type="button" id="save-cite" class="btn secondary">Download</button></div><p id="copy-result" role="status"></p>';
    fillSource('txt');
    modal.showModal();modal.scrollTop=0;writeURL();
  }
  modal.addEventListener('close',()=>{selected=null;writeURL();});
  modal.addEventListener('click',async e=>{
    const format=e.target.closest('[data-style]');
    if(format){fillSource(format.dataset.style);return;}
    if(e.target.closest('#save-cite')){saveData([selected],referenceStyle);return;}
    if(e.target.closest('#copy-cite')){
      const code=$('source-code');
      try{await navigator.clipboard.writeText(code.textContent);$('copy-result').textContent='Citation copied.';}
      catch{
        const range=document.createRange();range.selectNodeContents(code);
        const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);
        $('copy-result').textContent='Reference selected. Choose Copy on your device.';
      }
    }
  });
  const args=new URLSearchParams(location.search);
  query.value=args.get('q')||'';
  for(const s of [year,type,author,sort])s.value=[...s.options].some(o=>o.value===args.get(s.id))?args.get(s.id):'';
  page=Number.parseInt(args.get('page'),10)||1;
  refresh(true);
  if(args.has('work'))openPaper(Number(args.get('work')));
}
if(typeof document!=='undefined')initCatalog();
