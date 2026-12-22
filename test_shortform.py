import datetime as dt
import json
import unittest

import creator_signals as c
import shortform as s

NOW = int(dt.datetime(2026, 12, 22, 6, tzinfo=dt.timezone.utc).timestamp())
IG = "Instagram Reels"
TT = "TikTok"
CHANNEL = c.CHANNELS["mshaffuan"][0]


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()


def ld(items):
    data = {"@type": "ItemList", "itemListElement": items}
    return '<script type="application/ld+json">'+json.dumps({"@graph": [data]})+'</script>'


def chart(platform=IG, t=NOW, n=6, growth=0):
    posts = []
    for i in range(1, n+1):
        link = (f"https://www.instagram.com/reel/Abc_1234{i}/" if platform == IG
                else f"https://www.tiktok.com/@demouser/video/123456789012345678{i}")
        post = dict(name="Can ChatGPT help? DO_NOT_REPUBLISH", url=link, author={"name": f"user{max(i,2)}"},
                    datePublished=iso(NOW-30000), interactionStatistic=dict(
                        interactionType="https://schema.org/WatchAction", userInteractionCount=300+i*growth))
        posts.append({"position": i, "item": post})
    return json.dumps({"dateModified": iso(t)}) + ld(posts)


def yt():
    url = "https://www.youtube.com/shorts/abcABC1234_"
    return ('Updated <!-- -->December 22 at 1:00 AM EST' +
            ld([dict(position=1, name="ChatGPT test", url=url)]) +
            '<li><span>20K views/hour</span> · <!-- -->1.2M<!-- --> views · posted 2 days ago · Demo'
            '<a>Make my version</a><a href="'+url+'">Watch the original</a></li>')


def channel_page(channel=CHANNEL, shorts=False):
    if shorts:
        card = dict(shortsLockupViewModel=dict(entityId="shorts-shelf-item-abcABC1234_",
                    overlayMetadata=dict(primaryText={"content": "test"},
                    secondRow={"metadataParts": [{"text": {"content": "1.2M views"}}]})))
    else:
        parts = [{"accessibilityLabel": "2.8 thousand views"}, {"accessibilityLabel": "2 days ago"}]
        info = dict(title={"content": "ChatGPT test"}, metadata={"contentMetadataViewModel":
                    {"metadataRows": [{"metadataParts": parts}]}})
        card = dict(lockupViewModel=dict(contentId="abcABC1234_", metadata={"lockupMetadataViewModel": info}))
    content = {"richGridRenderer": {"contents": [{"richItemRenderer": {"content": card}}]}}
    tab = dict(tabRenderer=dict(selected=True, title="Shorts" if shorts else "Videos", content=content))
    return "var ytInitialData = " + json.dumps(dict(
        metadata={"channelMetadataRenderer": {"externalId": channel}},
        contents={"twoColumnBrowseResultsRenderer": {"tabs": [tab]}})) + ";</script>"


class TrendTests(unittest.TestCase):
    def test_format_and_source(self):
        for platform in (TT, IG):
            data = chart(platform)
            stamp, rows = s.chart(platform, data, NOW)
            self.assertEqual((stamp, len(rows)), (NOW, 6))
            for bad in (data.replace("/video/", "/photo/").replace("/reel/", "/p/"),
                        data.replace("WatchAction", "LikeAction"),
                        data.replace(".com/", ".com.example.org/"),
                        data.replace("/reel/", "/reel/../../").replace("/video/", "/video/../../")):
                self.assertEqual(s.chart(platform, bad, NOW)[1], [])
        self.assertEqual(s.chart(IG, chart(TT), NOW)[1], [])

    def test_expiry_and_wrong_dates(self):
        for page in (chart(t=NOW-5*s.DAY), chart(t=NOW+s.DAY), ld([])):
            with self.assertRaises(ValueError):
                s.chart(IG, page, NOW)
        self.assertEqual(s.chart(IG, chart().replace(iso(NOW-30000), iso(NOW+s.DAY)), NOW)[1], [])

    def test_shorts_only(self):
        stamp, result = s.chart(s.YT, yt(), NOW)
        self.assertEqual(stamp, NOW)
        self.assertEqual((result[0]["views"], result[0]["chartPerHour"]), (1200000, 20000))
        self.assertEqual(s.chart(s.YT, yt().replace("/shorts/", "/watch?v="), NOW)[1], [])
        self.assertEqual(s.chart(s.YT, yt().replace("views/hour", "likes/hour"), NOW)[1], [])
        self.assertEqual(s.chart_stamp(s.YT, "Updated December 31 at 10:00 AM EST",
                                       NOW+10*s.DAY), NOW+9*s.DAY+9*3600)

    def test_distinct_creators_no_titles_and_daily_rotation(self):
        first = c.short_study({}, NOW, lambda url: chart())
        rep = first["platforms"][IG]
        self.assertEqual([p["position"] for p in rep["picks"]], [1, 3])
        self.assertEqual(rep["cueCreators"], {"challenge": 5})
        self.assertNotIn("DO_NOT_REPUBLISH", json.dumps(first))
        self.assertNotIn("user2", json.dumps(first))
        second = c.short_study(first, NOW+s.DAY, lambda url: chart(t=NOW+s.DAY, growth=24))
        p = second["platforms"][IG]["picks"][0]
        self.assertEqual((p["position"], p["gainedPerHour"]), (6, 6))
        cached = c.short_study(first, NOW+s.DAY, lambda url: chart())
        self.assertNotIn("gain", cached["platforms"][IG]["picks"][0])
        self.assertEqual(cached["platforms"][TT]["picks"], [])

    def test_verified_channel_identity_and_tab(self):
        self.assertEqual(s.public_listing(channel_page(), CHANNEL)[0][2:], (2800, 172800))
        short = s.public_listing(channel_page(shorts=True), CHANNEL, True)[0]
        self.assertEqual(short[2:], (1200000, None))
        self.assertRaises(ValueError, s.public_listing, channel_page(), "wrong")
        self.assertRaises(ValueError, s.public_listing, channel_page(), CHANNEL, True)
        self.assertEqual(s.count("43,205 views"), 43205)
        self.assertRaises(ValueError, s.count, "320 likes")

    def test_outage_bounded_and_same_day_cache(self):
        calls, reads = [], []
        def offline(url):
            calls.append(url)
            raise OSError("source unavailable")
        def read(url):
            reads.append(url)
            if url == s.CHARTS[TT]:
                return chart(TT)
            if url == s.channel_url(CHANNEL):
                return channel_page()
            if url == s.channel_url(CHANNEL, True):
                return channel_page(shorts=True)
            raise OSError()
        old = {"date": iso(NOW)[:10], "samples": {"old": [NOW, 8]}}
        data = c.collect(old, NOW, offline, read)
        self.assertEqual(sum("feeds/videos" in u for u in calls), 1)
        self.assertEqual(len(reads), len(c.CHANNELS)+6)
        self.assertEqual(len(data["shortForm"]["references"]), 1)
        self.assertTrue(data["videos"][0]["approximate"])
        self.assertEqual(data["youtube"]["mshaffuan"], "public uploads")
        self.assertEqual(data["shortForm"]["platforms"][TT]["sampled"], 6)
        self.assertIs(data, c.collect(data, NOW+60, None, None))

    def test_sources_cannot_inject_fetches(self):
        seen = []
        def get(url):
            seen.append(url)
            return chart().replace("https://www.instagram.com", "http://example.org")
        data = c.short_study({}, NOW, get)
        self.assertFalse(data["samples"])
        self.assertEqual(len(seen), 6)
        self.assertFalse(any("example.org" in url for url in seen))
