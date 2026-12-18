"""Immutable, bilingual proof sheets with page-level changes and a separate approval record."""
from html import escape as esc
import re
import shutil
from .base import HERE, RATIOS, FPS, check, digest, fresh, read, sha, write
from .layout import WEB, COVERS, LABEL_SCRIPT, composition, logo_for, open_page, posters, web
from .library import browser, brand, brand_hashes, asset
from .planning import fact
from .story import changes, clean, views
from .copydesk import approved_design, merge_major_into_cover
from . import visual_check


def template_stamp(job=None):
    paths = [*WEB.glob("*"), *(HERE/f for f in ("icons.py","story.py","production.py"))]
    hashes = {p.name:sha(p) for p in paths if p.is_file()}
    # Existing proofs name the byte-identical original renderer "layout.py".
    hashes["layout.py"] = sha(HERE/"classic_layout.py")
    if job and any("label_en" in item for item in job.get("visual_review", {}).get("assets", {}).values()):
        hashes["scene_label.js"] = sha(LABEL_SCRIPT)
        hashes["labeled_layout"] = sha(HERE/"layout.py")
    theme = composition(job["pages"][0]) if job and job.get("pages") else None
    if theme:
        hashes["cover_layout"] = sha(HERE/"cover_layout.py")
        if job["pages"][0].get("fit_heading"):
            hashes["fit_heading"] = sha(HERE/"photo_layout.py")
        if theme == "blue_award":
            hashes["award_layout"] = sha(HERE/"layout.py")
            for source in ("blue_award.css", "blue_award.js"):
                hashes["covers/"+source] = sha(COVERS/source)
        hashes["cover_logo"] = sha(logo_for(theme))
        for source in ("cover.css","check.js"):
            hashes["covers/"+source] = sha(COVERS/source)
    return digest(hashes)


def still(folder, r, n, poster=False, *, part=1):
    suffix = f"-{part:02d}" if part > 1 else ""
    return folder / r / f"{'poster' if poster else 'page'}-{n:02d}{suffix}.png"


def clock(p):
    return f"{p['start']/FPS:g} – {p['end']/FPS:g} s"


def thumbnail_check(job, poster_count):
    """Display the actual proof at phone feed scale, only in the internal review."""
    front, topic = job["pages"][0], job["topic"]
    rows = ['<h3 id="thumbnails" style="scroll-margin-top:90px">手机缩略图检查</h3>']
    if topic.get("student_question"):
        rows.append(f'<p>学生关心　{esc(topic["student_question"])}</p>')
    rows.append('<p>每张宽 112 像素。能一眼看出项目和好处吗？</p>'
                '<div style="display:flex;flex-wrap:wrap;gap:14px;margin-top:14px">')
    for i in range(poster_count + 1):
        page = len(job["pages"]) + i if i else 1
        label = f"海报 {i}" if i else "首帧"
        name = f"poster-{i:02d}" if i else "page-01"
        for r in RATIOS:
            caption = f"{label} · {r.replace('x', ':')}"
            rows.append(f'<a href="#f{page}" style="width:112px"><img style="border-radius:5px" src="{r}/{name}.png" '
                        f'alt="{caption}"><small>{caption}</small></a>')
    rows.append('</div>')
    if topic.get("cover_benefit"):
        rows.append(f'<p>选题时主推　{esc(clean(topic["cover_benefit"]["en"]))}</p>')
    copy = clean(" ".join([front["tag"], *front["en"]])).casefold()
    if "scholarship" in copy:
        if front.get("composition") == "blue_award" and front["en"][2].strip().casefold() != "*scholarship*":
            rows.append('<p>建议将 Scholarship 单独放大到接近金额的宽度，资助周期另排一行。</p>')
        else:
            rows.append('<p>能同时读清金额和 Scholarship 吗？请核对资助周期，避免误读为学费。</p>')
    if "for selected applicants" in copy:
        rows.append('<p>建议将 “For selected applicants” 移至正文，首帧和海报保留影响金额含义的限定。</p>')
    return "".join(rows)


def sheet(folder, job, delta):
    name = esc(job["school"]["name"])
    title = esc(job["id"])
    pages = job["pages"]
    duration = job["total_frames"]/FPS
    groups = posters(job)
    css = web("review.css").replace("MANROPE",brand()["font"].as_uri())
    shutil.copyfile(brand()["logo"], folder/"mark.png")
    links = "".join(f'<a href="#f{n}">{n:02}</a>' for n in range(1,len(pages)+len(groups)+1))
    tabs = "".join(f'<button data-v="{k}" aria-pressed="{str(k=="both").lower()}">{v}</button>'
                   for k,v in (("both","双幅对照"),("3x4","3:4"),("9x16","9:16")))
    a = [f'<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
         f'<meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>{name} · {title}</title><style>{css}</style><body data-mode="both">'
         f'<header><img src="mark.png" alt="Mr.Su | Study in China"><small>内部审稿　/　{title}</small>'
         f'<h1>{name} <span>· {esc(job["topic"]["angle"])}</span></h1>'
         f'<p><b>{esc(job["topic"]["pitch"])}</b></p>'
         f'<p>{len(pages)} 页　·　预计 {duration:g} 秒　·　无配音　·　点击图片放大</p></header>']
    md = [f"# {job['id']} · {job['school']['name']}", "", job["topic"]["pitch"], "",
          f"预计 {duration:g} 秒。固定字标 Mr.Su | STUDY IN CHINA（Mr.Su｜留学中国）。", ""]
    if delta:
        a.append('<aside id="changes"><h2>本版变更</h2><ul>')
        for x in delta:
            m = re.match(r"第 (\d+) 页",x)
            text = f'<a href="#f{m[1]}">{esc(x)}</a>' if m else esc(x)
            a.append(f'<li>{text}</li>')
        a.append('</ul></aside>')
        md += ["## 本版变更","", *["- "+x for x in delta], ""]
    a.append(f'<nav><div><section>{links}</section><menu>{tabs}</menu></div></nav><main>')
    for n in range(1,len(pages)+len(groups)+1):
        poster = n>len(pages)
        i = n-len(pages) if poster else n
        row = groups[i-1] if poster else pages[i-1]
        cap = f"海报 {i}" if poster else clean(row["cn"][0])
        when = "静态预览" if poster else clock(row)
        a.append(f'<article id="f{n}"><div class="title"><span class="n">{n:02}</span>'
                 f'<h2>{esc(cap)}</h2><time>{when}</time></div><div class="stack"><div>')
        scenes = [pages[0]] if poster else list(views(row))
        for part, scene in enumerate(scenes, 1):
            if len(scenes) > 1:
                a.append(f'<p>第 {n:02} 页　·　镜头 {part}/{len(scenes)}　·　{clock(scene)}　·　换图时文字保留</p>')
            a.append('<div class="gallery">')
            for r,c in zip(RATIOS,("land","tall")):
                filename = still(folder,r,i,poster,part=part).relative_to(folder).as_posix()
                ratio = r.replace("x",":")
                a.append(f'<button class="{c}"><img src="{filename}" alt="{title} {esc(cap)} {ratio}">'
                         f'<label>{ratio}　·　1080 × {3*RATIOS[r]}</label></button>')
            a.append('</div>')
        a.append('</div><div class="copy"><dl>')
        for key in (pages[0] if poster else row)["media"]:
            label = job.get("visual_review", {}).get("assets", {}).get(key, {}).get("label_en")
            if label:
                a.append(f'<dt lang="en">{esc(label)}</dt><dd>图注 · {esc(job["sources"][key]["scene"])}</dd>')
        if not poster:
            rows = [(row["tag"],row["tag_cn"]), *zip(row["en"],row["cn"],strict=True)]
            md.extend([f"## {n:02}　{cap}　{when}",""])
            for e,c in rows:
                if e:
                    a.append(f'<dt lang="en">{esc(clean(e))}</dt><dd>{esc(clean(c))}</dd>')
                    md.extend([f"**{clean(e)}**　{clean(c)}",""])
        else:
            a.append('<dt>同版海报</dt><dd>沿用本版首帧、条件和站内私信。</dd>')
            if not row:
                a.append('<dt>Course details</dt><dd>课程详情</dd>')
            else:
                a.append('<dt>Majors taught in '+("English" if row["lang"]=="en" else "Chinese")+
                         '</dt><dd>'+("英语" if row["lang"]=="en" else "汉语")+'授课专业</dd>')
            if row:
                for e,c in zip(row["en"][1:],row["cn"][1:]):
                    a.append(f'<dt>{esc(e)}</dt><dd>{esc(c)}</dd>')
        a.append('</dl></div></div></article>')
    a.append('</main><aside class="preflight"><h2>英文发布文案</h2>')
    for k,t in job["captions"].items():
        label = "短版" if k=="short" else "完整版"
        a.append(f'<h3>{label}</h3><p lang="en">{esc(t)}</p>')
        md.extend(["## "+label,"",t,""])
    a.append('<h3>本批招生依据</h3><ul>')
    for key in job["topic"].get("uses",job["facts"]):
        row = job["facts"][key]
        source = row.get("source","")
        link = (f' <a href="{esc(source)}" rel="noreferrer" target="_blank">原文</a>'
                if source.startswith(("https://","http://")) else "")
        status, statement = fact(row)
        a.append(f'<li>{esc(row["label"])}（{esc(status)}）　{esc(statement)}{link}</li>')
    a.append('</ul>')
    a.append(thumbnail_check(job, len(groups)))
    if "visual_review" in job:
        visual = job["visual_review"]
        a.append('<h3>选图理由与人物核对（内部）</h3><p>'+esc(visual["cover_reason"])+'</p><ul>')
        for key, result in visual["scan"].items():
            item = visual["assets"][key]
            status = "无人" if item["people"] == "none" else visual_check.VIEWS[item["view"]]
            if item.get("false_positive"):
                status += "，人工复核误报"
            a.append(f'<li>{esc(key)} · {esc(job["sources"][key]["scene"])} · {status} · '
                     f'抽查 {result["samples"]} 帧，提示 {len(result["flags"])} 帧'
                     f'<br>{esc(item.get("benefit", ""))}</li>')
        a.append('</ul><p>人工复看两种画幅和全段动画。检查讲台、侧脸、屏幕、反光、姓名及任课暗示。</p>')
    a.append('<h3>内部核对</h3><p>每页保留 Mr.Su | STUDY IN CHINA（Mr.Su｜留学中国）。')
    a.append("对外可用校名。" if job["school"].get("public") else "公开画面隐藏校名。")
    a.append('请一并检查图片中的校徽、门牌、可辨识人物和素材使用范围。</p></aside>')
    a.append('<dialog><button aria-label="关闭">×</button><img alt=""></dialog>'
             f'<script>{web("review.js")}</script></body></html>')
    write(folder / "index.html", "".join(a))
    write(folder / "copy.md", "\n".join(md))


def preview(selection, design_path, previous=None):
    design = read(design_path)
    job = approved_design(selection, design)
    job["visual_review"] = visual_check.inspect(job, design.get("visual_review"))
    from playwright.sync_api import sync_playwright
    job.update(brand=brand_hashes(), template=template_stamp(job))
    folder = selection.parent / job["version"]
    old = read(previous / "job.json") if previous else None
    delta = changes(job,old)
    if old:
        before = old.get("visual_review", {}).get("assets", {})
        for i, page in enumerate(job["pages"], 1):
            if any(k in before and before[k].get("label_en") != job["visual_review"]["assets"][k]["label_en"]
                   for k in page["media"]):
                delta.append(f"第 {i} 页 · 英文图注已更新")
    if old and composition(job["pages"][0]) != composition(old["pages"][0]):
        delta.insert(0, "第 1 页及配套海报的构图已更新")
    with fresh(folder) as tmp, sync_playwright() as pl:
        b = browser(pl)
        try:
            for r in RATIOS:
                (tmp/r).mkdir()
                for n, card in enumerate(job["pages"],1):
                    if card["kind"]=="brand":
                        shutil.copyfile(brand()[r],still(tmp,r,n))
                        continue
                    try:
                        for part, scene in enumerate(views(card), 1):
                            page = open_page(b,job,scene,r)
                            page.screenshot(path=still(tmp,r,n,part=part))
                            page.close()
                    except Exception as error:
                        raise ValueError(f"{r} 第 {n} 页 {card['key']}　{error}") from error
                for n, group in enumerate(posters(job),1):
                    page = open_page(b,job,job["pages"][0],r,poster=True,group=group)
                    page.screenshot(path=still(tmp,r,n,True))
                    page.close()
        finally:
            b.close()
        sheet(tmp,job,delta)
        write(tmp/"changes.json",delta)
        job["proof"] = {p.relative_to(tmp).as_posix():sha(p) for p in tmp.rglob("*") if p.is_file()}
        write(tmp/"job.json",job)
        write(tmp/"review.sha256",digest(job))
    return folder


def checked(folder, approved=False):
    job = read(folder/"job.json")
    check((folder/"review.sha256").read_text("utf-8").strip() == digest(job),
          "预览后数据已修改，请重新出审稿")
    if approved:
        receipt = folder/"approval.json"
        check(receipt.is_file(), "等待用户审核完整分镜，选题或封面通过不能出片")
        check(read(receipt)=={"id":job["id"],"approved":digest(job)}, "当前稿和已确认版本不一致")
    check(job["brand"]==brand_hashes() and job["template"]==template_stamp(job),
          "模板或品牌文件发生变化，请先更新实际预览")
    for k,row in job["sources"].items():
        check(asset(job["school"],k)==row, f"审稿后素材变化 {k}")
    for name,value in job["proof"].items():
        check(sha(folder/name)==value, f"审稿文件变化 {name}")
    return job


def approve(folder, exact_id):
    job = checked(folder)
    check(job["id"] == exact_id, f"选题与版本不符，本页编号为 {job['id']}")
    check(not job["sources"] or "visual_review" in job, "旧分镜缺少配图复核，请保留旧稿并重新 review")
    write(folder/"approval.json", {"id":exact_id, "approved":digest(job)})
    return exact_id
