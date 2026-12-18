"""Render compact covers unchanged, or opt into fitting a longer photo headline."""
from . import cover_layout
from .base import RATIOS, check
from .cover_layout import COVERS, WEB, COMPOSITIONS, composition, html_page, logo_for, posters, web
from .story import clean, tip_page


def open_page(browser, job, page, ratio, *, poster=False, group=None):
    if not page.get("fit_heading"):
        return cover_layout.open_page(browser, job, page, ratio, poster=poster, group=group)
    check(composition(page) == "photo", "长标题仅用于实景封面及同款海报")
    tab = browser.new_page(viewport={"width":360, "height":RATIOS[ratio]}, device_scale_factor=3)
    tab.goto((WEB/"blank.html").as_uri())
    tab.set_content(html_page(job, page, poster, group))
    tab.evaluate("()=>document.fonts.ready")
    tab.evaluate("()=>Promise.all([...document.images].map(i=>i.decode()))")
    tab.evaluate("""() => {
        const title = document.querySelector('.photo h1');
        const benefit = document.querySelector('.benefit');
        const min = document.querySelector('.print') ? 26 : 32;
        const limit = benefit.getBoundingClientRect().top - 12;
        // Measure the final font and the underline, including its overhang.
        const fits = () => {
            const rect = title.getBoundingClientRect();
            return title.scrollWidth <= title.clientWidth && rect.bottom <= limit
                && [...title.querySelectorAll('em svg')].every(el => {
                    const r=el.getBoundingClientRect();
                    return r.left>=12 && r.right<=innerWidth-12 && r.bottom<=limit;
                });
        };
        let size = parseFloat(getComputedStyle(title).fontSize);
        while (!fits() && size > min) title.style.fontSize = (size -= .5) + "px";
        if (!fits()) throw Error("请缩短实景标题，保留所有限定条件");
    }""")
    tab.evaluate((COVERS / "check.js").read_text("utf-8"))
    expected = [page["tag"], *page["en"]]
    if poster:
        check(group, "长标题海报需要提供专业名单")
        language = "English" if group["lang"]=="en" else "Chinese"
        expected.extend([f"Majors taught in {language}", *group["en"][1:], *tip_page(job["pages"])["en"][-2:]])
    norm = lambda text: "".join(clean(text).split()).lower()
    check(norm(tab.locator("main").inner_text()) == norm("".join(expected)), f"{ratio} 长标题或正文不完整")
    return tab
