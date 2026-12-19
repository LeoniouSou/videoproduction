"""Render selectable Daylight covers from the reviewed first page without a video template."""
from hashlib import sha256
from io import BytesIO
import re
from secrets import token_hex
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from . import cover_edits, library
from .base import HERE, ROOT, RATIOS, check, digest, fresh, read, sha, slug, within, write

TEMPLATE = HERE.parent/"desk"/"cover-template.html"
CATALOGUE = ROOT/"references"/"desk-covers.json"
SCENES = {"gate":("校门","School Gate"),"campus":("校园","Campus View"),
          "landmark":("校园地标","Campus Landmark"),"aerial":("校园航拍","Campus Aerial View")}
LIMIT=15*1024*1024


def add_photo(folder,raw,scene):
    from PIL import Image
    check(isinstance(raw,bytes) and 0<len(raw)<=LIMIT and scene in SCENES,"请选一张 15 MB 以内的本校照片。")
    try:
        with Image.open(BytesIO(raw)) as image:
            check(image.format in ("PNG","JPEG","WEBP") and not getattr(image,"is_animated",False)
                  and min(image.size)>=320 and image.width*image.height<=40000000,
                  "请用清晰的 JPG、PNG 或 WebP 单张照片，短边至少 320 像素。")
            ext = {"PNG":".png","JPEG":".jpg","WEBP":".webp"}[image.format]
            image.verify()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("无法读取这张照片，请更换文件。") from exc
    key=sha256(raw).hexdigest()
    folder.mkdir(parents=True,exist_ok=True)
    check(not (folder/key).exists(),"已添加过这张照片。")
    with fresh(folder/key) as stage:
        (stage/("photo"+ext)).write_bytes(raw)
        write(stage/"source.json",dict(scene=scene,file="photo"+ext))


def official(row):
    # URLs are maintained in the repository. No model- or browser-supplied network addresses.
    file = library.local(row)
    if not file.exists():
        url = row["photo_url"]
        check(urlsplit(url).scheme=="https","请检查校方图片来源。")
        with urlopen(Request(url,headers={"Referer":row["source"]}),timeout=5) as result:
            data = result.read(LIMIT+1)
        check(len(data)<=LIMIT and sha256(data).hexdigest()==file.stem,"来源图片已更新，需要重新核对。")
        file.parent.mkdir(exist_ok=True,parents=True)
        with file.open("xb") as f:
            f.write(data)
    check(sha(file)==file.stem,"本校原图有改动，请重新核对。")
    return file


def sources(school,folder,*,include_body=False):
    seen=set()
    for row in read(CATALOGUE).get(school,[]):
        if row.get("excluded") or row["file"] in seen or not (row["cover"] or include_body and row.get("body")):
            continue
        try:
            photo=official(row)
        except (OSError,ValueError):
            continue
        seen.add(row["file"])
        yield dict(key=slug(row["id"]),title=row["scene"],scene=row["english"],skin=row["skin"],
                   reason=row["reason"],photo=photo,source=row["source"],position=row["position"],
                   sign=not row["anonymous"])
    for i,path in enumerate(sorted(folder.glob("*/source.json"),key=lambda p:p.stat().st_mtime_ns)):
        item=read(path)
        photo=within(path.parent/item["file"],folder)
        check(sha(photo)==path.parent.name,"本地候选照片有改动。")
        title,label=SCENES[item["scene"]]
        yield dict(key="local-"+path.parent.name[:16],title=f"本校{title} · 自选 {i+1}",scene=label,
                   photo=photo,skin=("light","full","blue")[i%3],source="",position="50% 50%",
                   sign=True,reason="本机导入，请核对取景和校名展示范围。")


def lines(en):
    parts=[p.strip() for p in en.splitlines() if p.strip()]
    if len(parts)>1:
        return parts[0],"\n".join(parts[1:])
    parts=re.split(r"(?<=[?!])\s+|\s+(?=· )",en,maxsplit=1)
    return parts[0],parts[1] if len(parts)>1 else ""


def assets(skin):
    brand=library.brand()
    logo=brand["logo"]
    if skin in ("full","bottom","blue","type alt"):
        logo=logo.with_name("mrsu-lockup-h-white.png")
    return {"font":brand["font"],"logo":logo}


def render(browser,folder,card,en,previous=None):
    lead,payoff=lines(en)
    paths=assets(card["skin"])
    opts={k:v.as_uri() if v.is_file() else "" for k,v in paths.items()}
    opts.update(skin="full" if card["skin"]=="bottom" else card["skin"],lead=lead,payoff=payoff,scene=card["scene"],
                photo=card["photo"].resolve().as_uri() if card.get("photo") else "",position=card.get("position"))
    adjust=TEMPLATE.with_name("cover-adjust.js").read_text(encoding="utf-8") if previous else None
    with fresh(folder) as stage:
        for ratio,h in RATIOS.items():
            page=browser.new_page(viewport=dict(width=360,height=h),device_scale_factor=3)
            try:
                page.goto(TEMPLATE.as_uri())
                text=page.evaluate("opt=>compose(opt)",opts)
                check(text.split()==en.split(),"封面与审稿用字不一致。")
                if adjust:
                    page.evaluate(adjust,dict(skin=card["skin"],tune=card["tune"]))
                page.screenshot(path=stage/(ratio+".png"))
            finally:
                page.close()
        if previous:
            check(any(sha(stage/(r+".png"))!=sha(previous/(r+".png")) for r in RATIOS),
                  "画面没有可见变化，原版已保留。请换个版式或指定要强调的文字。")
        write(stage/"cover.json",dict(headline=en,**{k:v for k,v in card.items() if k!="photo"},
                                      photo_hash=sha(card["photo"]) if card.get("photo") else None))


def originals(school,run):
    cards=list(sources(school,run/"cover-photos"))
    # Keep an existing typography version editable when a photo is added later.
    if not cards or any(read(p).get("skin","").startswith("type") for p in (run/"covers").glob("*/cover.json")):
        cards.extend(dict(key=k,title=t,scene="",skin=skin,sign=False,source="",
                          reason="先看文字排版，添加本校照片后可对比实景封面。")
                     for k,t,skin in [("day","浅色排版","type"),("royal","蓝色排版","type alt")])
    return cards


def variant(path,link):
    data=read(path/"cover.json")
    return dict(data,version=path.name,images={r:link(path/(r+".png")) for r in RATIOS},
                imageHashes={r:sha(path/(r+".png")) for r in RATIOS})


def revise(state,run,link,key,note,quick):
    from playwright.sync_api import sync_playwright, Error as BrowserError
    all_cards=state["coverCards"]+state["coverEdits"]
    parent=next((c for c in all_cards if c["key"]==key),None)
    check(parent,"请重新选择当前稿件中的封面。")
    previous=within(run/"covers"/slug(parent["version"]),run)
    delta,en,usage=cover_edits.plan(state,parent,note,quick,images=[previous/(r+".png") for r in RATIOS])
    source=next((c for c in originals(state["school"],run) if c["key"]==delta["photoKey"]),None)
    check(source,"找不到原来的本校照片，请重新选图。")
    origin=parent.get("origin",key)
    number=2+sum(1 for c in state["coverEdits"] if c["origin"]==origin)
    vid="rev-"+token_hex(10)
    card={**source,**delta,"origin":origin,"parent":key,"key":vid,"number":number}
    folder=run/"covers"/vid
    try:
        with sync_playwright() as pl:
            browser=library.browser(pl)
            try:
                render(browser,folder,card,en,previous)
            finally:
                browser.close()
    except BrowserError as exc:
        raise ValueError("未能完成两种画幅排版。原图和意见已保留，请缩短标题或切换版式。") from exc
    return variant(folder,link),usage


def generate(school,front,run,link):
    from playwright.sync_api import sync_playwright
    cards=originals(school,run)
    output=[]
    missing=[]
    layout=sha(TEMPLATE)
    for card in cards:
        meta={k:v for k,v in card.items() if k!="photo"}
        files=list(assets(card["skin"]).values())
        if card.get("photo"):
            files.append(card["photo"])
        code=digest([layout,school,front["en"],meta,[sha(p) if p.is_file() else None for p in files]])
        folder=within(run/"covers"/code,run)
        if not folder.is_dir():
            missing.append((folder,card))
        output.append(dict(meta,version=code,images={r:link(folder/(r+".png")) for r in RATIOS}))
    if missing:
        with sync_playwright() as pl:
            browser=library.browser(pl)
            try:
                for folder,card in missing:
                    render(browser,folder,card,front["en"])
            finally:
                browser.close()
    edits=[variant(path.parent,link) for path in (run/"covers").glob("rev-*/cover.json")]
    edits.sort(key=lambda c:c["number"])
    for card in output+edits:
        check(all((run/"covers"/card["version"]/(r+".png")).is_file() for r in RATIOS),"封面文件不完整，请核对本地文件。")
        if "imageHashes" not in card:
            card["imageHashes"]={r:sha(run/"covers"/card["version"]/(r+".png")) for r in RATIOS}
    previous=sorted((run/"cover-choices").glob("*.json"))
    saved=read(previous[-1])["version"] if previous else None
    choice=next((c["key"] for c in output+edits if c["version"]==saved),None)
    return dict(coverCards=output,coverEdits=edits,chosenCover=choice)


def choose(run,cards,key):
    card=next((c for c in cards if c["key"]==key),None)
    check(card,"请选择当前稿件下的封面。")
    folder=within(run/"covers"/slug(card["version"]),run)
    check(all((folder/(r+".png")).is_file() for r in RATIOS),"封面已变更，请重新选图。")
    records=run/"cover-choices"
    path=records/f"choice-{len(list(records.glob('*.json')))+1:06}.json"
    write(path,dict(key=key,version=card["version"],headline=read(folder/"cover.json")["headline"],
                    translation=card.get("translation"),images={r:str((folder/(r+'.png')).relative_to(run)) for r in RATIOS}))
    return key


def template_options(selection,gates,design_for,folder,link):
    """Draw the approved template's real first frame for each available gate."""
    from playwright.sync_api import sync_playwright
    from . import copydesk,review,visual_check
    cards=[]
    skipped=[]
    with sync_playwright() as pl:
        browser=library.browser(pl)
        try:
            for gate in gates:
                design=design_for(gate["key"])
                job=copydesk.approved_design(selection,design)
                try:
                    job["visual_review"]=visual_check.inspect(job,design["visual_review"])
                except ValueError as exc:
                    skipped.append(gate["cn"]+" · "+str(exc))
                    continue
                front=job["pages"][0]
                version=digest([front,review.template_stamp(job),job["approved_copy"],gate])
                target=folder/"fronts"/version
                if not target.exists():
                    with fresh(target) as tmp:
                        for ratio in RATIOS:
                            tab=review.open_page(browser,job,front,ratio)
                            tab.screenshot(path=tmp/(ratio+".png"))
                            tab.close()
                cards.append(dict(key=gate["key"],title=gate["cn"],scene=gate["label"],sign=True,
                                  reason=gate["reason"],source="",images={r:link(target/(r+".png")) for r in RATIOS}))
        finally:
            browser.close()
    check(cards,"没有通过检查的候选封面。"+"\n".join(skipped))
    return cards,skipped
