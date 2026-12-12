import unittest
from copy import deepcopy
from sync_orcid import (PEOPLE, candidates, merge, match_record, orcid_metadata,
                        bib_fields, wos_key, verified_supplement)

OID = PEOPLE['damjan'][2]
WOS = 'WOS:000123456789012'

def work(put=11, doi='', wos='', year=2025, title='Test publication', author='Jakšić, Damjan and Smith, Jane', kind='journal-article'):
    ids = []
    for t, val in [('doi', doi), ('wosuid', wos)]:
        if val: ids.append({'external-id-type':t,'external-id-value':val,'external-id-relationship':'self'})
    return {'put-code':put,'type':kind,'title':{'title':{'value':title}},
            'journal-title':{'value':'Journal'},'publication-date':{'year':{'value':str(year)}},
            'external-ids':{'external-id':ids},'citation':{'citation-type':'bibtex','citation-value':'@article{x, author={'+author+'}, title={'+title+'}, volume={2}, pages={1--4}}'}}

def payload(*works): return {'group':[{'work-summary':[w]} for w in works]}
def unavailable(*args): raise ValueError('not registered in Crossref')

def run(records, works, previous=None, metadata=unavailable):
    by_put={w['put-code']:w for w in works}
    return merge({}, records, lambda oid:payload(*works) if oid==OID else payload(), metadata, previous, lambda oid,put:by_put[put])

class ExtendedTests(unittest.TestCase):
    def test_wos_and_no_identifier_rank_with_doi(self):
        groups=payload(work(1,doi='10.1234/a',year=2023),work(2,wos=WOS,year=2026),work(3,year=2024))
        self.assertEqual([x[0] for x in candidates(groups)],[WOS,'put:3','10.1234/a'])
        self.assertEqual(wos_key('000123456789012'),WOS)
    def test_import_wos_and_repeat(self):
        records=[]; w=work(wos=WOS)
        st,errs=run(records,[w]); self.assertFalse(errs)
        self.assertEqual(len(records),1); self.assertEqual(records[0]['doi'],''); self.assertEqual(records[0]['wos'],WOS)
        self.assertEqual(records[0]['authors'],[['Jakšić','Damjan'],['Smith','Jane']])
        run(records,[w],st);self.assertEqual(len(records),1)
    def test_doi_upgrade_retains_id(self):
        records=[];w=work(wos=WOS);st,_=run(records,[w]);w2=work(12,doi='10.1234/new',wos=WOS)
        run(records,[w2],st);self.assertEqual(len(records),1);self.assertEqual(records[0]['id'],1);self.assertEqual(records[0]['doi'],'10.1234/new')
    def test_fingerprint_merges_existing_record(self):
        records=[{'id':39,'doi':'','title':'Test publication','year':2025,'authors':[['Jakšić','Damjan'],['Smith','Jane']],'lab':['stefan']}]
        run(records,[work(11,doi='10.1234/new')]);self.assertEqual(len(records),1);self.assertEqual(records[0]['id'],39);self.assertEqual(records[0]['lab'],['stefan','damjan'])
    def test_different_dois_never_merge_by_title(self):
        a=orcid_metadata(work(1,doi='10.1234/a'),OID,(2025,0,0),'10.1234/a')
        b=orcid_metadata(work(2,doi='10.1234/b'),OID,(2025,0,0),'10.1234/b')
        self.assertIsNone(match_record([a],b))
    def test_conflicting_wos_and_doi_not_merged(self):
        with self.assertRaises(ValueError): match_record([{'doi':'10.1234/a','wos':WOS}],{'doi':'10.1234/b','wos':WOS})
    def test_incomplete_authors_not_invented(self):
        records=[];w=work(wos=WOS);w['citation']={'citation-type':'formatted-apa','citation-value':'Original citation.'}
        st,err=run(records,[w]);self.assertEqual(records[0]['authors'],[]);self.assertTrue(records[0]['authorsIncomplete']);self.assertEqual(st['authors']['damjan']['state'],'partial')
        self.assertEqual(records[0]['orcidCitation'],'Original citation.')
        self.assertEqual(st['authors']['damjan']['incompleteAuthorIds'],[1])
    def test_doi_fallback_without_crossref(self):
        records=[];st,err=run(records,[work(doi='10.1234/a')]);self.assertFalse(err);self.assertEqual(records[0]['source'],'ORCID (public work record)')
    def test_put_code_scoped_to_person(self):
        a={'orcidWorkKeys':['a:1']};b={'orcidWorkKeys':['b:1']};self.assertIsNone(match_record([a],b))
    def test_wos_group_alias(self):
        data={'group':[{'work-summary':[work(1,doi='10.1234/a'),work(2,wos=WOS)]}]}
        c=candidates(data);self.assertEqual(len(c),1);self.assertEqual(c[0][2]['wos'],WOS)
    def test_bib_nested(self):
        self.assertEqual(bib_fields('@article{x, title={A {Nested} Title}, year=2025, author="Smith, Jane"}')['title'],'A {Nested} Title')
    def test_url_sanitization(self):
        w=work(wos=WOS);w['url']={'value':'javascript:alert(1)'}
        self.assertTrue(orcid_metadata(w,OID,(2025,0,0),wos=WOS)['url'].startswith('https://www.webofscience.com/'))
    def test_unsupported_kind_excluded(self):
        self.assertEqual(candidates(payload(work(kind='dataset',wos=WOS))),[])
    def test_no_doi_no_wos_but_put_code(self):
        records=[];st,err=run(records,[work(put=41)]);self.assertFalse(err);self.assertEqual(records[0]['orcidWorkKeys'],[OID+':41'])
    def test_part_of_not_used(self):
        w=work(wos=WOS);w['external-ids']['external-id'][0]['external-id-relationship']='part-of'
        self.assertEqual(candidates(payload(w))[0][0],'put:11')
