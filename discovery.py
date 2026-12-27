"""Discover experiments from local structure and public evidence. Never execute remote text."""
import ast
from dataclasses import dataclass
import hashlib
import json
import random
import re
import shutil
import subprocess as sp
import tempfile
from pathlib import Path

TARGET = "director/producer.py"
FIXTURE = "director/example.json"
BUDGET = 2
FIELD = re.compile(r"[a-z][A-Za-z0-9]{1,30}")
ANCHOR = "    if r.get('qc'):lines+="
TABLE = "    continuity_pairs = [\n"
GROUPS = ("asset", "speaker", "job")
# Terms are signals, not instructions. Newly observed shot fields can also match by name.
WORDS = {
    "speaker": "actor|actors|speaker|speakers|character|characters|cast|演员|角色",
    "asset": "asset|assets|reference|references|identity|道具|参考",
    "job": "clip|clips|generation|image.to.video|render|生成",
    "action": "movement|action|motion|blocking|动作",
    "framing": "framing|angle|lens|camera|composition|shot size|机位|构图",
    "expression": "expression|performance|acting|emotion|表演|表情",
    "voice": "speech|voice|dialogue|dialog|声音|对白",
    "transition": "transition|transitions|cut|editing|剪辑|转场",
    "eyeline": "gaze|eyeline|eye line|视线",
    "ambience": "ambience|atmosphere|ambient|room tone|环境音",
    "foley": "foley|sound effects|sfx|音效",
    "blocking": "blocking|staging|走位",
}
STAGE = {0: "Directing", 1: "Scriptwriting", 2: "Storyboarding", 3: "AI video generation",
         4: "Editing", 5: "Sound design"}
DEPT = dict(voice=5, ambience=5, foley=5, transition=4, framing=2, asset=3, speaker=1,
            action=0, expression=0, eyeline=0, blocking=0)


def read(root, name):
    f = root / name
    if f.is_symlink() or f.parent.is_symlink() or not f.is_file() or f.stat().st_size > 400000:
        raise ValueError("Unexpected studio layout")
    return f.read_text(encoding="utf-8")


def revision(root):
    raw = (read(root, TARGET) + "\0" + read(root, FIXTURE)).encode()
    return hashlib.sha256(raw).hexdigest()[:24]


@dataclass(frozen=True)
class Idea:
    kind: str
    group: str
    field: str
    stage: str
    reason: str = ""

    @property
    def key(self):
        raw = f"{self.kind}/{self.group}/{self.field}".encode()
        return "auto_" + hashlib.sha256(raw).hexdigest()[:16]

    @property
    def title(self):
        if self.kind == "blank":
            return f"Treat whitespace-only {self.group}.{self.field} as missing in producer review"
        return f"Trace changes in {self.field} across shots sharing the same {self.group}"

    def cases(self, seed=None):
        if seed is not None:
            rng = random.Random(f"{self.key}/{seed}")
            if self.kind == "blank":
                return [("".join(rng.choices(" \t\n\u3000\u00a0", k=i+1)) + ("A" if i%2 else ""),
                         i%2 == 0) for i in range(8)]
            return [(rng.choice(["ABA", "AAA", "ABC", "AAB"]), rng.choice(["xyx", "xyy", "xxx"]),
                     str(rng.randrange(10000))) for _ in range(8)]
        if self.kind == "blank":
            return ([("", True), ("  ", True), ("\t", True), ("Amir", False)],
                    [(" \u3000 ", True), (" A ", False), ("\u00a0", True), ("雨", False)])
        return ([("AAA", "xyy", ""), ("ABA", "xyy", ""), ("ABC", "xyz", ""), ("AAA", "xxx", "")],
                [("AAB", "xzz", ""), ("ABA", "xyx", ""), ("AAA", "xzy", ""), ("A-A", "x-y", "")])

    def harness(self, rows):
        lines = ('"""Discovered producer regression on the public sample plan."""\n'
                 'import json\nimport unittest\nimport producer\n\n\n'
                 'class ReviewCases(unittest.TestCase):\n    def test_discovered(self):\n'
                 '        cases = ' + repr(rows) + '\n'
                 '        for case in cases:\n            with self.subTest(case=case):\n'
                 "                plan = json.loads((producer.HERE / 'example.json').read_bytes())\n")
        if self.kind == "blank":
            owner = "plan" if self.group == "plan" else "plan['shots'][0]"
            return lines + f"""                value, expected = case
                {owner}[{self.field!r}] = value
                issues = producer.audit(plan)['issues']
                self.assertEqual(any(i['reason'] == {self.reason!r} for i in issues), expected)
"""
        return lines + f"""                groups, values, suffix = case
                report = producer.audit(plan)
                shots = plan['shots'][:3]
                plan['shots'] = shots
                for shot, group, value in zip(shots, groups, values):
                    shot[{self.group!r}] = '' if group == '-' else group + suffix
                    shot[{self.field!r}] = '' if value == '-' else value + suffix
                prefix = '- 复核变化 {self.group}/{self.field} · '
                observed = [s for s in producer.markdown(plan, report).splitlines() if s.startswith(prefix)]
                expected = []
                for j in range(3):
                    if groups[j] == '-' or values[j] == '-':
                        continue
                    for i in reversed(range(j)):
                        if groups[i] == groups[j] and values[i] != '-':
                            if values[i] != values[j]:
                                expected.append(prefix + shots[i]['id'] + ' → ' + shots[j]['id'])
                            break
                self.assertEqual(observed, expected)
"""

    def generate(self, root, index):
        test = f"director/test_cloud_{self.key}.py"
        if type(index) is not int or index not in (0, 1) or (root/test).exists() or (root/test).is_symlink():
            raise ValueError("Invalid or already installed experiment")
        source = read(root, TARGET)
        if self.kind == "blank":
            obj = "p" if self.group == "plan" else "r"
            expr = f"{obj}.get('{self.field}')"
            old = "not " + expr
            method = "strip(' ')" if index == 0 else "strip()"
            new = f"not str({expr} or '').{method}"
        else:
            row = f"        ({self.group!r}, {self.field!r}),\n"
            if TABLE in source:
                old = TABLE
                new = TABLE + row
                if row in source or index == 0:
                    raise ValueError("Installed pair or incompatible helper")
            else:
                old = ANCHOR
                new = TABLE + row + CONTINUITY + ANCHOR
                if index == 0:
                    new = new.replace("if identity and detail:", "if identity and detail:\n                if identity not in prior: prior.clear()")
        if source.count(old) != 1 or new in source:
            raise ValueError("Changed studio source")
        train, held = self.cases()
        return {TARGET: source.replace(old, new), test: self.harness(train + held)}


CONTINUITY = """    ]
    # Show transitions for review. Intentional changes never block sign-off.
    for group, field in continuity_pairs:
        prior = {}
        for beat in p['shots']:
            identity = str(beat.get(group) or '').strip()
            detail = str(beat.get(field) or '').strip()
            if identity and detail:
                if identity in prior and prior[identity][1] != detail:
                    lines.append(f"- 复核变化 {group}/{field} · {prior[identity][0]} → {beat['id']}")
                prior[identity] = beat['id'], detail
"""


def catalog(root):
    """Re-derive the space of possible edits from this checkout, including in the write job."""
    src = read(root, TARGET)
    plan = json.loads(read(root, FIXTURE))
    audit = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "audit")
    found = {}
    # Learn which string fields have an existing explicit required-value diagnostic.
    for branch in ast.walk(audit):
        if not isinstance(branch, ast.If) or not isinstance(branch.body[0], ast.Expr):
            continue
        call = branch.body[0].value
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id in ("add", "pending") and len(call.args) >= 3
                and isinstance(call.args[0], ast.Constant) and call.args[0].value in STAGE
                and isinstance(call.args[2], ast.Constant) and isinstance(call.args[2].value, str)):
            continue
        for node in ast.walk(branch.test):
            if not isinstance(node, ast.UnaryOp) or not isinstance(node.op, ast.Not):
                continue
            expr = ast.get_source_segment(src, node)
            match = re.fullmatch(r"not ([pr])\.get\('([a-z][A-Za-z0-9]{1,30})'\)", expr or "")
            if not match or src.count(expr) != 1:
                continue
            owner, key = match.groups()
            fixture = plan if owner == "p" else plan["shots"][0]
            if not isinstance(fixture.get(key), str) or not fixture[key].strip():
                continue
            idea = Idea("blank", "plan" if owner == "p" else "shot", key,
                        STAGE[call.args[0].value], call.args[2].value)
            found[idea.key] = idea
    # Other eligible identifiers must be present in the local schema, never obtained from a README.
    keys = {k for shot in plan["shots"] for k, value in shot.items()
            if isinstance(value, str) and FIELD.fullmatch(k)}
    keys |= set(re.findall(r"\b(?:r|beat|shot)\.get\('([a-z][A-Za-z0-9]{1,30})'", src)) & WORDS.keys()
    keys -= {"id", "title", "line", "start", "end", "sync", "job"}
    keys = {k for k in keys if not re.search("token|secret|password|email|phone|path|url", k, re.I)}
    for group in GROUPS:
        if not any(s.get(group) for s in plan["shots"]):
            continue
        for key in sorted(keys)[:30]:
            if key == group:
                continue
            idea = Idea("shift", group, key, STAGE[DEPT.get(key, 2)])
            found[idea.key] = idea
    return {k: v for k, v in found.items() if not (root / f"director/test_cloud_{k}.py").exists()}


def mentions(doc, fields):
    """Find co-occurrences in a short passage, discarding all upstream prose."""
    terms = {f: re.compile(r"(?<![a-z])(?:" + WORDS.get(f, re.escape(f)) + r")(?![a-z])", re.I)
             for f in fields}
    pairs = set()
    for line in doc.splitlines():
        for i in range(0, len(line), 320):
            part = line[i:i+360]
            groups = [g for g in GROUPS if g in terms and terms[g].search(part)]
            if groups:
                hits = [f for f in terms if terms[f].search(part)]
                pairs.update((g, f) for g in groups for f in hits if g != f)
    return pairs


def research_more(study, today, documents):
    """Two public READMEs at most. Leads can supply signals, never paths, instructions or code."""
    query = study.QUERIES[(today.toordinal() - 1) % len(study.QUERIES)]
    page = study.api("search/repositories", q=query + " stars:>=20 archived:false fork:false",
                     sort="updated", order="desc", per_page=10)
    leads = {}
    attempted = 0
    for row in page["items"]:
        name = row["full_name"]
        if not study.REPO.fullmatch(name) or name in documents or name.startswith("frm4creator-design/"):
            continue
        attempted += 1
        try:
            sha = study.api(f"repos/{name}/commits", per_page=1)[0]["sha"]
            if study.REV.fullmatch(sha):
                documents[name] = study.read_file(name, "README.md", sha)
                leads[name] = sha
        except (ValueError, KeyError, IndexError, OSError, TypeError):
            pass
        if attempted == 2:
            break
    return leads


def evidence(pool, docs):
    fields = set(GROUPS) | {i.field for i in pool.values() if i.kind == "shift"}
    coverage = {repo: mentions(doc, fields) for repo, doc in docs.items()}
    return {k: [repo for repo in coverage if (i.group, i.field) in coverage[repo]]
            for k, i in pool.items()}


def cycle(root, old, study, docs, select):
    """Two trials per Malaysia date, no repeats against the same studio inputs."""
    day = study["day"]
    previous = old.get("discovery", {})
    rev = revision(root)
    pool = catalog(root)
    seen = previous.get("records", {}) if previous.get("revision") == rev else {}
    records = {k: dict(seen[k]) for k in pool if k in seen}
    spent = previous.get("spent", 0) if previous.get("day") == day else 0
    links = evidence(pool, docs)
    pending = {"blank": [], "shift": []}
    # One watched document, or two independent repositories, must support a new pairing.
    for k, idea in pool.items():
        if k in records:
            continue
        watched = any(name in study["sources"] for name in links[k])
        if idea.kind == "blank" or watched or len({n.split("/")[0].lower() for n in links[k]}) >= 2:
            pending[idea.kind].append(k)
    for keys in pending.values():
        keys.sort(key=lambda k: (-len(links[k]), k))
    # Mix a concrete audit defect with an exploratory continuity check when possible.
    batch = []
    while len(batch) + spent < BUDGET and any(pending.values()):
        for keys in pending.values():
            if keys and len(batch) + spent < BUDGET:
                batch.append(keys.pop(0))
    for k in batch:
        idea = pool[k]
        seed = int(hashlib.sha256((rev + k).encode()).hexdigest()[:12], 16)
        row = dict(day=day, title=idea.title, stage=idea.stage, kind=idea.kind, evidence=links[k][:3],
                   status="no gain", seed=seed)
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "studio"
            shutil.copytree(root, dest, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            try:
                winner = select(dest, k, seed, idea)
                if winner:
                    row.update(status="qualified", before=winner["passed"], total=winner["total"],
                               extra=len(idea.cases(seed)), index=winner["index"])
            except (sp.SubprocessError, ValueError, RuntimeError, OSError) as exc:
                row.update(status="failed", error=type(exc).__name__)
        records[k] = row
    # Eligibility for a PR is checked separately. Never emit candidate code in the notes.
    return dict(day=day, revision=rev, spent=spent + len(batch), budget=BUDGET, records=records,
                remaining=sum(map(len, pending.values())), discovered=len(records) + sum(map(len, pending.values())))


def qualified(root, note):
    report = note.get("discovery", {})
    if not report or report.get("revision") != revision(root):
        return {}
    pool, records = catalog(root), report["records"]
    keys = sorted((k for k in pool if records.get(k, {}).get("status") == "qualified"),
                  key=lambda k: (records[k]["day"], k))
    return {k: pool[k] for k in keys}


def summary(report):
    ready = sum(r["status"] == "qualified" for r in report["records"].values())
    lines = [f"## Automatic experiments · {ready} qualified",
             f"{report['spent']}/{BUDGET} trials used today · {report['remaining']} untested on these studio files."]
    for key, row in report["records"].items():
        if row["day"] != report["day"]:
            continue
        outcome = row["status"]
        if outcome == "qualified":
            outcome += f" · {row['before']}/{row['total']} → {row['total']}/{row['total']} plus {row['extra']} probes"
        lines.append(f"- {row['stage']} · {row['title']} · {outcome} · {key}")
    return "\n\n".join(lines)



def feedback(pool, items, prefix):
    """Prefer kinds that reviewers have accepted. Retire the exact topic in bench.eligible."""
    score = {"shift": 0, "blank": 0}
    for pr in items:
        # PR title prefixes are set locally by bench.submit. Treat them only as ranking hints.
        if not pr["headRefName"].startswith(prefix + "auto_"):
            continue
        title = pr.get("title", "")
        kind = ("shift" if title.startswith("AIGC · Trace changes in ") else
                "blank" if title.startswith("AIGC · Treat whitespace-only ") else None)
        if kind:
            score[kind] += {"MERGED": 1, "CLOSED": -1}.get(pr["state"], 0)
    return sorted(pool, key=lambda k: -score[pool[k].kind])
