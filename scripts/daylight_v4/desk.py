"""Local poster workspace. The model supplies text only. Decisions are explicit actions."""
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from secrets import token_hex
from . import page_editor

from . import asr, copydesk, deepseek, desk_covers, editing, interview, library, planning, poster_copy, review, revisions, story
from .base import ROOT, RATIOS, SIGNOFF, check, digest, read, slug, within, write


def new_id():
    return datetime.now().strftime("ds-%Y%m%d-%H%M%S-") + token_hex(3)


def apply_copy(profile, topic, rows, batch):
    # Approved amounts, CTA, cover fields, asset IDs and total page are local-only.
    code = topic["id"]
    brief = deepcopy(profile["brief"])
    brief["topics"][code]["why"] = topic["why"]
    design = deepcopy(profile["design"])
    design.update(batch=batch, version="v1", copy_version="c1")
    by_key = {p["key"]: p for p in design["pages"]}
    design["pages"][0].update(profile["fronts"][code])
    for spec, row in zip(profile["slots"], rows, strict=True):
        check(spec["label"] == row["label"], "文案区块不匹配。")
        story.protect(row["en"], dict(brief["school"], public=False))
        if spec["target"] == "intro":
            design["full_copy"][0] = row["en"]
        else:
            page = by_key[spec["target"]]
            for lang in ("en", "cn"):
                page[lang][spec["index"]] = row[lang]
    return brief, design


def picture(gate):
    return {"kind": "campus", "people": "none", "label_en": gate["label"],
            "cover_reason": gate["reason"]}


def field(data, key, limit):
    value = data.get(key, "")
    check(type(value) is str and len(value) <= limit, "输入格式或长度不符合要求。")
    return value.strip()


class Desk:
    def __init__(self, profile=None, root=None):
        self.root = Path(root or ROOT/"work")
        self.profile = profile
        self.saved = None
        if profile:
            planning.validate(profile["brief"])
            self.saved = {"school": profile["brief"]["school"]["name"], "source": profile["source"]}
        self.files = {}
        self.state = {"step": 0, "usage": [], "revision": token_hex(8)}
        self.folder = self.selection = self.copy_folder = self.proof = None
        self.design = None
        self.run = None
        self.undo, self.redo = [], []

    def status(self):
        fields = revisions.targets(self.state,self.profile) if self.state["step"]==2 else []
        return dict(self.state, preset=self.saved, model=deepseek.MODEL, key=deepseek.available(),
                    draftId=self.run if self.state["step"] in (2,3) else None,
                    editable=[t["page"] for t in fields], editFields=fields,
                    recommendationPage=poster_copy.pick_number(self.state), wordLimit=poster_copy.WORD_LIMIT,
                    canUndo=bool(self.undo), canRedo=bool(self.redo),
                    voice=asr.available(), voiceModel=asr.MODEL, axes=interview.AXES,
                    recent=self.recent(), hasDraft=bool(self.latest_draft()),
                    steps=[s["label"] for s in read(ROOT/"references/plan.json")["steps"]])

    def recent(self):
        root = self.root/"desk"
        files = sorted(root.glob("chat-*/turn-*.json"), key=lambda f:f.stat().st_mtime_ns, reverse=True)
        chats = {}
        for file in files:
            if file.parent.name not in chats:
                data = read(file)
                stage = "文案" if data.get("draftRef") else "选题" if data.get("topics") else "访谈"
                chats[file.parent.name] = {"id":file.parent.name,"school":data["school"] or "待补校名",
                                           "count":len(data["conversation"]), "stage":stage,
                                           "time":datetime.fromtimestamp(file.stat().st_mtime).strftime("%m/%d %H:%M")}
                if len(chats) >= 5:
                    break
        return list(chats.values())

    def interview(self, data, notify):
        continuation = data["action"] == "answer"
        if continuation:
            check("conversation" in self.state and self.state["step"] <= 1, "请先开始访谈。")
            school, original = self.state["school"], self.state["original"]
            previous = self.state["conversation"]
            last = previous[-1]
            question = last["question"] or "补充或修正本批项目"
            skipped = data.get("skip") is True
            answer = "这项暂时不清楚，不作为宣传依据。" if skipped else field(data, "answer", 4000)
            check(answer, "请先回答，暂时不清楚也可以跳过。")
            turns = previous[1:] + [dict(answer=answer, skipped=skipped, question=question, focus=last["focus"])]
            history = [dict(answer=t["answer"], skipped=t["skipped"], question=previous[i]["question"] or
                            "补充或修正本批项目", focus=previous[i]["focus"]) for i,t in enumerate(turns)]
            folder = self.root/"desk"/slug(self.state["chat"])
        else:
            school, original = field(data, "school", 120), field(data, "source", 6000)
            check(original, "请先讲一下项目的卖点。")
            previous, history, answer, skipped = [], [], original, False
            folder = self.root/"desk"/("chat-"+new_id())
        report, usage = interview.analyze(school, original, history, notify)
        school = report["school"]
        prepared = {"school": school, "source": original} == self.saved and not history
        source = original + "".join("\nBD 补充（以最新为准）：" + t["answer"]
                                    for t in history if not t["skipped"])
        usages = [*self.state["usage"], usage] if continuation else [usage]
        conversation = previous + [dict(answer=answer,skipped=skipped,**report)]
        record = dict(school=school, original=original, source=source, chat=folder.name,
                      conversation=conversation, prepared=prepared, usage=usages)
        if not report["question"]:
            if notify:
                notify(report["reply"], phase="topics")
            self.make_topics(record)
        self.save_chat(record)

    def make_topics(self, record):
        turns = record["conversation"]
        info = dict(summary=turns[-1]["summary"], dialogue=[
            dict(question=a["question"], answer=b["answer"], skipped=b["skipped"])
            for a,b in zip(turns,turns[1:])])
        try:
            result, cost = deepseek.plan(record["school"],record["source"],
                self.profile["candidates"] if record["prepared"] else None,info)
        except ValueError as exc:
            record["planError"] = str(exc)
            return
        record.pop("planError",None)
        record["usage"].append(cost)
        if "question" in result:
            turns[-1].update(focus="evidence",question=result["question"],options=[])
        else:
            record.update(result)

    def snapshot(self, record):
        folder = within(self.root/"desk"/slug(record["chat"]),self.root/"desk")
        write(folder/("turn-"+new_id()+".json"), record)

    def save_chat(self, record):
        self.snapshot(record)
        self.enter_chat(record)

    def enter_chat(self, record):
        prepared = record["prepared"] and self.saved == {"school":record["school"],"source":record["source"]}
        self.folder = None
        if "topics" in record:
            sid = slug(self.profile["brief"]["school"]["id"]) if prepared else "desk"
            self.folder = within(self.root/sid/new_id(), self.root)
            write(self.folder/"topics.json", dict(result={"topics":record["topics"]},usage=record["usage"][-1],
                  school=record["school"],source=record["source"],chat=record.get("chat")))
        self.files.clear()
        self.state = dict(record, step=int("topics" in record), prepared=prepared)

    def reopen(self, record, topics_only):
        ref = record.pop("draftRef", None)
        if ref and not topics_only and (not record["prepared"] or self.saved):
            sid = slug(self.profile["brief"]["school"]["id"]) if record["prepared"] else "desk"
            run = within(self.root/sid/slug(ref["folder"])/slug(ref["run"]), self.root/sid)
            if (run/"model.json").is_file() and (run.parent/"topics.json").is_file():
                plan = read(run.parent/"topics.json")
                check(plan.get("chat")==record["chat"] and plan["source"]==record["source"]
                      and plan["result"]["topics"]==record["topics"], "访谈与草稿不匹配。")
                other = Desk(self.profile,self.root)
                other.state.update(record)
                if record["prepared"]:
                    other.restore_profile(run/"model.json")
                elif (run/"copy.md").is_file():
                    model = read(run/"model.json")
                    check(model["topic"] in record["topics"], "草稿选题不匹配。")
                    other.folder = run.parent
                    other.text_draft(run, model["topic"], model["pages"], model.get("cover"), restore=True)
                    other.load_editor(run,model)
                    if any(run.glob("cover-guide-*.md")):
                        other.prepare_cover()
                if other.state["step"] in (2,3):
                    self.__dict__.update(other.__dict__)
                    return
        self.enter_chat(record)

    def link(self, path):
        key = token_hex(12)
        self.files[key] = Path(path)
        return "/files/" + key

    def act(self, data, notify=None):
        check(type(data) is dict and data.get("revision") == self.state["revision"],
              "项目进度已变化，刷新后再操作。")
        action = data.get("action")
        step = self.state["step"]
        if action=="page-views" and step==2:
            return page_editor.views(self)
        if action=="page-look" and step==2 and not self.state["prepared"]:
            page_editor.change(self,data,field(data,"note",1200))
        elif action in ("start","answer"):
            self.interview(data,notify)
        elif action == "retry-topics" and step == 0 and self.state.get("planError"):
            record = deepcopy(self.state)
            self.make_topics(record)
            self.save_chat(record)
        elif action == "resume-chat":
            chat = field(data,"chat",64)
            check(chat in [x["id"] for x in self.recent()], "这份访谈暂时无法打开。")
            folder = within(self.root/"desk"/slug(chat), self.root/"desk")
            record = read(max(folder.glob("turn-*.json"),key=lambda f:f.stat().st_mtime_ns))
            self.reopen(record, data.get("view")=="topics")
        elif action == "resume-draft":
            other = Desk(self.profile,self.root)
            other.resume_latest()
            check(other.state["step"] == 2, "没有可恢复的待审稿。")
            self.__dict__.update(other.__dict__)
        elif action == "reset":
            self.state = {"step": 0, "usage": []}
            self.files.clear()
        elif action == "manual" and step == 2:
            rows, locks, info = editing.apply(self.state,self.profile,data)
            self.store_edit(rows, locks, info)
        elif action in ("undo","redo") and step == 2:
            self.restore_edit(action)
        elif action == "free-copy" and step == 2 and self.state["prepared"]:
            self.free_copy()
        elif action == "draft" and step in (1, 2):
            code = field(data, "code", 1)
            topic = next((t for t in self.state["topics"] if t["id"] == code), None)
            check(topic, "请先选择一个有效卖点。")
            note = field(data, "note", 1200)
            conversation = self.state.get("conversation",[])
            context = None
            if conversation:
                context = dict(summary=conversation[-1]["summary"],
                               answers=[{"asked":a["question"],"answer":b["answer"],"excluded":b["skipped"]}
                                        for a,b in zip(conversation,conversation[1:])])
            cover, info = None, None
            if step == 2:
                check(code == self.state["code"] and note, "请填写当前文案的改稿意见。")
                rows, usage, info = revisions.revise(self.state, self.profile, topic, note, data.get("page"), context)
                if not self.state["prepared"]:
                    cover, rows = rows[0], rows[1:]
            else:
                rows, usage = deepseek.copy(self.state["source"], topic,
                                            self.profile["slots"] if self.state["prepared"] else None, context)
            self.save_draft(topic, rows, usage, cover, info)
        elif action=="review-page" and step==4:
            self.enter_review()
        elif action=="back" and step==3:
            self.enter_review()
        elif action == "back" and 1 <= step <= 4:
            self.state.update(step=step-1)
        elif action == "confirm" and step == 2:
            check(self.state["prepared"], "请先为新项目准备本校素材和审核配置。")
            self.confirm()
        elif action == "prepare-cover" and step == 2 and not self.state["prepared"]:
            self.prepare_cover()
        elif action == "cover-photo" and step in (2,3) and not self.state["prepared"]:
            desk_covers.add_photo(self.folder/self.run/"cover-photos",data.get("photo"),field(data,"scene",12))
            if step==3:
                self.prepare_cover()
            else:
                self.state.pop("coverCards",None)
        elif action == "copy-cover" and step==3 and self.state["prepared"]:
            key=field(data,"gate",64)
            check(any(c["key"]==key for c in self.state["coverCards"]),"请选择通过检查的校门。")
            row=library.asset(dict(self.profile["brief"]["school"],public=True),key,True)
            photo=library.local(row).read_bytes()
            other=self.free_copy(switch=False)
            desk_covers.add_photo(other.folder/other.run/"cover-photos",photo,"gate")
            other.prepare_cover()
            self.__dict__.update(other.__dict__)
        elif action == "revise-cover" and step==3 and not self.state["prepared"]:
            variant,usage=desk_covers.revise(self.state,self.folder/self.run,self.link,field(data,"gate",64),
                                            field(data,"note",1200),field(data,"quick",16))
            self.state["coverEdits"]=[*self.state["coverEdits"],variant]
            if usage:
                self.state["usage"].append(usage)
        elif action == "choose-cover" and step == 3 and not self.state["prepared"]:
            cards=self.state["coverCards"]+self.state["coverEdits"]
            key=desk_covers.choose(self.folder/self.run,cards,field(data,"gate",64))
            self.state.update(chosenCover=key,guide=self.cover_guide(self.folder/self.run,key))
        elif action == "preview" and (step==3 or step==2 and not self.state["prepared"] and self.state.get("chosenCover")):
            key = field(data, "gate", 64)
            if self.state["prepared"]:
                check(any(c["key"]==key for c in self.state["coverCards"]),"请选择通过检查的封面。")
                check(data.get("allowSign") is True, "请确认所选校门照片可展示校名。")
                self.preview(key)
            else:
                from . import desk_proof
                folder,job=desk_proof.preview(self.state,self.folder/self.run,key)
                if "baseFront" in self.state:
                    self.state["pages"]=[self.state.pop("baseFront"),*self.state["pages"][1:]]
                self.show_proof(folder,job,key)
                self.state.update(captions=job["captions"],showName=job["showName"],
                                  proofLabels=[p["label"] for p in job["pages"]],
                                  proofDuration=round(job["total_frames"]/desk_proof.FPS,1))
        elif action == "render" and step == 4:
            check(data.get("approvedId") == self.state["proofId"], "请确认当前完整设计。")
            if not self.state["prepared"] and self.state["showName"]:
                check(data.get("allowSign") is True,"请先确认画面中可展示校名。")
            self.render()
        else:
            raise ValueError("请先完成当前步骤。")
        self.state["revision"] = token_hex(8)
        return self.status()

    def latest_draft(self):
        if not self.saved:
            return
        school = slug(self.profile["brief"]["school"]["id"])
        drafts = sorted((self.root/school).glob("ds-*/ds-*/model.json"),
                        key=lambda f: f.stat().st_mtime_ns, reverse=True)
        return next((p for p in drafts if not any(p.parent.glob("selected/*/poster-c1/copy-approval.json"))), None)

    def resume_latest(self):
        """Open only an unapproved draft whose source, selection and layout still match."""
        path = self.latest_draft()
        if path:
            self.restore_profile(path)

    def restore_profile(self, path):
        run, folder = path.parent, path.parent.parent
        try:
            saved, plan = read(path), read(folder/"topics.json")
            topic = saved["topic"]
            if not all(plan[k] == v for k, v in self.saved.items()) or topic not in plan["result"]["topics"]:
                return
            brief, design = apply_copy(self.profile, topic, saved["pages"], run.name)
            code = slug(topic["id"])
            choice = run/"selected"/code/"selected.json"
            copy = choice.parent/"poster-c1"
            if (copy/"copy-approval.json").exists() or read(run/"design.json") != design:
                return
            record = copydesk.checked(copy)
            if read(choice)["brief"] != brief or record["selection"] != digest([code, brief]):
                return
            if record["copy"] != copydesk.poster_text(copydesk.poster_job(choice, design, draft=True)):
                return
            self.folder, self.selection, self.design, self.copy_folder = folder, choice, design, copy
            self.state.update(**self.saved, prepared=True, topics=plan["result"]["topics"],
                              usage=[u for u in (plan["usage"],saved["usage"]) if u], resumed=True)
            if plan.get("chat"):
                folder = within(self.root/"desk"/slug(plan["chat"]), self.root/"desk")
                for snapshot in sorted(folder.glob("turn-*.json"),key=lambda f:f.stat().st_mtime_ns,reverse=True):
                    data = read(snapshot)
                    if data.get("draftRef",{}).get("run")==run.name and data["source"]==plan["source"]:
                        self.state.update({k:data[k] for k in ("original","chat","conversation","usage")})
                        break
            self.review_text(topic, record["copy"], saved["pages"], copy/"copy.md")
            self.load_editor(run,saved)
        except (ValueError, OSError, KeyError, TypeError, IndexError):
            return

    def review_text(self, topic, content, edits, path):
        pages = [dict(label=p["tag_cn"] or "品牌片尾", en=" · ".join(p["en"]),
                      cn=" · ".join(p["cn"])) for p in content["pages"]]
        self.state.update(step=2, code=topic["id"], pages=pages, download=self.link(path),
                          pageKeys=[p["key"] for p in content["pages"]],
                          captions=content["captions"], edits=edits)

    def load_editor(self,run,model):
        self.run = run.name
        self.undo, self.redo = model.get("undo",[]), model.get("redo",[])
        if "undo" not in model and not self.state["prepared"]:
            self.undo = editing.previous_version(run,model,self.state["pages"])
        self.state.update(revisionInfo=model.get("revisionInfo"), locked=model.get("locked",[]),
                          confirmedRows=model.get("confirmedRows",[]))
        if not self.state["prepared"]:
            for key in ("coverCards","coverEdits","chosenCover","gate","captions","proofId","images","baseFront","guide"):
                self.state.pop(key,None)
            self.state["looks"]=model.get("looks") or [{} for _ in self.state["pages"]]
            if (run/"cover-choices").is_dir():
                self.state.update(desk_covers.generate(self.state["school"],self.state["pages"][0],run,self.link))
                self.enter_review()

    def enter_review(self):
        state=self.state
        state.update(step=2)
        if state["prepared"]:
            return
        chosen=next((c for c in state.get("coverEdits",[]) if c["key"]==state.get("chosenCover")),None)
        if chosen:
            state.setdefault("baseFront",state["pages"][0])
            state["pages"]=[dict(state["pages"][0],en=chosen["headline"],cn=chosen["translation"]),*state["pages"][1:]]
            text="\n\n".join(poster_copy.markdown(p) for p in state["pages"])
            path=self.folder/self.run/("review-"+digest(text)[:16]+".md")
            if not path.exists():
                write(path,text)
            state.update(download=self.link(path))

    def topic(self):
        return next(t for t in self.state["topics"] if t["id"]==self.state["code"])

    def store_edit(self,rows,locks,info):
        info["locked"]=locks
        if self.state["prepared"]:
            self.save_draft(self.topic(),rows,None,info=info)
        else:
            self.save_draft(self.topic(),rows[1:],None,rows[0],info)

    def restore_edit(self,direction):
        back = direction=="undo"
        stack = self.undo if back else self.redo
        check(stack,"没有可恢复的版本。")
        path=within(self.folder/slug(stack[-1])/"model.json",self.folder)
        saved=read(path)
        check(saved["topic"]==self.topic(), "只能恢复本选题的版本。")
        history = (self.undo[:-1],self.redo+[self.run]) if back else (self.undo+[self.run],self.redo[:-1])
        info = dict(local=True,note="已撤销上次操作" if back else "已重做上次操作",
                    changes=[],locked=saved.get("locked",[]))
        self.save_draft(saved["topic"],saved["pages"],None,saved.get("cover"),info,
                        history=history,confirmed=saved.get("confirmedRows",[]),
                        restore_run=path.parent,looks=saved.get("looks"))

    def free_copy(self, *, switch=True):
        # Start a separate text project. The template, approvals and original chat stay untouched.
        record = {k:deepcopy(self.state[k]) for k in ("school","source","topics","usage")}
        record.update(chat="chat-"+new_id(),original=self.state.get("original",record["source"]),
                      prepared=False, conversation=self.state.get("conversation",[]))
        tip_key = story.tip_page(self.design["pages"])["key"]
        tip = next(p for p in copydesk.checked(self.copy_folder)["copy"]["pages"] if p["key"]==tip_key)
        keys = self.state["pageKeys"]
        order = [key for key in keys if key not in ("signoff",tip_key)]+[tip_key]
        pages, locks = [], []
        for key in order:
            index = keys.index(key)
            if index+1 in self.state["locked"]:
                locks.append(len(pages)+1)
            page = dict(self.state["pages"][index])
            if key==tip_key:
                page["label"] = poster_copy.PICK
                for lang in ("en","cn"):
                    # The template includes its title, action prompt and CTA in the tip.
                    page[lang] = "\n".join(tip[lang][1:-2])
            pages.append(page)
        check(len(pages)>=2,"模板缺少正文。")
        pages[0]["label"]="封面"
        other=Desk(self.profile,self.root)
        other.enter_chat(record)
        info=dict(local=True,note="从模板另存为自由稿",changes=[],locked=locks)
        other.save_draft(self.topic(),pages[1:],None,pages[0],info)
        if switch:
            self.__dict__.update(other.__dict__)
        return other

    def save_draft(self, topic, rows, usage, cover=None, info=None, *, history=None, confirmed=None,
                   restore_run=None,looks=None):
        editing_now = self.state["step"]==2 and self.run is not None
        if not self.state["prepared"]:
            pick = poster_copy.pick_number(self.state) if editing_now else None
            if pick:
                previous = self.state["pages"][pick-1]
                if history is not None and not any(map(poster_copy.is_pick,rows)):
                    # Keep the dedicated tip when restoring a pre-upgrade body.
                    rows = [*rows,previous]
                elif rows and poster_copy.is_pick(rows[-1]) and "basis" in previous:
                    rows = [*rows[:-1],dict(rows[-1],basis=rows[-1].get("basis",previous["basis"]))]
            if pick or not editing_now or any(map(poster_copy.is_pick,rows)):
                poster_copy.verify(rows)
        if history is None:
            history = (self.undo+[self.run],[]) if editing_now else ([],[])
        if confirmed is None:
            confirmed = editing.confirmed(self.state,([cover] if cover else [])+rows,info or {}) if editing_now else []
        locks = (info or {}).get("locked", self.state.get("locked",[]) if editing_now else [])
        run = self.folder/new_id()
        if self.state["prepared"]:
            brief, design = apply_copy(self.profile, topic, rows, run.name)
            planning.select(brief, topic["id"], run/"selected")
            choice = run/"selected"/topic["id"]/"selected.json"
            draft = copydesk.draft(choice, design)
            write(run/"design.json", design)
            content = copydesk.checked(draft)["copy"]
            self.selection, self.design, self.copy_folder = choice, design, draft
            self.review_text(topic, content, rows, draft/"copy.md")
        else:
            if editing_now:
                previous=self.folder/self.run
                old=self.state["pages"]
                same=not cover or cover["en"]==old[0]["en"] and cover["cn"]==old[0]["cn"]
                if same and not restore_run:
                    cover=self.state.get("baseFront",cover)
                page_editor.inherit(restore_run or previous,run,bool(restore_run) or same)
                if looks is None and not restore_run:
                    looks=page_editor.carry(self.state.get("looks"),old,[cover or old[0],*rows,*old[-2:]],info or {})
            self.text_draft(run, topic, rows, cover)
        model = dict(topic=topic, pages=rows, usage=usage, cover=cover, revisionInfo=info,
                     locked=locks, confirmedRows=confirmed, undo=history[0], redo=history[1],looks=looks)
        write(run/"model.json",model)
        self.load_editor(run,model)
        if usage:
            self.state["usage"].append(usage)
        if self.state.get("chat"):
            snapshot = {k:self.state[k] for k in ("school","source","original","chat","conversation",
                                                 "topics","prepared","usage")}
            snapshot["draftRef"] = dict(folder=run.parent.name,run=run.name)
            self.snapshot(snapshot)

    def text_draft(self, run, topic, rows, cover=None, restore=False):
        request = {"dm_request": "program_contact"}
        pages = [cover or {"label": "封面", "en": topic["cover"], "cn": topic["title"]}, *rows,
                 {"label": "私信", "en": planning.cta(request), "cn": planning.cta(request,"cn")},
                 {"label": "片尾", "en": SIGNOFF, "cn": story.BRAND_CN}]
        path = within(run/"copy.md", run)
        text = "\n\n".join(poster_copy.markdown(p) for p in pages)
        if restore:
            check(path.read_text(encoding="utf-8").strip()==text.strip(),"本地审核稿有改动，请先核对。")
        else:
            write(path,text)
        self.state.update(step=2, code=topic["id"], pages=pages, download=self.link(path))

    def prepare_cover(self):
        draft = self.files[self.state["download"].split("/")[-1]]
        if "baseFront" in self.state:
            self.state["pages"]=[self.state.pop("baseFront"),*self.state["pages"][1:]]
        result=desk_covers.generate(self.state["school"],self.state["pages"][0],draft.parent,self.link)
        self.state.update(step=3, guide=self.cover_guide(draft.parent,result["chosenCover"]), **result)

    def cover_guide(self,run,chosen):
        needs = ["从学校官网或国际教育学院收集不同角度的校门、地标照片，保留来源链接。",
                 "按各页内容准备有辨识度的教学、生活实景。避免重复素材和可辨识的个人特写。",
                 "为实景标注英文场景名，核对校名是否可露出，配置本批素材和排版后再审图。"]
        needs.append("同一页的文字可以搭配多个镜头。根据英文阅读时间和画面变化调节时长，无需为换图拆页。")
        rows=list(self.state["pages"])
        if chosen and chosen.startswith("rev-"):
            selected=read(run/"covers"/slug(chosen)/"cover.json")
            rows[0]=dict(rows[0],en=selected["headline"],cn=selected["translation"])
        pages = [poster_copy.markdown(p,f"{i:02}　") for i,p in enumerate(rows,1)]
        text = "\n\n".join([f"# {self.state['school']} · 文案和选图清单（内部）",
                            "## 待准备的素材", *("- "+n for n in needs), *pages])
        guide = run / ("cover-guide-"+digest(text)[:12]+".md")
        if not guide.exists():
            write(guide,text)
        check(guide.read_text(encoding="utf-8").strip()==text.strip(),"选图清单有改动，请核对。")
        return self.link(guide)

    def confirm(self):
        rec = copydesk.checked(self.copy_folder)
        if not (self.copy_folder/"copy-approval.json").exists():
            copydesk.approve(self.copy_folder, rec["id"])
        copydesk.checked(self.copy_folder, approved=True)
        gates = self.profile["gates"]
        cards,skipped=desk_covers.template_options(self.selection,gates,self.gate_design,self.copy_folder,self.link)
        self.state.update(step=3,coverCards=cards,skippedCovers=skipped)

    def gate_design(self, key):
        gate = next((g for g in self.profile["gates"] if g["key"] == key), None)
        check(gate, "请选择本项目候选图。")
        d = deepcopy(self.design)
        front = d["pages"][0]
        choices = d["visual_review"]["assets"]
        del choices[front["media"][0]]
        front["media"] = [key]
        choices[key] = picture(gate)
        d["visual_review"]["cover_reason"] = gate["reason"]
        return d

    def preview(self, key):
        d = self.gate_design(key)
        d["version"] = "v-" + token_hex(4)
        path = write(self.selection.parent/(d["version"]+".json"), d)
        folder = review.preview(self.selection, path)
        job = review.checked(folder)
        self.show_proof(folder,job,key)

    def show_proof(self,folder,job,key):
        images = {ratio: [dict(name=file.stem, url=self.link(file))
                          for file in sorted((folder/ratio).glob("*.png"),
                                             key=lambda f: (f.stem[:7], len(f.stem), f.stem))]
                  for ratio in RATIOS}
        self.proof = folder
        self.state.update(step=4, proofId=job["id"], images=images, gate=key)

    def render(self):
        if self.state["prepared"]:
            from .production import render
            check(read(self.proof/"job.json")["id"] == self.state["proofId"], "审稿版本不一致。")
            if not (self.proof/"approval.json").exists():
                review.approve(self.proof, self.state["proofId"])
            package = render(self.proof, self.proof.parent/("delivery-"+self.proof.name))
        else:
            from . import desk_movie
            package=desk_movie.render(self.proof,self.state["proofId"],self.state["chosenCover"])
        self.state.update(step=5, package=self.link(package/"MrSu-post.zip"),
                          videos={r:self.link(package/"public"/f"video-{r}.mp4") for r in RATIOS})
