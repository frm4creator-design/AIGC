"""Bounded, public creator research. Never download video, captions or accounts."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import json
import os
import re
from statistics import median
import subprocess as sp
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

# Keep channels separate. A story reference need not be a tool review.
CHANNELS = {
    "mshaffuan": ("UCmKXvoR95NPQKpyBPsENWRw", "story"),
    "Zach King": ("UCq8DICunczvLuJJq414110A", "story"),
    "Theoretically Media": ("UC9Ryt3XOGYBoAJVsBHNGDzA", "film"),
    "Matt Wolfe": ("UChpleBmo18P08aKCIgti38g", "tools"),
    "Futurepedia": ("UC_RovKmk0OCbuZjA8f08opw", "tools"),
    "AI實驗室": ("UCn1cOcuUBo44bUZ7099E7eA", "tools"),
    "Dr. Jackei": ("UCZgwgJ1i9ywc2UweRwp09gg", "tools"),
    "The AI Advantage": ("UCHhYXsLBEVVnbvsq57n1MTQ", "tools"),
    "OpenAI": ("UCXZCJLdBC09xxGZ6gcdrc6A", "official"),
}
CUTS = {"host": [4, 5, 4, 6, 6, 6], "screen": [4, 5, 4, 5, 6, 6],
        "sketch": [3, 4, 5, 5, 6, 4, 4]}
TOPIC = {
    "ChatGPT": r"chat\s*gpt|gpt[- ]?\d|openai",
    "Gemini": r"gemini|nano banana|notebooklm",
    "Claude": r"claude|anthropic",
    "video": r"video|影片|视频|kling|veo|seedance|sora|動畫|动画",
    "audio": r"voice|audio|music|声音|聲音|音樂|音乐|suno",
    "images": r"image|photo|图|圖|照片|midjourney",
    "agents": r"agent|automat|智能体|自動|自动",
}
CUES = {
    "comparison": r"\bvs\b|compar|versus|對比|对比|比較|比较",
    "test": r"test|tried|review|實測|实测|測試|测试",
    "tutorial": r"how to|tutorial|guide|怎[么麼]|教程|教学|教學",
    "question": r"[？?]",
    "list": r"^\s*\d{1,2}\s",
}


def classify(title, menu, fallback):
    return next((name for name, pattern in menu.items() if re.search(pattern, title, re.I)), fallback)


def fetch(url):
    req = Request(url, headers={"User-Agent": "AIGC-public-study/1.0"})
    with urlopen(req, timeout=5) as response:
        raw = response.read(300001)
    if len(raw) > 300000 or b"<!DOCTYPE" in raw.upper():
        raise ValueError("Unexpected feed")
    return raw


def videos(name, raw, now, previous):
    """Classify title cues only. RSS cannot establish what happens inside a clip."""
    channel, kind = CHANNELS[name]
    tree = ET.fromstring(raw)
    if tree.findtext("{*}channelId") != channel:
        raise ValueError("Wrong channel")
    rows = []
    for item in tree.findall("{*}entry")[:12]:
        video = item.findtext("{*}videoId", "")
        if not re.fullmatch(r"[\w-]{11}", video, re.ASCII):
            continue
        try:
            published = int(dt.datetime.fromisoformat(item.findtext("{*}published")).timestamp())
            views = int(item.find(".//{*}statistics").get("views"))
        except (ValueError, TypeError, AttributeError, OverflowError):
            continue
        age = now - published
        if not 0 <= age <= 30*86400 or not 0 <= views < 10**12:
            continue
        title = item.findtext("{*}title", "")[:250]
        row = dict(id=video, channel=name, kind=kind,
                   subject=classify(title, TOPIC, kind), titleCue=classify(title, CUES, "unknown"))
        observe(row, now, previous, published, views)
        rows.append(row)
    return rows


def peer_videos(raw, now, previous, topic):
    """Sepia Search returns public PeerTube metadata. Never fetch URLs from results."""
    rows = []
    for v in json.loads(raw)["data"][:12]:
        try:
            url = v["url"]
            if v.get("nsfw") is not False or not re.fullmatch(
                    r"https://(?:[a-zA-Z0-9-]{1,63}\.){1,6}[a-zA-Z]{2,20}/videos/watch/"
                    r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", url):
                continue
            published = int(dt.datetime.fromisoformat(v["publishedAt"]).timestamp())
            views = int(v["views"])
            if not 0 <= now-published <= 14*86400 or not 0 < views < 10**12:
                continue
            title = v["name"][:250]
            row = dict(id=url.rsplit("/", 1)[1], channel="PeerTube", kind=topic, url=url,
                       subject=classify(title, TOPIC, topic), titleCue=classify(title, CUES, "unknown"))
            observe(row, now, previous, published, views)
            row["metric"] = "gainedPerHour" if "gain" in row else "lifetimePerHour"
            rows.append(row)
        except (ValueError, KeyError, TypeError, OverflowError):
            continue
    return rows


def observe(row, now, previous, published, views):
    row.update(published=published, views=views,
               lifetimePerHour=round(views / max(1, (now-published)/3600), 2))
    if row["id"] in previous:
        when, count = previous[row["id"]]
        if 3600 <= now-when <= 3*86400 and views >= count:
            row.update(gain=views-count, hours=round((now-when)/3600, 2),
                       gainedPerHour=round((views-count)*3600/(now-when), 2))


def discussion(raw, now):
    hits = []
    for item in json.loads(raw)["hits"][:15]:
        key = str(item["objectID"])
        if not re.fullmatch(r"[0-9]{1,12}", key):
            continue
        posted = int(item["created_at_i"])
        points = int(item.get("points") or 0)
        topic = classify(item.get("title") or "", TOPIC, "")
        if topic and 0 <= now-posted <= 7*86400 and 0 < points < 1000000:
            hits.append(dict(subject=topic, posted=posted, points=points,
                             url="https://news.ycombinator.com/item?id=" + key))
    return sorted(hits, key=lambda x: -x["points"])[:2]


def collect(old, now, get=fetch):
    day = dt.datetime.fromtimestamp(now, dt.timezone.utc).date().isoformat()
    if old.get("date") == day and old.get("samples"):
        return old
    prev = old.get("samples", {})
    urls = {k: "https://www.youtube.com/feeds/videos.xml?channel_id=" + v[0] for k, v in CHANNELS.items()}
    urls["discussion"] = ("https://hn.algolia.com/api/v1/search?tags=story&query=ChatGPT"
                          "&hitsPerPage=15&numericFilters=created_at_i%3E" + str(now-7*86400))

    since = dt.datetime.fromtimestamp(now-14*86400, dt.timezone.utc).date().isoformat()
    searches = {"ChatGPT": "ChatGPT", "AI video": "AI%20video"}
    for topic, query in searches.items():
        urls[topic] = ("https://sepiasearch.org/api/v1/search/videos?search=" + query +
                       "&nsfw=false&sort=-views&count=12&startDate=" + since + "T00%3A00%3A00.000Z")

    def sample(name):
        try:
            raw = get(urls[name])
            if name in searches:
                return peer_videos(raw, now, prev, name)
            return discussion(raw, now) if name == "discussion" else videos(name, raw, now, prev)
        except Exception:
            # Network, private channels, missing metrics and schema changes are independent.
            return None

    with ThreadPoolExecutor(max_workers=3) as pool:
        feeds = dict(zip(urls, pool.map(sample, urls)))
    failed = [k for k, v in feeds.items() if v is None]
    threads = feeds.pop("discussion") or []
    samples, candidates = {}, []
    recent = [i for i in old.get("rotation", []) if i[0] != day][-6:]
    seen = {key for _, ids in recent for key in ids}
    peer = {topic: feeds.pop(topic) or [] for topic in searches}
    for rows in feeds.values():
        for row in rows or ():
            samples[row["id"]] = [now, row["views"]]
            if now-row["published"] > 14*86400:
                continue
            # Same-channel comparison, always using the same clock within the group.
            metric = "gainedPerHour" if "gain" in row else "lifetimePerHour"
            peers = [p[metric] for p in rows if p != row and metric in p]
            if len(peers) >= 3 and median(peers) > 0:
                row["vsPeerMedian"] = round(row[metric]/median(peers), 2)
            row["metric"] = metric
            row["url"] = "https://www.youtube.com/watch?v=" + row["id"]
            candidates.append(row)
    def rank(row):
        return (row["id"] not in seen, "gain" in row,
                row.get("vsPeerMedian", 0), row[row["metric"]])
    selected = []
    for kind in ("tools", "story", "film", "official", "tools"):
        choices = [r for r in candidates if r["kind"] == kind and
                   all(r["channel"] != s["channel"] for s in selected)]
        if choices:
            selected.append(max(choices, key=rank))
    for rows in peer.values():
        for row in rows:
            samples[row["id"]] = [now, row["views"]]
        choices = [r for r in rows if all(r["id"] != s["id"] for s in selected)]
        if choices:
            selected.append(max(choices, key=rank))
    return dict(date=day, sampledUTC=now, unavailable=failed, videos=selected,
                discussion=threads, rotation=recent+[[day, [r["id"] for r in selected]]],
                samples=samples)


def checked_cuts(studio):
    """Exercise the real language-independent edit check, including a negative control."""
    code = """
import json, sys
from review_cut import check_edits
for durations in json.load(sys.stdin).values():
    rows, t = [], 0
    for i, d in enumerate(durations):
        rows.append({'in':t,'out':t+d,'source':f'S{i+1:02}.mov'})
        t += d
    if check_edits(rows, t):
        sys.exit(1)
    rows[1]['in'] += 0.5
    if not check_edits(rows, t):
        sys.exit(2)
"""
    sp.run(["python3", "-B", "-c", code], input=json.dumps(CUTS), text=True,
           cwd=studio/"director", timeout=12, check=True, capture_output=True,
           env={"PATH": os.environ["PATH"], "PYTHONUTF8": "1"})
    return CUTS


def update(data, old, studio, now):
    try:
        result = collect(old.get("creator", {}), now)
        try:
            result["aidramaCuts"] = checked_cuts(studio)
        except (OSError, sp.SubprocessError):
            result.pop("aidramaCuts", None)
            print("::warning::Edit grids could not be checked")
        # Leave headroom for the original study and the workflow's environment limit.
        if len(json.dumps({**data, "creator": result}, separators=(",", ":"))) < 112000:
            data["creator"] = result
        else:
            print("::warning::Creator signals skipped for size")
    except Exception as exc:
        print("::warning::Creator sample unavailable. " + type(exc).__name__)
