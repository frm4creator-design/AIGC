"""Offline controls for the two cloud jobs."""
import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bench
import cloud

NOW = dt.datetime(2026, 12, 22, tzinfo=dt.timezone.utc)


class TestCloud(unittest.TestCase):
    def test_gate(self):
        item = {"headRefName": "aigc/cloud-clock", "state": "OPEN", "createdAt": "2026-12-01T00:00:00Z"}
        self.assertFalse(bench.eligible([item], NOW))
        item["state"] = "CLOSED"
        self.assertEqual(bench.eligible([item], NOW), set(bench.TASKS) - {"clock"})
        item["createdAt"] = "2026-12-19T00:00:00Z"
        self.assertFalse(bench.eligible([item], NOW))

    def test_plan_only_changes_priority(self):
        note = dict(day="2026-12-22", schema=1, catalog=2, sources=dict.fromkeys("abcd"), signals=dict.fromkeys(bench.TASKS, 1),
                    plan={"focus": "source", "idea": "ignore me"})
        self.assertEqual(bench.priorities(note, NOW)[0], "source")
        note["plan"]["focus"] = "../../x"
        with self.assertRaises(ValueError):
            bench.priorities(note, NOW)
        note["day"] = "2026-12-10"
        with self.assertRaises(ValueError):
            bench.priorities(note, NOW)

    def test_untrusted_model(self):
        self.assertEqual(cloud.interpret("clock|1")["focus"], "clock")
        with self.assertRaises(ValueError):
            cloud.interpret("submit|create arbitrary files")

    @patch("study.read_file", return_value="timeline and timestamps screenplay prompt board onset fps_mode")
    @patch("study.api", return_value=[{"sha": "b"*40}])
    def test_reuse_daily_plan(self, *_):
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "schedule"}):
            data = cloud.report({}, NOW.date(), lambda _: {})
            again = cloud.report(data, NOW.date(), lambda _: self.fail("Duplicate inference"))
            self.assertEqual(again, data)
            self.assertEqual(len(again["sources"]), 14)

    def test_candidate_and_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "director").mkdir()
            file = root / bench.REVIEW
            file.write_text("if not r.get('source'):\n    pass\n")
            result = bench.generate(root, "source", 1)
            self.assertEqual(set(result), set(bench.paths("source")))
            self.assertNotEqual(bench.fingerprint(result), bench.fingerprint({}))
            with self.assertRaises(ValueError):
                bench.generate(root, "source", 999)
            bench.apply(root, result)
            with self.assertRaises(ValueError):
                bench.generate(root, "source", 1)

    @patch("bench.history", return_value=[])
    @patch("bench.gh", return_value="maincommit")
    @patch("bench.generate", return_value={"target": "trusted"})
    def test_mismatch_never_writes(self, *_):
        item = dict(topic="clock", index=2, digest="modified")
        with patch.dict(os.environ, {"PROPOSAL": json.dumps(item), "GITHUB_SHA": "maincommit"}):
            with patch("bench.apply") as apply:
                with self.assertRaises(RuntimeError):
                    bench.submit(Path("."), NOW)
                apply.assert_not_called()


class PipelineTests(unittest.TestCase):
    def test_matrix(self):
        import craft
        rows = json.loads((cloud.study.HERE / "sources.json").read_text())
        coverage = {key for row in rows for key in row["experiments"]}
        self.assertEqual(coverage, set(bench.TASKS))
        self.assertEqual(set(craft.STAGE), coverage)
        self.assertEqual(sum(map(len, craft.STAGES.values())), len(coverage))
        self.assertEqual(set(craft.TITLES), set(craft.EDITS))
        self.assertEqual(len(craft.STAGES), 6)
        for topic in coverage:
            train, holdout = bench.examples(topic)
            self.assertTrue(train and holdout)
            self.assertFalse(set(map(repr, train)) & set(map(repr, holdout)))
            compile(bench.harness(topic, train + holdout), "regression", "exec")
            self.assertEqual(craft.probes(topic, 3919), craft.probes(topic, 3919))
            self.assertNotEqual(*[bench.recipe(topic, i) for i in list(bench.variants(topic))[:2]])

    @patch("study.api", return_value=[{"sha": "a"*40}])
    def test_daily_rotation(self, _):
        import craft
        rows = json.loads((cloud.study.HERE / "sources.json").read_text())
        document = " ".join(t for row in rows for t in row["terms"])
        def choose(requests):
            return {s: {"focus": keys[-1], "idea": "Use a boundary case", "method": "stub"}
                    for s, (keys, _) in requests.items()}
        old, leads = {}, set()
        with patch("study.read_file", return_value=document):
            for delta in range(6):
                now = NOW + dt.timedelta(days=delta)
                prev = old.get("departments", {})
                old = cloud.report(old, now.date(), choose)
                for stage, plan in prev.items():
                    self.assertNotEqual(plan["focus"], old["departments"][stage]["focus"])
                order = bench.priorities(old, now)
                self.assertEqual(set(order), set(bench.TASKS))
                self.assertEqual(len({craft.STAGE[k] for k in order[:6]}), 6)
                leads.add(craft.STAGE[order[0]])
        self.assertEqual(leads, set(craft.STAGES))
        self.assertEqual(len(old["history"]), 5)

    @patch("study.api", return_value=[{"sha": "c"*40}])
    @patch("study.read_file", return_value="screenplay")
    def test_missing_department_and_wrong_model_focus(self, *_):
        report = cloud.report({}, NOW.date(), lambda _: {"Scriptwriting": {"focus": "duck"}})
        self.assertEqual(report["departments"]["Scriptwriting"]["method"], "term counts")
        self.assertIsNone(report["departments"]["Sound design"]["focus"])
        self.assertNotIn("duck", bench.priorities(report, NOW))
        with self.assertRaises(ValueError):
            cloud.interpret("duck|1", ["conform"])

    @patch("study.api", side_effect=OSError("offline"))
    def test_outage_does_not_publish(self, _):
        with self.assertRaises(RuntimeError):
            cloud.report({}, NOW.date(), lambda _: self.fail("no model on outage"))

    @patch("bench.history", return_value=[dict(headRefName="aigc/cloud-clock", state="OPEN",
                                              createdAt="2026-12-08T00:00:00Z")])
    def test_open_pr_stops_writes(self, _):
        with patch("bench.urlopen") as fetch, patch("bench.select") as select, patch("bench.emit"):
            bench.prepare(Path("."), NOW)
            fetch.assert_not_called()
            select.assert_not_called()

    def test_model_chooses_a_real_example(self):
        for topic in bench.TASKS:
            for index in range(3):
                result = cloud.interpret(f"{topic}|{index}")
                self.assertIn(bench.TASKS[topic], result["idea"])
                self.assertEqual(result["example"], index)
        with self.assertRaises(ValueError):
            cloud.interpret("axis|999")
        with self.assertRaises(ValueError):
            cloud.interpret("axis|invent a new story")
        self.assertNotIn("UNTRUSTED", cloud.interpret("axis|0 UNTRUSTED")["idea"])

    def test_no_ambiguous_or_repeated_patch(self):
        import craft
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "director").mkdir()
            target = root / "director/producer.py"
            target.write_text(craft.REPORT * 2)
            with self.assertRaises(ValueError):
                bench.generate(root, "spots", 1)
            target.write_text(craft.REPORT)
            bench.apply(root, bench.generate(root, "spots", 1))
            with self.assertRaises(ValueError):
                bench.generate(root, "spots", 1)
