import datetime as dt
import unittest
from collect import update, TZ, classify

class TestDaily(unittest.TestCase):
    def test_issues(self):
        t=dt.datetime(2026,1,1,8,tzinfo=TZ)
        a=dict(url='https://example.org/a',title='test',source='s',category='世界',summary='',via=False,date='2026')
        db=update({},t,[a],[])
        self.assertEqual(db['issues'][0]['id'],'2026-01-01-am')
        update(db,t+dt.timedelta(hours=12),[dict(a,url=a['url']+'?utm_source=b')],[])
        self.assertTrue(db['empty'])
        self.assertEqual(len(db['issues']),1)
        update(db,t+dt.timedelta(hours=12),[dict(a,url=a['url']+'2',title='second')],[])
        self.assertEqual(db['issues'][0]['id'],'2026-01-01-pm')
        update(db,t+dt.timedelta(days=1),[],['error'])
        self.assertEqual(len(db['issues']),2)
        self.assertTrue(db['empty'])
    def test_topics(self):
        self.assertIsNone(classify('少年Jump 剧透','漫画'))
        self.assertIsNone(classify('电影首映','人工智能'))
        self.assertEqual(classify('Chovy',''),'电竞')
        self.assertEqual(classify('ROCKETOYS 预售',''),'收藏')


