"""Compare assistant-extracted facts. Different sources keep their original scope."""
import re
import unicodedata
from .base import check, digest, fresh, pairs, read, require, slug, write

LANGUAGES = {"en": ("英语", "English"), "zh": ("汉语", "Chinese")}
WEIGHTS = {"benefit": 25, "difference": 20, "evidence": 20,
           "concerns": 15, "insight": 10, "dm": 10}


def readiness(topic):
    """Apply the editor's rubric. Never infer enrollment facts or quality from word counts."""
    data = topic.get("assessment")
    if not data:
        return "缺少访谈后的内部评估，请先梳理已有卖点和学生顾虑"
    check(isinstance(data, dict), "请按六个维度评估选题")
    for key, limit in WEIGHTS.items():
        check(type(data.get(key)) is int and 0 <= data[key] <= limit,
              f"内部评估 {key} 应为 0 至 {limit} 的整数")
    total = sum(data[k] for k in WEIGHTS)
    if total >= 80:
        return ""
    require(data, "gap", "question")
    advice = "暂缓制作，建议换角度" if total < 60 else "需要补充信息"
    return f"{advice}。{data['gap']} {data['question']}"


def normal(x):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(x))).strip().casefold()


def fact(row):
    require(row, "label")
    bd, official, final = [str(row.get(k, "")).strip() for k in ("bd", "official", "confirmed")]
    if official:
        require(row, "source")
    if final:
        return "已确认", final
    if row.get("question") or (bd and official and normal(bd) != normal(official)):
        return "待确认", row.get("question") or "两份资料不同，请确定本批适用范围"
    if official:
        return "已核对", official
    if bd:
        return "BD", bd
    return "待确认", "缺少依据"


def major_status(row, project):
    require(row, "cn", "en", "lang")
    check(row["lang"] in LANGUAGES, f"请核对授课语言 {row['lang']}")
    keys = ("cn", "en", "lang")
    match = any(all(normal(row[k]) == normal(c.get(k, "")) for k in keys)
                for c in project.get("catalog", []))
    if match:
        return "已核对"
    if row.get("confirmed"):
        return "本批已确认"
    if row.get("bd_only") and not project.get("catalog"):
        return "BD"
    return "待确认"


def school_for(brief, topic):
    school = brief["school"]
    project = brief["projects"][topic["project"]]
    public = topic.get("public", project.get("public", school.get("public", False)))
    check(type(public) is bool, "请明确校名可见性")
    return {**school, "public": public}


def review_item(brief, code):
    topic = brief["topics"][code]
    p = brief["projects"][topic["project"]]
    ids = topic.get("uses", list(p["facts"]))
    check(ids and set(ids)<=p["facts"].keys(), f"{code} 缺少本项目招生依据")
    conflicts = []
    for key in ids:
        row = p["facts"][key]
        status, detail = fact(row)
        if status == "待确认":
            conflicts.append(f"{row['label']}待确认。{detail}")
    issue = readiness(topic)
    if issue:
        conflicts.append(issue)
    selected = topic.get("majors", list(p.get("majors", {})))
    check(len(selected) == len(set(selected)), f"{code} 选了重复的专业编号")
    majors = [dict(p["majors"][k], key=slug(k)) for k in selected]
    if p["type"] == "degree" and not majors:
        conflicts.append("本批专业名单")
    for m in majors:
        if major_status(m, p) == "待确认":
            conflicts.append(m["en"] + " 的名称或授课语言")
    check(len({(normal(m["en"]), m["lang"]) for m in majors}) == len(majors),
          f"{code} 同一授课语言下专业重复")
    return p, topic, majors, conflicts


def validate(brief):
    school = brief["school"]
    require(school, "id", "name", "city")
    slug(school["id"])
    check("S" in brief["topics"], "缺少主推方案 S")
    check(type(school.get("public", False)) is bool, "public 必须为布尔值")
    for k, p in pairs(brief["projects"]):
        require(p, "label")
        check(p["type"] in ("degree", "course"), f"不支持的项目类型 {k}")
        check(p["facts"], f"请先核对 {k} 的项目信息")
        for _, row in pairs(p["facts"]):
            fact(row)
        if p.get("catalog"):
            require(p, "catalog_source")
        for _, m in pairs(p.get("majors", {})):
            major_status(m, p)
    for code, t in pairs(brief["topics"]):
        check(re.fullmatch(r"[A-Z][A-Z0-9]*", code), f"选题编号请用大写英文 {code}")
        require(t, "project")
        check(t["project"] in brief["projects"], f"{code} 项目不存在")
        school_for(brief, t)
        if review_item(brief, code)[3]:
            continue  # No need to invent a cover, recommendation or CTA to request missing facts.
        require(t, "pitch", "why", "cover", "cover_cn", "story", "tip",
                "tip_cn", "angle", "student_question")
        check(isinstance(t["student_question"], str), f"{code} 学生问题请用一句话表达")
        if "cover_benefit" in t:
            benefit = t["cover_benefit"]
            check(isinstance(benefit, dict) and all(isinstance(benefit.get(k), str) and benefit[k].strip()
                                                    for k in ("en", "cn")),
                  f"{code} 请补齐封面卖点的英文和中文对照")
        cta(t)


PROGRAM_DM_LINES = ("DM me your program of interest", "and your WeChat ID or WhatsApp number.")
DM_REQUESTS = {
    "program_contact": (" ".join(PROGRAM_DM_LINES),
                        "请私信发我你感兴趣的项目，以及你的微信号或 WhatsApp 号码。"),
    "whatsapp": ("DM me your WhatsApp number.", "请私信发我你的 WhatsApp 号码。"),
    "major": ("DM me your intended major.", "请私信告诉我你想申请的专业。"),
}


def cta(t, lang="en"):
    """Use one private action across the topic, images and captions."""
    if "dm_request" in t:
        check("keyword" not in t, "私信内容和旧版口令只选一种")
        mode = t["dm_request"]
        check(isinstance(mode, str) and mode in DM_REQUESTS, "请核对私信内容 dm_request")
        return DM_REQUESTS[mode][0 if lang == "en" else 1]
    # Reproduce older keyword campaigns without changing their approved wording.
    word = t.get("keyword")
    check(isinstance(word, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,22}", word),
          "请指定私信内容 dm_request 或已有的站内私信关键词")
    return f'DM me “{word}”' if lang == "en" else f"站内私信我「{word}」"


def cell(text):
    return str(text or "—").replace("|", r"\|").replace("\n", " ")


def cover_line(topic, count, lang):
    """Show the title and any separate offer together on the first-round card."""
    title = topic["cover" if lang == "en" else "cover_cn"]
    benefit = topic.get("cover_benefit", {}).get(lang)
    line = " · ".join(filter(None, (title, benefit)))
    return " ".join(line.replace("{count}", str(count)).replace("*", "").split())


def plan(brief):
    validate(brief)
    s, topics = brief["school"], brief["topics"]
    order = ["S", *[c for c in topics if c != "S"]]
    items = {c: review_item(brief, c) for c in order}
    ready = [c for c in order if not items[c][3]]
    alerts = [f"- {c}　{'、'.join(items[c][3])}" for c in order if c not in ready]
    if not ready:
        return "\n".join([f"# {s['name']} · BD 访谈", "",
                          "目前的信息还不足以策划一条有竞争力的招生视频。", "", *alerts])
    rows = [f"# {s['name']} · 选题确认", ""]
    if "S" in ready:
        rows.extend(["**主推 S**　" + topics["S"]["pitch"], "", topics["S"]["why"], ""])
    rows.extend(["**Mr.Su 原话**　" + (brief.get("opinion") or "未提供，以下推荐语为拟稿"), "",
                 f"城市　{s['city']}　｜　默认{'可公开校名' if s.get('public') else '隐藏校名'}", ""])
    intro_end = len(rows)
    for name, p in brief["projects"].items():
        rows.extend([f"## {p['label']} · {p.get('intake') or '入学季未指定'}", "",
                     "| 事项 | BD | 公开资料 | 状态 | 采用内容或疑点 |",
                     "|---|---|---|---|---|"])
        for f in p["facts"].values():
            state, final = fact(f)
            src = f" [来源]({f['source']})" if f.get("source") else ""
            rows.append(f"| {cell(f['label'])} | {cell(f.get('bd'))} | {cell(f.get('official'))}{src} | "
                        f"{state} | {cell(final)} |")
        rows.append("")
        if p["type"] == "degree":
            rows.extend(["| 本批专业 | 英文名 | 授课语言 | 来源核对 | 适用条件 |",
                         "|---|---|---|---|---|"])
            for m in p.get("majors", {}).values():
                rows.append(f"| {cell(m['cn'])} | {cell(m['en'])} | {LANGUAGES[m['lang']][0]} | "
                            f"{major_status(m,p)} | {cell(m.get('note'))} |")
            if p.get("catalog"):
                rows.extend(["", f"[校方目录]({p['catalog_source']}) 仅供对照。校方名单不自动进入本批推广。"])
            rows.append("")
    rows.extend(["## 选题总览", "", "| 编号 | 项目 | 角度 | 推荐理由 |", "|---|---|---|---|"])
    cards = []
    for code in ready:
        p, t, majors, _ = items[code]
        rows.append(f"| {'★ ' if code=='S' else ''}{code} | {cell(p['label'])} | {cell(t['angle'])} | {cell(t['why'])} |")
        title, title_cn = (cover_line(t, len(majors), lang) for lang in ("en", "cn"))
        visibility = "公开校名" if school_for(brief,t)["public"] else "隐藏校名"
        subjects = "、".join(m["cn"]+"（"+LANGUAGES[m["lang"]][0]+"）" for m in majors)
        scope = f"{p['label']} · {visibility}" + (f" · {subjects}" if subjects else "")
        cards.extend([f"### {code}　{t['angle']}", "", t["pitch"], ""])
        if t.get("student_question"):
            cards.append(f"- 学生关心　{t['student_question']}")
        cards.extend([f"- 推广范围　{scope}",
                      f"- 英文封面　**{title}**　{title_cn}",
                      f"- 顺序与拟用实景　{t['story']}",
                      f"- 预计时长　{t.get('duration', '按页数与可读性调整')}",
                      f"- Mr.Su 拟用推荐语　{t['tip']}　{t['tip_cn']}",
                      f"- 站内私信　{cta(t)}", ""])
    return "\n".join(rows[:intro_end] + (["**待补充的选题**", *alerts, ""] if alerts else []) +
                     rows[intro_end:] + [""] + cards +
                     ["回复选题编号。选定后先审中英文文案，文案通过再做设计，完整设计通过再出片。"])


def choose(brief, codes):
    validate(brief)
    raw = codes.strip().strip("。！!")
    if raw in ("按你的推荐做", "按推荐做", "推荐", "按你的推荐", "按推荐"):
        return ["S"]
    if raw in ("全部做", "全部", "all"):
        ready = [c for c in brief["topics"] if not review_item(brief, c)[3]]
        check(ready, "没有可选题目，请先补充 BD 访谈或核对招生信息")
        return ready
    selected = re.split(r"[,，、\s]+", raw.removeprefix("做").strip().upper())
    check(all(k in brief["topics"] for k in selected), "请按已选编号执行，例如 S,A")
    return list(dict.fromkeys(selected))


def select(brief, codes, folder):
    """Record exactly the requested topics. A disputed topic need not block its siblings."""
    ids = choose(brief, codes)
    with fresh(folder) as tmp:
        for code in ids:
            _, _, _, issues = review_item(brief, code)
            record = {"code": code, "brief": brief, "issues": issues,
                      "selection": digest([code, brief])}
            write(tmp / code / "selected.json", record)
    return ids


def chosen(path):
    rec = read(path)
    b, code = rec["brief"], rec["code"]
    check(rec["selection"] == digest([code, b]), "已选内容被改动，请在新目录记录最新的用户决定")
    validate(b)
    p, t, majors, conflicts = review_item(b, code)
    check(not conflicts, "该选题仍需确认 " + "、".join(conflicts))
    return b, code, p, t, majors
