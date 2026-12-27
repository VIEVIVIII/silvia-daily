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
        media=edit(dict(self.r,tier='media',source='专业媒体',url='https://example.org/news',raw='TVアニメ『あかね噺』第2期 2027年1月9日 放送開始'))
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
        self.assertEqual(db['issues'][0]['items'],[])
        self.assertEqual(db['issues'][0]['log']['duplicates'],1)
        update(db,self.now+dt.timedelta(days=1),[],[{'name':'feed','error':'timeout'}])
        self.assertEqual(len(db['issues']),3)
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

    def test_rollover_and_rerun(self):
        db=update({},self.now,[],[])
        evening=self.now+dt.timedelta(hours=12)
        update(db,evening,[],[])
        update(db,evening+dt.timedelta(hours=5),[],[])
        self.assertEqual([i['id'] for i in db['issues']],['2026-01-02-pm','2026-01-02-am'])
        update(db,evening+dt.timedelta(hours=24),[],[])
        self.assertEqual(db['issues'][1]['mode'],'缺期补建')
        self.assertEqual(len(db['issues']),4)

    def test_window(self):
        db=update({},self.now,[],[])
        a=edit(self.r)
        old=dict(a,event='prior',published=self.now.isoformat())
        new=dict(a,event='fresh',published=(self.now+dt.timedelta(minutes=1)).isoformat())
        update(db,self.now+dt.timedelta(hours=12),[a,old,new],[])
        self.assertEqual([x['section'] for x in db['issues'][0]['items']],['new','supplement','supplement'])

    def test_milestones(self):
        promo=edit(dict(self.r,raw='Akane-banashi Season 2 Anime Reveals 1st Promo Video'))
        self.assertNotEqual(edit(self.r)['event'],promo['event'])

    def test_interrupted_collection(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        import json,collect
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/'news.json'
            with patch.object(collect,'DB',db),patch.object(collect,'AUDIT',Path(tmp)/'log.json'):
                with self.assertRaises(SystemExit):
                    collect.issue(Path(tmp)/'missing.json')
            issue=json.loads(db.read_text('utf8'))['issues'][0]
            self.assertEqual(issue['items'],[])
            self.assertIn('采集不可用',issue['status'])
