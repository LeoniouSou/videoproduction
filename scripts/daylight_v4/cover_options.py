"""A small internal comparison of real photos, separate from the full design proof."""
from html import escape
from . import copydesk, library, planning, visual_check
from .base import check, fresh, read, write
from .layout import WEB, apply_labels


def board(copy_folder, options, target):
    record = copydesk.checked(copy_folder, approved=True)
    selection = copy_folder.parent / "selected.json"
    brief, _, _, topic, _ = planning.chosen(selection)
    check(record["mode"] == "poster" and record["selection"] == read(selection)["selection"],
          "请使用本题已通过的动态海报文案")
    school = planning.school_for(brief, topic)
    picks = options["assets"]
    check(isinstance(picks, dict) and picks, "请提供合适的封面候选图")
    cards, labels, sources, reports = [], {}, {}, {}
    for i, (key, choice) in enumerate(picks.items(), 1):
        row = sources[key] = library.asset(school, key, cover=True)
        job = dict(school=school, sources={key: row}, pages=[{"media": [key]}])
        reason = choice.get("cover_reason")
        reports[key] = visual_check.inspect(job, dict(focus=options.get("focus","program"),
                                                     cover_reason=reason, assets={key: choice}))
        labels[key] = choice["label_en"]
        src = escape(library.local(row).as_uri())
        cards.append(f'<article><figure><img src="{src}" data-media="{key}"></figure>'
                     f'<p><b>{i:02}</b>{escape(reason)}</p></article>')
    visual_check.check_reuse(dict(sources=sources, pages=[{"media": list(picks)}]))
    html = """<!doctype html><meta charset="utf-8"><style>
      *{margin:0;box-sizing:border-box}body{background:#edf3ff;padding:16px;display:flex;flex-wrap:wrap;gap:14px;
      font:600 15px/1.55 "Segoe UI","Microsoft YaHei",sans-serif;color:#192842}
      article{background:white;width:360px;border-radius:16px;overflow:hidden}
      figure{position:relative}img{width:100%;display:block}p{padding:14px}
      b{color:#1d57e4;margin-right:12px;font-size:18px}
      </style>""" + "".join(cards)
    from playwright.sync_api import sync_playwright
    with fresh(target) as tmp, sync_playwright() as pl:
        browser = library.browser(pl)
        try:
            # Only the row width is bounded. More candidates flow onto new rows.
            columns = min(3, len(cards)) if len(cards) != 4 else 2
            tab = browser.new_page(viewport={"width":374*columns+18,"height":200}, device_scale_factor=2)
            tab.goto((WEB/"blank.html").as_uri())
            tab.set_content(html)
            tab.evaluate("()=>Promise.all([...document.images].map(i=>i.decode()))")
            # The shared label fitter checks its viewport, including rows below the fold.
            tab.set_viewport_size({**tab.viewport_size, "height": tab.evaluate("document.body.scrollHeight")})
            apply_labels(tab, labels)
            tab.screenshot(path=tmp/"options.png", full_page=True)
            write(tmp/"options.json", dict(copy_id=record["id"], order=list(picks), review=reports))
        finally:
            browser.close()
    return target/"options.png"
