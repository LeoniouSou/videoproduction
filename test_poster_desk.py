"""Offline tests for the real interface and its model boundary."""
import http.client
import json
import os
import ssl
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/"scripts"))
from daylight_v4 import asr, deepseek, desk, interview, planning, poster_copy
from daylight_v4.base import read
from poster_desk import LocalServer


TOPIC = dict(id="B", title="一学期中文课", why="学费为 3,500 元", cover="Learn Chinese")
ROWS = [dict(label="课程", en="Chinese classes", cn="中文课程")]
USAGE = {"model": deepseek.MODEL, "tokens": 24}


def model_copy(rows):
    return dict(pages=rows,recommendation=dict(en="My pick for Chinese learners",cn="推荐给汉语学习者",quote="中文课"))


def analysis(ready):
    return dict(reply="先看中文课。", school="测试",
                facts={k:"已提供的条件" if ready else "" for k in planning.WEIGHTS},
                scores={k:v if ready else 0 for k,v in planning.WEIGHTS.items()},
                summary=dict(audience="初学者",reason="课程贴合需求" if ready else "",excluded=""),
                focus="" if ready else "evidence",question="" if ready else "课程多少钱？",options=[])


class DeskTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, DEEPSEEK_API_KEY="", DASHSCOPE_API_KEY="")
        env.start()
        self.addCleanup(env.stop)
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.app = desk.Desk(root=self.root)

    def act(self, action, **kwargs):
        return self.app.act(dict(revision=self.app.state["revision"], action=action, **kwargs))

    def draft(self,rows):
        with patch.object(deepseek,"complete", side_effect=[
                (analysis(True),USAGE),({"topics":[TOPIC]},USAGE),(model_copy(rows),USAGE)]):
            self.act("start",school="测试",source="中文课 3500，宿舍另付")
            return self.act("draft",code="B")

    def manual(self, operation, page, **fields):
        return self.act("manual",operation=operation,page=page,**fields)

    def test_recommendation_is_its_own_page_after_reflow_and_reopen(self):
        initial=self.draft(ROWS*2)
        pick=initial["pages"][-3]
        self.assertEqual(pick["label"],"Mr.Su 推荐")
        with patch.object(deepseek,"complete",return_value=({"body":ROWS},USAGE)) as api:
            reduced=self.act("draft",code="B",note="正文太碎，合并页面")
            self.assertNotIn(pick["en"],[t["en"] for t in api.call_args.args[1]["targets"]])
        self.assertEqual(reduced["pages"][-3],pick)
        self.assertEqual(reduced["pages"][-2:],initial["pages"][-2:])
        with self.assertRaises(ValueError):
            self.manual("remove",3)
        with self.assertRaises(ValueError):
            self.manual("merge",2,row=ROWS[0])
        self.manual("insert",2,row=ROWS[0])
        self.app=desk.Desk(root=self.root)
        current=self.act("resume-chat",chat=initial["chat"])
        self.assertEqual(current["pages"][-3],pick)
        self.assertEqual(self.act("undo")["pages"],reduced["pages"])
        md=self.app.files[self.app.state["download"].split("/")[-1]].read_text(encoding="utf8")
        self.assertEqual(md.count("Mr.Su’s Pick"),1)

    def test_only_the_problem_page_is_repaired_and_usage_is_counted(self):
        long=dict(ROWS[0], en="After the program, apply to continue studying Chinese in the city with other students.")
        short=dict(en="Chinese classes\nTuition ¥3,500/semester",cn="中文课\n学费 ¥3,500/学期")
        with patch.object(deepseek,"complete",side_effect=[
                (model_copy([long,*ROWS]),USAGE), ({"p1":short},USAGE)]) as api:
            rows,usage=deepseek.copy("中文课 3500",TOPIC)
        self.assertEqual(api.call_args.args[0],deepseek.REPAIR)
        self.assertEqual(list(api.call_args.args[1]["repairs"]),["p1"])
        self.assertEqual(rows[0]["en"],short["en"])
        self.assertEqual(rows[1],ROWS[0])
        self.assertEqual(usage["tokens"],2*USAGE["tokens"])

    def test_missing_or_untraceable_recommendation_never_reaches_review(self):
        fake=dict(model_copy(ROWS)["recommendation"],quote="老师最推荐的项目")
        with patch.object(deepseek,"complete",side_effect=[
                (dict(pages=ROWS),USAGE), ({"recommendation":fake},USAGE)]) as api:
            with self.assertRaisesRegex(ValueError,"BD 原话"):
                deepseek.copy("中文课 3500",TOPIC)
            self.assertEqual(api.call_count,2)
        with patch.object(deepseek,"complete",return_value=({"question":"适合哪类学生？"},USAGE)) as api:
            with self.assertRaisesRegex(ValueError,"继续聊"):
                deepseek.copy("中文课 3500",TOPIC)
            api.assert_called_once()

    def test_bilingual_pick_repair_and_reflow_keep_the_evidence_and_locks(self):
        good=model_copy(ROWS)["recommendation"]
        bad=dict(pages=ROWS,recommendation=dict(good,cn="适合读1学期的学生"))
        with patch.object(deepseek,"complete",side_effect=[(bad,USAGE),({"recommendation":good},USAGE)]) as api:
            rows,_=deepseek.copy("中文课 3500",TOPIC)
        self.assertEqual(list(api.call_args.args[1]["repairs"]),["recommendation"])
        self.assertEqual(rows[-1]["basis"],good["quote"])
        initial=self.draft(ROWS*2)
        self.assertEqual(initial["recommendationPage"],4)
        self.manual("lock",4)
        with patch.object(deepseek,"complete",return_value=({"body":ROWS},USAGE)):
            changed=self.act("draft",code="B",note="合并重复页")
        self.assertEqual(changed["locked"],[3])
        self.assertEqual(changed["pages"][-3],initial["pages"][-3])
        self.manual("lock",3)
        with patch.object(deepseek,"complete",return_value=(
                {"changes":[dict(page=3,en="My pick for beginners",cn="推荐给初学者")]},USAGE)):
            current=self.act("draft",code="B",note="改推荐页")
        self.assertEqual(current["pages"][-3]["basis"],good["quote"])
        self.assertEqual(current["pages"][-3]["en"],"My pick for beginners")
        self.assertEqual(current["pages"][-2:],initial["pages"][-2:])

    def test_editing_pick_accepts_extra_quote_without_changing_the_original_evidence(self):
        before=self.draft(ROWS*2)
        old=before["pages"][3]
        long=dict(page=4,en="If you cannot continue with your language course, this is a useful transition to further studies.",
                  cn="如果不能续读语言课程，可以读预科过渡。")
        short=dict(en="Chinese classes ending?\nTry prep before a degree.",cn="语言课不能续读？\n我建议用预科过渡。")
        fix=dict(short,quote="模型自行给出的依据",page=4,label="临时标题")
        with patch.object(deepseek,"complete",side_effect=[
                ({"changes":[long]},USAGE),({"p1":fix},USAGE)]) as api:
            after=self.act("draft",code="B",page=4,note="Mr. 苏的建议是不能继续读语言的话可以读预科过渡。")
        self.assertEqual(after["pages"][3],dict(old,**short))
        self.assertEqual(after["pages"][:3]+after["pages"][4:],before["pages"][:3]+before["pages"][4:])
        self.assertEqual(after["usage"][-1]["tokens"],2*USAGE["tokens"])
        self.assertFalse(api.call_args.args[1]["repairs"]["p1"]["require_quote"])
        self.assertNotIn(fix["quote"],json.dumps(after,ensure_ascii=False))
        self.assertEqual(api.call_count,2)
        self.assertEqual(self.act("undo")["pages"],before["pages"])

    def test_pick_repair_preserves_study_duration_and_handles_wrapped_response(self):
        source="广州中文课 3500。已经读了两年以上的语言，可以再读1学期预科过渡。"
        old=dict(page=4,en="Try prep before college",cn="读预科过渡")
        fix=dict(en="Guangzhou · 2 years of Chinese\nCan’t continue? Try prep.",cn="广州已读2年中文\n不能续读？我推荐预科。")
        with patch.object(deepseek,"complete",side_effect=[
                (analysis(True),USAGE),({"topics":[TOPIC]},USAGE),(model_copy(ROWS*2),USAGE),
                ({"changes":[old]},USAGE),({"repairs":{"p1":dict(fix,quote="附带的备注")}},USAGE)]) as api:
            self.act("start",school="测试",source=source)
            first=self.act("draft",code="B")
            final=self.act("draft",code="B",page=4,note="在广州读满了两年的语言不能继续读，推荐预科过渡")
        self.assertEqual(api.call_args.args[1]["confirmed_durations"],["2年"])
        self.assertEqual(final["pages"][3],dict(first["pages"][3],**fix))

    def test_repair_errors_name_missing_content_and_reject_wrong_page(self):
        original=self.draft(ROWS*2)
        long=dict(page=4,en="You can study Chinese.",cn="可读中文课")
        for fix,error in ((dict(en="Try prep",quote="附带信息"),"缺少中文"),
                          (dict(page=3,en="Try prep",cn="读预科"),"页码")):
            with self.subTest(fix=fix),patch.object(deepseek,"complete",side_effect=[
                    ({"changes":[long]},USAGE),({"p1":fix},USAGE)]):
                with self.assertRaisesRegex(ValueError,error):
                    self.act("draft",code="B",page=4,note="重写推荐语")
                self.assertEqual(self.app.status(),original)

    def test_initial_repair_keeps_valid_quote_when_only_text_was_requested(self):
        data=model_copy(ROWS)
        data["recommendation"]["en"]="You can study Chinese."
        short=dict(en="My pick for beginners",cn="适合初学者")
        with patch.object(deepseek,"complete",side_effect=[
                (data,USAGE),({"recommendation":short},USAGE)]) as api:
            rows,_=deepseek.copy("中文课 3500",TOPIC)
        self.assertFalse(api.call_args.args[1]["repairs"]["recommendation"]["require_quote"])
        self.assertEqual(rows[-1]["basis"],"中文课")

    def test_word_limit_and_chatter_in_edits_preserve_last_good_draft(self):
        original=self.draft(ROWS)
        for text in ("You can study Chinese here.", "After prep, apply for a degree.",
                     " ".join(["Chinese"]*13)):
            with self.subTest(text=text):
                words=dict(en=text,cn="中文课程")
                with patch.object(deepseek,"complete",side_effect=[
                        ({"changes":[dict(page=2,**words)]},USAGE),({"p1":words},USAGE)]):
                    with self.assertRaisesRegex(ValueError,"复核"):
                        self.act("draft",code="B",note="改第2页")
                self.assertEqual(original,self.app.status())
        self.assertFalse(poster_copy.concise_error(dict(en="Tuition after scholarship\n¥3,500/semester")))
        self.assertEqual(poster_copy.count("Tuition · ¥3,500/semester"),2)
        manual=self.manual("edit",2,row=dict(ROWS[0],en=" ".join(["Chinese"]*13)))
        self.assertGreater(poster_copy.count(manual["pages"][1]["en"]),manual["wordLimit"])

    def test_local_edit_cycle_and_persistent_history(self):
        original=self.draft(ROWS)
        first=dict(label="学费",en="Tuition is CNY 3600.",cn="学费为 3600 元。")
        add=dict(label="住宿",en="Pay separately for housing.",cn="住宿另付。")
        merged=dict(label="费用",en=first["en"]+" "+add["en"],cn=first["cn"]+add["cn"])
        with patch.object(deepseek,"complete",side_effect=AssertionError("local operation used AI")):
            old_file=self.app.files[original["download"].split("/")[-1]]
            self.manual("edit",2,row=first)
            self.manual("insert",2,row=add)
            self.assertEqual(self.manual("merge",2,row=merged)["pages"][1:-3],[merged])
            self.assertEqual(self.manual("split",2,rows=[first,add])["pages"][1:-3],[first,add])
            moved=self.manual("move",2,to=3)
            self.assertEqual(moved["pages"][1:-3],[add,first])
            self.assertEqual(self.manual("remove",2)["pages"][1:-3],[first])
            self.app=desk.Desk(root=self.root)
            resumed=self.act("resume-chat",chat=original["chat"])
            self.assertTrue(resumed["canUndo"])
            self.assertEqual(self.act("undo")["pages"],moved["pages"])
            self.app=desk.Desk(root=self.root)
            self.assertTrue(self.act("resume-chat",chat=original["chat"])["canRedo"])
            self.assertEqual(self.act("redo")["pages"],resumed["pages"])
            self.act("undo")
            final=self.manual("remove",3)
            self.assertFalse(final["canRedo"])
            self.assertEqual(final["usage"],original["usage"])
            self.assertIn("Chinese classes",old_file.read_text(encoding="utf8"))
            self.assertEqual(final["pages"][-2:],original["pages"][-2:])
            self.assertFalse(list(self.root.rglob("*approval.json")))

    def test_free_pages_keep_locks_and_reject_stale_or_invalid_actions(self):
        initial=self.draft(ROWS*2)
        locked=self.manual("lock",3)
        for op,n in [("remove",3),("move",3),("merge",2),("edit",4),("remove",1)]:
            with self.assertRaises(ValueError):
                self.manual(op,n,to=2,row=ROWS[0])
        with self.assertRaisesRegex(ValueError,"进度"):
            self.app.act(dict(action="undo",revision=initial["revision"]))
        with self.assertRaisesRegex(ValueError,"数字"):
            self.manual("edit",2,row=dict(ROWS[0],en="CNY 200"))
        self.assertEqual(locked,self.app.status())
        shifted=self.manual("insert",1,row=ROWS[0])
        self.assertEqual(shifted["locked"],[4])
        with patch.object(deepseek,"complete",side_effect=[
                ({"changes":[dict(ROWS[0],page=4)]},USAGE),({"body":ROWS},USAGE),
                ({"body":[{"keep":4},ROWS[0]]},USAGE)]) as ai:
            with self.assertRaisesRegex(ValueError,"锁定"):
                self.act("draft",code="B",note="改第四页")
            ai.assert_not_called()
            with self.assertRaisesRegex(ValueError,"页码"):
                self.act("draft",code="B",note="优化文案")
            with self.assertRaisesRegex(ValueError,"锁页"):
                self.act("draft",code="B",note="压缩页数")
            self.assertEqual(self.app.status(),shifted)
            final=self.act("draft",code="B",note="压缩页数")
            self.assertEqual(final["locked"],[2])
            self.assertEqual(final["pages"][1],shifted["pages"][3])
            self.assertEqual(self.act("undo")["locked"],[4])
            self.assertEqual(self.manual("lock",4)["locked"],[])

    def test_no_six_page_limit_or_automatic_halving(self):
        original=self.draft(ROWS*8)
        self.assertEqual(len(original["pages"]),12)
        self.assertEqual(len(self.manual("insert",2,row=ROWS[0])["pages"]),13)
        with patch.object(deepseek,"complete",return_value=({"body":ROWS*7},USAGE)) as model:
            state=self.act("draft",code="B",note="合并重复页，页数太多")
            self.assertEqual(len(state["pages"]),11)
            self.assertNotIn("max_body",model.call_args.args[1])

    def test_alternate_ai_and_manual_edits(self):
        self.draft(ROWS)
        first=dict(label="学费",en="Tuition costs CNY 4200.",cn="学费 4200 元。")
        self.manual("edit",2,row=first)
        with patch.object(deepseek,"complete",return_value=(
                {"changes":[dict(first,page=2,en="Pay CNY 4200 for tuition.")]},USAGE)) as api:
            second=self.act("draft",code="B",page=2,note="英语简短些")
            self.assertIn(first,api.call_args.args[1]["manual_facts"])
            self.assertTrue(second["confirmedRows"])
        self.assertEqual(self.act("undo")["pages"][1],first)
        self.assertEqual(self.act("redo")["pages"],second["pages"])

    def test_invalid_ai_numbers_can_be_corrected_without_a_second_request(self):
        old=self.draft(ROWS)
        row=dict(ROWS[0],en="Tuition is CNY 3500.")
        with patch.object(deepseek,"complete",return_value=({"changes":[dict(row,page=2)]},USAGE)) as ai:
            with self.assertRaises(deepseek.BilingualMismatch) as mismatch:
                self.act("draft",code="B",page=2,note="写清学费")
            self.assertEqual(self.app.status(),old)
            change=mismatch.exception.correction
            fixed=self.manual("edit",change["page"],row=dict(change["row"],cn="学费 3500 元。"))
            self.assertEqual(fixed["pages"][1]["en"],row["en"])
            self.assertEqual(ai.call_count,1)

    def test_text_trial_no_media_or_approval(self):
        with patch.object(deepseek, "complete", side_effect=[
            (analysis(False), USAGE), (analysis(True), USAGE), ({"topics":[TOPIC]}, USAGE),
            (model_copy(ROWS), USAGE), ({"changes":[dict(ROWS[0], page=2,en="Tuition 9999")]}, USAGE)]):
            state = self.act("start", school="测试", source="中文课")
            self.assertEqual(state["step"], 0)
            self.assertEqual(state["conversation"][-1]["question"], "课程多少钱？")
            self.act("answer", answer="中文课 3500")
            with self.assertRaises(ValueError):
                self.act("render", approvedId="fake")
            draft = self.act("draft", code="B")
            self.assertEqual(draft["step"], 2)
            with self.assertRaisesRegex(ValueError, "数字"):
                self.act("draft", code="B", note="改短一点")
            self.assertEqual(self.app.status(), draft)
            with self.assertRaises(ValueError):
                self.act("confirm")
            self.assertFalse(list(self.root.rglob("*approval.json")))
            self.app = desk.Desk(root=self.root)
            resumed = self.act("resume-chat",chat=draft["chat"])
            self.assertEqual(resumed["pages"],draft["pages"])
            self.assertEqual(resumed["conversation"],draft["conversation"])
            self.assertNotEqual(resumed["download"],draft["download"])
            self.assertFalse(resumed["prepared"])
            handoff=self.act("prepare-cover")
            self.assertEqual(handoff["step"],3)
            path=self.app.files[handoff["guide"].split("/")[-1]]
            self.assertIn("Chinese classes",path.read_text(encoding="utf8"))
            self.assertIn("校门",path.read_text(encoding="utf8"))
            with self.assertRaises(ValueError):
                self.act("preview",gate="sky",allowSign=True)
            self.assertEqual(self.act("back")["pages"],resumed["pages"])
            self.assertFalse(list(self.root.rglob("*approval.json")))
            self.assertEqual(self.act("resume-chat",chat=draft["chat"],view="topics")["step"],1)

    def test_profile_resume_and_stale_or_unapproved_actions(self):
        demo = ROOT/"examples/daylight"
        course = read(demo/"course.json")
        profile = dict(brief=read(demo/"brief.json"),source="中文课 3500", candidates=[TOPIC],
                       design=course,slots=[],fronts={"B":{}})
        self.app = desk.Desk(profile,self.root)
        with patch.object(deepseek,"complete",return_value=(analysis(True),USAGE)), \
             patch.object(deepseek,"plan",return_value=({"topics":[TOPIC]},USAGE)), \
             patch.object(deepseek,"copy",return_value=([],USAGE)):
            state = self.act("start",**self.app.saved)
            draft = self.act("draft",code="B")
        with self.assertRaisesRegex(ValueError, "进度"):
            self.app.act(dict(action="confirm",revision=state["revision"]))
        other = desk.Desk(profile,self.root)
        other.resume_latest()
        self.assertEqual(other.state["pages"],draft["pages"])
        self.assertEqual(other.state["conversation"],draft["conversation"])
        self.assertEqual(self.act("resume-chat",chat=draft["chat"])["pages"],draft["pages"])
        with self.assertRaises(ValueError):
            self.act("preview",gate="sky",allowSign=True)
        self.assertFalse(list(self.root.rglob("*approval.json")))
        (self.app.copy_folder/"copy.md").write_text("changed",encoding="utf8")
        other = desk.Desk(profile,self.root)
        other.resume_latest()
        self.assertEqual(other.state["step"],0)

    def test_cover_revisions_compare_then_adopt_and_reopen_without_editing_copy(self):
        from PIL import Image
        first=self.draft(ROWS)
        base=self.act("prepare-cover")["coverCards"][0]
        self.act("choose-cover", gate=base["key"])
        def local(url):
            return self.app.files[url.split("/")[-1]]
        original={r:local(url).read_bytes() for r,url in base["images"].items()}
        with patch.object(deepseek,"complete",side_effect=AssertionError("quick layout is local")):
            changed=self.act("revise-cover",gate=base["key"],quick="layout")
        v2=changed["coverEdits"][-1]
        self.assertEqual(changed["chosenCover"],base["key"])
        self.assertEqual(v2["parent"],base["key"])
        with patch.object(deepseek,"complete",return_value=(
                dict(en="Chinese classes",cn="中文课程",align="center"),USAGE)) as model:
            result=self.act("revise-cover",gate=v2["key"],note="标题改成中文课程，居中")
            material=model.call_args.args[1]
            self.assertEqual(material["current"]["skin"],v2["skin"])
            self.assertNotIn("source",material)
            self.assertEqual(set(material["reviewed"][0]),{"en","cn"})
        v3=result["coverEdits"][-1]
        self.assertEqual((v3["origin"],v3["parent"],v3["number"]),(base["key"],v2["key"],3))
        self.assertEqual(result["chosenCover"],base["key"])
        self.assertEqual(result["pages"],first["pages"])
        for ratio,h in [("3x4",1440),("9x16",1920)]:
            self.assertEqual(original[ratio],local(base["images"][ratio]).read_bytes())
            self.assertNotEqual(original[ratio],local(v3["images"][ratio]).read_bytes())
            with Image.open(local(v3["images"][ratio])) as img:
                self.assertEqual(img.size,(1080,h))
        self.act("choose-cover",gate=v3["key"])
        self.app=desk.Desk(root=self.root)
        res=self.act("resume-chat",chat=first["chat"])
        self.assertEqual(res["chosenCover"],v3["key"])
        self.assertEqual([c["number"] for c in res["coverEdits"]],[2,3])
        self.assertIn("Chinese classes",local(res["guide"]).read_text(encoding="utf-8"))
        self.assertNotIn("Learn Chinese",local(res["guide"]).read_text(encoding="utf-8"))
        self.assertEqual(res["pages"],first["pages"])
        self.assertIn("Learn Chinese",local(self.act("choose-cover",gate=base["key"])["guide"]).read_text(encoding="utf-8"))
        self.act("back")
        self.manual("edit",1,row=dict(label="封面",en="Learn Chinese in class",cn="课堂学中文"))
        self.assertFalse(self.act("prepare-cover")["coverEdits"])
        with self.assertRaisesRegex(ValueError,"当前稿件"):
            self.act("revise-cover",gate=v3["key"],quick="layout")

    def test_page_design_follows_reorder_split_and_undo(self):
        self.draft(ROWS+[dict(label="语言",en="Language classes",cn="语言课程")])
        self.app.state["looks"][1]={"tone":"mint"}
        self.app.state["looks"][2]={"tone":"sky"}
        moved=self.manual("move",2,to=3)
        self.assertEqual(moved["looks"][1:3],[{"tone":"sky"},{"tone":"mint"}])
        inserted=self.manual("insert",1,row=dict(label="图文",en="Study Chinese",cn="学中文"))
        self.assertEqual(inserted["looks"][1:4],[{},{"tone":"sky"},{"tone":"mint"}])
        self.assertEqual(self.act("undo")["looks"],moved["looks"])
        self.assertEqual(self.act("redo")["looks"],inserted["looks"])
        for n in (1,len(inserted["pages"])):
            with self.assertRaisesRegex(ValueError,"封面"):
                self.act("page-look",page=n,patch={"tone":"sky"})

    def test_visual_review_uses_approved_words_and_reuses_unmodified_pngs(self):
        from daylight_v4 import library
        if not all(p.is_file() for p in library.brand().values()):
            self.skipTest("requires the local Daylight brand kit")
        first=self.draft(ROWS)
        def file(url):
            return self.app.files[url.split("/")[-1]]
        def frames():
            return [[file(view["images"][r]) for r in ("3x4","9x16")]
                    for view in self.act("page-views")["views"]]
        initial=frames()
        self.assertEqual(len(initial),len(first["pages"]))
        self.assertFalse(self.app.state.get("chosenCover"))
        self.assertFalse(list(self.root.rglob("cover-guide-*.md")))
        with patch.object(deepseek,"complete",return_value=({"tone":"mint","align":"center"},USAGE)) as api:
            updated=self.act("page-look",page=2,note="这张改薄荷绿，标题居中")
        self.assertEqual(api.call_args.kwargs["images"],initial[1])
        self.assertNotIn("source",api.call_args.args[1])
        self.assertEqual(updated["pages"],first["pages"])
        after=frames()
        self.assertNotEqual(initial[1],after[1])
        self.assertEqual(initial[2:],after[2:])
        with self.assertRaisesRegex(ValueError,"不支持"):
            self.act("page-look",page=2,patch={"html":"unsupported"})
        key=self.act("prepare-cover")["coverCards"][0]["key"]
        self.act("choose-cover",gate=key)
        self.act("back")
        revised=self.manual("edit",2,row=dict(label="课程",en="Study Chinese",cn="学中文"))
        self.assertEqual(revised["chosenCover"],key)
        self.assertEqual(revised["looks"][1],{"tone":"mint","align":"center"})
        latest=frames()
        self.assertNotEqual(latest[1],after[1])
        proof=self.act("preview",gate=key)
        for i,pair in enumerate(latest):
            for r,path in zip(("3x4","9x16"),pair):
                self.assertEqual(path.read_bytes(),file(proof["images"][r][i]["url"]).read_bytes())
        self.assertEqual(self.act("review-page",page=2)["step"],2)
        self.assertFalse(list(self.root.rglob("*approval.json")))

    def test_free_preview_uses_only_the_adopted_revision_and_never_auto_approves(self):
        from daylight_v4 import library
        if not all(p.is_file() for p in library.brand().values()):
            self.skipTest("requires the local Daylight brand kit")
        original=self.draft(ROWS)
        base=self.act("prepare-cover")["coverCards"][0]
        self.act("choose-cover",gate=base["key"])
        with patch.object(deepseek,"complete",return_value=(dict(en="Study Chinese",cn="学中文"),USAGE)):
            changed=self.act("revise-cover",gate=base["key"],note="换个标题")
        v2=changed["coverEdits"][-1]
        with self.assertRaisesRegex(ValueError,"先选用"):
            self.act("preview",gate=v2["key"])
        self.act("choose-cover",gate=v2["key"])
        self.app=desk.Desk(root=self.root)
        self.act("resume-chat",chat=original["chat"])
        proof=self.act("preview",gate=v2["key"])
        self.assertEqual(proof["step"],4)
        self.assertEqual(proof["proofLabels"],[p["label"] for p in original["pages"]])
        self.assertTrue(proof["captions"]["short"].startswith("Study Chinese"))
        self.assertEqual(proof["pages"],original["pages"])
        def file(url):
            return self.app.files[url.split("/")[-1]]
        for ratio,images in proof["images"].items():
            self.assertEqual(len(images),len(original["pages"])+1)
            self.assertEqual(images[-1]["name"],"poster-01")
            cover=proof["coverEdits"][-1]["images"][ratio]
            self.assertEqual(file(images[0]["url"]).read_bytes(),file(cover).read_bytes())
        with self.assertRaisesRegex(ValueError,"当前完整设计"):
            self.act("render",approvedId="other")
        file(proof["images"]["9x16"][1]["url"]).write_bytes(b"tampered proof")
        with self.assertRaisesRegex(ValueError,"预览图"):
            self.act("render",approvedId=proof["proofId"],allowSign=True)
        back=self.act("back")
        self.assertEqual((back["step"],back["chosenCover"]),(3,v2["key"]))
        self.assertFalse(list(self.root.rglob("approval.json")))
        self.assertFalse(list(self.root.rglob("*.mp4")))

    def test_cover_only_repairs_translation_and_keeps_the_proposed_price(self):
        from daylight_v4 import cover_edits
        base=dict(key="west",skin="light",scene="School Gate",title="西门")
        state=dict(coverCards=[base],pages=[dict(en="Study in Guangzhou",cn="广州预科"),
                  dict(en="Tuition ¥6,900/semester",cn="每学期学费 6900 元"),{},{}])
        proposal=dict(type="json_object",zoom=115,en="Tuition ¥6,900/semester\nGuangzhou prep",
                      cn="学费 ¥6900/学期\n广州预科 1 学期")
        repair=dict(cn="每学期学费 ¥6900\n广州预科")
        with patch.object(deepseek,"complete",side_effect=[(proposal,USAGE),(repair,USAGE)]) as model:
            delta,en,used=cover_edits.plan(state,base,"学费放上面，校门放大","")
        self.assertEqual(model.call_args.args[1],{"en":proposal["en"]})
        self.assertEqual(delta["translation"],repair["cn"])
        self.assertEqual(delta["tune"]["zoom"],115)
        self.assertEqual(en,proposal["en"])
        self.assertEqual(used["tokens"],2*USAGE["tokens"])

    def test_cover_invalid_or_unchanged_feedback_never_replaces_selection(self):
        self.draft(ROWS)
        base=self.act("prepare-cover")["coverCards"][0]
        rev=self.act("choose-cover",gate=base["key"])["revision"]
        for delta in ({},{"url":"http://example.com"},{"skin":"../../test"},{"size":900},
                      {"en":"Tuition 900","cn":"学费 900"},{"en":"Incomplete"}):
            with self.subTest(delta=delta),patch.object(deepseek,"complete",return_value=(delta,USAGE)):
                with self.assertRaises(ValueError):
                    self.act("revise-cover",gate=base["key"],note="改一下")
                self.assertEqual(self.app.state["chosenCover"],base["key"])
                self.assertEqual(self.app.state["revision"],rev)
                self.assertFalse(self.app.state["coverEdits"])
        self.app.state["locked"]=[1]
        with patch.object(deepseek,"complete",return_value=(dict(en="Study Chinese",cn="学中文"),USAGE)):
            with self.assertRaisesRegex(ValueError,"锁定"):
                self.act("revise-cover",gate=base["key"],note="改标题")

    def test_real_covers_both_sizes_and_choice_are_scoped_to_the_draft(self):
        from PIL import Image
        first=self.draft(ROWS)
        offered=self.act("prepare-cover")
        self.assertIsNone(offered["chosenCover"])
        self.assertGreaterEqual(len(offered["coverCards"]),2)
        self.assertTrue(all(not card["scene"] for card in offered["coverCards"]))
        def local(url):
            return self.app.files[url.split("/")[-1]]
        for card in offered["coverCards"]:
            for ratio,height in (("3x4",1440),("9x16",1920)):
                path=local(card["images"][ratio])
                with Image.open(path) as image:
                    self.assertEqual(image.size,(1080,height))
                self.assertEqual(read(path.parent/"cover.json")["headline"],first["pages"][0]["en"])
        with self.assertRaisesRegex(ValueError,"当前稿件"):
            self.act("choose-cover",gate="other-school")
        with self.assertRaisesRegex(ValueError,"读取"):
            self.act("cover-photo",scene="gate",photo=b"invalid")
        photo=local(offered["coverCards"][0]["images"]["3x4"]).read_bytes()
        updated=self.act("cover-photo",scene="gate",photo=photo)
        self.assertEqual(updated["coverCards"][0]["scene"],"School Gate")
        with self.assertRaisesRegex(ValueError,"已添加"):
            self.act("cover-photo",scene="gate",photo=photo)
        key=updated["coverCards"][0]["key"]
        self.assertEqual(self.act("choose-cover",gate=key)["chosenCover"],key)
        self.app=desk.Desk(root=self.root)
        resumed=self.act("resume-chat",chat=first["chat"])
        self.assertEqual(resumed["step"],3)
        self.assertEqual(resumed["chosenCover"],key)
        self.assertEqual(resumed["pages"],first["pages"])
        self.assertFalse(list(self.root.rglob("*approval.json")))
        self.act("back")
        self.manual("edit",1,row=dict(label="封面",en="Learn Chinese in class",cn="课堂学中文"))
        self.assertIsNone(self.act("prepare-cover")["chosenCover"])

    def test_provider_never_sets_actions_or_bypasses_approved_fields(self):
        with patch.object(deepseek, "complete", return_value=({"topics":[TOPIC], "approved":True}, USAGE)):
            with self.assertRaises(ValueError):
                deepseek.plan("测试","3500")
        with patch.object(deepseek, "complete", return_value=(
            {"topics":[dict(TOPIC, cover="Free tuition")]},USAGE)):
            result,_ = deepseek.plan("测试","3500",[TOPIC])
            self.assertEqual(result["topics"][0]["cover"],TOPIC["cover"])
        for text in ["guaranteed admission", "https://example.org", "¥9000 upfront", "<script>"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                deepseek.checked_text(text,80,"3500",english=True)

    def test_interview_can_skip_resume_and_retry_without_losing_answers(self):
        with patch.object(deepseek, "complete", side_effect=[
                (analysis(False),USAGE),(analysis(False),USAGE),(analysis(True),USAGE),
                ValueError("内容不匹配"),({"topics":[TOPIC,dict(TOPIC,id="A"),dict(TOPIC,id="C")]},USAGE)]) as ai:
            old = self.act("start",source="测试，中文课 3500")
            self.assertEqual(old["school"], "测试")
            skipped = self.act("answer",skip=True)
            self.assertNotEqual(skipped["conversation"][-1]["question"],"课程多少钱？")
            self.assertNotIn("暂时不清楚",skipped["source"])
            self.act("reset")
            restored = self.act("resume-chat", chat=old["chat"])
            self.assertEqual(restored["conversation"],skipped["conversation"])
            error = self.act("answer",answer="我首推这个课程")
            self.assertIn("planError",error)
            planned = self.act("retry-topics")
            self.assertEqual([x["id"] for x in planned["topics"]], ["B","A"])
            self.assertEqual(planned["conversation"],error["conversation"])
            self.assertNotIn("planError",planned)
            self.assertEqual(ai.call_count,5)

    def test_no_invented_numbers_or_incomplete_recommendation(self):
        self.assertEqual(deepseek.numbers("先付8,200，1到2个月后返，四天中文"),{"8200","1","2","4"})
        report=analysis(True)
        report["facts"]["insight"]="授课 9 天"
        report["summary"]["excluded"]="未提供的限制"
        with patch.object(deepseek,"complete",return_value=(report,USAGE)):
            result,_=interview.analyze("测试","中文",[])
            self.assertEqual(result["facts"]["insight"],"")
            self.assertEqual(result["focus"],"insight")
            self.assertTrue(result["question"])
            self.assertFalse(result["summary"]["excluded"])

    def test_stream_never_shows_metadata(self):
        changes=[]
        chunks=[dict(choices=[{"delta":{"reasoning_content":"private"}}]),
                dict(choices=[{"delta":{"content":'{"reply":"收到'}}]),
                dict(choices=[{"delta":{"content":'了","scores":{}}'},"finish_reason":"stop"}]),
                dict(choices=[],usage={"total_tokens":5})]
        result=deepseek._stream([b"data: "+json.dumps(c).encode() for c in chunks]+[b"data: [DONE]"],changes.append)
        self.assertEqual(changes,["收到","收到了"])
        self.assertEqual(result["usage"]["total_tokens"],5)

    def test_voice_request_and_failure(self):
        with patch.dict(os.environ,DASHSCOPE_API_KEY="fake-private"), \
             patch.object(asr.http.client, "HTTPSConnection") as conn:
            response=conn.return_value.getresponse.return_value
            response.status=200
            response.read.return_value=json.dumps({"choices":[{"message":{"content":"中文加 CSCA"}}]})
            self.assertEqual(asr.transcribe(b"audio","audio/webm"),"中文加 CSCA")
            body=conn.return_value.request.call_args.args[2]
            self.assertNotIn(b"fake-private",body)
            self.assertIn(b"data:audio/webm;base64,",body)
            response.status=401
            with self.assertRaisesRegex(ValueError,"401"):
                asr.transcribe(b"audio","audio/wav")
            with self.assertRaises(ValueError):
                asr.transcribe(b"audio","text/html")
            self.assertFalse(list(self.root.iterdir()))

    def test_stream_and_audio_endpoints(self):
        def emit(prompt,material,notify):
            notify("先看中文课。")
            return analysis(False),USAGE
        with LocalServer(self.app,0) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
            headers={"Origin":server.origin,"X-Desk":server.token}
            try:
                with patch.object(asr,"transcribe",return_value="中文课"):
                    c.request("POST","/transcribe",b"test",{**headers,"Content-Type":"audio/webm"})
                    self.assertEqual(json.loads(c.getresponse().read()),{"text":"中文课"})
                    self.assertFalse(list(self.root.iterdir()))
                with patch.object(deepseek,"complete",side_effect=emit):
                    data=dict(revision=self.app.state["revision"],action="start",school="测试",source="中文课")
                    c.request("POST","/chat",json.dumps(data),{**headers,"Content-Type":"application/json"})
                    events=[json.loads(x) for x in c.getresponse().read().splitlines()]
                    self.assertEqual(events[0],dict(text="先看中文课。",phase="reply"))
                    self.assertEqual(events[-1]["state"]["step"],0)
            finally:
                c.close()
                server.shutdown()

    def test_real_request_structure_and_secret_redaction(self):
        with patch.dict(os.environ, DEEPSEEK_API_KEY="private-test-value"), \
             patch.object(deepseek.http.client, "HTTPSConnection") as conn:
            response = conn.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"choices":[{"finish_reason":"stop",
                "message":{"content":json.dumps({"topics":[TOPIC]})}}],"usage":{"total_tokens":24}})
            result, usage = deepseek.plan("测试","3500")
            self.assertEqual(result["topics"], [TOPIC])
            self.assertEqual(usage["tokens"],24)
            call = conn.return_value.request.call_args.args
            self.assertNotIn(b"private-test-value", call[2])
            self.assertEqual(json.loads(call[2])["response_format"]["type"],"json_object")
            response.status = 402
            with self.assertRaisesRegex(ValueError,"余额"):
                deepseek.plan("测试","3500")
            self.assertEqual(conn.return_value.request.call_count,2)

    def test_unclear_page_rewrites_student_copy_even_if_first_answer_is_unchanged(self):
        old=dict(label="升学路径",en="Diploma here\nBachelor’s or master’s options\nBased on your highest qualification",
                 cn="本校大专\n也可另选本科或硕士\n按最高学历申请")
        new=dict(page=3,en="After prep\nDiploma at this college\nBachelor’s or master’s depending on qualifications",
                 cn="预科后可申请本校大专\n本科或硕士按最高学历另选",
                 meaning="读完预科可以申请本校大专，或者根据最高学历另选本科、硕士项目。")
        original=self.draft([*ROWS,old])
        with patch.object(deepseek,"complete",side_effect=[
                ({"changes":[dict(old,page=3)]},USAGE),({"changes":[new]},USAGE)]) as api:
            result=self.act("draft",code="B",page=3,note="这句话不知道什么意思，你想表达什么？")
        self.assertEqual(result["pages"][2]["en"],new["en"])
        self.assertEqual(result["revisionInfo"]["changes"][0]["meaning"],new["meaning"])
        self.assertNotIn(new["meaning"],self.app.files[result["download"].split("/")[-1]].read_text("utf8"))
        self.assertEqual([p["page"] for p in api.call_args.args[1]["targets"]],[3])
        self.assertTrue(api.call_args.args[1]["clarify"])
        self.assertTrue(api.call_args.args[1]["rewrite"])
        self.assertEqual(result["pages"][:2]+result["pages"][3:],original["pages"][:2]+original["pages"][3:])
        self.assertEqual(result["usage"][-1]["tokens"],2*USAGE["tokens"])
        self.assertEqual(api.call_count,2)
        self.assertEqual(self.act("undo")["pages"],original["pages"])

    def test_unclear_feedback_retries_question_empty_and_punctuation_only(self):
        original=self.draft(ROWS)
        new=dict(page=2,en="Learn Chinese in class",cn="课堂学中文")
        for first in ({"question":"请给出替换句。"},{"changes":[]},
                      {"changes":[dict(page=2,en="Chinese classes!",cn="中文授课")]},
                      {"changes":[dict(page=2,en="Chinese classes",cn="汉语课")]}):
            with self.subTest(first=first),patch.object(deepseek,"complete",side_effect=[
                    (first,USAGE),({"changes":[new]},USAGE)]) as api:
                updated=self.act("draft",code="B",page=2,note="我看不懂这句话")
                self.assertEqual(updated["pages"][1]["en"],new["en"])
                self.assertEqual(api.call_count,2)
                self.assertEqual(self.act("undo")["pages"],original["pages"])

    def test_partial_rewrite_retries_only_the_missing_page(self):
        self.draft(ROWS*2)
        a=dict(page=2,en="Mandarin course",cn="普通话课程")
        b=dict(page=3,en="Chinese lessons",cn="汉语课")
        with patch.object(deepseek,"complete",side_effect=[
                ({"changes":[a]},USAGE),({"changes":[b]},USAGE)]) as api:
            result=self.act("draft",code="B",note="第2页和第3页都看不懂")
        self.assertEqual([r["page"] for r in api.call_args.args[1]["targets"]],[3])
        self.assertEqual([r["en"] for r in result["pages"][1:3]],[a["en"],b["en"]])

    def test_clarification_can_fit_the_limit_without_dropping_eligibility(self):
        self.draft(ROWS)
        sentence="After prep\nDiploma at this college\nBachelor’s or master’s depending on prior qualifications"
        change=dict(page=2,en=sentence,cn="预科后可申请本校大专，或按学历条件申请本科或硕士。")
        with patch.object(deepseek,"complete",return_value=({"changes":[change]},USAGE)) as api:
            result=self.act("draft",code="B",page=2,note="這是什麼意思？")
        api.assert_called_once()
        actual=result["pages"][1]["en"]
        self.assertLessEqual(poster_copy.count(actual),poster_copy.WORD_LIMIT)
        self.assertIn("Bachelor’s / master’s depending on prior qualifications",actual)
        self.assertEqual(poster_copy.compact_line("Tuition ¥6900 per semester"),"Tuition ¥6900 per semester")

    def test_no_new_revision_if_both_rewrites_only_change_translation(self):
        original=self.draft(ROWS)
        with patch.object(deepseek,"complete",return_value=(
                {"changes":[dict(page=2,en="Chinese classes",cn="汉语课程")]},USAGE)) as api:
            with self.assertRaisesRegex(ValueError,"没有改动"):
                self.act("draft",code="B",page=2,note="这句话不知道什么意思，你想表达什么？")
        self.assertEqual(api.call_count,2)
        self.assertEqual(self.app.status(),original)

    def test_no_retry_for_missing_facts_or_connection_error(self):
        original=self.draft(ROWS)
        with patch.object(deepseek,"complete",return_value=({"question":"没有奖学金金额。"},USAGE)) as api:
            with self.assertRaisesRegex(ValueError,"没有奖学金"):
                self.act("draft",code="B",page=2,note="补充奖学金金额")
            api.assert_called_once()
        with patch.object(deepseek,"complete",side_effect=ValueError("连接中断")) as api:
            with self.assertRaisesRegex(ValueError,"连接中断"):
                self.act("draft",code="B",page=2,note="什么意思？")
            api.assert_called_once()
        self.assertEqual(self.app.status(),original)

    def test_unchanged_revision_not_saved(self):
        with patch.object(deepseek, "complete", side_effect=[
                (analysis(True),USAGE), ({"topics":[TOPIC]},USAGE),
                (model_copy(ROWS),USAGE), ({"changes":[dict(ROWS[0],page=2)]},USAGE),
                ({"changes":[dict(ROWS[0],page=2)]},USAGE)]):
            self.act("start",school="测试",source="中文课 3500")
            original=self.act("draft",code="B")
            with self.assertRaisesRegex(ValueError, "没有改动"):
                self.act("draft",code="B",note="把中文课换成汉语课")
            self.assertEqual(self.app.status(),original)
            self.assertEqual(len(list(self.root.rglob("model.json"))),1)

    def test_visible_page_numbers_and_preserved_cover(self):
        rows=ROWS+[dict(label="课程安排",en="Class schedule",cn="课表"),
                   dict(label="学费",en="Tuition only",cn="仅学费")]
        good=dict(page=4, en="Tuition is CNY 3,500.",cn="学费 3500 元。")
        with patch.object(deepseek,"complete",side_effect=[
                (analysis(True),USAGE), ({"topics":[TOPIC]},USAGE),(model_copy(rows),USAGE),
                ({"changes":[dict(good,page=3)]},USAGE), ({"changes":[good]},USAGE),
                ({"changes":[dict(page=1,en="Study Chinese",cn="学中文")]},USAGE)]) as mock:
            self.act("start",school="测试",source="中文课 3500")
            v1=self.act("draft",code="B")
            with self.assertRaisesRegex(ValueError,"页码"):
                self.act("draft",code="B",note="只改第四页，写学费")
            self.assertEqual(v1,self.app.status())
            v2=self.act("draft",code="B",note="只改第4页，写学费")
            payload=mock.call_args.args[1]
            self.assertEqual(payload["targets"][0]["page"],4)
            self.assertEqual(payload["targets"][0]["en"],"Tuition only")
            self.assertEqual(v2["pages"][:3],v1["pages"][:3])
            self.assertEqual(v2["pages"][3]["en"],good["en"])
            self.assertEqual(v2["revisionInfo"]["changes"][0]["before"]["cn"],"仅学费")
            self.assertEqual(v2["revisionInfo"]["note"],"只改第4页，写学费")
            v3=self.act("draft",code="B",note="换个封面标题",page=1)
            self.assertEqual(v3["pages"][0]["en"],"Study Chinese")
            self.assertEqual(v3["pages"][1:],v2["pages"][1:])
            self.app=desk.Desk(root=self.root)
            restored=self.act("resume-chat",chat=v3["chat"])
            self.assertEqual(restored["revisionInfo"],v3["revisionInfo"])
            self.assertEqual(restored["pages"],v3["pages"])
            with self.assertRaisesRegex(ValueError,"固定"):
                self.act("draft",code="B",page=6,note="重写一下")
            self.assertEqual(mock.call_count,6)

    def test_first_connect_fails(self):
        with patch.dict(os.environ,DEEPSEEK_API_KEY="offline"), patch("time.sleep"), \
             patch.object(deepseek.http.client,"HTTPSConnection") as conn:
            conn.return_value.connect.side_effect=[ssl.SSLEOFError(),None]
            def issue(*args,**kwargs):
                if conn.return_value.connect.call_count==0:
                    conn.return_value.connect()
            conn.return_value.request.side_effect=issue
            response=conn.return_value.getresponse.return_value
            response.status=200
            response.read.return_value=json.dumps({"choices":[{"finish_reason":"stop",
                "message":{"content":json.dumps({"topics":[TOPIC]})}}]})
            self.assertEqual(deepseek.plan("测试","3500")[0]["topics"],[TOPIC])
            self.assertEqual(conn.return_value.connect.call_count,2)
            self.assertEqual(conn.return_value.request.call_count,1)

    def test_restructure_body_can_add_a_page_without_touching_signoff(self):
        rows = ROWS+[dict(label="学费",en="Tuition is CNY 3500",cn="学费 3500 元")]
        with patch.object(deepseek,"complete",side_effect=[
                (analysis(True),USAGE),({"topics":[TOPIC]},USAGE),(model_copy(ROWS),USAGE),
                ({"body":rows},USAGE),({"body":ROWS},USAGE)]) as model:
            self.act("start",school="测试",source="中文课 3500")
            first=self.act("draft",code="B")
            second=self.act("draft",code="B",note="加一页学费明细")
            self.assertTrue(model.call_args.args[1]["allow_reflow"])
            self.assertEqual(second["pages"][2],rows[1])
            self.assertEqual(second["pages"][-2:],first["pages"][-2:])
            third=self.act("draft",code="B",note="删除第3页")
            self.assertEqual(third["pages"],first["pages"])
            self.assertIsNone(third["revisionInfo"]["changes"][-1]["after"])

    def test_tuition_billing_unit_is_not_an_extra_semester(self):
        source="每学期 6900 元，已学 2 年，可续 1 个学期，申请费 400 元"
        en="Tuition is CNY 6,900 per semester. Housing and fees are extra."
        for cn in ("学费6900元一个学期，仅学费，住宿和杂费另付。","学费 6,900 元 1 个学期。",
                   "一个学期学费 6900 元。","每学期学费6900元"):
            with self.subTest(cn=cn):
                deepseek.checked_row(dict(label="学费",en=en,cn=cn),source,{})
        for cn in ("学费400元一个学期。","学费6900元两个学期。","每学期6900元，可再续一个学期。","每年学费6900元。"):
            with self.subTest(cn=cn),self.assertRaises(ValueError):
                deepseek.checked_row(dict(label="学费",en=en,cn=cn),source,{})
        with self.assertRaises(ValueError):
            deepseek.checked_row(dict(label="学费",en="CNY 6900 for 2 semesters",cn="6900元一个学期"),source,{})
        deepseek.checked_row(dict(label="预科",en="A one-semester prep program",cn="一个学期的预科项目"),source,{})
        with self.assertRaises(ValueError):
            deepseek.checked_row(dict(label="预科",en="Two semesters of prep",cn="一个学期的预科项目"),source,{})

    def test_spoken_density_feedback_merges_and_restores_tuition(self):
        old=ROWS+[dict(label="费用",en="Tuition only.",cn="仅含学费。"),
                  dict(label="住宿",en="Housing costs extra.",cn="住宿另付。")]
        combined=[dict(label="课程和费用",en="Chinese classes cost 3500 yuan per semester. Housing costs extra.",
                       cn="中文课学费3500元一个学期，住宿另付。")]
        with patch.object(deepseek,"complete",side_effect=[
                (analysis(True),USAGE),({"topics":[TOPIC]},USAGE),(model_copy(old),USAGE),
                ({"body":combined},USAGE)]) as model:
            self.act("start",school="测试",source="中文课3500块钱一个学期，住宿另付。")
            initial=self.act("draft",code="B")
            changed=self.act("draft",code="B",note="第一个没有写学费，第二个为什么是一句话一个画面呢？")
            self.assertTrue(model.call_args.args[1]["allow_reflow"])
            self.assertLess(len(changed["pages"]),len(initial["pages"]))
            self.assertIn("3500",changed["pages"][1]["cn"])
            self.assertEqual(changed["pages"][-2:],initial["pages"][-2:])

    def test_title_only_change(self):
        with patch.object(deepseek,"complete",side_effect=[
                (analysis(True),USAGE),({"topics":[TOPIC]},USAGE),(model_copy(ROWS),USAGE),
                ({"changes":[dict(page=2,label="中文学习",en="Chinese classes",cn="中文课程")]},USAGE)]):
            self.act("start",school="测试",source="中文课 3500")
            self.act("draft",code="B")
            changed=self.act("draft",code="B",note="只改标题，改成中文学习",page=2)
            self.assertEqual(changed["pages"][1]["label"],"中文学习")

    def test_no_replay_after_send_or_certificate_failure(self):
        with patch.dict(os.environ,DEEPSEEK_API_KEY="offline"), patch("time.sleep"), \
             patch.object(deepseek.http.client,"HTTPSConnection") as conn:
            conn.return_value.connect.side_effect=ssl.SSLCertVerificationError()
            with self.assertRaisesRegex(ValueError,"证书"):
                deepseek.plan("测试","3500")
            self.assertEqual(conn.call_count,1)
            self.assertEqual(conn.return_value.request.call_count,0)
            conn.return_value.connect.side_effect=None
            conn.return_value.getresponse.side_effect=TimeoutError()
            with self.assertRaisesRegex(ValueError,"已发送"):
                deepseek.plan("测试","3500")
            self.assertEqual(conn.return_value.request.call_count,1)

    def test_origin_and_file_boundary(self):
        with LocalServer(self.app,0) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            try:
                c = http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
                with patch.dict(os.environ, DEEPSEEK_API_KEY="must-not-leak"):
                    c.request("GET","/state")
                    body=c.getresponse().read()
                    self.assertNotIn(b"must-not-leak",body)
                c.request("GET","/files/../../README.md")
                self.assertEqual(c.getresponse().status,404)
                for origin,token in [("https://example.com",server.token),(server.origin,"wrong")]:
                    c.request("POST","/action","{}",headers={"Origin":origin,"X-Desk":token,
                                                            "Content-Type":"application/json"})
                    self.assertEqual(c.getresponse().status,403)
                c.close()
            finally:
                server.shutdown()
