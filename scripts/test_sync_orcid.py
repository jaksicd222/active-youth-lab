import unittest
from sync_orcid import candidates, merge, doi_key, PEOPLE


def work(doi, year=2025, month=1, relationship='self'):
    return {'work-summary': [{'publication-date': {'year':{'value':str(year)},'month':{'value':str(month)}}, 'external-ids':{'external-id':[{'external-id-type':'doi','external-id-relationship':relationship,'external-id-value':doi}]}}]}


def meta(doi, date):
    return {'doi':doi,'lab':[],'year':date[0], 'title':'Fixture'}

class TestSync(unittest.TestCase):
    def test_order_limit_dedup(self):
        groups = [work('10.1234/'+str(i), 2025, i) for i in range(1,13)]
        groups += [work('https://doi.org/10.1234/12',2025,12),work('10.1234/invalid',2026,1,'part-of')]
        found = candidates({'group':groups})
        self.assertEqual(len(found),10)
        self.assertEqual(found[0][0],'10.1234/12')
        self.assertEqual(found[-1][0],'10.1234/3')
    def test_merge_preserves_history_and_ids(self):
        records=[{'id':39,'doi':'','lab':['damjan']},{'id':22,'doi':'10.1234/OLD','lab':['damjan']}]
        payload={'group':[work('10.1234/old'),work('10.1234/new')]}
        status, errors=merge({},records,lambda oid:payload,meta)
        self.assertEqual(len(records),3)
        self.assertEqual(records[2]['id'],40)
        self.assertEqual(set(records[2]['lab']),set(PEOPLE))
        self.assertEqual(records[0]['id'],39)
        self.assertFalse(errors)
        self.assertEqual(len(status['authors']['damjan']['ids']),2)
        merge({},records,lambda oid:payload,meta,status)
        self.assertEqual(len(records),3)
    def test_failure_keeps_prior(self):
        def fail(_): raise RuntimeError('offline')
        records=[{'id':1,'doi':'10.1234/old','lab':['damjan']}]
        status, errors=merge({},records,fail,meta,{'authors':{'damjan':{'ids':[1]}}})
        self.assertEqual(status['authors']['damjan']['ids'],[1])
        self.assertEqual(len(errors),10)
        self.assertEqual(len(records),1)
    def test_doi(self):
        self.assertEqual(doi_key('https://doi.org/10.1234/ABC'),'10.1234/abc')
        self.assertFalse(doi_key('not a doi'))

if __name__=='__main__': unittest.main()
