"""Static design and video use one DOM, one reference size and the same measurement checks."""
from html import escape
from .base import HERE, RATIOS, check
from .library import brand, local
from .icons import icon, disc, mark
from .story import clean, tip_page
from .planning import PROGRAM_DM_LINES

WEB = HERE / "web"
TICK = '<svg width="16" height="16" viewBox="0 0 24 24"><path fill="none" stroke="currentColor" stroke-width="2.4" d="m4 12 5 5L20 6"/></svg>'


def web(name):
    return (WEB / name).read_text("utf-8-sig")


def style(text, heading=False):
    parts = [escape(s) for s in text.split("*")]
    for i in range(1, len(parts), 2):
        parts[i] = mark(parts[i]) if heading else "<b>"+parts[i]+"</b>"
    return "".join(parts).replace("\n", "<br>")


def photo(job, media, name=""):
    row = job["sources"][media]
    uri = local(row).as_uri()
    x, y = row.get("focus", [50, 50])
    zoom = row.get("zoom", 1)
    check(0 <= x <= 100 and 0 <= y <= 100 and 1 <= zoom <= 3, "请核对素材焦点和放大比例")
    pos = f"object-position:{x}% {y}%;transform-origin:{x}% {y}%;transform:scale({zoom})"
    return (f'<figure class="{name}"><img src="{uri}" style="{pos}" '
            f'data-media="{row["id"]}" data-scale="{zoom}"></figure>')


def amount(e):
    value = style(e[1])
    if value.startswith(("¥", "$", "€")):
        value = f"<span>{value[0]}</span>{value[1:]}"
    return (f'<div class="fee"><div class="huge">{value}</div>'
            f'<div><h3>{style(e[2])}</h3><p>{style(e[3])}</p></div></div>')


def dm_button(text):
    if text == " ".join(PROGRAM_DM_LINES):
        lines = "<br>".join(map(escape, PROGRAM_DM_LINES))
        return f'<strong class="program-contact">{lines}</strong>'
    return f'<strong>{icon("msg",18)}{style(text)}</strong>'


def action(e):
    return f'<div class="cta"><p>{style(e[-2])}</p>{dm_button(e[-1])}</div>'


def page_body(job, page):
    k, e, photos = page["kind"], page["en"], page["media"]
    if k == "overview":
        rows = "".join(f'<div><dt>{style(e[i])}</dt><dd>{style(e[i+1])}</dd></div>'
                       for i in range(2, len(e)-2, 2))
        return (f'<h1>{style(e[0])}</h1><p>{style(e[1])}</p><dl>{rows}</dl>'
                f'<div class="cta"><p>{style(e[-2])}</p>{dm_button(e[-1])}</div>')
    if k == "tip":
        return (photo(job, photos[0], "friends") +
                f'<div id="tip"><img src="{brand()["avatar"].as_uri()}">'
                f'<div><b>{style(e[0])}</b><h2>{style(e[1],True)}</h2></div></div>'
                f'<p class="advice">{style(e[2])}</p>' + action(e))
    if k == "cover":
        s = photo(job, photos[0], "city")
        s += f'<div class="hero"><h1>{style(e[0],True)}</h1></div>'
        s += '<div class="quick' + (' single' if len(e)==6 else '') + '">' + amount(e)
        for index,i in enumerate(range(4,len(e),2)):
            s += (f'<div class="line">{disc(["english","doc"][index])}'
                  f'<div><h3>{style(e[i])}</h3><p>{style(e[i+1])}</p></div></div>')
        return s + "</div>"
    s = f'<h1 class="head">{style(e[0], True)}</h1>'
    if k == "majors":
        s += f'<div class="choices" data-count="{len(photos)}" style="--count:{len(photos)}">'
        for ref, name in zip(photos, e[1:], strict=True):
            s += f'<div class="major">{photo(job, ref)}<h2>{escape(name)}</h2></div>'
        return s + "</div>"
    if k == "campus" and len(photos) > 1:
        s += '<div class="album">'+''.join(photo(job, ref) for ref in photos)+'</div>'
    else:
        s += photo(job, photos[0], "scene")
    symbol = {"fees":"award","campus":"award","requirements":"doc","detail":"globe"}[k]
    return (s + f'<div class="answer"><div class="answerTitle">{disc(symbol,18)}'
            f'<h2>{style(e[1])}</h2></div><p>{style(e[2])}</p></div>')


def posters(job):
    groups = [p for p in job["pages"] if p["kind"] == "majors"]
    return groups or [None]


def poster_body(job, group):
    front, tip = job["pages"][0], tip_page(job["pages"])
    e = front["en"]
    group_title = "Majors taught in " + ("English" if group and group["lang"] == "en" else "Chinese")
    if group:
        title, options = group_title, group["en"][1:]
    else:
        body = [p for p in job["pages"] if p["kind"] in {"detail","campus","fees","requirements"}]
        title = "Course details"
        options = [clean(p["en"][1]) for p in body[:3]] or [clean(tip["en"][1])]
    city = photo(job, front["media"][0], "city")
    s = (city + f'<div class="hero"><h1>{style(e[0],True)}</h1></div>'
         f'<div class="panel">{amount(e)}<div class="options">'
         f'<h2>{icon("cap",18)}{escape(title)}</h2>')
    for text in options:
        s += f'<div class="option">{TICK}<span>{escape(text)}</span></div>'
    s += '</div><div class="tests">'
    for n,i in enumerate(range(4,len(e),2)):
        s += (f'<div class="test">{disc(["english","doc"][n],17)}'
              f'<div><b>{style(e[i])}</b>{style(e[i+1])}</div></div>')
    return s + '</div></div>' + action(tip["en"])


def html_page(job, page, poster=False, group=None):
    tag = escape(page["tag"])
    mast = f'<header><img src="{brand()["logo"].as_uri()}"><span>{tag}</span></header>'
    css = web("daylight.css").replace("BRAND/fonts/manrope-latin.woff2",brand()["font"].as_uri())
    if poster:
        css += web("poster.css")
        content, name = poster_body(job, group), "poster"
    else:
        content = page_body(job, page)
        name = "apply" if page["kind"]=="tip" else page["kind"]
    return (f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><style>{css}</style>'
            f'<body><main class="{name}">{mast}{content}</main></body></html>')


def open_page(browser, job, page, ratio, *, poster=False, group=None):
    p = browser.new_page(viewport={"width":360, "height":RATIOS[ratio]}, device_scale_factor=3)
    # Same file origin as the local brand and campus images, without injecting user script.
    p.goto((WEB/"blank.html").as_uri())
    p.set_content(html_page(job, page, poster, group))
    if page["kind"]=="tip":
        p.evaluate(web("avatar.js"))
    p.evaluate("()=>document.fonts.ready")
    p.evaluate("()=>Promise.all([...document.images].map(i=>i.decode()))")
    p.evaluate(web("fit.js"))
    norm = lambda s: "".join(clean(s).split()).lower()
    if poster:
        if group:
            check(p.locator(".option span").all_text_contents()==group["en"][1:], "海报专业遗漏")
    else:
        check(norm(p.locator("main").inner_text()) == norm(page["tag"]+"".join(page["en"])),
              f"{ratio} 画面文字和审稿不符 {page['key']}")
    return p
