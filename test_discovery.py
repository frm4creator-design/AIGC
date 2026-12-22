"""Offline end-to-end discovery, replay, retirement and proposal controls."""
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bench
import discovery as d
import study

NOW = dt.datetime(2026, 12, 22, tzinfo=dt.timezone.utc)
DOCS = {"demo/camera": "The same character changes camera framing during a turn."}
SAMPLE = """
from pathlib import Path
HERE = Path(__file__).parent

def audit(p):
    issues = []
    def add(stage, ref, reason, note):
        issues.append(dict(reason=reason))
    if not p.get('premise'):add(1, 'script', 'Missing premise', 'write one')
    if not p.get('budget'):add(3, 'price', 'Check budget', 'verify')
    return dict(issues=issues)

def markdown(p, r):
    lines = []
    if r.get('qc'):lines+=['checked']
    return '\\n'.join(lines)
"""


class Automatic(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/"director").mkdir()
        self.file = self.root/d.TARGET
        self.file.write_text(SAMPLE)
        plan = dict(premise="test", budget=1, shots=[dict(id=str(i), framing="close", speaker="Ali")
                                                     for i in range(3)])
        (self.root/d.FIXTURE).write_text(json.dumps(plan))
        self.pool = d.catalog(self.root)
        self.note = dict(day=NOW.date().isoformat(), sources=dict.fromkeys([*DOCS, "a", "b", "c"]),
                         schema=1, catalog=2, plan=dict(focus="clock"), signals=dict.fromkeys(bench.TASKS, 1))

    def test_unknown_studio_field_and_trial(self):
        self.assertIn("premise", [i.field for i in self.pool.values()])
        self.assertNotIn("budget", [i.field for i in self.pool.values()])
        original = self.file.read_bytes()
        report = d.cycle(self.root, {}, self.note, DOCS, bench.select)
        self.assertEqual(report["spent"], 2)
        self.assertTrue(all(r["status"] == "qualified" for r in report["records"].values()))
        self.assertEqual(self.file.read_bytes(), original)
        self.note["discovery"] = report
        self.assertEqual(len(d.qualified(self.root, self.note)), 2)
        self.file.write_text(SAMPLE + "\n# revision")
        self.assertFalse(d.qualified(self.root, self.note))
        self.assertEqual(d.cycle(self.root, self.note, self.note, DOCS,
                                 lambda *_: self.fail("repeat"))["spent"], 2)

    def test_evidence_is_not_executable(self):
        docs = {"demo/camera": "character camera; rm -rf /tmp/UNTRUSTED; ../writer.py"}
        links = d.evidence(self.pool, docs)
        idea = next(i for i in self.pool.values() if links[i.key])
        self.assertEqual(idea.field, "framing")
        files = idea.generate(self.root, 1)
        self.assertNotIn("UNTRUSTED", str(files))
        self.assertEqual(set(files), {d.TARGET, f"director/test_cloud_{idea.key}.py"})
        bench.apply(self.root, files)
        self.assertNotIn(idea.key, d.catalog(self.root))
        with self.assertRaises(ValueError):
            idea.generate(self.root, 1)

    def test_limits_failures_and_deduplication(self):
        def fail(*_):
            raise ValueError("Cannot use this trial")
        result = d.cycle(self.root, {}, self.note, DOCS, fail)
        self.assertEqual(result["spent"], d.BUDGET)
        self.assertTrue(all(r["status"] == "failed" for r in result["records"].values()))
        old = {"discovery": result}
        self.assertFalse(d.qualified(self.root, old))
        self.assertEqual(d.cycle(self.root, old, self.note, DOCS, self.fail), result)
        later = dict(self.note, day="2026-12-23")
        self.assertEqual(d.cycle(self.root, old, later, DOCS, self.fail)["spent"], 0)

    def test_requires_evidence_for_new_pair(self):
        report = d.cycle(self.root, {}, self.note, {"other/one": "character camera"}, lambda *_: None)
        self.assertEqual(report["spent"], 1)
        self.assertEqual(next(iter(report["records"].values()))["kind"], "blank")
        self.assertFalse(d.qualified(self.root, {"discovery": dict(report, records={"../x": {}})}))

    def test_feedback_and_cooldown(self):
        group = next(i for i in self.pool.values() if i.kind == "shift")
        item = dict(state="MERGED", headRefName=bench.PREFIX+"auto_prior", createdAt="2026-12-01T00:00:00Z",
                    title="AIGC · " + group.title)
        self.assertEqual(d.feedback(self.pool, [item], bench.PREFIX)[0], group.key)
        item.update(state="CLOSED", headRefName=bench.PREFIX+group.key)
        self.assertNotEqual(d.feedback(self.pool, [item], bench.PREFIX)[0], group.key)
        self.assertNotIn(group.key, bench.eligible([item], NOW, self.pool))
        item["state"] = "OPEN"
        self.assertFalse(bench.eligible([item], NOW, self.pool))

    def test_ready_after_static_catalog_exhausted(self):
        seen = [dict(state="CLOSED", headRefName=bench.PREFIX+t, createdAt="2026-11-11T01:02:03Z")
                for t in bench.TASKS]
        result = d.cycle(self.root, {}, self.note, DOCS, lambda *_: dict(index=1, passed=4, total=8))
        self.note["discovery"] = result
        output = self.root/"result"
        with patch("bench.history", return_value=seen), patch("bench.latest", return_value=self.note), \
             patch("bench.emit"), patch.dict(os.environ, {"GITHUB_OUTPUT":str(output)}):
            bench.prepare(self.root, NOW)
        data = json.loads(output.read_text().split("=", 1)[1])
        self.assertIn(data["topic"], self.pool)
        self.assertEqual(data["index"], 1)

    def test_capped_search(self):
        rows = [dict(full_name=s) for s in ("bad name", "x/a", "y/b", "z/c")]
        with patch("study.api", side_effect=[dict(items=rows), [{"sha":"a"*40}], [{"sha":"b"*40}]]), \
             patch("study.read_file", return_value="camera character") as read:
            leads = d.research_more(study, NOW.date(), {})
        self.assertEqual(set(leads), {"x/a", "y/b"})
        self.assertEqual(read.call_count, 2)
