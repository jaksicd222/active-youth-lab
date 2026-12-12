'use strict';
(() => {
  if (typeof publications === 'undefined' || typeof orcidStatus === 'undefined') return;
  const people = {'0000-0002-2788-493X':'visnja','0000-0003-3628-4239':'tanja','0000-0002-3059-2719':'radenko','0000-0002-2278-0111':'damjan','0000-0002-2510-3044':'darinka','0000-0002-2068-8442':'lidija','0000-0003-1792-0738':'milorad','0000-0001-9580-6944':'stefan','0000-0002-6633-3575':'stevo','0000-0002-9551-237X':'selcuk'};
  const byId = new Map(publications.map(p=>[p.id,p]));
  document.querySelectorAll('article.person').forEach(card=>{
    const orcid=card.querySelector('a[href^="https://orcid.org/"]');
    const key=orcid && people[orcid.href.split('/').pop()];
    if (!key) return;
    const count=publications.filter(p=>p.lab.includes(key)).length;
    let link=card.querySelector('.pub-link');
    if (!link) {link=document.createElement('a');link.className='pub-link';card.append(link);}
    link.href='publications.html?author='+encodeURIComponent(key);
    link.textContent=count+' '+(count===1?'publication':'publications');
    const status=orcidStatus.authors[key];
    if (!status || !status.ids.length) return;
    const section=document.createElement('details');
    const summary=document.createElement('summary');summary.textContent='Latest ORCID publications ('+status.ids.length+')';section.append(summary);
    const list=document.createElement('ol');
    status.ids.forEach(id=>{const p=byId.get(id);if(!p)return;const li=document.createElement('li');const a=document.createElement('a');a.href='publications.html?work='+id;a.textContent=p.title+' ('+p.year+')';li.append(a);list.append(li);});
    section.append(list);
    if(status.state!=='ok'){const note=document.createElement('small');note.textContent='Latest synchronization incomplete; previous verified records retained.';section.append(note);}
    card.append(section);
  });
  const indicator=document.getElementById('orcid-sync-status');
  if(indicator && orcidStatus.lastRun){const incomplete=Object.values(orcidStatus.authors).some(a=>a.state!=='ok');indicator.textContent='Last ORCID check: '+orcidStatus.lastRun.slice(0,10)+(incomplete?' (some records could not be refreshed).':'.');}
})();
