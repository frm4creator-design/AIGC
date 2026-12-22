"""Offline checks for source fidelity, duplicate suppression and per-platform limits."""
import datetime
import unittest
from unittest.mock import patch
import commons_study as study


TT = 'https://www.tiktok.com/@example/video/1234567890123456789'
IG = 'https://www.instagram.com/reel/abcdef1234/'
DAY = datetime.date(2026,12,22)


def example(n,link):
    info = {'url':'https://upload.wikimedia.org/wikipedia/commons/a/ab/test.webm',
            'size':1,'duration':30,'width':720,'height':1280,'mime':'video/webm',
            'extmetadata':{'LicenseShortName':{'value':'CC0'}}}
    raw = '|source={{own}}\n|other versions=\n['+link+' version]\n}}\n'
    return {'pageid':n,'imageinfo':[info],'revisions':[{'slots':{'main':{'*':raw}}}]}


class CopyTests(unittest.TestCase):
    def test_source_must_be_bound(self):
        p = example(1,TT)
        self.assertEqual(study.eligible(p,'TikTok')['post'],TT)
        p['revisions'][0]['slots']['main']['*']='|source={{own}}\n|other versions=\n}}\nMusic: '+TT
        self.assertIsNone(study.eligible(p,'TikTok'))
        self.assertIsNone(study.eligible(example(3,IG),'TikTok'))

    def test_reject_untrusted_or_restricted(self):
        for change in [{'url':'https://upload.wikimedia.org.other.test/test.webm'},
                       {'size':study.LIMIT+1},{'extmetadata':{'LicenseShortName':{'value':'copyright'}}},
                       {'extmetadata':{'LicenseShortName':{'value':'CC0'},'Restrictions':{'value':'other'}}}]:
            p = example(1,TT)
            p['imageinfo'][0].update(change)
            self.assertIsNone(study.eligible(p,'TikTok'))

    def test_day_cap(self):
        pages = [example(1,TT),example(2,IG),example(3,IG.replace('abc','xyz'))]
        with patch.object(study,'query',return_value=pages), patch.object(study,'get',side_effect=[b'a',b'b']) as get, \
                patch.object(study,'measure',return_value={'audio':{'status':'measured'}}):
            a = study.collect({}, {}, DAY, None)
            self.assertEqual(len(a['lessons']),2)
            self.assertFalse(any(i['onChart'] for i in a['lessons']))
            self.assertIs(study.collect(a,{},DAY,None),a)
            self.assertEqual(get.call_count,2)

    def test_media_loss(self):
        with patch.object(study,'query',return_value=[example(1,TT)]),patch.object(study,'get',side_effect=OSError):
            a = study.collect({}, {}, DAY, None)
            self.assertEqual(a['lessons'],[])
            self.assertEqual(a['status']['TikTok'],'media_unavailable')
