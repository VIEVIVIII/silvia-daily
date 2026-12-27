import unittest
import datetime as dt
from collect import update,TZ
from editor import edit,OFF,UNVERIFIED,fact_fields
from ingest import entries

class Editorial(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,1,2,8,tzinfo=TZ)
        self.r=dict(raw='TVアニメ『あかね噺』第2期 2027年1月9日 放送開始',detail='',date='2026-01-01',
                    source='周刊少年 Jump',url='https://www.shonenjump.com/j/news/',at=self.now.isoformat(),tier='official',category='漫画')

    def test_merge_and_retention(self):
        media=edit(dict(self.r,tier='media',source='Anime News Network',url='https://example.org/news',raw='Akane-banashi Season 2 Anime Reveals 1st Promo Video'))
        item=edit(self.r)
        db=update({},self.now,[media,item],[])
        self.assertEqual(len(db['issues'][0]['items']),1)
        row=db['issues'][0]['items'][0]
        self.assertEqual(row['status'],OFF)
        self.assertEqual(len(row['sources']),2)
        self.assertNotEqual(row['title'],self.r['raw'])
        self.assertEqual(db['slot'],'2026-01-02-am')
        update(db,self.now+dt.timedelta(hours=12),[item],[])
        self.assertEqual(db['slot'],'2026-01-02-pm')
        self.assertTrue(db['empty'])
        update(db,self.now+dt.timedelta(days=1),[],[{'name':'feed','error':'timeout'}])
        self.assertEqual(len(db['issues']),1)
        self.assertEqual(db['failed'],['feed'])

    def test_guard(self):
        for title in ['【剧透】'+self.r['raw'],'匿名爆料！！！','新作值得期待']:
            self.assertIsNone(edit(dict(self.r,raw=title)))
        self.assertEqual(edit(dict(self.r,raw='rumor '+self.r['raw']))['status'],UNVERIFIED)
        self.assertRaises(ValueError,list,entries(dict(parser='youtube',url='https://www.youtube.com/feeds/videos.xml?channel_id=UC123'),'<feed/>'))

    def test_details(self):
        self.assertEqual(fact_fields('SKU: MMS123 Price: $299 预售开始：2027-02-01 09:00'),
                         {'产品编号':'MMS123','售价':'$299','开放预订':'2027-02-01 09:00'})
        self.assertFalse(fact_fields('2027 年即将发售'))
    def test_legacy(self):
        db=update({'issues':[{'id':'2026-01-02-am','items':[{'title':'旧报'}]}]},self.now,[edit(self.r)],[])
        self.assertEqual(len(db['issues']),2)
        self.assertEqual(db['issues'][1]['items'][0]['title'],'旧报')
