"""Text-only decisions for Daylight posters and Mr.Su narration. No rendering or speech calls."""
from copy import deepcopy
from pathlib import Path
import re

from .base import FPS, check, digest, fresh, read, require, sha, slug, write
from .library import PLANNED_SHOT
from .planning import chosen, cta, fact, normal, school_for
from .story import assemble, clean, protect


def merge_major_into_cover(job):
    """Keep the verified program in captions, but don't spend a second slide repeating it."""
    pages = job["pages"]
    front, card = pages[:2]
    check(len(job["majors"]) == 1 and card["kind"] == "majors" and len(card["en"]) == 2,
          "只有单专业学历选题可以把专业页合入首帧")
    title = clean(" ".join(front["en"])).casefold()
    name = card["en"][1].casefold()
    # A heading can carry the acronym while the full program name sits in the footer.
    terms = [s.strip() for s in re.split(r"[()]", name) if s.strip()]
    check(all(re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", title) for s in terms),
          "请在首帧写清本批专业全名及简称")
    language = {"en": "english", "zh": "chinese"}[card["lang"]]
    check(re.search(rf"\b(in {language}|{language}[- ]taught)\b", title),
          "请在首帧写清专业授课语言")
    duration = card["end"] - card["start"]
    del pages[1]
    for page in pages[1:]:
        page["start"] -= duration
        page["end"] -= duration
    job["total_frames"] -= duration
    for key in card["media"]:
        if not any(key in p["media"] for p in pages):
            job["sources"].pop(key, None)


def identity(selection, data, mode):
    rec = read(selection)
    version = slug(data.get("copy_version", "c1"))
    batch = slug(data["batch"])
    code = slug(rec["code"])
    sid = slug(rec["brief"]["school"]["id"])
    return f"{sid}-{batch}-{code}-{mode}-{version}", selection.parent / f"{mode}-{version}"


def poster_job(selection, data, *, draft):
    design = deepcopy(data)
    if draft:
        majors = chosen(selection)[-1]
        design["version"] = slug(design.get("copy_version", "c1"))
        design["major_media"] = {m["key"]: PLANNED_SHOT for m in majors}
        for page in design["pages"]:
            # Copy review does not prescribe how many real photos will illustrate a point.
            page["media"] = [PLANNED_SHOT] * max(1, len(page.get("media", [])))
    job = assemble(selection, design)
    if design.get("major_on_cover") is True:
        merge_major_into_cover(job)
    return job


def poster_text(job):
    # Approve the words that actually reach the video, including generated
    # major lists, signoff and captions. Reflow and new photos don't change them.
    pages = []
    for p in job["pages"]:
        pages.append(dict(key=p["key"], kind=p["kind"], tag=clean(p["tag"]), tag_cn=clean(p["tag_cn"]),
                          en=list(map(clean, p["en"])), cn=list(map(clean, p["cn"]))))
    return dict(pages=pages, captions=job["captions"])


def intro(topic):
    return [f"**主卖点**　{topic['pitch']}", f"**学生关心**　{topic['student_question']}",
            f"**推荐理由**　{topic['why']}", ""]


def poster_draft(selection, data):
    job = poster_job(selection, data, draft=True)
    lines = intro(job["topic"])
    lines.extend([f"预计 {job['total_frames']/FPS:g} 秒，以下仅为文字与拟用画面。", ""])
    for i, p in enumerate(job["pages"], 1):
        if p["kind"] == "majors":
            purpose, visual = clean(p["cn"][0]), "按授课语言对照各专业的课堂与实训"
        elif p["kind"] == "brand":
            purpose, visual = "品牌片尾", "固定真人片尾与字标"
        else:
            require(p, "purpose", "visual")
            purpose, visual = p["purpose"], p["visual"]
        lines += [f"## {i:02}　{purpose}（{p['seconds']:g} 秒）", "", f"拟用画面　{visual}", ""]
        if p["kind"] == "tip":
            lines += ["**Mr.Su’s Insights · 个人建议与私信**", ""]
        for en, cn in [(p["tag"], p["tag_cn"]), *zip(p["en"], p["cn"], strict=True)]:
            if en:
                lines += [f"**{clean(en)}**　{clean(cn)}", ""]
    for key, label in (("short", "短版"), ("full", "完整版")):
        lines += [f"## 英文发布文案 · {label}", "", job["captions"][key], ""]
    return lines, poster_text(job)


def speech_lines(plan):
    beats = plan.get("beats")
    check(isinstance(beats, list) and beats, "缺少口播内容")
    for row in beats:
        check(isinstance(row.get("text"), str) and row["text"].strip(), "缺少英文口播")
    return [row["text"] for row in beats]


def check_cta(text, keyword):
    call = r"(?i:\b(?:DM|message|send|direct message)\b)[^.!?]{0,48}(?<!\w)"
    check(re.search(call + re.escape(keyword) + r"(?!\w)", text),
          "请在口播中明确引导站内私信已选的关键词")


def speech_draft(selection, data):
    brief, _, project, topic, _ = chosen(selection)
    words = speech_lines(data)
    beats = data["beats"]
    for row in beats:
        require(row, "cn")
        check(isinstance(row.get("bd", []), list), "口播依据请按编号列成数组")
    used = set(topic.get("uses", project["facts"]))
    mentioned = {k for row in beats for k in row.get("bd", [])}
    check(mentioned == used, f"口播与选题的招生依据不一致 {sorted(mentioned ^ used)}")
    text = "\n".join(words)
    protect(text, school_for(brief, topic), topic=topic)
    if "dm_request" in topic:
        check(cta(topic) in text, "请在口播中使用所选私信引导")
    else:
        check_cta(text, topic["keyword"])
    evidence = []
    for key in used:
        field = project["facts"][key]
        evidence.append(fact(field)[1])
        related = normal(" ".join(r["text"] for r in beats if key in r.get("bd", [])))
        for phrase in field.get("must_show", []):
            check(normal(phrase) in related, f"口播缺少必要限定 {key} · {phrase}")
        for phrase in field.get("forbid", []):
            check(normal(phrase) not in normal(text), f"口播与已核对信息冲突 {key} · {phrase}")

    def numbers(s):
        return set(re.findall(r"\d+(?:\.\d+)?", s.replace(",", "")))

    extra = numbers(text) - numbers(" ".join(evidence + [project.get("intake") or ""]))
    check(not extra, f"请核对口播中的数字 {sorted(extra)}")
    lines = intro(topic)
    count = len(text.split())
    lines += [f"英文约 {count} 词，按每分钟 140 词估计 {round(count*60/140)} 秒。以实际试读为准。", "",
              "## 英文提词稿", "", "\n\n".join(words), "", "## 中文对照", ""]
    for i, row in enumerate(beats, 1):
        lines += [f"**{i:02}**　{row['cn']}", ""]
    lines += ["## 讲述顺序与画面建议", "", data.get("delivery") or topic["story"], "",
              f"站内私信　{cta(topic)}", ""]
    return lines, dict(speech=words)


def draft(selection, data):
    mode = data.get("mode", "poster")
    check(mode in ("poster", "speech"), "请选择 poster 或 speech")
    name, folder = identity(selection, data, mode)
    lines, copy = (speech_draft if mode == "speech" else poster_draft)(selection, data)
    title = "口播稿" if mode == "speech" else "动态海报文案"
    record = dict(id=name, mode=mode, selection=read(selection)["selection"], copy=copy)
    with fresh(folder) as tmp:
        write(tmp/"copy.md", "\n".join([f"# {title} · {name}", "", *lines,
              "请确认这版文字或指出要改的段落。本次只审文案。"]))
        if mode == "speech":
            write(tmp/"speech.txt", "\n".join(copy["speech"]))
        record["files"] = {p.name: sha(p) for p in tmp.iterdir()}
        write(tmp/"record.json", record)
        write(tmp/"copy.sha256", digest(record))
    return folder


def checked(folder, *, approved=False):
    check((folder/"record.json").is_file(), "请先生成纯文字稿，交给用户确认")
    record = read(folder/"record.json")
    check((folder/"copy.sha256").read_text("utf-8").strip() == digest(record),
          "文案记录已改动，请创建新版本")
    for name, value in record["files"].items():
        check(sha(folder/name) == value, "展示过的文案已修改，请在新版本重新确认")
    if approved:
        path = folder/"copy-approval.json"
        check(path.is_file(), "等待用户确认这版文案。选题通过不能开始制作")
        check(read(path) == {"id": record["id"], "approved": digest(record)}, "文案与确认记录不符")
    return record


def approve(folder, exact_id):
    record = checked(folder)
    check(record["id"] == exact_id, f"文案版本不符，本稿编号为 {record['id']}")
    write(folder/"copy-approval.json", dict(id=exact_id, approved=digest(record)))
    return exact_id


def approved_design(selection, data):
    check(data.get("mode", "poster") == "poster", "静态设计需要海报文案")
    name, folder = identity(selection, data, "poster")
    rec = checked(folder, approved=True)
    check(rec["id"] == name and rec["mode"] == "poster" and
          read(selection)["selection"] == rec["selection"], "选题或批次与确认稿不符")
    text = poster_text(poster_job(selection, data, draft=True))
    check(rec["copy"] == text, "文案发生变化，请用新的 copy_version 重新确认文案")
    job = poster_job(selection, data, draft=False)
    check(poster_text(job) == text, "画面文案与确认稿不符")
    job["approved_copy"] = {"id": name, "digest": digest(rec)}
    return job


def approved_speech(plan, base):
    require(plan, "copy_folder")
    rec = checked(Path(base)/plan["copy_folder"], approved=True)
    # Editing may split an approved paragraph into shorter timed shots.
    spoken = " ".join(speech_lines(plan))
    check(rec["mode"] == "speech" and " ".join(rec["copy"]["speech"]).split() == spoken.split(),
          "请使用已确认的英文口播原文和句序")
    if "keyword" in plan:
        check_cta(spoken, plan["keyword"])
    if "dm_request" in plan:
        check(cta(plan) in spoken, "请核对口播稿中的私信引导")
    return rec["id"]
