"""Low-volume, public listing readers. No video, credentials, browser or paid API."""
import datetime as dt
import gzip
from html import unescape
from io import BytesIO
import json
import re
from urllib.request import Request, urlopen

CHARTS = {
    "TikTok": "https://ignix.social/trends/tiktok/ai",
    "Instagram Reels": "https://ignix.social/trends/instagram/ai",
    "YouTube Shorts": "https://kreogrid.ai/shorts-trends/ai-tech",
}
LINKS = {
    "TikTok": r"https://www\.tiktok\.com/@[a-zA-Z0-9._]{1,32}/video/([0-9]{15,22})/?",
    "Instagram Reels": r"https://www\.instagram\.com/reel/([a-zA-Z0-9_-]{6,18})/?",
    "YouTube Shorts": r"https://www\.youtube\.com/shorts/([a-zA-Z0-9_-]{11})/?",
}
DAY = 86400
YT = "YouTube Shorts"


def read_page(url):
    """Only called with built-in chart and channel URLs, never with a discovered URL."""
    req = Request(url, headers={"User-Agent": "AIGC-public-study/1.0",
                                "Accept-Language": "en-US,en;q=0.9", "Accept-Encoding": "gzip"})
    with urlopen(req, timeout=9) as response:
        zipped = response.headers.get("Content-Encoding") == "gzip"
        limit = 800000 if zipped else 2500000
        data = response.read(limit+1)
        if len(data) > limit:
            raise ValueError("listing too large")
    if zipped:
        with gzip.GzipFile(fileobj=BytesIO(data)) as stream:
            data = stream.read(2500001)
    if len(data) > 2500000:
        raise ValueError("listing too large")
    return data.decode("utf-8", "replace")


def count(label):
    m = re.fullmatch(r"([\d,.]+)\s*(k|m|b|thousand|million|billion)?(?: views?)?",
                     label.strip(), re.I | re.ASCII)
    if not m:
        raise ValueError("unrecognized count")
    scales = {"": 1, "k": 1000, "m": 1000000, "b": 10**9, "t": 1000}
    n = float(m[1].replace(",", "")) * scales[(m[2] or "")[:1].lower()]
    if not 0 <= n < 10**12:
        raise ValueError("invalid count")
    return round(n)


def age(label):
    m = re.fullmatch(r"(?:Streamed |Premiered )?(\d{1,3})\s*(sec(?:ond)?|min(?:ute)?|hour|day|week|h|d|w)s? ago",
                     label.strip(), re.I)
    if not m:
        raise ValueError("no usable age")
    return int(m[1])*{"s": 1, "m": 60, "h": 3600, "d": DAY, "w": DAY*7}[m[2][0].lower()]


def public_listing(html, channel, shorts=False):
    """Read the selected public tab only. Exclude recommendations, ads and other tabs."""
    marker = "var ytInitialData = "
    data, _ = json.JSONDecoder().raw_decode(html, html.index(marker)+len(marker))
    if data["metadata"]["channelMetadataRenderer"]["externalId"] != channel:
        raise ValueError("wrong channel")
    tabs = data["contents"]["twoColumnBrowseResultsRenderer"]["tabs"]
    tab = next(t["tabRenderer"] for t in tabs if t.get("tabRenderer", {}).get("selected"))
    if tab.get("title") != ("Shorts" if shorts else "Videos"):
        raise ValueError("wrong tab")
    cards = tab["content"]["richGridRenderer"]["contents"]
    result = []
    for card in cards[:20]:
        try:
            content = card["richItemRenderer"]["content"]
            if shorts:
                item = content["shortsLockupViewModel"]
                key = item["entityId"].removeprefix("shorts-shelf-item-")
                meta = item["overlayMetadata"]
                title = meta.get("primaryText", {}).get("content", "")
                views = count(meta["secondRow"]["metadataParts"][0]["text"]["content"])
                seconds = None  # The Shorts tab does not show publication dates.
            elif "lockupViewModel" in content:
                item = content["lockupViewModel"]
                key = item["contentId"]
                meta = item["metadata"]["lockupMetadataViewModel"]
                title = meta["title"]["content"]
                rows = meta["metadata"]["contentMetadataViewModel"]["metadataRows"]
                labels = [part.get("accessibilityLabel") or part["text"]["content"]
                          for r in rows for part in r["metadataParts"]]
                views = count(next(s for s in labels if s.lower().endswith((" view", " views"))))
                seconds = age(next(s for s in labels if s.endswith(" ago")))
            else:
                item = content["videoRenderer"]
                key = item["videoId"]
                title = item["title"]["runs"][0]["text"]
                views = count(item["viewCountText"]["simpleText"])
                seconds = age(item["publishedTimeText"]["simpleText"])
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", key) and isinstance(title, str):
                result.append((key, title[:250], views, seconds))
        except (KeyError, IndexError, ValueError, TypeError, StopIteration, AttributeError):
            continue
        if len(result) == 12:
            break
    return result


def channel_url(channel, shorts=False):
    return "https://www.youtube.com/channel/" + channel + ("/shorts" if shorts else "/videos") + "?hl=en"


def json_lists(html):
    scripts = re.findall(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
                         html, re.S | re.I)
    for raw in scripts[:14]:
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict):
            for group in obj.get("@graph", [obj]):
                if isinstance(group, dict) and group.get("@type") == "ItemList":
                    yield from group.get("itemListElement", [])[:30]


def chart_stamp(platform, html, now):
    """Use the chart's own clock to avoid measuring an unchanged cached page twice."""
    if platform != YT:
        stamp = re.search(r'"dateModified"\s*:\s*"([^"]{10,40})"', html)
        if stamp:
            return int(dt.datetime.fromisoformat(stamp[1]).timestamp())
    else:
        label = re.search(r"Updated\s*(\w+ \d+ at \d+:\d+ [AP]M) (E[SD]T)", html.replace("<!-- -->", ""))
        if label:
            year = dt.datetime.fromtimestamp(now, dt.timezone.utc).year
            for y in (year, year-1):
                d = dt.datetime.strptime(f"{y} {label[1]}", "%Y %B %d at %I:%M %p")
                t = d.replace(tzinfo=dt.timezone.utc).timestamp() + (4 if label[2] == "EDT" else 5)*3600
                if t <= now+3600:
                    return int(t)
    return None


def short_stats(html):
    """Bind each rounded count to the direct Shorts link in that same card."""
    stats = {}
    for card in re.findall(r"<li\b[^>]*>(.*?)</li>", html, re.S)[:150]:
        link = re.search(r'href="(https://www\.youtube\.com/shorts/[A-Za-z0-9_-]{11})"', card)
        if not link:
            continue
        text = unescape(re.sub("<[^>]+>", "", card))
        m = re.search(r"([\d.,]+[KMB]?) views/hour\s*·\s*([\d.,]+[KMB]?) views\s*·\s*"
                      r"posted ([\w ]{1,32} ago)\s*·\s*(.{1,100}?)Make my version", text, re.I)
        if m:
            try:
                stats[link[1]] = count(m[2]), count(m[1]), age(m[3]), m[4].strip()
            except ValueError:
                pass
    return stats


def chart(platform, html, now):
    stamp = chart_stamp(platform, html, now)
    if stamp is None or not -3600 <= now-stamp <= 4*DAY:
        raise ValueError("undated or stale chart")
    stats = short_stats(html) if platform == YT else {}
    rows = {}
    for entry in json_lists(html):
        try:
            post = entry if platform == YT else entry["item"]
            url = post["url"]
            match = re.fullmatch(LINKS[platform], url)
            if not match or match[1] in rows:
                continue
            rank = int(entry["position"])
            if not 1 <= rank <= 50:
                continue
            title = post.get("name") or ""
            row = dict(id=match[1], url=url, platform=platform, position=rank, chartUTC=stamp)
            if platform == YT:
                views, rate, seconds, author = stats[url]
                published = stamp-seconds
                row.update(chartPerHour=rate, approximate=True)
            else:
                info = post["interactionStatistic"]
                if info["interactionType"] != "https://schema.org/WatchAction":
                    continue
                views = int(info["userInteractionCount"])
                published = int(dt.datetime.fromisoformat(post["datePublished"]).timestamp())
                author = post["author"]["name"]
            if not 0 < views < 10**12 or not -3600 <= now-published <= 30*DAY:
                continue
            if not isinstance(author, str) or not author.strip() or not isinstance(title, str):
                continue
            # These two private processing fields are removed before publishing.
            rows[match[1]] = dict(row, views=views, published=published, _author=author.casefold(),
                                  _title=title[:250])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    return stamp, list(rows.values())
