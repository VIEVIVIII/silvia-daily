import unittest
import json
from datetime import datetime,timedelta,timezone
from pathlib import Path
from sports import stage,riot
from social import accepts,weibo
from collect import update,TZ
from extended_editor import artist_name,sm

class Coverage(unittest.TestCase):
    def test_stage(self):
        for tournament,phase,expected in [
            ('LCK 2026 Rounds 1-2','WEEK1','group'),
            ('2026 First Stand','GROUPS.DAY5','group'),
            ('2026 First Stand','SEMIFINALS','knockout'),
            ('LPL 2026 Grand Finals','ROUND2','knockout'),
            ('LCK Cup 2026','PLAYOFFS.ROUND2','knockout'),
            ('MSI 2026','PLAY-IN.DAY2','qualifier'),
            ('MSI 2026','ROUND1','knockout'),
            ('LCK','ROUND1','unknown'),('LPL','Swiss','group')]:
            self.assertEqual(stage(tournament,phase),expected)
        self.assertEqual(riot(''),[])
        self.assertEqual(datetime.fromisoformat('2026-12-28T17:00:00+00:00').astimezone(TZ).strftime('%d %H'),'29 01')

    def test_personal(self):
        for s in json.loads(Path('social.json').read_text('utf8')):
            self.assertTrue(accepts(dict(s,mode='A'),''))
            self.assertRaises(ValueError,list,weibo(s,'Sina Visitor System'))
        self.assertFalse(accepts(dict(mode='B',keywords=['Gen.G']),'SM'))
        self.assertTrue(accepts(dict(mode='B',keywords=['Gen.G']),'gen.g'))
        self.assertTrue(accepts(dict(mode='C'),'预告'))
        self.assertFalse(accepts(dict(mode='C'),'日常'))

    def test_aliases(self):
        self.assertEqual(artist_name('백현'),'BAEKHYUN')
        self.assertEqual(artist_name('NCT WISH'),'NCT WISH')
        self.assertIsNone(artist_name('winter sale'))
        self.assertIsNone(sm(dict(source='Soompi',raw='aespa fan war',tier='media')))

    def test_edition_replay(self):
        # Only use previously published source rows, in memory.
        data=json.loads(Path('docs/news.json').read_text('utf8'))
        row=next(a for i in data['issues'] for a in i['items'] if a.get('event'))
        now=datetime(2026,12,28,8,tzinfo=TZ)
        db=update({},now,[row,row],[])
        self.assertEqual(len(db['issues'][0]['items']),1)
        update(db,now+timedelta(hours=12),[row],[])
        self.assertEqual(db['issues'][0]['items'],[])
        self.assertTrue(db['issues'][0]['id'].endswith('-pm'))

