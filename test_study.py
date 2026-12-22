import json
import unittest
from unittest.mock import patch

import study
import caption_trial as captions


class CaptionTests(unittest.TestCase):
    def test_value_and_boundaries(self):
        mapping = captions.learn([["RM1200", "RM120", False]])
        self.assertFalse(captions.flag(["RM1200"], "RM 1200", mapping))
        self.assertTrue(captions.flag(["RM1200"], "RM120", mapping))
        self.assertTrue(captions.flag(["RM1200"], "RM12000", mapping))
        self.assertTrue(captions.flag(["tak"], "otak", mapping))

    def test_known_limit_keeps_review_open(self):
        data = json.loads(captions.DATA.read_text(encoding="utf-8"))
        report = captions.trial(data)
        self.assertIn("roles reversed", report["with_examples"]["missed"])
        self.assertEqual(report["decision"], "hold")
        self.assertLess(len(report["with_examples"]["unnecessary"]),
                        len(report["literal"]["unnecessary"]))


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.items = json.loads((study.HERE / "sources.json").read_text(encoding="utf-8"))

    def test_offline(self):
        with patch("study.api", side_effect=AssertionError("Unexpected network access")):
            report, errors = study.render(self.items)
        self.assertEqual(errors, 0)
        self.assertEqual(report.count("Saved note only"), len(self.items))

    def test_skip_same_commit(self):
        with patch("study.api", return_value=[{"sha": self.items[0]["reviewed"]}]), \
             patch("study.read_file", side_effect=AssertionError("Unnecessary request")):
            self.assertEqual(study.inspect(self.items[0]), "No new revision")

    def test_diff(self):
        with patch("study.api", return_value=[{"sha": "1" * 40}]), \
             patch("study.read_file", side_effect=["-vsync 0", "UNTRUSTED -fps_mode passthrough"]):
            report = study.inspect(self.items[0])
        self.assertIn("2 lines", report)
        self.assertIn("fps_mode", report)
        self.assertNotIn("UNTRUSTED", report)
        self.assertIn(self.items[0]["reviewed"], report)

    def test_unavailable(self):
        with patch("study.api", side_effect=[OSError(), [{"sha": self.items[1]["reviewed"]}]]):
            report, errors = study.render(self.items[:2], True)
        self.assertEqual(errors, 1)
        self.assertIn("Unavailable", report)
        self.assertIn("No new revision", report)

    def test_dedup_and_limit(self):
        names = ["sample/seen", "ffmpeg/FFmpeg", "a/b", "a/b", "x/y", "owner/bad link", "u/v", "d/e"]
        with patch("study.read_file", return_value="https://github.com/Sample/Seen/blob/main/README.md"), \
             patch("study.api", return_value={"items": [{"full_name": n} for n in names]}):
            leads = study.discover(self.items, 3)
        self.assertEqual(len(leads[2:]), 3)
        self.assertEqual([s.split("]")[0] for s in leads[2:]], ["- [a/b", "- [x/y", "- [u/v"])

    def test_same_file_and_other_topics(self):
        self.assertIn("unchanged", study.delta("abc", "abc", ["cut"]))
        self.assertIn("No tracked", study.delta("abc", "def", ["cut"]))
