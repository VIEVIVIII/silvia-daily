import unittest
from datetime import date
from concerts import plan
from social import youtube

class Additions(unittest.TestCase):
    def test_limits(self):
        event=dict(venue=dict(city='Shanghai',country='China',name='星临天下 Star World'),
                   eventDate='2027-01-27',isDeleted=False,isInternational=False,
                   name='Ari Hicks',tickets=[],lineup=[dict(id='1715280',name='Ari Hicks',isPrimary=True)])
        day=date(2026,12,28)
        self.assertEqual(plan(event,day)['city'],'上海')
        self.assertIsNone(plan(event,date(2027,1,28)))
        self.assertIsNone(plan(dict(event,name='延期'),day))
        self.assertIsNone(plan(dict(event,venue=dict(city='Hong Kong',country='China')),day))
        self.assertIsNone(plan(dict(event,lineup=[dict(isPrimary=True,id='unknown')]),day))

    def test_channel(self):
        uid='UC1XXc1NF9-wnDpkO82tWJ9g'
        feed=f"""<feed><channelId>{uid[2:]}</channelId><title>The Figure Hideout</title>
        <entry><channelId>{uid}</channelId><videoId>xwg0GfIakzY</videoId>
        <link href="https://www.youtube.com/shorts/xwg0GfIakzY"/>
        <published>2026-12-25T16:08:37+00:00</published></entry></feed>"""
        self.assertTrue(next(youtube(dict(account=uid),feed))['short'])
        self.assertRaises(ValueError,list,youtube(dict(account='other'),feed))
