"""Fictional interviews and text approvals. No graphics, network or paid audio."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from daylight_v4 import copydesk, library, planning, review, story
from daylight_v4.base import SIGNOFF, read, write

EXAMPLE = ROOT / "examples/daylight"


class InterviewAndCopy(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.brief = read(EXAMPLE / "brief.json")
        self.poster = read(EXAMPLE / "design.json")

    def select(self, code="S"):
        planning.select(self.brief, code, self.root / "selected")
        return self.root / "selected" / code / "selected.json"

    def test_cli_follows_poster_plan_offline(self):
        flow = read(ROOT / "references/plan.json")
        cli = [sys.executable, "-X", "utf8", "-S", "scripts/daylight.py"]

        def output(*args):
            return subprocess.run([*cli, *args], cwd=ROOT, check=True,
                                  capture_output=True, encoding="utf-8").stdout

        summary = output()
        self.assertEqual([s["id"] for s in flow["steps"]], ["topic", "copy", "cover", "design"])
        for i, step in enumerate(flow["steps"], 1):
            self.assertIn(f"{i}. {step['label']}", summary)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            output("select", str(EXAMPLE / "brief.json"), "S", str(folder / "selected"))
            chosen = folder / "selected/S/selected.json"
            output("draft", str(chosen), str(EXAMPLE / "design.json"))
            draft = chosen.parent / "poster-c1"
            self.assertEqual(read(draft / "record.json")["mode"], flow["mode"])
            self.assertFalse((draft / "copy-approval.json").exists())

    @staticmethod
    def assessment(total):
        values = {"gap": "尚不清楚首付金额。", "question": "奖学金什么时候发？"}
        for k, limit in planning.WEIGHTS.items():
            values[k] = min(limit, total)
            total -= values[k]
        return values

    def test_score_boundaries_and_invalid_values(self):
        for total, expected in [(59, "暂缓"), (60, "补充"), (79, "补充"), (80, ""), (100, "")]:
            issue = planning.readiness({"assessment": self.assessment(total)})
            if expected:
                self.assertIn(expected, issue)
            else:
                self.assertEqual(issue, "")
        self.assertIn("缺少", planning.readiness({}))
        for value in [True, -1, 26, 20.5, None]:
            with self.assertRaisesRegex(ValueError, "benefit"):
                planning.readiness({"assessment": dict(self.assessment(80), benefit=value)})

    def test_no_placeholder_copy_until_there_is_an_angle(self):
        self.brief["topics"] = {"S": {"project": "ug", "assessment": self.assessment(62)}}
        report = planning.plan(self.brief)
        for s in ["不足以策划", "首付金额", "什么时候发"]:
            self.assertIn(s, report)
        self.assertNotIn("英文封面", report)
        with self.assertRaisesRegex(ValueError, "没有可选"):
            planning.choose(self.brief, "全部")
        selection = self.select()
        with self.assertRaisesRegex(ValueError, "首付金额"):
            copydesk.draft(selection, self.poster)
        self.assertFalse((selection.parent / "poster-c1").exists())

    def test_dispute_beats_high_score_without_blocking_other_projects(self):
        self.brief["topics"]["S"]["assessment"] = self.assessment(100)
        self.brief["projects"]["ug"]["facts"]["fee"]["question"] = "学费按年还是按学期？"
        report = planning.plan(self.brief)
        self.assertIn("学费按年还是按学期", report)
        self.assertNotIn("### S", report)
        self.assertIn("### B", report)
        self.assertNotIn("S", planning.choose(self.brief, "全部做"))
        with self.assertRaisesRegex(ValueError, "学费"):
            copydesk.draft(self.select(), self.poster)

    def test_text_only_includes_auto_pages_and_blocks_design(self):
        selection = self.select()
        del self.poster["major_media"], self.poster["version"]
        for page in self.poster["pages"]:
            del page["media"]
        with patch.object(library, "library", side_effect=AssertionError), \
             patch.object(review, "browser", side_effect=AssertionError):
            folder = copydesk.draft(selection, self.poster)
            md = (folder / "copy.md").read_text("utf-8")
            for text in ["Finance", "金融学", SIGNOFF, "WeChat ID or WhatsApp number", "拟用画面", "还要额外", "英文发布文案"]:
                self.assertIn(text, md)
            self.assertEqual({p.name for p in folder.iterdir()}, {"copy.md", "record.json", "copy.sha256"})
            with self.assertRaisesRegex(ValueError, "等待用户"):
                review.preview(selection, write(self.root / "input.json", self.poster))
        self.assertFalse((selection.parent / "v1").exists())

    def test_course_and_new_version(self):
        selection = self.select("B")
        course = read(EXAMPLE / "course.json")
        first = copydesk.draft(selection, course)
        self.assertIn("3,500", (first / "copy.md").read_text("utf-8"))
        copydesk.approve(first, "sample-demo01-B-poster-c1")
        changed = deepcopy(course)
        changed["overview"]["en"][-1] = "Different fee note."
        with self.assertRaisesRegex(ValueError, "文案发生变化"):
            copydesk.approved_design(selection, changed)
        course["copy_version"] = "c2"
        second = copydesk.draft(selection, course)
        with self.assertRaisesRegex(ValueError, "等待用户"):
            copydesk.checked(second, approved=True)
        copydesk.checked(first, approved=True)

    def test_visual_revision_is_allowed_but_copy_changes_need_review(self):
        selection = self.select()
        folder = copydesk.draft(selection, self.poster)
        with self.assertRaisesRegex(ValueError, "版本不符"):
            copydesk.approve(folder, "sample-demo01-S-poster-c2")
        copydesk.approve(folder, "sample-demo01-S-poster-c1")
        self.poster["version"] = "v2"
        self.poster["pages"][0]["media"] = ["new-campus"]
        self.poster["pages"][0]["en"][1] = "*Tuition*\nper year"
        with patch.object(story, "asset", side_effect=lambda school, k, cover: {"id": k}):
            job = copydesk.approved_design(selection, self.poster)
        self.assertIn("new-campus", job["sources"])
        self.assertEqual(job["approved_copy"]["id"], "sample-demo01-S-poster-c1")
        for field in ("en", "cn", "tags"):
            changed = deepcopy(self.poster)
            if field == "tags":
                changed["tags"].append("#NewCaption")
            else:
                changed["pages"][-1][field][0] += "!"
            with self.assertRaisesRegex(ValueError, "文案发生变化"):
                copydesk.approved_design(selection, changed)

    def test_reject_foreign_mode_before_writing_or_approving(self):
        selection = self.select()
        with self.assertRaisesRegex(ValueError, "动态海报"):
            copydesk.draft(selection, dict(self.poster, mode="speech"))
        self.assertEqual(list(selection.parent.iterdir()), [selection])

        foreign = selection.parent / "other"
        write(foreign/"record.json", {"mode": "speech", "id": "old"})
        with self.assertRaisesRegex(ValueError, "动态海报"):
            copydesk.approve(foreign, "old")
        self.assertFalse((foreign/"copy-approval.json").exists())

    def test_default_poster_preserves_existing_approval_id(self):
        selection = self.select()
        self.poster.pop("mode", None)
        folder = copydesk.draft(selection, self.poster)
        self.assertEqual(folder.name, "poster-c1")
        copydesk.approve(folder, "sample-demo01-S-poster-c1")
        self.assertEqual(copydesk.checked(folder, approved=True)["mode"], "poster")
        with self.assertRaisesRegex(ValueError, "动态海报"):
            copydesk.approved_design(selection, dict(self.poster, mode="other"))

    def test_changed_copy_file_invalidates_approval(self):
        folder = copydesk.draft(self.select(), self.poster)
        copydesk.approve(folder, "sample-demo01-S-poster-c1")
        (folder / "copy.md").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "已修改"):
            copydesk.checked(folder, approved=True)


if __name__ == "__main__":
    unittest.main()
