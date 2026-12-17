"""Offline checks for Daylight source review, without real student or teacher images."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from daylight_v4 import visual_check as visual


class VisualCheck(unittest.TestCase):
    def setUp(self):
        self.job = {
            "school": {"id":"demo", "name":"测试大学", "en":"Demo University", "public":False},
            "pages": [{"media": ["sky"]}, {"media": ["lesson"]}, {"media": []}],
            "sources": {"sky": dict(id="sky", scene="校园", file="aaa.jpg"),
                        "lesson": dict(id="lesson", scene="课室", file="bbb.jpg")},
        }
        self.plan = dict(focus="program", cover_reason="校园说明项目所在环境", assets={
            "sky": dict(kind="campus", people="none", label_en="West Gate"),
            "lesson": dict(kind="study", people="none", label_en="Group Discussion", benefit="分组练习时能和同伴讨论"),
        })
        self.model = Mock()
        self.model.detectMultiScale.return_value = ()
        self.far = Mock()
        self.far.detectMultiScale.return_value = ()
        self.detectors = self.model, self.far
        rand = np.random.default_rng(215)
        self.pictures = {k: rand.integers(0, 256, (400, 550), dtype=np.uint8)
                         for k in self.job["sources"]}
        for mock in (patch.object(visual, "detector", return_value=self.detectors),
                     patch.object(visual, "samples", side_effect=lambda row: [
                         ("静帧", self.pictures[row["id"]])])):
            mock.start()
            self.addCleanup(mock.stop)

    def assess(self):
        return visual.inspect(self.job, self.plan)

    def test_missing_context(self):
        del self.plan["assets"]["lesson"]
        with self.assertRaisesRegex(ValueError, "逐项覆盖"):
            self.assess()

    def test_each_scene_requires_a_public_english_label(self):
        for key in self.plan["assets"]:
            for label in (None, " ", "课堂", "Lab\nDM me", "Demo University Gate", "www.test.com"):
                with self.subTest(key=key,label=label), self.assertRaises(ValueError):
                    self.plan["assets"][key]["label_en"] = label
                    self.assess()
            self.plan["assets"][key]["label_en"] = "Morse Code Walkway"
        self.job["school"]["public"] = True
        self.plan["assets"]["sky"]["label_en"] = "Demo University Gate"
        self.assess()

    def test_bed_detail_and_housing_topic(self):
        self.job["sources"]["sky"]["scene"] = "宿舍床头和窗帘"
        with self.assertRaisesRegex(ValueError, "局部"):
            self.assess()
        self.job["sources"]["sky"]["scene"] = "双人间全景"
        self.plan["assets"]["sky"]["kind"] = "housing"
        with self.assertRaisesRegex(ValueError, "住宿"):
            self.assess()
        self.plan.update(focus="housing", cover_reason="整间宿舍展示床位和书桌")
        self.assess()

    def test_each_body_image_needs_a_rationale(self):
        self.plan["assets"]["lesson"]["benefit"] = "  "
        with self.assertRaisesRegex(ValueError, "lesson.*benefit"):
            self.assess()

    def test_activity_with_no_faces(self):
        for view in ("backs", "hands", "distant"):
            with self.subTest(view=view):
                self.plan["assets"]["lesson"].update(people="unidentifiable", view=view)
                self.assess()

    def test_group_is_not_an_exemption(self):
        self.plan["assets"]["lesson"].update(people="unidentifiable")
        with self.assertRaisesRegex(ValueError, "lesson.*view"):
            self.assess()
        self.plan["assets"]["lesson"].update(view="backs", false_positive="集体活动")
        self.model.detectMultiScale.side_effect = [(), [(1, 3, 50, 50)]]
        with self.assertRaisesRegex(ValueError, "lesson.*疑似人脸"):
            self.assess()

    def test_only_distant_figures_in_a_campus_landscape_on_cover(self):
        cover = self.plan["assets"]["sky"]
        cover.update(people="unidentifiable", view="distant")
        self.assess()
        cover.update(view="backs")
        with self.assertRaisesRegex(ValueError, "首帧"):
            self.assess()
        cover.update(view="distant", kind="study")
        with self.assertRaisesRegex(ValueError, "首帧"):
            self.assess()

    def test_teacher_portrait_is_not_a_campus_shot(self):
        self.model.detectMultiScale.side_effect = [(), [(1, 3, 50, 50)]]
        with self.assertRaisesRegex(ValueError, "lesson.*疑似人脸"):
            self.assess()
        self.model.detectMultiScale.side_effect = None
        self.plan["assets"]["lesson"].update(people="cleared", permission="招生宣传授权登记 #123")
        with self.assertRaisesRegex(ValueError, "正脸"):
            self.assess()

    def test_small_lecturer_face_despite_foreground_backs(self):
        self.plan["assets"]["lesson"].update(people="unidentifiable", view="backs")
        self.far.detectMultiScale.side_effect = [(), [(215, 62, 23, 23)]]
        with self.assertRaisesRegex(ValueError, "lesson.*疑似人脸"):
            self.assess()
        self.assertEqual(self.far.detectMultiScale.call_args.args[0].shape, (800, 1100))

    def test_false_positive_review_is_recorded(self):
        self.model.detectMultiScale.side_effect = [(), [(3, 2, 60, 60)]]
        self.plan["assets"]["lesson"]["false_positive"] = "核对为建筑窗格"
        result = self.assess()
        self.assertEqual(result["scan"]["lesson"]["flags"], ["静帧"])
        self.assertIn("窗格", result["assets"]["lesson"]["false_positive"])

    def test_same_bytes_or_video_different_ids(self):
        self.job["sources"]["lesson"]["file"] = "aaa.jpeg"
        with self.assertRaisesRegex(ValueError, "同一图片"):
            self.assess()
        self.job["sources"]["lesson"]["file"] = "bbb.jpg"
        for row in self.job["sources"].values():
            row["clip"] = dict(file="same.mp4")
        with self.assertRaisesRegex(ValueError, "同一视频"):
            self.assess()
        self.job["sources"]["sky"]["clip"]["file"] = "different.mp4"
        for row in self.job["sources"].values():
            row["original"] = "source-01"
        with self.assertRaisesRegex(ValueError, "同一原片"):
            self.assess()

    def test_reframed_picture(self):
        self.pictures["lesson"] = self.pictures["sky"][30:370, 50:495]
        with self.assertRaisesRegex(ValueError, "重复镜头"):
            self.assess()

    def test_same_asset_on_two_pages(self):
        self.job["pages"][1]["media"].append("sky")
        with self.assertRaisesRegex(ValueError, "素材编号"):
            self.assess()

    def test_face_inside_video(self):
        still, middle = self.pictures.values()
        self.model.detectMultiScale.side_effect = [(), [(1, 3, 50, 50)], ()]
        with patch.object(visual, "samples", return_value=[
                ("静帧", still), ("1.50s", middle), ("2.00s", still)]):
            result = visual.scan(self.job["sources"]["lesson"], self.detectors, [])
        self.assertEqual(result, {"samples": 3, "flags": ["1.50s"]})

    def test_returning_shot_inside_montage(self):
        # Distinct, large-scale scenes survive reduction to a 32-pixel thumbnail.
        a = np.tile(np.arange(256, dtype=np.uint8), (192, 1))
        b = np.fliplr(a).copy()
        frames = [("静帧", a), ("0.00s", a), ("0.25s", a), ("0.50s", b)]
        with patch.object(visual, "samples", return_value=frames):
            visual.scan(self.job["sources"]["lesson"], self.detectors, [])
        with patch.object(visual, "samples", return_value=frames + [("1.00s", a)]):
            with self.assertRaisesRegex(ValueError, "片段内"):
                visual.scan(self.job["sources"]["lesson"], self.detectors, [])
