"""FSFV 2022–2026: public ORCID retrieval, not authoritative WoS export.
Run next to FSFV_ORCID_radna_baza.csv. Python 3.9+, no packages required.
Required environment variable ORCID_TOKEN: existing GitHub Actions secret.
"""
import csv, json, os, re, time, unicodedata
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from collections import defaultdict

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'FSFV_ORCID_rezultati'
OUT.mkdir(exist_ok=True)
TOKEN = os.getenv('ORCID_TOKEN', '').strip()

def get(oid, part):
    headers = {'Accept': 'application/json', 'User-Agent': 'FSFV-bibliography/1.0'}
    if TOKEN: headers['Authorization'] = 'Bearer ' + TOKEN
    url = f'https://pub.orcid.org/v3.0/{oid}/{part}'
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=25) as res:
                return json.load(res)
        except HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 2: raise
            time.sleep(3 * (attempt + 1))
        except (URLError, TimeoutError):
            if attempt == 2: raise
            time.sleep(2 * (attempt + 1))

def at(obj, *keys):
    for key in keys:
        if not isinstance(obj, dict): return ''
        obj = obj.get(key)
    return obj if obj is not None else ''

def norm(value):
    value = str(value).lower().replace('đ', 'dj')
    return re.sub(r'[^a-z0-9]', '', ''.join(c for c in unicodedata.normalize('NFKD', value) if not unicodedata.combining(c)))

def ids(record):
    d, u = set(), set()
    for x in at(record, 'external-ids','external-id') or []:
        if x.get('external-id-relationship') not in (None, 'self'): continue
        v = str(x.get('external-id-value') or '').strip()
        t = str(x.get('external-id-type') or '').lower()
        if t == 'doi':
            v = re.sub(r'^https?://(?:dx\.)?doi\.org/|^doi:\s*', '', v, flags=re.I).lower()
            if v.startswith('10.'): d.add(v)
        match = re.fullmatch(r'(?:WOS:)?(\d{10,})', v, re.I)
        if match and (v.upper().startswith('WOS:') or t in ('wosuid','wos','wos-uid','web-of-science')):
            u.add('WOS:' + match.group(1))
    return d, u

def dump_csv(name, rows, fields):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)

def main():
    if not TOKEN: raise SystemExit('Missing ORCID_TOKEN repository secret; no retrieval attempted.')
    roster = list(csv.DictReader((ROOT/'FSFV_ORCID_radna_baza.csv').open(encoding='utf-8-sig')))
    links, statuses = [], []
    for i, p in enumerate(roster,1):
        name, oid = p['Ime i prezime'], p['ORCID'].strip()
        status={'ime':name,'orcid':oid,'status':'','broj_kandidata':'','broj_bez_godine':'','orcid_ime':''}
        statuses.append(status)
        print(f'[{i}/{len(roster)}] {name}',flush=True)
        if not oid: status['status']='Nema ORCID; dopunska WoS pretraga po imenu'; continue
        if p['Status identifikatora']=='Potrebna provera': status['status']='Sporni ORCID; izostavljen do provere identiteta'; continue
        try:
            person=get(oid,'person')
            actual=' '.join(str(at(person,'name',k,'value') or '') for k in ('given-names','family-name')).strip()
            status['orcid_ime']=actual
            if norm(actual)!=norm(name):
                # Different transliteration, name order or initials may be legitimate. Do not auto-attribute.
                status['status']='Ime se razlikuje ili nije javno; potrebna ručna provera'
                continue
            works=get(oid,'works')
            count=unknown=0
            for group in works.get('group',[]):
                summaries=group.get('work-summary') or []
                gd,gu=ids(group)
                for s in summaries:
                    d,u=ids(s); gd.update(d);gu.update(u)
                if not summaries: continue
                # Each assertion retains its own year/type; don't infer WoS document type.
                seen=set()
                for s in summaries:
                    title=at(s,'title','title','value')
                    year=at(s,'publication-date','year','value')
                    if not str(year).isdigit(): unknown+=1; continue
                    if not 2022<=int(year)<=2026: continue
                    typ=s.get('type','')
                    if typ not in ('journal-article','review'): continue
                    sd,su=ids(s)
                    # Group IDs can be ambiguous if conflicting; retain flags for review.
                    d=sd or gd; u=su or gu
                    key=(str(year),typ,norm(title),tuple(sorted(d)),tuple(sorted(u)))
                    if key in seen:continue
                    seen.add(key); count+=1
                    links.append({'ime':name,'orcid':oid,'godina':int(year),'naslov':title,'casopis':at(s,'journal-title','value'),'orcid_tip':typ,'doi':'; '.join(sorted(d)),'ut':'; '.join(sorted(u)),'izvor_unosa':at(s,'source','source-name','value'),'put_code':s.get('put-code',''),'status':'UT u ORCID; WoS tip i indeks nisu provereni' if u else 'ORCID kandidat; WoS nije proveren','orcid_url':f'https://orcid.org/{oid}','napomena':'Konflikt identifikatora' if len(d)>1 or len(u)>1 or len(gd)>1 or len(gu)>1 else ''})
            status.update(status='ORCID preuzet; javni zapisi mogu biti nepotpuni',broj_kandidata=count,broj_bez_godine=unknown)
        except Exception as e:
            status['status']=f'Greška preuzimanja: {type(e).__name__}' + (f' HTTP {e.code}' if isinstance(e, HTTPError) else '')
        time.sleep(.25)
    fields=['ime','orcid','godina','naslov','casopis','orcid_tip','doi','ut','izvor_unosa','put_code','status','orcid_url','napomena']
    dump_csv('autor_rad.csv',links,fields)
    dump_csv('status_autora.csv',statuses,['ime','orcid','orcid_ime','status','broj_kandidata','broj_bez_godine'])
    # Aggregate only unequivocal same UT or DOI; preserve ambiguous groups separately.
    by_doi=defaultdict(set)
    for r in links:
        if r['doi'] and ';' not in r['doi'] and r['ut'] and ';' not in r['ut']: by_doi[r['doi']].add(r['ut'])
    works={}
    for i,r in enumerate(links):
        doi,ut=r['doi'],r['ut']; conflict=r['napomena'] or (doi and len(by_doi[doi])>1)
        if conflict: key=f'REVIEW:{i}'
        elif ut: key=ut
        elif doi: key=next(iter(by_doi[doi])) if len(by_doi[doi])==1 else 'DOI:'+doi
        else: key=f'NO_ID:{i}' # no automatic fuzzy merge
        if key not in works: works[key]={**r,'kljuc':key,'autori_FSFV':set(),'izvorne_godine':set()}
        w=works[key];w['autori_FSFV'].add(r['ime']);w['izvorne_godine'].add(str(r['godina']))
        if ut:w['ut']=ut;w['status']=r['status']
        if doi and not w['doi']:w['doi']=doi
    result=[]
    for w in works.values():
        w['autori_FSFV']='; '.join(sorted(w['autori_FSFV']));w['izvorne_godine']='; '.join(sorted(w['izvorne_godine']));result.append(w)
    result.sort(key=lambda r:(-r['godina'],r['naslov']))
    dump_csv('radovi_kandidati.csv',result,['kljuc','godina','izvorne_godine','naslov','casopis','orcid_tip','doi','ut','autori_FSFV','status','napomena'])
    dump_csv('radovi_sa_UT.csv',[r for r in result if r['ut']],['kljuc','godina','izvorne_godine','naslov','casopis','orcid_tip','doi','ut','autori_FSFV','status','napomena'])
    (OUT/'radovi_kandidati.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    # Conservative selection; ORCID type is not equivalent to WoS document type.
    candidates=[r for r in result if r['ut'] and not r['napomena'] and not r['kljuc'].startswith('REVIEW:') and r['orcid_tip']=='journal-article' and ';' not in r['izvorne_godine'] and not re.search(r'^(corrigendum|erratum|correction|author correction|editorial|abstracts? from|retraction)\b',r['naslov'],re.I)]
    # Exclude conflicting type assertions within the same identifier.
    types=defaultdict(set)
    for r in links:
        if r['ut']: types[r['ut']].add(r['orcid_tip'])
        if r['doi']: types[r['doi']].add(r['orcid_tip'])
    candidates=[r for r in candidates if types[r['ut']] <= {'journal-article'} and types[r['doi']] <= {'journal-article'}]
    dump_csv('ut_article_candidates.csv',candidates,['kljuc','godina','izvorne_godine','naslov','casopis','orcid_tip','doi','ut','autori_FSFV','status','napomena'])
    counts={s['ime']:{'status':s['status'],'candidate_count':None} for s in statuses}
    for s in statuses:
        if s['status'].startswith('ORCID preuzet'):
            counts[s['ime']]['candidate_count']=sum(s['ime'] in r['autori_FSFV'].split('; ') for r in candidates)
    summary={'roster_count':len(roster),'retrieved_count':sum(s['status'].startswith('ORCID preuzet') for s in statuses),'unique_work_candidates':len(result),'unique_ut_article_candidates':len(candidates),'by_year':{str(y):sum(r['godina']==y for r in candidates) for y in range(2022,2027)},'by_author':counts,'limitation':'Provisional roster and ORCID evidence only. No live WoS document type or index verification. Null means not processed; zero means no qualifying ORCID evidence, not absence of WoS articles.'}
    (OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
    if not summary['retrieved_count']: raise SystemExit('No ORCID profiles retrieved. See status_autora.csv.')
    print(f'Završeno: {len(result)} radnih zapisa, {len(links)} veza autora i rada. Pogledati status_autora.csv. Ovo nije kompletan potvrđeni WoS izvoz.')

if __name__=='__main__':main()
