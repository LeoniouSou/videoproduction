"""Choose an opt-in cover and matching poster. All body pages use the original Daylight layout."""
from html import escape
from . import classic_layout as classic
from .base import RATIOS, check
from .classic_layout import WEB, posters, web, photo, style, action, TICK
from .library import brand
from .story import clean, tip_page

COVERS = WEB / "covers"
COMPOSITIONS = ("scholarship", "count", "photo")


def logo_for(theme):
    ink = brand()["logo"]
    return ink if theme == "scholarship" else ink.with_name("mrsu-lockup-h-white.png")


def composition(page):
    name = page.get("composition")
    if name is not None:
        check(page["kind"] == "cover" and name in COMPOSITIONS, "请核对封面构图编号")
    return name


def listing(job, group):
    if group:
        label = "Majors taught in " + ("English" if group["lang"] == "en" else "Chinese")
        entries = group["en"][1:]
    else:
        label = "Course details"
        entries = [clean(p["en"][1]) for p in job["pages"][1:] if p["kind"] not in ("tip", "overview", "brand")][:3]
        entries = entries or [clean(tip_page(job["pages"])["en"][1])]
    rows = "".join(f'<div class="option">{TICK}<span>{escape(t)}</span></div>' for t in entries)
    return f'<section class="list"><h2>{label}</h2>{rows}</section>'


def html_page(job, page, poster=False, group=None):
    theme = composition(page)
    if not theme:
        return classic.html_page(job, page, poster, group)
    e = page["en"]
    check(len(e) == 6, "新构图请保留标题、三项主信息和两项补充信息，更多条件放进正文")
    if theme == "count":
        check(job["majors"] and clean(e[1]) == str(len(job["majors"])), "数量构图需与本批专业数一致")
        check(len(posters(job)) == 1, "数量构图需在同一张海报列出全部精选专业")
    css = web("daylight.css").replace("BRAND/fonts/manrope-latin.woff2", brand()["font"].as_uri())
    css += (COVERS / "cover.css").read_text("utf-8")
    lockup = f'<header><img src="{logo_for(theme).as_uri()}"><span>{escape(page["tag"])}</span></header>'
    title = style(e[0], True)
    if theme == "photo":
        lead, sep, question = e[0].partition("\n")
        check(sep and question, "实景构图需在项目名和主问题之间换行")
        title = f'<span class="lead">{style(lead)}</span>' + style(question, True)
    value_class = "value" if theme == "photo" else "value huge"
    main = (f'<h1>{title}</h1><div class="benefit"><strong class="{value_class}">{style(e[1])}</strong>'
            f'<strong class="what">{style(e[2])}</strong><span class="condition">{style(e[3])}</span></div>')
    summary = f'<div class="summary"><b>{style(e[4])}</b><span>{style(e[5])}</span></div>'
    extra = listing(job, group) + action(tip_page(job["pages"])["en"]) if poster else ""
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{css}</style>'
            f'<body><main class="composition {theme} {"print" if poster else "first"}">'
            f'{lockup}{photo(job,page["media"][0],"place")}{main}{summary}{extra}</main></body></html>')


def open_page(browser, job, page, ratio, *, poster=False, group=None):
    if not composition(page):
        return classic.open_page(browser, job, page, ratio, poster=poster, group=group)
    tab = browser.new_page(viewport={"width":360, "height":RATIOS[ratio]}, device_scale_factor=3)
    tab.goto((WEB/"blank.html").as_uri())
    tab.set_content(html_page(job, page, poster, group))
    tab.evaluate("()=>document.fonts.ready")
    tab.evaluate("()=>Promise.all([...document.images].map(i=>i.decode()))")
    tab.evaluate((COVERS / "check.js").read_text("utf-8"))
    norm = lambda text: "".join(clean(text).split()).lower()
    words = norm(tab.locator("main").inner_text())
    front = norm(page["tag"]+"".join(page["en"]))
    check(words.startswith(front) if poster else words==front, f"{ratio} 封面与审稿文字不符")
    if poster:
        if group:
            check(tab.locator(".option span").all_text_contents()==group["en"][1:], "海报专业遗漏")
        check(words.endswith(norm("".join(tip_page(job["pages"])["en"][-2:]))), "海报私信不一致")
    return tab
