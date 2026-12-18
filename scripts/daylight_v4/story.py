"""Assemble all public materials from the same approved topic and scope."""
import re
import math
from collections import defaultdict
from .base import FPS, SIGNOFF, check, digest, require, slug
from .library import asset
from .planning import LANGUAGES, chosen, cta, fact, normal, school_for

BODY = {"detail", "fees", "requirements", "campus"}
BRAND_CN = "我是 Mr.Su，助你获得最适合你的中国高校录取！"


def clean(s):
    return " ".join(s.replace("*", "").split())


def protect(text, school, *, topic=None):
    # Exempt only the prewritten request for the student's own details by DM.
    # Any other contact mention, link, handle or claim must still pass below.
    if topic and "dm_request" in topic:
        text = text.replace(cta(topic), "DM me.")
    check(not re.search(r"https?://|www\.|@\w|wa\.me|whatsapp|wechat|telegram|t\.me/|"
                        r"guaranteed (?:scholarship|admission)|\b[\w.-]+\.com\b", text, re.I),
          "对外稿含有站外导流或无依据承诺")
    check(not re.search(r"[\u4e00-\u9fff]", text), "英文画面中有中文")
    if not school.get("public"):
        names = [school["id"], school["name"], school.get("en", ""), *school.get("aliases", [])]
        for alias in filter(None, names):
            check(not re.search(r"(?<!\w)" + re.escape(normal(alias)) + r"(?!\w)", normal(text)),
                  f"隐藏校名项目出现了 {alias}")


def pack_majors(majors, media, badge, badge_cn, duration):
    groups = defaultdict(list)
    for row in majors:
        groups[row["lang"]].append(row)
    for lang, items in groups.items():
        cn, en = LANGUAGES[lang]
        groups_count = math.ceil(len(items) / 3)
        for i in range(groups_count):
            # Balance 4 into 2+2 and 7 into 3+2+2, avoiding an isolated last card.
            part = items[math.ceil(i*len(items)/groups_count):math.ceil((i+1)*len(items)/groups_count)]
            title = f"What can I study\nin *{en}?*"
            yield dict(key=f"majors-{lang}-{i+1}", kind="majors", lang=lang, seconds=duration,
                       tag=badge, tag_cn=badge_cn,
                       media=[media[m["key"]] for m in part],
                       en=[title]+[m["en"] for m in part],
                       cn=[f"有哪些专业可以用{cn}读？"]+[m["cn"] for m in part])


def media_groups(page):
    """Keep the copy still. Balance campus collages and rotate single-scene photos in order."""
    media = page["media"]
    if page["kind"] not in BODY | {"tip"} or len(media) <= 1:
        return [media]
    groups = math.ceil(len(media) / 3) if page["kind"] == "campus" else len(media)
    size, extra = divmod(len(media), groups)
    bounds = [i*size + min(i, extra) for i in range(groups+1)]
    return [media[a:b] for a, b in zip(bounds, bounds[1:])]


def views(page):
    """The same exact frame boundaries drive the design proof, playback and QA."""
    groups = media_groups(page)
    minimum = page.get("group_min_frames", [0] * len(groups))
    spare = page["end"] - page["start"] - sum(minimum)
    start = page["start"]
    for i, (media, needed) in enumerate(zip(groups, minimum, strict=True)):
        end = start + needed + (i+1)*spare//len(groups) - i*spare//len(groups)
        yield dict(page, media=media, start=start, end=end, seconds=(end-start)/FPS)
        start = end


def fit_duration(page, sources):
    """Estimate only missing timings. Leave room to see each group and play its clips."""
    groups = media_groups(page)
    if page.get("seconds") is None:
        # Editorial starting point, adjustable during review. Include on-screen numbers.
        words = len(clean(" ".join(page["en"])).split())
        page["seconds"] = max(2.0 * len(groups), math.ceil((.6 + words/3.4)*10)/10)
    frames = page["seconds"] * FPS
    check(math.isfinite(frames) and frames >= 1.6*FPS and abs(frames-round(frames)) < 1e-6,
          f"{page['key']} 时长需覆盖入场、阅读和退场，且能换算为整帧")
    # A long clip on one shot must not stretch all the other photos on this page.
    minimum = [round(1.6 * FPS)] * len(groups)
    for i, group in enumerate(groups):
        for key in group:
            clip = (sources[key] or {}).get("clip")
            if clip:
                minimum[i] = max(minimum[i], math.ceil(round((clip["end"]-clip["start"])*FPS, 6)))
    page["group_min_frames"] = minimum
    page["seconds"] = max(round(frames), sum(minimum)) / FPS


def page_ok(page):
    require(page, "key", "kind", "tag", "tag_cn")
    slug(page["key"])
    kind, en, cn = page["kind"], page["en"], page["cn"]
    if kind == "overview":
        # Title, course summary, label/value pairs, estimate note, private action.
        check(len(en) == len(cn) and len(en) >= 6 and len(en) % 2 == 0,
              "项目总览需有中英文标题、课程简介、成对的费用项目和金额、备注")
        check(all(isinstance(x, str) and clean(x) and x.count("*") % 2 == 0 for x in en+cn),
              "项目总览有空白内容或未配对的强调标记")
        return
    counts = {"cover": (6, 8), "majors": (2, 3, 4), "tip": (5,)}
    check(kind in BODY | set(counts), f"未知模板 {kind}")
    check(len(en) == len(cn) and len(en) in counts.get(kind, (3,)),
          f"{page['key']} 请核对模板字段数量与中英文逐条对应")
    check(all(isinstance(x, str) and clean(x) and x.count("*") % 2 == 0 for x in en+cn),
          f"{page['key']} 文案不完整或强调标记不成对")
    media = page["media"]
    check(isinstance(media, list) and media and (kind != "majors" or len(media) == len(en)-1)
          and (kind != "cover" or len(media) == 1),
          f"{page['key']} 缺少实景或素材数量不符")


def tip_page(pages):
    return next(page for page in pages if page["kind"] == "tip")


def caption(story, design):
    front, tip = story[0], tip_page(story)
    en = front["en"]
    program = [f"Taught in {LANGUAGES[p['lang']][1]}\n" +
               "\n".join("• "+name for name in p["en"][1:]) for p in story if p["kind"] == "majors"]
    intro = clean(en[0])
    terms = f"{clean(en[1])} {clean(en[2])} · {clean(en[3])}"
    notes = [f"{clean(en[i])}\n{clean(en[i+1])}" for i in range(4, len(en), 2)]
    end = clean(tip["en"][-1])
    tags = design["tags"]
    check(tags and all(re.fullmatch(r"#[A-Za-z][A-Za-z0-9_]*", t) for t in tags), "请核对英文话题标签")
    def build(parts):
        return "\n\n".join([intro, *program, terms, *parts, end, " ".join(tags)])
    def sentence(s):
        line = clean(s)
        return line if line.endswith((".", "!", "?")) else line+"."
    more = [" ".join(map(sentence, p["en"])) for p in story if p["kind"] in BODY]
    full = design.get("full_copy") or more + [clean(tip["en"][1])]
    short = design.get("short_copy") or notes
    check(all(isinstance(parts, list) and all(isinstance(x, str) for x in parts)
              for parts in (full, short)), "发布文案按段落填写")
    return {"short": build(short), "full": build(full)}


def assemble(selection, design):
    b, code, p, topic, majors = chosen(selection)
    school = school_for(b, topic)
    version = slug(design["version"])
    front, *middle, tip = design["pages"]
    check(front["kind"] == "cover" and tip["kind"] == "tip" and
          all(d["kind"] in BODY for d in middle), "顺序需为封面、可选正文、Mr.Su 私信页")
    check(len(tip["en"]) == len(tip["cn"]) == 2, "推荐页填写理由和行动问句")
    degree = p["type"] == "degree"
    if degree:
        check(set(design.get("major_media", {})) == {m["key"] for m in majors},
              "专业配图需与本批已选专业一一对应")
    else:
        check(not majors and not design.get("major_media"), "语言班不套用学历专业")
    pages = []
    for page in design["pages"]:
        item = dict(page)
        if page is front:
            for lang, key in [("en", "cover"), ("cn", "cover_cn")]:
                item[lang] = [topic[key].replace("{count}", str(len(majors)))] + page[lang]
            count = re.search(r"\b(\d+)\s+(?:[\w-]+\s+){0,3}(?:majors?|programs?|options?)\b", clean(item["en"][0]), re.I)
            if count and degree:
                check(int(count[1]) == len(majors), "封面专业数量与本批名单不符")
            if degree:
                title = clean(item["en"][0])
                for lang, (_, name) in LANGUAGES.items():
                    if re.search(rf"\b(?:in {name}|{name}[- ]taught)\b", title, re.I):
                        check(all(m["lang"]==lang for m in majors), "封面授课语言与本批名单不符")
        if page is tip:
            item["en"] = ["Mr.Su’s take", topic["tip"], *tip["en"], cta(topic)]
            item["cn"] = ["Mr.Su 的看法", topic["tip_cn"], *tip["cn"], cta(topic, "cn")]
        pages.append(item)
        if page is front and degree:
            pages.extend(pack_majors(majors, design["major_media"], front["tag"], front["tag_cn"],
                                     design.get("major_seconds")))
    if "overview" in design:
        data = design["overview"]
        check(isinstance(data, dict) and all(isinstance(data.get(k), list) and data[k]
                                            for k in ("en", "cn", "facts")), "请补充项目总览及其招生依据")
        check(not data.get("media"), "项目总览使用静态清单，无需配图")
        require(data, "tag", "tag_cn")
        pages.append(dict(key="overview", kind="overview", media=[], seconds=data.get("seconds", 8),
                          tag=data["tag"], tag_cn=data["tag_cn"], facts=data["facts"],
                          purpose="课程和各项费用合起来是多少？", visual="完整费用清单同屏，方便截图保存。",
                          en=[*data["en"], cta(topic)], cn=[*data["cn"], cta(topic, "cn")]))
    sources = {}
    for page in pages:
        page_ok(page)
        for name in page["media"]:
            sources[name] = asset(school, name, page["kind"] == "cover")
        fit_duration(page, sources)
    pages.append(dict(kind="brand", key="signoff", seconds=3.6, media=[], tag="", tag_cn="",
                      en=[SIGNOFF], cn=[BRAND_CN]))
    check(len({x["key"] for x in pages}) == len(pages), "页面 key 不可重复")
    frame = 0
    for page in pages:
        page["start"] = frame
        frame += round(page["seconds"]*FPS)
        page["end"] = frame
    captions = caption(pages, design)
    declared = set(topic.get("uses", p["facts"]))
    mentioned = set()
    for page in pages:
        mentioned.update(page.get("facts", []))
    check(mentioned == declared, f"选题与分镜的招生依据不一致 {sorted(declared ^ mentioned)}")
    evidence = " ".join(fact(p["facts"][k])[1] for k in declared)
    text = "\n".join([*(clean(" ".join([v["tag"], *v["en"]])) for v in pages),
                      *captions.values()])
    protect(text, school, topic=topic)
    for key in declared:
        row = p["facts"][key]
        for phrase in row.get("must_show", []):
            check(any(normal(phrase) in normal(clean(" ".join(page["en"])))
                      for page in pages if key in page.get("facts", [])),
                  f"缺少必要限定 {key} · {phrase}")
        for phrase in row.get("forbid", []):
            check(normal(phrase) not in normal(text), f"与已核对信息冲突 {key} · {phrase}")
    # Amounts, dates and scores must have an adopted source. Ignore list counts.
    def numbers(s):
        return set(re.findall(r"(?<!\d)\d+(?:\.\d+)?", s.replace(",", "")))
    allowed = numbers(evidence + " " + str(p.get("intake", "")))
    if "overview" in design:
        overview = pages[-2]
        basis = " ".join(fact(p["facts"][k])[1] for k in overview["facts"])
        amounts = numbers(" ".join(overview["en"][2:-1]))
        check(amounts <= numbers(basis), f"项目总览含缺少对应依据的数字 {sorted(amounts - numbers(basis))}")
    if degree:
        # A count of majors must never double as evidence for a fee or score.
        text = re.sub(rf"\b{len(majors)}(?=\s+(?:[\w-]+\s+){{0,3}}(?:majors?|programs?|options?)\b)", "", text, flags=re.I)
    for n, word in [(1, "首年|第一年"), (2, "次年|第二年")]:
        if re.search(word, evidence):
            text = re.sub(rf"\byear\s+{n}\b", "", text, flags=re.I)
    extra = numbers(text) - allowed
    check(not extra, f"以下数字未出现在已采用的招生信息中 {sorted(extra)}")
    return dict(id=f"{school['id']}-{slug(design['batch'])}-{code}-{version}", code=code,
                school=school, version=version, batch=design["batch"], project=topic["project"],
                topic=topic, opinion=b.get("opinion", ""), facts=p["facts"], majors=majors,
                intake=p.get("intake", ""), catalog_source=p.get("catalog_source", ""),
                selection=digest([code, b]), pages=pages, total_frames=frame,
                captions=captions, sources=sources)


def changes(new, old):
    if not old:
        return []
    check(all(new[k] == old[k] for k in ("code", "project", "batch")) and
          new["school"]["id"] == old["school"]["id"], "只能对照同一学校、批次及选题")
    check(new["version"] != old["version"], "修订需使用新版本号")
    existing = {p["key"]: (n, p) for n, p in enumerate(old["pages"], 1)}
    result = []
    for n, p in enumerate(new["pages"], 1):
        label = f"第 {n} 页"
        if p["key"] not in existing:
            result.append(f"{label} 新增 · {p['cn'][0]}")
            continue
        before, q = existing.pop(p["key"])
        keys = [("en","英文"),("cn","中文对照"),("tag","页签"),("tag_cn","页签译文"),
                ("kind","版式"),("seconds","停留时间")]
        edits = [what for key, what in keys if q[key] != p[key]]
        if [old["sources"][k] for k in q["media"]] != [new["sources"][k] for k in p["media"]]:
            edits.append("实景素材")
        if edits:
            result.append(f"{label}（原第 {before} 页） · {'、'.join(edits)}已更新")
        elif before != n:
            result.append(f"{label} 沿用原第 {before} 页")
    result.extend(f"删除原第 {n} 页 · {p['cn'][0]}" for n, p in existing.values())
    for field, name in (("captions","发布文案"),("facts","招生依据"),("majors","专业范围"),
                        ("brand","品牌文件"), ("template","模板"), ("school","校名设置"),
                        ("intake","入学季"), ("topic","选题"), ("catalog_source","简章来源")):
        if old.get(field) != new.get(field):
            result.append(name+"已更新")
    return result or ["逐页内容与上一版一致"]
