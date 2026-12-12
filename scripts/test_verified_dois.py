import unittest
from sync_orcid import verified_supplement

class VerifiedTests(unittest.TestCase):
    def test_merge_twice_without_duplicate(self):
        records=[{'id':76,'doi':'10.1234/old','lab':['damjan']}]
        status={'authors':{'milorad':{'ids':[], 'state':'ok'}}}
        seed={'milorad':[{'doi':'10.1234/new','evidence':'https://example.org'}]}
        def meta(d,date):
            return {'doi':d,'lab':[],'authors':[['Jaksic','Milorad']], 'year':2022}
        self.assertFalse(verified_supplement(records,status,seed,meta))
        self.assertFalse(verified_supplement(records,status,seed,meta))
        self.assertEqual(len(records),2)
        self.assertEqual(records[1]['id'],77)
        self.assertEqual(status['authors']['milorad']['ids'],[])
        self.assertEqual(status['authors']['milorad']['supplementalIds'],[77])
    def test_wrong_author_rejected(self):
        records=[]; status={'authors':{'selcuk':{'ids':[], 'state':'ok'}}}
        seed={'selcuk':[{'doi':'10.1234/test','evidence':'https://example.org'}]}
        failures=verified_supplement(records,status,seed,lambda d,date:{'doi':d,'lab':[],'authors':[['Akpinar','Selahattin']],'year':2026})
        self.assertEqual(len(failures),1)
        self.assertEqual(records,[])
        self.assertEqual(status['authors']['selcuk']['supplementalUnresolved'],['10.1234/test'])
