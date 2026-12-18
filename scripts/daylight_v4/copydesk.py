"""Bilingual copy and approval records for Daylight posters."""
from copy import deepcopy
import re

from .base import FPS, check, digest, fresh, read, require, sha, slug, write
from .library import PLANNED_SHOT
from .planning import chosen
from .story import assemble, clean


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


def identity(selection, data):
    check(data.get("mode", "poster") == "poster", "本分支只支持动态海报，请使用 poster 文案")
    rec = read(selection)
    version = slug(data.get("copy_version", "c1"))
    batch = slug(data["batch"])
    code = slug(rec["code"])
    sid = slug(rec["brief"]["school"]["id"])
    return f"{sid}-{batch}-{code}-poster-{version}", selection.parent / f"poster-{version}"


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


def draft(selection, data):
    name, folder = identity(selection, data)
    lines, copy = poster_draft(selection, data)
    record = dict(id=name, mode="poster", selection=read(selection)["selection"], copy=copy)
    with fresh(folder) as tmp:
        write(tmp/"copy.md", "\n".join([f"# 动态海报文案 · {name}", "", *lines,
              "请确认这版文字或指出要改的段落。本次只审文案。"]))
        record["files"] = {p.name: sha(p) for p in tmp.iterdir()}
        write(tmp/"record.json", record)
        write(tmp/"copy.sha256", digest(record))
    return folder


def checked(folder, *, approved=False):
    check((folder/"record.json").is_file(), "请先生成纯文字稿，交给用户确认")
    record = read(folder/"record.json")
    check(record.get("mode") == "poster", "请使用动态海报文案记录")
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
    name, folder = identity(selection, data)
    rec = checked(folder, approved=True)
    check(rec["id"] == name and read(selection)["selection"] == rec["selection"], "选题或批次与确认稿不符")
    text = poster_text(poster_job(selection, data, draft=True))
    check(rec["copy"] == text, "文案发生变化，请用新的 copy_version 重新确认文案")
    job = poster_job(selection, data, draft=False)
    check(poster_text(job) == text, "画面文案与确认稿不符")
    job["approved_copy"] = {"id": name, "digest": digest(rec)}
    return job
