"""Read public ORCID works, enrich DOI metadata, and merge without deleting records."""
import datetime as dt
import json
import os
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs/publications-data.js'
STATUS = ROOT / 'docs/orcid-status.js'
PEOPLE = {
    'visnja': ('Đorđić', 'Višnja', '0000-0002-2788-493X'),
    'tanja': ('Tubić', 'Tatjana', '0000-0003-3628-4239'),
    'radenko': ('Matić', 'Radenko', '0000-0002-3059-2719'),
    'damjan': ('Jakšić', 'Damjan', '0000-0002-2278-0111'),
    'darinka': ('Korovljev', 'Darinka', '0000-0002-2510-3044'),
    'lidija': ('Marković', 'Lidija', '0000-0002-2068-8442'),
    'milorad': ('Jakšić', 'Milorad', '0000-0003-1792-0738'),
    'stefan': ('Maričić', 'Stefan', '0000-0001-9580-6944'),
    'stevo': ('Popović', 'Stevo', '0000-0002-6633-3575'),
    'selcuk': ('Akpınar', 'Selçuk', '0000-0002-9551-237X'),
}
LIMIT = 10


def doi_key(value):
    value = re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi\s*:\s*)', '', str(value or '').strip(), flags=re.I).strip().lower()
    return value if re.fullmatch(r'10\.\d{4,9}/\S+', value) else ''


def get_json(url, token=None):
    headers = {'Accept': 'application/json', 'User-Agent': 'ActiveYouthLab/2.1 (https://github.com/jaksicd222/active-youth-lab)'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
        headers['Accept'] = 'application/vnd.orcid+json'
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=25) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def date_tuple(obj):
    if not obj:
        return (0, 0, 0)
    try:
        return tuple(int((obj.get(key) or {}).get('value') or 0) for key in ('year', 'month', 'day'))
    except (ValueError, TypeError):
        return (0, 0, 0)


def candidates(payload):
    works = {}
    for group in payload.get('group', []):
        for summary in group.get('work-summary', []):
            date = date_tuple(summary.get('publication-date'))
            if not 1000 <= date[0] <= dt.date.today().year:
                continue
            for ident in (summary.get('external-ids') or {}).get('external-id', []):
                if str(ident.get('external-id-type', '')).lower() != 'doi' or ident.get('external-id-relationship') != 'self':
                    continue
                doi = doi_key(ident.get('external-id-value'))
                if doi:
                    works[doi] = max(date, works.get(doi, (0, 0, 0)))
    return sorted(works.items(), key=lambda item: (item[1], item[0]), reverse=True)[:LIMIT]


def read_catalog(path=DATA):
    s = path.read_text(encoding='utf-8')
    decoder = json.JSONDecoder()
    people = decoder.raw_decode(s.split('const labPeople =', 1)[1].lstrip())[0]
    publications = decoder.raw_decode(s.split('const publications =', 1)[1].lstrip())[0]
    return people, publications


def metadata(doi, date):
    # Crossref returns authoritative citation metadata for Crossref-registered DOIs.
    msg = get_json('https://api.crossref.org/works/' + quote(doi, safe=''))['message']
    if doi_key(msg.get('DOI')) != doi:
        raise ValueError('DOI mismatch')
    kind = {'journal-article': 'article', 'proceedings-article': 'article', 'book-chapter': 'chapter', 'book': 'book', 'monograph': 'book', 'edited-book': 'book'}.get(msg.get('type'))
    if not kind:
        raise ValueError('unsupported publication type: ' + str(msg.get('type')))
    title = (msg.get('title') or [''])[0]
    authors = [[a.get('family') or a.get('name') or '', a.get('given') or ''] for a in msg.get('author', [])]
    authors = [a for a in authors if a[0]]
    if not title or not authors:
        raise ValueError('incomplete citation')
    venue = (msg.get('container-title') or [msg.get('publisher') or ''])[0]
    result = dict(type=kind, title=title, year=date[0], venue=venue, volume=str(msg.get('volume') or ''), issue=str(msg.get('issue') or ''), pages=str(msg.get('page') or msg.get('article-number') or ''), doi=doi, url='https://doi.org/'+quote(doi, safe='/'), lab=[], authors=authors, source='ORCID/Crossref', publicationDate=list(date))
    if msg.get('publisher'):
        result['publisher'] = msg['publisher']
    if msg.get('editor'):
        result['editors'] = [[a.get('family') or a.get('name') or '', a.get('given') or ''] for a in msg['editor'] if a.get('family') or a.get('name')]
    return result


def merge(people, records, fetch_works, fetch_metadata, previous=None):
    people.update({k: list(v[:2]) for k, v in PEOPLE.items()})
    index = {}
    for item in records:
        key = doi_key(item.get('doi'))
        if key:
            index.setdefault(key, item)
    next_id = max((p['id'] for p in records), default=0) + 1
    prior = (previous or {}).get('authors', {})
    status = {'authors': {}}
    failures = []
    for key, (_, _, orcid) in PEOPLE.items():
        try:
            selected = candidates(fetch_works(orcid))
        except Exception as exc:
            failures.append(key + ': ORCID ' + type(exc).__name__)
            status['authors'][key] = {**prior.get(key, {'ids': []}), 'state': 'error'}
            continue
        ids, unresolved = [], []
        for doi, date in selected:
            item = index.get(doi)
            if item is None:
                try:
                    item = fetch_metadata(doi, date)
                except Exception as exc:
                    unresolved.append(doi)
                    failures.append(key + ': ' + doi + ' ' + type(exc).__name__)
                    continue
                item['id'] = next_id
                next_id += 1
                records.append(item)
                index[doi] = item
            if key not in item['lab']:
                item['lab'].append(key)
            ids.append(item['id'])
        old_ids = prior.get(key, {}).get('ids', [])
        # Incomplete retrieval must not erase the last successful profile list.
        if unresolved and old_ids:
            ids = list(dict.fromkeys(ids + old_ids))[:LIMIT]
        status['authors'][key] = {'ids': ids, 'selected': len(selected), 'unresolved': unresolved, 'state': 'partial' if unresolved else 'ok', 'checked': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}
    return status, failures


def atomic_write(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(value, encoding='utf-8')
    tmp.replace(path)


def main():
    token = os.environ.get('ORCID_TOKEN', '').strip()
    if not token:
        raise SystemExit('Missing ORCID_TOKEN repository secret. No catalogue changes made.')
    people, records = read_catalog()
    previous = {}
    if STATUS.exists():
        previous = json.JSONDecoder().raw_decode(STATUS.read_text(encoding='utf-8').split('const orcidStatus =', 1)[1].lstrip())[0]
    status, failures = merge(people, records, lambda oid: get_json(f'https://pub.orcid.org/v3.0/{oid}/works', token), metadata, previous)
    if all(v['state'] == 'error' for v in status['authors'].values()):
        raise SystemExit('All ORCID requests failed. No catalogue changes made.')
    status['lastRun'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    print(f'Catalogue: {len(records)} records; {len(failures)} unresolved requests')
    for failure in failures:
        print('WARNING:', failure)
    dump = lambda value: json.dumps(value, ensure_ascii=False, indent=2)
    atomic_write(DATA, '/* Active Youth Lab publications. Stable IDs; author pairs [family, given]. */\nconst labPeople = '+dump(people)+';\nconst publications = '+dump(records)+';\n')
    atomic_write(STATUS, 'const orcidStatus = '+dump(status)+';\n')

if __name__ == '__main__':
    main()
