"""Synthesize bounded review changes. Only the read-only test runner imports studio code."""
import argparse
import craft
import discovery
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
from urllib.request import urlopen

LAB = "frm4creator-design/AIGC"
STUDIO = "frm4creator-design/Aidrama"
TASKS = {
    **craft.TITLES,
    "clock": "Reject impossible SRT minute and second fields",
    "source": "Reject missing and whitespace-only edit sources",
    "handset": "Recognize additional phone terms in handset review",
    "blank": "Flag malformed subtitle cue numbers",
}
PHONE_WORDS = ("handphone", "smartfon", "cellphone", "iphone")
TARGETS = {**dict.fromkeys(craft.TITLES, "director/producer.py"), "handset": "director/dialogue_review.py"}
PREFIX = "aigc/cloud-"
REVIEW = "director/review_cut.py"


def recipe(topic, index):
    if topic in craft.TITLES:
        return craft.recipe(topic, index)
    if topic == "source":
        return ("if not r.get('source'):", [
            "if not str(r.get('source', '')).strip():",
            "if not (r.get('source') or '').strip():",
        ][index])
    if topic == "clock":
        old = r"\d\d:\d\d:\d\d,\d{3}"
        new = [r"\d\d:[0-5]\d:\d\d,\d{3}", r"\d\d:\d\d:[0-5]\d,\d{3}",
               r"\d\d:[0-5]\d:[0-5]\d,\d{3}"][index]
        return (old + " --> " + old, new + " --> " + new)
    if topic == "blank":
        return ("if len(lines)<3 or not re.fullmatch(",
                "if len(lines)<3 or not " + ["lines[0].strip()",
                "re.fullmatch(r'[0-9]+', lines[0].strip())"][index] + " or not re.fullmatch(")
    if topic != "handset" or index not in range(1, 16):
        raise ValueError("Unknown proposal")
    terms = [w for i, w in enumerate(PHONE_WORDS) if index & (1 << i)]
    return ("phones?|smartphones?|", "phones?|smartphones?|" + "|".join(terms) + "|")


def variants(topic):
    if topic in craft.TITLES:
        return range(2)
    return {"source": range(2), "clock": range(3), "blank": range(2),
            "handset": range(1, 16)}[topic]


def examples(topic):
    if topic in craft.TITLES:
        return craft.examples(topic)
    if topic == "source":
        return ([("demo", False), (" ", True), (None, True), ("", True)],
                [("  demo.mov ", False), ("\t", True), ("\u3000", True), ("棚内 01", False)])
    if topic == "handset":
        positives = [(s, True) for s in PHONE_WORDS]
        return (positives + [("phone", True), ("headphones", False), ("receipt", False)],
                [("Dia ambil " + s.upper() + ".", True) for s in PHONE_WORDS]
                + [("handphoneshell", False), ("TELEFON", True), ("手表", False), ("手机", True)])
    if topic == "blank":
        return ([("1", False), ("foo", True), ("3A", True), ("27", False)],
                [("004", False), ("-3", True), ("02.1", True), (" 8 ", False)])
    return ([("00:00:01,002", False), ("00:00:60,000", True), ("00:60:00,000", True)],
            [("00:59:59,999", False), ("10:01:01,000", False), ("00:99:01,002", True),
             ("00:20:71,100", True), ("00:01:00,000", False)])


def harness(topic, samples):
    start = '"""Synthetic review cases. No production assets or network."""\nimport unittest\n'
    start += "\n\nclass ReviewCases(unittest.TestCase):\n    def test_" + topic + "(self):\n"
    if topic in craft.TITLES:
        return start + craft.harness(topic, samples)
    start += "        cases = " + repr(samples) + "\n"
    if topic == "source":
        return start + """        from review_cut import check_edits
        for value, expected in cases:
            with self.subTest(source=value):
                row = {'in': 0, 'out': 1, 'source': value}
                self.assertEqual(bool(check_edits([row], 1)), expected)
"""
    if topic == "handset":
        return start + """        from dialogue_review import requirements
        for value, expected in cases:
            with self.subTest(action=value):
                checks = {key for key, *_ in requirements({'action': value})}
                self.assertEqual('handset' in checks, expected)
"""
    return start + """        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        import review_cut
        with tempfile.TemporaryDirectory() as folder:
            edits = Path(folder) / 'cuts.csv'
            edits.write_text('in,out,source\\n0,40000,test\\n', encoding='utf-8')
            srt = Path(folder) / 'demo.srt'
            for value, expected in cases:
                with self.subTest(cue=value), patch.object(review_cut, 'scan',
                        return_value={'errors': [], 'notes': []}):
""" + ("                    number, end = '1', value\n" if topic == "clock"
       else "                    number, end = value, '00:00:03,000'\n") + """                    srt.write_text(f'{number}\\n00:00:00,000 --> {end}\\nAmal', encoding='utf-8')
                    result = review_cut.review('fixture', 40000, edits, srt)
                    self.assertEqual(bool(result['errors']), expected)
"""


def paths(topic):
    return TARGETS.get(topic, REVIEW), f"director/test_cloud_{topic}.py"


def generate(root, topic, index):
    if index not in variants(topic):
        raise ValueError("Unknown variant")
    target, test = paths(topic)
    src = root / target
    if src.is_symlink() or src.parent.is_symlink() or (root / test).exists() or (root / test).is_symlink():
        raise ValueError("Unexpected file layout or already proposed")
    text = src.read_text(encoding="utf-8")
    old, new = recipe(topic, index)
    if text.count(old) != 1 or new in text:
        raise ValueError("Studio source changed")
    train, holdout = examples(topic)
    return {target: text.replace(old, new), test: harness(topic, train + holdout)}


def fingerprint(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def apply(root, files):
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")


def score(root, topic, cases, idea=None):
    # Called only on a disposable, read-only-token job. Count actual assertion failures.
    runner = (idea.harness(cases) if idea else harness(topic, cases)) + """
suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReviewCases)
result = unittest.TestResult()
suite.run(result)
if result.errors or result.skipped or result.testsRun != 1:
    raise RuntimeError('Invalid benchmark: ' + str(result.errors))
print(len(result.failures))
"""
    result = sp.run([sys.executable, "-B", "-c", runner], cwd=root / "director",
                    env={"PATH": os.environ["PATH"], "PYTHONUTF8": "1"},
                    capture_output=True, text=True, timeout=30, check=True)
    return len(cases) - int(result.stdout.strip())


def select(root, topic, seed=0, idea=None):
    if idea is not None and topic != idea.key:
        raise ValueError("Mismatched discovery")
    train, holdout = idea.cases() if idea else examples(topic)
    target_name = discovery.TARGET if idea else paths(topic)[0]
    target = root / target_name
    if not target.is_file() or target.is_symlink() or target.parent.is_symlink():
        return None
    before = target.read_text(encoding="utf-8")
    best = None
    for i in (range(2) if idea else variants(topic)):
        try:
            files = idea.generate(root, i) if idea else generate(root, topic, i)
        except ValueError:
            continue
        if best is None:
            base = score(root, topic, train, idea)
            best = (base, None)
        try:
            target.write_text(files[target_name], encoding="utf-8")
            gain = score(root, topic, train, idea)
        finally:
            target.write_text(before, encoding="utf-8")
        if gain > best[0]:
            best = (gain, i)
        if gain == len(train):
            break
    if not best or best[1] is None or best[0] != len(train):
        return None
    old_score = base + score(root, topic, holdout, idea)
    files = idea.generate(root, best[1]) if idea else generate(root, topic, best[1])
    try:
        target.write_text(files[target_name], encoding="utf-8")
        probes = idea.cases(seed) if idea else craft.probes(topic, seed)
        if score(root, topic, probes, idea) != len(probes):
            raise RuntimeError(f"New examples failed for {topic}, seed {seed}")
        if score(root, topic, holdout, idea) != len(holdout):
            return None
    finally:
        target.write_text(before, encoding="utf-8")
    apply(root, files)
    return dict(topic=topic, index=best[1], passed=old_score, total=len(train)+len(holdout),
                digest=fingerprint(files), seed=seed)


def gh(*args):
    return sp.check_output(["gh", *args], text=True, timeout=45).strip()


def history():
    return json.loads(gh("pr", "list", "--repo", STUDIO, "--state", "all", "--limit", "300",
                         "--json", "headRefName,state,createdAt,number,title"))


def eligible(items, now, extra=()):
    seen = set()
    for pr in items:
        name = pr["headRefName"]
        if name.startswith(PREFIX):
            age = now - dt.datetime.fromisoformat(pr["createdAt"].replace("Z", "+00:00"))
            if pr["state"] == "OPEN" or age < dt.timedelta(days=7):
                return set()
            seen.add(name[len(PREFIX):])
    return (set(TASKS) | set(extra)) - seen


def priorities(note, now):
    age = now.date() - dt.date.fromisoformat(note["day"])
    if note["schema"] != 1 or note.get("catalog") != 2 or not 0 <= age.days <= 2 or len(note["sources"]) < 4:
        raise ValueError("Research missing or stale")
    focus = note["plan"]["focus"]
    if focus not in TASKS:
        raise ValueError("No approved study domain")
    supported = [t for t in TASKS if int(note["signals"][t]) > 0]
    if focus not in supported:
        raise ValueError("Unsupported focus")
    leads = {p.get("focus") for p in note.get("departments", {}).values()}
    order = list(craft.STAGES)
    start = order.index(craft.STAGE[focus])
    return sorted(supported, key=lambda t: (
        t != focus, t not in leads, (order.index(craft.STAGE[t]) - start) % len(order),
        -int(note["signals"][t])))


def emit(message):
    print(message)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            print(message + "\n", file=f)


def latest():
    url = f"https://raw.githubusercontent.com/{LAB}/cloud-notes/study.json"
    with urlopen(url, timeout=30) as f:
        return json.loads(f.read(250000))


def prepare(root, now):
    items = history()
    if not eligible(items, now, ["_check_queue"]):
        emit("No submission due. An earlier review is open or the weekly limit applies.")
        return
    data = latest()
    base = priorities(data, now)
    pool = discovery.qualified(root, data)
    available = eligible(items, now, pool)
    ranked = discovery.feedback(pool, items, PREFIX)
    last = max((p for p in items if p["headRefName"].startswith(PREFIX)),
               key=lambda p: p["createdAt"], default={}).get("headRefName", "")
    # Alternate when both queues have work. A declined topic is never retried under a new name.
    order = base + ranked if last.startswith(PREFIX + "auto_") else ranked + base
    for topic in order:
        if topic not in available:
            continue
        seed = int(hashlib.sha256(json.dumps(data["sources"], sort_keys=True).encode()).hexdigest()[:12], 16)
        idea = pool.get(topic)
        candidate = select(root, topic, seed, idea)
        if candidate:
            candidate["day"] = data["day"]
            title = idea.title if idea else TASKS[topic]
            emit(f"**{title}** · {candidate['passed']}/{candidate['total']} before, all passed after.")
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                print("proposal=" + json.dumps(candidate), file=f)
            return
    emit("No candidate improved all the required tests. No change proposed.")


def submit(root, now):
    # Separate, fresh runner. Reconstruct a known transformation, never execute studio or model output.
    data = json.loads(os.environ["PROPOSAL"])
    topic = data["topic"]
    pool = discovery.catalog(root) if topic.startswith("auto_") else {}
    idea = pool.get(topic)
    if topic not in eligible(history(), now, pool):
        raise RuntimeError("A review already exists")
    base = os.environ["GITHUB_SHA"]
    if gh("api", f"repos/{STUDIO}/commits/main", "--jq", ".sha") != base:
        raise RuntimeError("Main changed during checks")
    files = idea.generate(root, data["index"]) if idea else generate(root, topic, data["index"])
    title = idea.title if idea else TASKS[topic]
    department = idea.stage if idea else craft.STAGE[topic]
    if fingerprint(files) != data["digest"]:
        raise RuntimeError("Rebuilt files differ from the tested files")
    total = sum(map(len, idea.cases() if idea else examples(topic)))
    count = int(data["passed"])
    date = dt.date.fromisoformat(data["day"])
    if not 0 <= (now.date() - date).days <= 2 or not 0 <= count < total:
        raise RuntimeError("No verified improvement")
    seed = int(data["seed"])
    extra = len(idea.cases(seed) if idea else craft.probes(topic, seed))
    branch = PREFIX + topic
    apply(root, files)
    def git(*args):
        return sp.check_output(["git", *args], cwd=root, text=True, timeout=60).strip()
    git("switch", "-c", branch)
    git("add", "--", *files)
    git("diff", "--cached", "--check")
    git("-c", "user.name=github-actions[bot]", "-c",
        "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit", "-m", title)
    git("push", "origin", "HEAD:refs/heads/" + branch)
    run = f"https://github.com/{STUDIO}/actions/runs/{int(os.environ['GITHUB_RUN_ID'])}"
    body = (f"From the [AIGC study](https://github.com/{LAB}/blob/cloud-notes/study.json) on {date}. "
            f"**{department}**. On synthetic {topic} cases the baseline passed {count}/{total} and the candidate passed "
            f"{total}/{total}, plus {extra} additional probes with seed {seed}. [Full candidate checks]({run}) passed before submission. "
            "The experiment searches a bounded set of source edits. No generated code from external "
            "documentation or model text is executed. Please review real-world edge cases before merging.")
    link = gh("pr", "create", "--repo", STUDIO, "--base", "main", "--head", branch,
              "--title", "AIGC · " + title, "--body", body)
    emit("Opened " + link)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("mode", choices=["prepare", "submit"])
    cli.add_argument("studio", type=Path)
    args = cli.parse_args()
    if os.environ.get("GITHUB_REPOSITORY") != STUDIO or os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise SystemExit("Only Aidrama main may schedule this job")
    (prepare if args.mode == "prepare" else submit)(args.studio.resolve(), dt.datetime.now(dt.timezone.utc))
