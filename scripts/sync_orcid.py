"""Read public ORCID works with DOI, WoS or ORCID identity; preserve catalogue history."""
import datetime as dt
import json
import os
import re
import time
import unicodedata
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote, urlsplit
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
    headers = {'Accept': 'application/json', 'User-Agent': 'ActiveYouthLab/2.2.2 (https://github.com/jaksicd222/active-youth-lab)'}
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


WORK_TYPES = {'journal-article': 'article', 'conference-paper': 'article',
              'book': 'book', 'book-chapter': 'chapter', 'book-section': 'chapter',
              'journal-issue': 'article', 'review': 'article'}


def wos_key(value):
    value = str(value or '').strip().upper()
    if re.fullmatch(r'(?:WOS:)?[0-9]{15}', value):
        return 'WOS:' + value.removeprefix('WOS:')
    return ''


def identifiers(work):
    result = {'doi': set(), 'wos': set()}
    for ident in (work.get('external-ids') or {}).get('external-id', []) or []:
        if ident.get('external-id-relationship') != 'self':
            continue
        kind = str(ident.get('external-id-type', '')).casefold()
        value = ident.get('external-id-value')
        if kind == 'doi' and doi_key(value):
            result['doi'].add(doi_key(value))
        if kind in ('wosuid', 'wos', 'wosid') and wos_key(value):
            result['wos'].add(wos_key(value))
    return result


def text_value(obj):
    return str((obj or {}).get('value') or '').strip() if isinstance(obj, dict) else str(obj or '').strip()


def work_title(work):
    return text_value((work.get('title') or {}).get('title'))


def candidates(payload):
    """One candidate per ORCID work group; DOI > WoS > profile-local put code."""
    works = []
    for group in payload.get('group', []) or []:
        summaries = []
        for summary in group.get('work-summary', []) or []:
            date = date_tuple(summary.get('publication-date'))
            if not 1000 <= date[0] <= dt.date.today().year:
                continue
            if summary.get('type') and summary['type'] not in WORK_TYPES:
                continue
            ids = identifiers(summary)
            if len(ids['doi']) > 1 or len(ids['wos']) > 1:
                continue  # conflicting identifiers in a single record
            if ids['doi'] or ids['wos'] or (summary.get('put-code') and work_title(summary)):
                summaries.append((summary, date, ids))
        if not summaries:
            continue
        # Prefer DOI-bearing sources, then WoS, then the most recent dated source.
        summaries.sort(key=lambda x: (bool(x[2]['doi']), bool(x[2]['wos']), x[1]), reverse=True)
        chosen, date, ids = summaries[0]
        doi = next(iter(ids['doi']), '')
        wos = next(iter(ids['wos']), '')
        # An unambiguous WoS alias in the same ORCID group can connect DOI and non-DOI records.
        all_doi = set().union(*(x[2]['doi'] for x in summaries))
        all_wos = set().union(*(x[2]['wos'] for x in summaries))
        if len(all_doi) <= 1 and len(all_wos) == 1:
            wos = next(iter(all_wos))
        ident = doi or wos or 'put:' + str(chosen['put-code'])
        compatible = [x[0] for x in summaries if (not x[2]['doi'] or not doi or doi in x[2]['doi']) and (not x[2]['wos'] or not wos or wos in x[2]['wos'])]
        works.append((ident, date, {'doi': doi, 'wos': wos, 'summaries': compatible}))
    works.sort(key=lambda x: (x[1], x[0]), reverse=True)
    unique = []
    seen = set()
    for candidate in works:
        ident, _, info = candidate
        keys = {x for x in (ident, info['doi'], info['wos']) if x}
        if keys & seen:
            continue
        seen.update(keys)
        unique.append(candidate)
    return unique[:LIMIT]


def safe_url(value):
    value = str(value or '').strip()
    try:
        u = urlsplit(value)
        return value if u.scheme in ('https', 'http') and u.netloc and not u.username and not u.password and not re.search(r'[\x00-\x20]', value) else ''
    except ValueError:
        return ''


def bib_fields(citation):
    """Read simple BibTeX fields, including nested braces; never evaluate macros."""
    if not re.match(r'\s*@\w+\s*[{(]', citation):
        return {}
    fields = {}
    i = citation.find(',') + 1
    while i > 0 and i < len(citation):
        match = re.match(r'\s*,?\s*([A-Za-z][\w-]*)\s*=\s*', citation[i:])
        if not match:
            break
        key = match[1].lower()
        i += match.end()
        if i >= len(citation):
            break
        delim = citation[i]
        if delim in ('{', '"'):
            end = '}' if delim == '{' else '"'
            depth = 1 if delim == '{' else 0
            start = i + 1
            i = start
            while i < len(citation):
                ch = citation[i]
                if ch == '\\':
                    i += 2
                    continue
                if delim == '{':
                    depth += (ch == '{') - (ch == '}')
                    if depth == 0:
                        break
                elif ch == end:
                    break
                i += 1
            if i >= len(citation):
                break
            value = citation[start:i]
            i += 1
        else:
            match = re.match(r'\d+', citation[i:])
            if not match:
                break
            value = match[0]
            i += len(value)
        fields[key] = value.strip()
    return fields


def author_pair(value):
    # Keep unstructured credit names verbatim rather than guessing compound surnames.
    value = str(value or '').strip().strip('{}').strip()
    if not value:
        return None
    if value.count(',') == 1:
        family, given = (v.strip() for v in value.split(',', 1))
        return [family, given] if family else None
    return [value, '']


def orcid_metadata(work, oid, date, doi='', wos=''):
    kind = WORK_TYPES.get(work.get('type'))
    if not kind:
        raise ValueError('unsupported ORCID publication type')
    citation = work.get('citation') or {}
    raw = str(citation.get('citation-value') or '').strip()
    fields = bib_fields(raw) if str(citation.get('citation-type') or '').lower() == 'bibtex' else {}
    title = work_title(work) or fields.get('title', '')
    if not title or not date[0]:
        raise ValueError('missing title or publication year')
    authors = []
    if fields.get('author'):
        authors = [author_pair(v) for v in re.split(r'\s+and\s+', fields['author'], flags=re.I)]
        authors = [a for a in authors if a and name_key(a[0]) != 'others']
    incomplete = not authors or bool(re.search(r'\band\s+others\b', fields.get('author', ''), re.I))
    if not authors:
        for contributor in (work.get('contributors') or {}).get('contributor', []) or []:
            role = (contributor.get('contributor-attributes') or {}).get('contributor-role')
            if role and role != 'author':
                continue
            pair = author_pair(text_value(contributor.get('credit-name')))
            if pair:
                authors.append(pair)
        # ORCID contributor lists are not guaranteed to be the full author list.
        incomplete = True
    venue = text_value(work.get('journal-title')) or fields.get('journal') or fields.get('booktitle') or fields.get('publisher') or ''
    put = work.get('put-code')
    url = safe_url(text_value(work.get('url'))) or safe_url(fields.get('url'))
    if doi:
        url = 'https://doi.org/' + quote(doi, safe='/')
    elif not url and wos:
        url = 'https://www.webofscience.com/wos/woscc/full-record/' + quote(wos, safe=':')
    elif not url:
        url = 'https://orcid.org/' + oid
    result = dict(type=kind, title=title, year=date[0], venue=venue, volume=fields.get('volume',''), issue=fields.get('number',''), pages=fields.get('pages','').replace('--','-'), doi=doi, wos=wos, url=url, lab=[], authors=authors, source='ORCID (public work record)', publicationDate=list(date), authorsIncomplete=incomplete)
    if put:
        result['orcidWorkKeys'] = [oid + ':' + str(put)]
    if raw:
        result['orcidCitation'] = raw
        result['orcidCitationType'] = str(citation.get('citation-type') or '')
    if fields.get('publisher'):
        result['publisher'] = fields['publisher']
    return result


def fingerprint(item):
    if item.get('authorsIncomplete') or item.get('group') or not item.get('title') or not item.get('year') or not item.get('authors'):
        return None
    names = tuple(sorted(name_key(' '.join([a[1], a[0]])) for a in item['authors'] if len(a) >= 2 and a[0]))
    return (name_key(item['title']), item['year'], names) if names else None


def match_record(records, incoming):
    doi, wos = doi_key(incoming.get('doi')), wos_key(incoming.get('wos'))
    local = set(incoming.get('orcidWorkKeys', []))
    strong = [r for r in records if (doi and doi_key(r.get('doi')) == doi) or (wos and wos_key(r.get('wos')) == wos) or (local & set(r.get('orcidWorkKeys', [])))]
    def compatible(r):
        return not ((doi and doi_key(r.get('doi')) and doi_key(r.get('doi')) != doi) or (wos and wos_key(r.get('wos')) and wos_key(r.get('wos')) != wos))
    if strong:
        if len(strong) != 1 or not compatible(strong[0]):
            raise ValueError('conflicting stable identifiers; manual review required')
        return strong[0]
    f = fingerprint(incoming)
    matches = [r for r in records if f and fingerprint(r) == f and compatible(r)]
    if len(matches) > 1:
        raise ValueError('ambiguous bibliographic match; manual review required')
    return matches[0] if matches else None


def enrich_existing(item, incoming):
    for key in ('doi','wos','venue','volume','issue','pages','publisher','orcidCitation','orcidCitationType'):
        if not item.get(key) and incoming.get(key):
            item[key] = incoming[key]
    if incoming.get('doi') and doi_key(item.get('doi')) == doi_key(incoming['doi']):
        item['url'] = 'https://doi.org/' + quote(doi_key(incoming['doi']), safe='/')
    if incoming.get('orcidWorkKeys'):
        item['orcidWorkKeys'] = sorted(set(item.get('orcidWorkKeys', []) + incoming['orcidWorkKeys']))
    if item.get('authorsIncomplete') and incoming.get('authors') and not incoming.get('authorsIncomplete'):
        item['authors'] = incoming['authors']
        item['authorsIncomplete'] = False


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
    if date is None:
        raw = (msg.get('published') or msg.get('published-online') or msg.get('published-print') or msg.get('issued') or {}).get('date-parts', [])
        parts = list(raw[0]) if raw else []
        date = tuple((parts + [0, 0, 0])[:3])
        if not 1000 <= date[0] <= dt.date.today().year:
            raise ValueError('missing or invalid publication date')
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


def merge(people, records, fetch_works, fetch_metadata, previous=None, fetch_detail=None):
    people.update({k: list(v[:2]) for k, v in PEOPLE.items()})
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
        ids, unresolved, incomplete = [], [], []
        for ident, date, info in selected:
            try:
                doi, wos = info['doi'], info['wos']
                keys = [orcid + ':' + str(x['put-code']) for x in info['summaries'] if x.get('put-code')]
                identity = {'doi': doi, 'wos': wos, 'orcidWorkKeys': keys}
                item = match_record(records, identity)
                incoming = identity
                if item is None or item.get('authorsIncomplete'):
                    incoming = None
                    if doi:
                        try:
                            incoming = fetch_metadata(doi, date)
                        except Exception:
                            pass  # use public ORCID work details if Crossref cannot supply metadata
                    if incoming is None:
                        if fetch_detail is None:
                            raise ValueError('ORCID work detail fetch unavailable')
                        last_error = None
                        for summary in info['summaries']:
                            try:
                                detail = fetch_detail(orcid, summary['put-code'])
                                detail_ids = identifiers(detail)
                                if len(detail_ids['doi']) > 1 or len(detail_ids['wos']) > 1:
                                    raise ValueError('ambiguous identifiers in ORCID detail')
                                if (doi and detail_ids['doi'] and doi not in detail_ids['doi']) or (wos and detail_ids['wos'] and wos not in detail_ids['wos']):
                                    raise ValueError('ORCID detail identifier mismatch')
                                d = doi or next(iter(detail_ids['doi']), '')
                                w = wos or next(iter(detail_ids['wos']), '')
                                incoming = orcid_metadata(detail, orcid, date, d, w)
                                if d:
                                    try:
                                        enriched = fetch_metadata(d, date)
                                        enriched['wos'] = w
                                        incoming = enriched
                                    except Exception:
                                        pass
                                break
                            except Exception as exc:
                                last_error = exc
                        if incoming is None:
                            raise ValueError('no usable public ORCID work details') from last_error
                    if wos and not incoming.get('wos'):
                        incoming['wos'] = wos
                    if keys:
                        incoming['orcidWorkKeys'] = sorted(set(keys + incoming.get('orcidWorkKeys', [])))
                    item = match_record(records, incoming)
                    if item is None:
                        item = incoming
                        item['id'] = next_id
                        next_id += 1
                        records.append(item)
                enrich_existing(item, incoming)
                if key not in item['lab']:
                    item['lab'].append(key)
                if item.get('authorsIncomplete'):
                    incomplete.append(item['id'])
                    failures.append(key + ': ' + ident + ' incomplete author metadata')
                if item['id'] not in ids:
                    ids.append(item['id'])
            except Exception as exc:
                unresolved.append(ident)
                failures.append(key + ': ' + ident + ' ' + type(exc).__name__ + ' ' + str(exc)[:160])
        old_ids = prior.get(key, {}).get('ids', [])
        if unresolved and old_ids:
            ids = list(dict.fromkeys(ids + old_ids))[:LIMIT]
        status['authors'][key] = {'ids': ids, 'selected': len(selected), 'unresolved': unresolved, 'incompleteAuthorIds': incomplete, 'state': 'partial' if unresolved or incomplete else 'ok', 'checked': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}
    return status, failures


def name_key(value):
    value = str(value).casefold().replace('đ', 'dj').replace('ı', 'i')
    return ''.join(c for c in unicodedata.normalize('NFKD', value) if c.isalnum())


def verified_supplement(records, status, seeds, fetch_metadata):
    """Merge curated DOI records without counting them as ORCID retrievals."""
    index = {doi_key(p.get('doi')): p for p in records if doi_key(p.get('doi'))}
    next_id = max((p['id'] for p in records), default=0) + 1
    failures = []
    for key, entries in seeds.items():
        if key not in PEOPLE:
            raise ValueError('unknown curated researcher: ' + key)
        family, given, _ = PEOPLE[key]
        state = status['authors'][key]
        ids, unresolved = [], []
        for entry in entries:
            doi = doi_key(entry['doi'])
            if not doi:
                raise ValueError('invalid curated DOI')
            try:
                item = index.get(doi)
                # Existing author links are retained; otherwise verify the full author name.
                if item is None:
                    item = fetch_metadata(doi, None)
                matches = any(name_key(a[0]) == name_key(family) and name_key(a[1]) == name_key(given)
                              for a in item.get('authors', []) if len(a) >= 2)
                if key not in item.get('lab', []) and not matches:
                    raise ValueError('full author name not found in citation metadata')
                if doi not in index:
                    existing = match_record(records, item)
                    if existing is not None:
                        enrich_existing(existing, item)
                        item = existing
                        index[doi] = item
                if doi not in index:
                    item['id'] = next_id
                    next_id += 1
                    item['source'] = 'Verified DOI/Crossref'
                    item['verificationUrl'] = entry['evidence']
                    records.append(item)
                    index[doi] = item
                if key not in item['lab']:
                    item['lab'].append(key)
                ids.append(item['id'])
            except Exception as exc:
                unresolved.append(doi)
                failures.append(key + ': curated ' + doi + ' ' + type(exc).__name__)
        by_id = {p['id']: p for p in records}
        ids = sorted(set(ids), key=lambda i: (tuple(by_id[i].get('publicationDate') or [by_id[i]['year'], 0, 0]), i), reverse=True)
        state['supplementalIds'] = ids
        state['supplementalUnresolved'] = unresolved
    return failures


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
    status, failures = merge(people, records, lambda oid: get_json(f'https://pub.orcid.org/v3.0/{oid}/works', token), metadata, previous, fetch_detail=lambda oid, put: get_json(f'https://pub.orcid.org/v3.0/{oid}/work/{int(put)}', token))
    if all(v['state'] == 'error' for v in status['authors'].values()):
        raise SystemExit('All ORCID requests failed. No catalogue changes made.')
    seeds = json.loads((ROOT / 'scripts/verified_dois.json').read_text(encoding='utf-8'))
    failures.extend(verified_supplement(records, status, seeds, metadata))
    status['lastRun'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    print(f'Catalogue: {len(records)} records; {len(failures)} unresolved requests')
    for failure in failures:
        print('WARNING:', failure)
    dump = lambda value: json.dumps(value, ensure_ascii=False, indent=2)
    atomic_write(DATA, '/* Active Youth Lab publications. Stable IDs; author pairs [family, given]. */\nconst labPeople = '+dump(people)+';\nconst publications = '+dump(records)+';\n')
    atomic_write(STATUS, 'const orcidStatus = '+dump(status)+';\n')

if __name__ == '__main__':
    main()
