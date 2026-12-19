"""Proof a free-layout draft using the selected PNGs and reviewed copy, entirely locally."""
from secrets import token_hex
import shutil
from functools import lru_cache

from . import desk_covers, library, poster_copy, visual_check
from .base import FPS, RATIOS, check, digest, fresh, read, sha, slug, within, write
from .review import still

TEMPLATE=desk_covers.TEMPLATE.with_name("proof-template.html")


def selection(state,run,key,*,sample=False):
    card=next((c for c in state["coverCards"]+state["coverEdits"] if c["key"]==key),None)
    check(card and (sample or key==state.get("chosenCover")),"请先选用当前版本的封面。")
    records=sorted((run/"cover-choices").glob("choice-*.json"))
    check(sample or records and read(records[-1])["version"]==card["version"],"选图记录已变，请刷新后重新选用。")
    path=within(run/"covers"/slug(card["version"]),run)
    meta=read(path/"cover.json")
    front=state["pages"][0]
    en=card.get("headline",front["en"])
    check(meta["headline"]==en and meta["key"]==key,"本地封面与选中版本不符，请核对。")
    for r in RATIOS:
        file=path/(r+".png")
        check(file.is_file() and sha(file)==card["imageHashes"][r],"已选封面有改动，请重新核对。")
    return path,meta,[dict(front,en=en,cn=card.get("translation",front["cn"])),*state["pages"][1:]]


@lru_cache(maxsize=40)
def screen(path,content_hash):
    import cv2
    import numpy as np
    from PIL import Image, ImageOps
    with Image.open(path) as image:
        gray=np.asarray(ImageOps.exif_transpose(image).convert("L"))
    scale=min(1,1000/max(gray.shape))
    preview=cv2.resize(gray,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    return visual_check.fingerprint(preview),visual_check.face_flag(gray,preview,visual_check.detector())


def scene_pool(sources,meta):
    """Exclude the exact cover photo and similar shots. Do not import material from other schools."""
    seen=[]
    chosen=meta.get("photo_hash")
    if not sources:
        return []
    photos=[]
    for source in sorted(sources,key=lambda c:sha(c["photo"])!=chosen):
        mark,face=screen(source["photo"],sha(source["photo"]))
        if sha(source["photo"])==chosen:
            seen.append(mark)
            check(not face,"封面可能包含可辨识的人脸，请改选一张校门或校园远景。")
            continue
        if face or any(visual_check.same_shot(old,mark) for old in seen):
            continue
        seen.append(mark)
        photos.append(source)
    return photos


def plan(state,run,key,*,sample=False):
    path,meta,rows=selection(state,run,key,sample=sample)
    sources=list(desk_covers.sources(state["school"],run/"cover-photos",include_body=True))
    pool={p["key"]:p for p in scene_pool(sources,meta)}
    looks=state.get("looks") or [{} for _ in rows]
    reserved={v.get("photo") for v in looks}
    remaining=iter(k for k in pool if k not in reserved)
    pages=[]
    elapsed=0
    for i,row in enumerate(rows):
        kind=("cover" if i==0 else "signoff" if i==len(rows)-1 else "contact" if i==len(rows)-2
              else "pick" if poster_copy.is_pick(row) else "body")
        look=looks[i]
        media=look.get("photo","auto")
        if media=="auto" or media not in pool and media!="none":
            media=next(remaining,None) if kind=="body" else None
        if media and media!="none":
            check(not any(media in p["media"] for p in pages),"同一张实景不能重复使用。")
        photo=pool.get(media)
        seconds=3.6 if kind=="signoff" else max(3,round(.8+poster_copy.count(row["en"])/3.4,1))
        end=elapsed+round(seconds*FPS)
        pages.append(dict(kind=kind,en=row["en"],label=row["label"],start=elapsed,end=end,
                          look=look,media=[photo["key"]] if photo else []))
        elapsed=end
    # Split the standalone poster only when its copy is dense. No text is silently truncated.
    groups=[]
    for p in pages[1:-2]:
        if not groups or len(groups[-1])>=3 or sum(len(t) for t in groups[-1])+len(p["en"])>245:
            groups.append([])
        groups[-1].append(p["en"])
    caption=[p["en"] for p in pages[:-1]]
    job=dict(version="proof-"+token_hex(6),cover=key,coverVersion=path.name,brand=library.brand_hashes(),
             pages=pages,total_frames=elapsed,posters=groups or [[]],
             captions=dict(short=caption[0]+"\n\n"+caption[-1],full="\n\n".join(caption)))
    return path,meta,job,pool


def paint(browser,folder,ratio,n,lines,layout,photo=None,poster=False,look=None):
    brand=library.brand()
    stuff={key:brand[key].resolve().as_uri() for key in ("logo","font","avatar")}
    marker="STUDY IN CHINA" if poster else f"{n:02}"
    opts=dict(**stuff,layout=layout,lines=lines,marker=marker,look=look or {})
    if photo:
        opts.update(scene=photo["scene"],photo=photo["photo"].resolve().as_uri(),position=photo["position"])
    with browser.new_page(viewport=dict(width=360,height=RATIOS[ratio]),device_scale_factor=3) as page:
        page.goto(TEMPLATE.as_uri())
        output=page.evaluate("opt=>compose(opt)",opts)
        label="配套海报" if poster else "分镜"
        check(output==lines,f"第 {n} 张{label}文字太多，请返回审稿缩短或拆页。")
        page.screenshot(path=still(folder,ratio,n,poster))


def files(job):
    for ratio in RATIOS:
        for kind,rows in (("page",job["pages"]),("poster",job["posters"])):
            for i in range(1,len(rows)+1):
                yield f"{ratio}/{kind}-{i:02}.png"


def frame_layout(p,n):
    if p["kind"]!="body":
        return p["kind"]
    if not p["media"]:
        return "type"
    align=p["look"].get("layout","auto")
    return "photo reverse" if align=="top" or align=="auto" and n%2 else "photo"


def frames(run,cover,job,sources,*,reviewing=False):
    """The review cards and production proof consume the very same immutable PNGs."""
    from playwright.sync_api import sync_playwright
    from contextlib import ExitStack
    layouts=[]
    template=sha(TEMPLATE)
    brand=job["brand"]
    browser=None
    with ExitStack() as stack:
        for n,p in enumerate(job["pages"],1):
            if p["kind"]=="cover":
                layouts.append({r:cover/(r+".png") for r in RATIOS})
                continue
            if p["kind"]=="signoff":
                layouts.append({r:library.brand()[r] for r in RATIOS})
                continue
            photo=sources[p["media"][0]] if p["media"] else None
            layout=frame_layout(p,n)
            reference=[sha(photo["photo"]),photo["scene"],photo["position"]] if photo else None
            stamp=digest([template,brand,n,layout,p["en"],reference,p["look"]])
            cache=run.parent/"page-previews"/stamp
            try:
                if not cache.is_dir():
                    if not browser:
                        pl=stack.enter_context(sync_playwright())
                        browser=library.browser(pl)
                        stack.callback(browser.close)
                    with fresh(cache) as tmp:
                        hashes={}
                        for r in RATIOS:
                            (tmp/r).mkdir()
                            paint(browser,tmp,r,n,p["en"].split("\n",1),layout,photo,look=p["look"])
                            hashes[r]=sha(still(tmp,r,n))
                        write(tmp/"hashes.json",hashes)
                hashes=read(cache/"hashes.json")
                images={r:still(cache,r,n) for r in RATIOS}
                check(all(sha(path)==hashes[r] for r,path in images.items()),f"第 {n} 页预览图已发生变化，请重新调整。")
                layouts.append(images)
            except ValueError as exc:
                if not reviewing:
                    raise
                layouts.append({"error":str(exc)})
    return layouts


def preview(state,run,key):
    from playwright.sync_api import sync_playwright
    cover,meta,job,sources=plan(state,run,key)
    images=frames(run,cover,job,sources)
    job["sources"]={}
    job["showName"]=bool(meta["sign"])
    folder=run/"proofs"/job["version"]
    with fresh(folder) as tmp, sync_playwright() as pl:
        browser=library.browser(pl)
        try:
            for r in RATIOS:
                (tmp/r).mkdir()
                pages=job["pages"]
                for i,p in enumerate(pages,1):
                    shutil.copyfile(images[i-1][r],still(tmp,r,i))
                    if p["media"]:
                        photo=sources[p["media"][0]]
                        job["showName"]|=bool(photo["sign"])
                        job["sources"][photo["key"]]=dict(scene=photo["scene"],source=photo["source"],sha=sha(photo["photo"]))
                for n,group in enumerate(job["posters"],1):
                    lines=[pages[0]["en"],*group,pages[-2]["en"]]
                    paint(browser,tmp,r,n,lines,"poster",poster=True)
        finally:
            browser.close()
        job["hashes"]={f:sha(tmp/f) for f in files(job)}
        job["id"]=digest(job)
        write(tmp/"job.json",job)
    return folder,job


def checked(folder,proof_id):
    job=read(folder/"job.json")
    identity=job.pop("id")
    check(identity==proof_id==digest(job),"分镜与确认版本不一致，请重新预览。")
    job["id"]=identity
    check(all((folder/f).is_file() and sha(folder/f)==job["hashes"][f] for f in files(job)),
          "预览图已变化，请重新生成分镜并确认。")
    check(job["brand"]==library.brand_hashes(),"品牌素材已更新，请重新预览。")
    return job
