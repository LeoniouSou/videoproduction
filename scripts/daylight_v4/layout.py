"""Dispatch to the reviewed Daylight layout, including the blue funding cover."""
from html import escape
from . import cover_layout, photo_layout
from .base import HERE, RATIOS, check
from .cover_layout import COVERS, WEB, logo_for, posters, web
from .story import clean, tip_page

COMPOSITIONS = (*cover_layout.COMPOSITIONS, "blue_award")
LABEL_SCRIPT = HERE / "scene_label.js"


def composition(page):
    if page.get("composition") != "blue_award":
        return cover_layout.composition(page)
    check(page.get("kind") == "cover" and not page.get("fit_heading"), "蓝色奖学金构图只用于封面")
    return "blue_award"


def html_page(job, page, poster=False, group=None):
    if composition(page) != "blue_award":
        return cover_layout.html_page(job, page, poster, group)
    e = page["en"]
    check(len(e) == 6, "蓝色奖学金封面需要标题、奖学金额、奖项、限定条件和两项补充信息")
    check(clean(e[1]).startswith(("¥", "$", "€", "RMB ", "CNY ", "USD ")), "请用奖学金额及币种替代专业数量")
    css = web("daylight.css").replace("BRAND/fonts/manrope-latin.woff2", cover_layout.brand()["font"].as_uri())
    css += (COVERS/"cover.css").read_text("utf-8") + (COVERS/"blue_award.css").read_text("utf-8")
    title, amount, label, condition, left, right = (cover_layout.style(line, i == 0) for i, line in enumerate(e))
    scene = cover_layout.photo(job, page["media"][0], "place")
    extra = cover_layout.listing(job, group) + cover_layout.action(tip_page(job["pages"])["en"]) if poster else ""
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{css}</style>'
            f'<body><main class="composition blue_award {"print" if poster else "first"}">'
            f'<header><img src="{logo_for("blue_award").as_uri()}"><span>{escape(page["tag"])}</span></header>'
            f'{scene}<h1>{title}</h1><div class="benefit"><strong class="value huge">{amount}</strong>'
            f'<strong class="what">{label}</strong><span class="condition">{condition}</span></div>'
            f'<div class="summary"><b>{left}</b><span>{right}</span></div>{extra}</main></body></html>')


def open_page(browser, job, page, ratio, *, poster=False, group=None):
    tab = _open_page(browser, job, page, ratio, poster=poster, group=group)
    assets = job.get("visual_review", {}).get("assets", {})
    if any("label_en" in item for item in assets.values()):
        labels = {k: assets[k]["label_en"] for k in page["media"]}
        apply_labels(tab, labels)
    return tab


def apply_labels(tab, labels):
    # The original copy and geometry have already been checked. Only the photo gets a caption.
    shown = tab.evaluate(LABEL_SCRIPT.read_text("utf-8"), labels)
    check(shown == list(labels.values()), "实景图注与审核记录不一致")


def _open_page(browser, job, page, ratio, *, poster=False, group=None):
    if composition(page) != "blue_award":
        return photo_layout.open_page(browser, job, page, ratio, poster=poster, group=group)
    tab = browser.new_page(viewport={"width":360,"height":RATIOS[ratio]}, device_scale_factor=3)
    tab.goto((WEB/"blank.html").as_uri())
    tab.set_content(html_page(job, page, poster, group))
    tab.evaluate("()=>document.fonts.ready")
    tab.evaluate("()=>Promise.all([...document.images].map(i=>i.decode()))")
    tab.evaluate((COVERS/"blue_award.js").read_text("utf-8"))
    tab.evaluate((COVERS/"check.js").read_text("utf-8"))
    norm = lambda text: "".join(clean(text).split()).lower()
    words = norm(tab.locator("main").inner_text())
    front = norm(page["tag"]+"".join(page["en"]))
    check(words.startswith(front) if poster else words==front, f"{ratio} 封面或海报金额与审稿不符")
    if poster:
        if group:
            check(tab.locator(".option span").all_text_contents() == group["en"][1:], "海报专业遗漏")
        check(words.endswith(norm("".join(tip_page(job["pages"])["en"][-2:]))), "海报私信不一致")
    return tab
