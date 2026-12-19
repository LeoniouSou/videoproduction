"""Local page operations. The browser sends one intent, never a replacement project."""
from . import deepseek, poster_copy, revisions
from .base import check, digest, read


def previous_version(run, model, pages):
    """Match a legacy revision to its exact predecessor. Never guess from the date alone."""
    diff = (model.get("revisionInfo") or {}).get("changes",[])
    if not diff:
        return []
    expected = list(pages[:-2])
    for change in sorted(diff,key=lambda c:c["page"]):
        i=change["page"]-1
        if i<0 or i>len(expected):
            return []
        if change["after"] is None:
            expected.insert(i, change["before"])
        elif i>=len(expected) or expected[i]!=change["after"]:
            return []
        else:
            expected[i]=change["before"]
    expected=[row for row in expected if row]
    topic=model["topic"]
    for path in sorted(run.parent.glob("ds-*/model.json"), reverse=True):
        if path.parent.name>=run.name:
            continue
        other=read(path)
        front=other.get("cover") or dict(label="封面",en=topic["cover"],cn=topic["title"])
        if other["topic"]==topic and [front,*other["pages"]]==expected:
            return [path.parent.name]
    return []


def plain(row):
    return {key:row[key] for key in ("label", "en", "cn")}


def manual_row(row, source, template=None, cover=False):
    check(type(row) is dict and set(row)=={"label","en","cn"} and
          all(isinstance(v,str) and v.strip() for v in row.values()), "请填好页名及中英文内容。")
    # A BD can correct an amount by explicitly saving both language versions.
    # In an existing production layout the original slot constraints still apply.
    if template:
        spec = template
    else:
        spec = dict(limit=110 if cover else 1800, cn_limit=1200, label_limit=60)
        if cover:
            spec["label"] = "封面"
        source = source+"\n"+"\n".join(row.values())
    return deepseek.checked_row(row, source, spec)


def apply(state, profile, data):
    mode, n = data.get("operation"), data.get("page")
    prepared = state["prepared"]
    targets = revisions.targets(state, profile)
    numbers = [row["page"] for row in targets]
    check(type(n) is int and n in numbers, "这页是固定内容，无法操作。")
    idx = numbers.index(n)
    pages = [plain(t) for t in targets]
    pick = poster_copy.pick_number(state)
    last_body = pick-1 if pick else len(pages)
    locked = set(state.get("locked",[]))
    info = dict(local=True, focus=n, changes=[])
    if mode=="lock":
        locked.symmetric_difference_update({n})
        info["note"] = "已锁定" if n in locked else "已解锁"
        return pages, sorted(locked), info

    check(n not in locked or mode=="insert", "请先解锁这页。")
    check(not prepared or mode=="edit", "模板页与镜头绑定。请先另存为自由稿再调整结构。")
    check(n!=1 or mode in ("edit","insert"), "封面保留在第一位。")
    check(n!=pick or mode=="edit", "Mr.Su 推荐独立保留在私信前，可以编辑或锁定。")
    source = state["source"]
    # Reindex locks along with their pages, including when an earlier page disappears.
    origins = numbers.copy()
    old = pages[idx]
    if mode=="edit":
        spec = targets[idx] if prepared else None
        new = manual_row(data.get("row"), source, spec, cover=n==1)
        check(n!=pick or poster_copy.is_pick(new), "请保留 Mr.Su 推荐的页名。")
        check(old!=new, "这页内容没有变化。")
        pages[idx] = new
        info.update(note="手动编辑",changes=[dict(page=n,before=old,after=new)])
    elif mode=="insert":
        new = manual_row(data.get("row"),source)
        pages.insert(idx+1,new)
        origins.insert(idx+1,None)
        info.update(note="新增正文",focus=n+1,changes=[dict(page=n+1,before=None,after=new)])
    elif mode=="remove":
        check(last_body>2, "请保留至少一页正文。")
        pages.pop(idx)
        origins.pop(idx)
        info.update(note="已删除正文",focus=min(n,len(pages)),changes=[dict(page=n,before=old,after=None)])
    elif mode=="merge":
        check(idx+1<last_body and n+1 not in locked, "下一页是固定内容或已锁定，不能合并。")
        merged = manual_row(data.get("row"),source)
        info.update(note="已合并相邻两页",changes=[dict(page=n,before=old,after=merged),
                    dict(page=n+1,before=pages[idx+1],after=None)])
        pages[idx:idx+2]=[merged]
        origins.pop(idx+1)
    elif mode=="split":
        pair=data.get("rows")
        check(type(pair) is list and len(pair)==2, "请填写拆分后的两页内容。")
        first,second=[manual_row(row,source) for row in pair]
        pages[idx:idx+1]=[first,second]
        origins.insert(idx+1,None)
        info.update(note="已拆成两页",changes=[dict(page=n,before=old,after=first),
                    dict(page=n+1,before=None,after=second)])
    elif mode=="move":
        to=data.get("to")
        check(type(to) is int and 2<=to<=last_body and to!=n, "只能在正文中更改顺序。")
        pages.insert(to-1,pages.pop(idx))
        origins.insert(to-1,origins.pop(idx))
        info.update(note=f"第 {n} 页移至第 {to} 页",focus=to)
    else:
        raise ValueError("未知的页面操作。")
    if not prepared:
        locked = {i for i,origin in enumerate(origins,1) if origin in locked}
        info["origins"]=origins
    return pages, sorted(locked), info


def confirmed(state, rows, info):
    # Keep new amounts through later rewordings without carrying deleted facts forward.
    approved = set(state.get("confirmedRows",[]))
    if info.get("local"):
        approved.update(digest(c["after"]) for c in info["changes"] if c["after"])
    source_numbers = deepseek.numbers(state["source"])
    return [digest(r) for r in rows if digest(r) in approved or deepseek.numbers(r["en"]) - source_numbers]
