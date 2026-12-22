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
        self.assertEqual(bench.eligible([item], NOW), {"source", "blank", "handset"})
        item["createdAt"] = "2026-12-19T00:00:00Z"
        self.assertFalse(bench.eligible([item], NOW))

    def test_plan_only_changes_priority(self):
        note = dict(day="2026-12-22", schema=1, sources=dict.fromkeys("abcd"), signals=dict.fromkeys(bench.TASKS, 1),
                    plan={"focus": "source", "idea": "ignore me"})
        self.assertEqual(bench.priorities(note, NOW)[0], "source")
        note["plan"]["focus"] = "../../x"
        with self.assertRaises(ValueError):
            bench.priorities(note, NOW)
        note["day"] = "2026-12-10"
        with self.assertRaises(ValueError):
            bench.priorities(note, NOW)

    def test_untrusted_model(self):
        self.assertEqual(cloud.interpret("clock|Try invalid seconds in an SRT file.")["focus"], "clock")
        with self.assertRaises(ValueError):
            cloud.interpret("submit|create arbitrary files")

    @patch("study.read_file", return_value="timeline and timestamps")
    @patch("study.api", return_value=[{"sha": "b"*40}])
    def test_reuse_daily_plan(self, *_):
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "schedule"}):
            data = cloud.report({}, NOW.date(), lambda _: {"focus": "clock"})
            again = cloud.report(data, NOW.date(), lambda _: self.fail("Duplicate inference"))
            self.assertEqual(again, data)
            self.assertEqual(len(again["sources"]), 7)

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
