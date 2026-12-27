import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import creator_signals as cs

NOW = 1782212400
CHANNEL = cs.CHANNELS["mshaffuan"][0]


def feed(stamp=NOW, views=500, channel=CHANNEL):
    when = dt.datetime.fromtimestamp(stamp-7200, dt.timezone.utc).isoformat()
    xml = (f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="yt" xmlns:media="media">'
           f'<yt:channelId>{channel}</yt:channelId>')
    for i, n in enumerate([views, 100, 200, 300]):
        xml += f"""<entry><yt:videoId>Ab0-cDe0_f{i}</yt:videoId><published>{when}</published>
        <title>ChatGPT vs other tools SECRETTEST</title><media:group><media:community>
        <media:statistics views="{n}"/></media:community></media:group></entry>"""
    return (xml+"</feed>").encode()


def sample(url):
    if CHANNEL in url:
        return feed()
    if "algolia" in url:
        return json.dumps({"hits": [{"created_at_i": NOW-44, "points": 123, "objectID": "1234",
                                     "title": "ChatGPT SECRETTEST"}]})
    raise OSError()


class TestCreator(unittest.TestCase):
    def test_morning_refresh_rolls_over_before_utc_midnight(self):
        now = int(dt.datetime(2026, 12, 27, 23, tzinfo=dt.timezone.utc).timestamp())
        yesterday = dict(date="2026-12-27", collector=2, samples={"prior": [now-86400, 1]})
        report = cs.collect(yesterday, now, lambda url: b"")
        self.assertEqual(report["date"], "2026-12-28")
        self.assertEqual(report["sampledUTC"], now)
        chart = cs.short_study({}, now, lambda url: "")
        self.assertEqual(chart["rotation"][-1][0], report["date"])
        report["samples"] = {"observed": [now, 1]}
        self.assertIs(report, cs.collect(report, now+3600, None))

    def test_first_sample_separates_sources_and_no_title(self):
        study = cs.collect({}, NOW, sample)
        self.assertEqual(len(study["unavailable"]), len(cs.CHANNELS)+1)
        self.assertEqual(study["discussion"][0]["points"], 123)
        lead, = study["videos"]
        self.assertEqual((lead["subject"], lead["titleCue"]), ("ChatGPT", "comparison"))
        self.assertEqual((lead["lifetimePerHour"], lead["vsPeerMedian"]), (250, 2.5))
        self.assertNotIn("gain", lead)
        self.assertNotIn("SECRETTEST", json.dumps(study))
        self.assertIs(study, cs.collect(study, NOW+1, None))

    def test_video_search_fallback(self):
        key = "19b89bd3-539f-4852-ad10-28995038a008"
        url = "https://example.org/videos/watch/" + key
        v = dict(name="Example ChatGPT review", url=url, nsfw=False, views=20,
                 publishedAt=dt.datetime.fromtimestamp(NOW-86400, dt.timezone.utc).isoformat())
        raw = json.dumps(dict(data=[v, dict(v, nsfw=True), dict(v, url="file:///x"),
                                    dict(v, views=-1), dict(v, url=url+"?q=1")]))
        row, = cs.peer_videos(raw, NOW, {key: [NOW-7200, 14]}, "ChatGPT")
        self.assertEqual((row["gainedPerHour"], row["titleCue"]), (3, "test"))
        first = cs.collect({}, NOW, lambda u: raw if "sepiasearch" in u else b"bad")
        self.assertEqual(len(first["videos"]), 1)
        self.assertEqual(first["samples"][key], [NOW, 20])
        self.assertNotIn("Example ChatGPT", json.dumps(first))

    def test_growth_and_rotation(self):
        first = cs.collect({}, NOW, sample)
        rows = cs.videos("mshaffuan", feed(views=740), NOW+86400, first["samples"])
        self.assertEqual(rows[0]["gainedPerHour"], 10)
        second = cs.collect(first, NOW+86400, sample)
        self.assertNotEqual(first["videos"][0]["id"], second["videos"][0]["id"])
        self.assertNotIn("gain", cs.videos("mshaffuan", feed(views=100), NOW+86400, first["samples"])[0])

    def test_invalid_data_and_old_feeds(self):
        self.assertEqual(cs.collect({}, NOW, lambda _: b"bad")["videos"], [])
        self.assertEqual(cs.collect({}, NOW, lambda _: feed(NOW-15*86400))["videos"], [])
        self.assertRaises(ValueError, cs.videos, "mshaffuan", feed(channel="no"), NOW, {})
        self.assertEqual(cs.videos("mshaffuan", feed().replace(b'views=', b'other='), NOW, {}), [])
        self.assertEqual(cs.videos("mshaffuan", feed().replace(b'Ab0-', b'///#'), NOW, {}), [])

    def test_edit_checker_must_reject_gap(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p/"director").mkdir()
            checker = p/"director"/"review_cut.py"
            checker.write_text("def check_edits(rows,t): return []")
            with self.assertRaises(cs.sp.CalledProcessError):
                cs.checked_cuts(p)
            checker.write_text("def check_edits(rows,t): return rows[1]['in'] != rows[0]['out']")
            self.assertEqual([sum(c) for c in cs.checked_cuts(p).values()], [31, 30, 31])

    @patch("builtins.print")
    def test_limits_and_failures(self, _log):
        data = {"plan": "a"*112000}
        with patch.object(cs, "collect", return_value={}), patch.object(cs, "checked_cuts", return_value={}):
            cs.update(data, {}, Path("."), NOW)
        self.assertNotIn("creator", data)
        with patch.object(cs, "collect", side_effect=ValueError):
            cs.update(data, {}, Path("."), NOW)
        self.assertEqual(list(data), ["plan"])
