"""Offline checks for planning, proofs and feedback. No brand files or paid calls required."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import csv
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"scripts"))
from daylight_v4 import layout, library, performance, planning, review, story
from daylight_v4.base import check, digest, fresh, read, sha, write
from daylight_v4.layout import posters

EXAMPLE = ROOT/"examples/daylight"


class Daylight(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.brief = read(EXAMPLE/"brief.json")
        self.design = read(EXAMPLE/"design.json")
        self.degree = self.brief["projects"]["ug"]
        self.topic = self.brief["topics"]["S"]

    def select(self, codes="S"):
        planning.select(self.brief,codes,self.root/"topics")
        return self.root/"topics"/codes.split(",")[0]/"selected.json"

    def job(self, path, design=None):
        with patch.object(story,"asset",side_effect=lambda school,k,cover: {"id":k}):
            return story.assemble(path,design or self.design)

    def test_plan_and_choice(self):
        self.topic["cover"] = "{count} business majors\nin *English*"
        plan = planning.plan(self.brief)
        self.assertIn("2 business majors in English",plan)
        self.assertNotIn("{count}",plan)
        self.assertNotIn("Architecture",plan)
        self.assertEqual(planning.choose(self.brief,"按你的推荐做！"),["S"])
        self.assertEqual(planning.choose(self.brief,"做 B、S、B"),["B","S"])
        with self.assertRaises(ValueError):
            planning.choose(self.brief,"封面可以")

    def test_private_request_across_poster_and_captions(self):
        prompt = "DM me your program of interest and your WeChat ID or WhatsApp number."
        self.assertIn(prompt, planning.plan(self.brief))
        job = self.job(self.select())
        tip = job["pages"][-2]
        self.assertEqual(tip["en"][-1], prompt)
        self.assertIn("微信号或 WhatsApp 号码", tip["cn"][-1])
        for text in job["captions"].values():
            self.assertEqual(text.count(prompt), 1)
            self.assertNotIn("BUDGET", text)

    def test_dm_request_does_not_allow_external_contact_ads(self):
        selection = self.select()
        for extra in ("WhatsApp me", "Visit wa.me/123", "@myaccount", "Add me on WeChat"):
            data = deepcopy(self.design)
            data["short_copy"] = [extra]
            with self.assertRaisesRegex(ValueError, "站外"):
                self.job(selection, data)

    def test_request_is_explicit_and_exclusive(self):
        with self.assertRaises(ValueError):
            planning.cta({"keyword": "BUDGET", "dm_request": "major"})
        with self.assertRaises(ValueError):
            planning.cta({"dm_request": "invalid"})
        self.assertEqual(planning.cta({"dm_request": "major"}), "DM me your intended major.")

    def test_keyword_remains_available_for_previously_selected_topics(self):
        del self.topic["dm_request"]
        self.topic["keyword"] = "BUDGET"
        job = self.job(self.select())
        self.assertEqual(story.tip_page(job["pages"])["en"][-1], "DM me “BUDGET”")
        self.assertIn("DM me “BUDGET”", job["captions"]["short"])

    def test_summary_is_a_still_between_recommendation_and_signoff(self):
        loc = self.select("B")
        course = read(EXAMPLE/"course.json")
        initial = self.job(loc, course)
        tip, card, brand = initial["pages"][-3:]
        self.assertEqual([tip["kind"],card["kind"],brand["kind"]], ["tip","overview","brand"])
        self.assertEqual(card["media"], [])
        self.assertEqual(len(list(story.views(card))), 1)
        self.assertEqual(card["end"]-card["start"], 8*story.FPS)
        self.assertEqual((card["start"],card["end"]), (tip["end"],brand["start"]))
        for lang in ("en","cn"):
            self.assertEqual(card[lang][-1], tip[lang][-1])
        del course["overview"]
        original = self.job(loc, course)
        self.assertEqual(original["captions"], initial["captions"])
        self.assertEqual(original["total_frames"]+8*story.FPS, initial["total_frames"])
        self.assertEqual(layout.cover_layout.listing(original, None), layout.cover_layout.listing(initial, None))

    def test_summary_rejects_unsupported_amount_and_missing_translation(self):
        loc = self.select("B")
        course = read(EXAMPLE/"course.json")
        course["overview"]["facts"] = ["start"]
        with self.assertRaisesRegex(ValueError, "总览含缺少对应依据"):
            self.job(loc, course)
        course["overview"]["cn"].pop()
        with self.assertRaisesRegex(ValueError, "中英文"):
            self.job(loc, course)

    def test_student_question_and_offer_stay_with_their_topic(self):
        plan = planning.plan(self.brief)
        card, other = plan.split("### A　", 1)
        benefit = self.topic["cover_benefit"]
        self.assertIn(self.topic["student_question"], card)
        self.assertIn("Business in English · " + benefit["en"], card)
        self.assertIn(benefit["cn"], card)
        self.assertNotIn(benefit["en"], other)
        job = self.job(self.select())
        self.assertEqual(job["pages"][0]["en"][0], self.topic["cover"])
        for caption in job["captions"].values():
            self.assertNotIn(self.topic["student_question"], caption)
            self.assertEqual(caption.count("¥8,000"), 1)
        del benefit["cn"]
        with self.assertRaisesRegex(ValueError, "封面卖点"):
            planning.plan(self.brief)

    def test_thumbnail_check_links_both_sizes_and_each_poster(self):
        job = self.job(self.select())
        job["topic"]["student_question"] = "A < B?"
        html = review.thumbnail_check(job, 2)
        self.assertIn("A &lt; B?", html)
        for size in ("3x4", "9x16"):
            self.assertIn(f'{size}/page-01.png', html)
            for i in (1, 2):
                self.assertIn(f'{size}/poster-{i:02d}.png', html)
                self.assertIn(f'href="#f{len(job["pages"])+i}"', html)
        del job["topic"]["student_question"], job["topic"]["cover_benefit"]
        front = job["pages"][0]
        front["composition"] = "blue_award"
        front["en"][1:4] = ["¥20,000", "First-Year Scholarship", "For selected applicants"]
        previous = review.thumbnail_check(job, 1)
        front["en"][2:4] = ["*Scholarship*", "For the first year"]
        revised = review.thumbnail_check(job, 1)
        for suggestion in ("单独放大", "For selected applicants"):
            self.assertIn(suggestion, previous)
            self.assertNotIn(suggestion, revised)

    def test_cover_themes_and_original_proof(self):
        job = self.job(self.select())
        front = job["pages"][0]
        self.assertEqual(review.template_stamp(job), review.template_stamp())
        with patch.object(review, "logo_for", return_value=EXAMPLE/"design.json"):
            front["composition"] = "photo"
            self.assertNotEqual(review.template_stamp(job), review.template_stamp())
        with self.assertRaisesRegex(ValueError, "构图编号"):
            layout.composition(dict(front, composition="other"))
        with self.assertRaisesRegex(ValueError, "构图编号"):
            layout.composition(dict(front, kind="detail"))

    def test_cover_and_poster_share_content(self):
        job = self.job(self.select())
        group = posters(job)[0]
        front = job["pages"][0]
        with patch.object(layout.cover_layout, "photo", return_value="<figure></figure>"):
            for name in layout.COMPOSITIONS:
                front["composition"] = name
                front["en"][0] = "Degree in China\n*Can I apply?*"
                front["en"][1] = {"count": "2", "blue_award": "¥20,000"}.get(name, "Example")
                cover = layout.html_page(job, front)
                poster = layout.html_page(job, front, True, group)
                self.assertIn(f'composition {name} first', cover)
                self.assertIn(f'composition {name} print', poster)
                self.assertIn("Can I apply?", cover)
                for major in group["en"][1:]:
                    self.assertIn(major, poster)
                self.assertIn(planning.cta(self.topic), poster.replace("<br>", " "))
        front["composition"] = "count"
        front["en"][1] = "9"
        with self.assertRaisesRegex(ValueError, "专业数一致"):
            layout.html_page(job, front)

    def test_funding_cover_does_not_use_a_program_count_for_the_amount(self):
        job = self.job(self.select())
        front = job["pages"][0]
        front["composition"] = "blue_award"
        front["en"][1] = "3"
        with self.assertRaisesRegex(ValueError, "奖学金额及币种"):
            layout.html_page(job, front)

    def test_conflict_is_scoped(self):
        self.degree["facts"]["fee"].update(official="¥9,000",source="https://demo.example")
        self.assertIn("待确认",planning.plan(self.brief))
        loc = self.select("S,B")
        with self.assertRaisesRegex(ValueError,"学费"):
            planning.chosen(loc)
        course = self.job(loc.parents[1]/"B/selected.json",read(EXAMPLE/"course.json"))
        self.assertEqual(posters(course),[None])
        self.assertIn("3,500",course["captions"]["short"])
        self.assertNotIn("8,000",course["captions"]["full"])

    def test_major_translation_and_language(self):
        row = self.degree["majors"]["fin"]
        row["en"]="Computer Science"
        self.assertEqual(planning.major_status(row,self.degree),"待确认")
        row.update(en="Finance",lang="zh")
        self.assertEqual(planning.major_status(row,self.degree),"待确认")
        row.update(confirmed=True)
        with self.assertRaisesRegex(ValueError,"封面授课语言"):
            self.job(self.select())

    def test_major_pagination(self):
        rows = [dict(key=str(i),cn=str(i),en=str(i),lang="en" if i<7 else "zh")
                for i in range(11)]
        result = list(story.pack_majors(rows,{r["key"]:r["key"] for r in rows},"UG","本科",4.8))
        self.assertEqual([len(r["media"]) for r in result],[3,2,2,2,2])
        self.assertEqual([r["lang"] for r in result],["en"]*3+["zh"]*2)
        self.assertEqual([x for r in result for x in r["en"][1:]],[str(i) for i in range(11)])

    def test_single_major_in_cover_preserves_captions_and_timing(self):
        self.topic.update(majors=["fin"], cover="Finance in *English*")
        self.design["major_media"] = {"fin":"fin"}
        job = self.job(self.select())
        card = job["pages"][1]
        total = job["total_frames"]
        review.merge_major_into_cover(job)
        self.assertEqual([p["kind"] for p in job["pages"]], ["cover","fees","tip","brand"])
        self.assertEqual(job["total_frames"], total - (card["end"] - card["start"]))
        for first, second in zip(job["pages"], job["pages"][1:]):
            self.assertEqual(first["end"], second["start"])
        self.assertEqual(job["pages"][-1]["end"], job["total_frames"])
        self.assertEqual(posters(job), [None])
        for caption in job["captions"].values():
            self.assertIn("• Finance", caption)

    def test_major_merge_requires_single_named_program_and_language(self):
        job = self.job(self.select())
        with self.assertRaisesRegex(ValueError, "单专业"):
            review.merge_major_into_cover(job)
        job["majors"] = job["majors"][:1]
        job["pages"][1]["en"] = job["pages"][1]["en"][:2]
        with self.assertRaisesRegex(ValueError, "专业全名"):
            review.merge_major_into_cover(job)
        job["pages"][0]["en"] = ["Finance"]
        with self.assertRaisesRegex(ValueError, "授课语言"):
            review.merge_major_into_cover(job)

    def test_selection_is_immutable(self):
        loc = self.select()
        loc.write_text(loc.read_text("utf-8").replace("program_contact","OTHER"),"utf-8")
        with self.assertRaisesRegex(ValueError,"改动"):
            planning.chosen(loc)
        with self.assertRaisesRegex(ValueError,"已存在"):
            self.select()

    def test_missing_major_or_fact(self):
        path = self.select()
        with self.assertRaisesRegex(ValueError,"专业配图"):
            self.job(path,dict(self.design,major_media={"fin":"one"}))
        self.design["pages"][0]["facts"].remove("lang")
        with self.assertRaisesRegex(ValueError,"招生依据"):
            self.job(path)

    def test_source_checks_and_exact_conditions(self):
        self.degree["facts"]["fee"]["bd"] += "次年续评。"
        loc = self.select()
        def caption(value):
            return self.job(loc,dict(self.design,short_copy=[value]))
        self.assertIn("Year 2",caption("Year 2 is reviewed.")["captions"]["short"])
        for invalid in ("¥2 tuition","¥6,800 per semester","Free tuition","Year 3",
                        "Email me at example.com","Sample University","中文","@contact"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                caption(invalid)
        self.design["pages"][0]["en"][1]="Per semester"
        with self.assertRaisesRegex(ValueError,"必要限定"):
            self.job(loc)

    def test_public_setting_override(self):
        self.brief["school"]["public"]=True
        self.topic["public"]=False
        self.assertFalse(self.job(self.select())["school"]["public"])

    def test_multirow_cover_options_keep_every_label_and_choice(self):
        try:
            from playwright.sync_api import Error
            from PIL import Image
        except ImportError:
            self.skipTest("Cover board requires the optional Daylight browser dependencies")
        from daylight_v4 import copydesk, cover_options, visual_check
        folder = copydesk.draft(self.select(), self.design)
        copydesk.approve(folder, copydesk.checked(folder)["id"])
        photo = self.root / "sample.png"
        Image.new("RGB", (360, 240), "skyblue").save(photo)
        def asset(school, key, cover):
            return dict(id=key, file=f"{key}.png", scene="test")
        with patch.object(library, "asset", side_effect=asset), \
             patch.object(library, "local", return_value=photo), \
             patch.object(visual_check, "inspect", return_value={}):
            for count in (1, 4, 7):
                assets = {f"p{i}": dict(label_en=f"Gate {i}", cover_reason="Campus view")
                          for i in range(count)}
                target = self.root / f"board-{count}"
                try:
                    png = cover_options.board(folder, {"assets": assets}, target)
                except Error as exc:
                    if "Executable doesn't exist" in str(exc):
                        self.skipTest("No local Chrome or Chromium installed")
                    raise
                self.assertEqual(read(target/"options.json")["order"], list(assets))
                with Image.open(png) as result:
                    self.assertGreaterEqual(result.height, 2 * 240 * ((count + 2)//3))

    def test_same_page_multishot_proof_has_every_view_in_both_sizes(self):
        self.design["pages"][1].update(kind="campus", media=[f"pic{i}" for i in range(7)])
        job = self.job(self.select())
        with patch.object(review, "brand", return_value=dict(font=EXAMPLE/"brief.json", logo=EXAMPLE/"design.json")):
            review.sheet(self.root, job, [])
        html = (self.root / "index.html").read_text("utf-8")
        self.assertEqual(html.count('id="f3"'), 1)
        for part, view in enumerate(story.views(job["pages"][2]), 1):
            self.assertIn(f"第 03 页　·　镜头 {part}/3　·　{review.clock(view)}", html)
            for ratio in ("3x4", "9x16"):
                path = review.still(self.root, ratio, 3, part=part)
                self.assertIn(path.relative_to(self.root).as_posix(), html)

    def test_many_shots_keep_one_page_and_one_copy(self):
        loc = self.select()
        reference = self.job(loc)
        for kind in ("detail", "fees", "requirements", "campus", "tip"):
            for count in (1, 2, 3, 4, 7, 11):
                with self.subTest(kind=kind, count=count):
                    index = -1 if kind == "tip" else 1
                    media = [f"photo{i}" for i in range(count)]
                    self.design["pages"][index].update(kind=kind, media=media)
                    job = self.job(loc)
                    self.assertEqual(len(job["pages"]), len(reference["pages"]))
                    self.assertEqual(job["captions"], reference["captions"])
                    page = job["pages"][-2 if kind == "tip" else 2]
                    parts = list(story.views(page))
                    self.assertEqual([k for p in parts for k in p["media"]], media)
                    spans = [len(p["media"]) for p in parts]
                    self.assertEqual(len(parts), (count+2)//3 if kind == "campus" else count)
                    self.assertLessEqual(max(spans)-min(spans), 1)
                    self.assertEqual(parts[0]["start"], page["start"])
                    self.assertEqual(parts[-1]["end"], page["end"])
                    for a, b in zip(parts, parts[1:]):
                        self.assertEqual(a["end"], b["start"])
                    for part in parts:
                        self.assertGreaterEqual(part["seconds"], 1.6)
                        self.assertEqual(part["en"], page["en"])
                    if count == 11 and kind == "fees":
                        self.assertGreater(job["total_frames"], 25*story.FPS)

    def test_timing_follows_words_and_only_extends_the_shot_with_a_long_clip(self):
        page = dict(kind="detail", key="test", media=["a"], en=["A short answer"])
        story.fit_duration(page, {"a": {}})
        longer = dict(page, seconds=None, en=["More detail " * 15])
        story.fit_duration(longer, {"a": {}})
        self.assertGreater(longer["seconds"], page["seconds"])
        page.update(media=["a", "b", "c"], seconds=4)
        story.fit_duration(page, {"a": {}, "b": {"clip": {"start": 1, "end": 5}}, "c": {}})
        page.update(start=0, end=round(page["seconds"]*story.FPS))
        self.assertEqual([p["seconds"] for p in story.views(page)], [1.6, 4, 1.6])

    def test_proof_diff_and_total_frames(self):
        loc = self.select()
        job = self.job(loc)
        self.assertEqual(job["total_frames"],684)
        self.assertEqual(job["pages"][1]["en"][1:],["Finance","International Business"])
        for text in job["captions"].values():
            self.assertIn("Finance",text)
            self.assertIn(planning.cta(self.topic), text)
        self.design["version"]="v2"
        extra = dict(self.design["pages"][1],key="extra",seconds=3.2)
        self.design["pages"].insert(1,extra)
        newer = self.job(loc)
        diff = story.changes(newer,job)
        self.assertEqual(newer["total_frames"],780)
        self.assertTrue(any("第 3 页 新增" in x for x in diff))
        self.assertTrue(any("沿用原第 3 页" in x for x in diff))

    def test_approval_only_for_reviewed_material(self):
        folder = self.root/"proof"
        file = write(folder/"copy.md","preview")
        job = dict(id="sample-batch-S-v1",brand={},template=review.template_stamp(),
                   sources={},proof={"copy.md":sha(file)})
        write(folder/"job.json",job)
        write(folder/"review.sha256",digest(job))
        with patch.object(review,"brand_hashes",return_value={}):
            with self.assertRaisesRegex(ValueError,"等待用户"):
                review.checked(folder,approved=True)
            with self.assertRaisesRegex(ValueError,"版本不符"):
                review.approve(folder,"wrong")
            review.approve(folder,job["id"])
            self.assertEqual(review.checked(folder,approved=True),job)
            file.write_text("new content","utf-8")
            with self.assertRaisesRegex(ValueError,"审稿文件变化"):
                review.checked(folder,approved=True)
            (folder/"job.json").write_text("{}","utf-8")
            with self.assertRaisesRegex(ValueError,"数据已修改"):
                review.checked(folder)

    def test_library_dedup_privacy_and_hash(self):
        from PIL import Image
        Image.new("RGB",(20,30)).save(self.root/"pic.jpg")
        row = dict(file="pic.jpg",publisher="demo",source="demo",campus="demo",
                   scene="demo",cover=False,anonymous=False)
        manifest = write(self.root/"media.json",dict(school="sample",items={"one":row,"two":row}))
        with patch.object(library,"ROOT",self.root):
            library.ingest(manifest)
            library.ingest(manifest)
            folder = library.library("sample")
            self.assertEqual(len(library.inventory("sample")),2)
            self.assertEqual(len(list((folder/"objects").iterdir())),1)
            school = self.brief["school"]
            with self.assertRaisesRegex(ValueError,"校徽"):
                library.asset(school,"one")
            school["public"]=True
            with self.assertRaisesRegex(ValueError,"封面"):
                library.asset(school,"one",True)
            library.local(library.asset(school,"one")).write_bytes(b"broken")
            with self.assertRaisesRegex(ValueError,"改动"):
                library.asset(school,"two")

    def test_abort_does_not_create_deliverable(self):
        folder = self.root/"approved"
        with self.assertRaises(ValueError):
            with fresh(folder) as tmp:
                write(tmp/"video.mp4","incomplete")
                check(False,"failed check")
        self.assertFalse(folder.exists())

    def stats(self, *rows):
        path = performance.template(self.root/"metrics.csv")
        with path.open("a",encoding="utf-8",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=performance.FIELDS)
            for row in rows:
                writer.writerow(dict(dict(video_id="sample-1-S-v1",school="sample",project="ug",
                                          angle="选专业",platform="测试",account="a",post_id="p",
                                          posted_on="2026-01-01",window_h=24,views=200),**row))
        return path

    def test_feedback_snapshots(self):
        path = self.stats(dict(dms=6,qualified=2,retention_3s_pct="20%"),
                          dict(window_h=48),dict(post_id="q",views=0))
        self.assertEqual(len(performance.collect([path,path])),3)
        text = performance.report([path,path],self.root/"results.md").read_text("utf-8")
        self.assertIn("33.33%",text)
        self.assertIn("30 | 10 |",text)
        self.assertIn("48 小时",text)
        self.assertIsNone(performance.rate(2,0))
        self.assertIsNone(performance.rate(None,8))
        self.assertEqual(performance.rate(0,8),0)

    def test_feedback_rejects_conflicting_counts(self):
        with self.assertRaisesRegex(ValueError,"不同数据"):
            performance.collect([self.stats(dict(views=200),dict(views=222))])

    def test_invalid_inquiries(self):
        with self.assertRaisesRegex(ValueError,"有效咨询"):
            performance.collect([self.stats(dict(dms=4,qualified=5))])


if __name__=="__main__":
    unittest.main()
