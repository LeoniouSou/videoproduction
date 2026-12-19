"""Apply BD edits to the numbered pages in the review, without replacing the rest."""
import re
import unicodedata
from itertools import zip_longest

from . import deepseek, poster_copy
from .base import check, digest


def targets(state, profile):
    if not state["prepared"]:
        # The cover is editable. The contact request and brand signoff are fixed.
        return [dict(row, page=i, limit=110 if i == 1 else 280)
                for i, row in enumerate(state["pages"][:-2], 1)]
    slots = []
    for spec, row in zip(profile["slots"], state["edits"], strict=True):
        number = 0 if spec["target"] == "intro" else state["pageKeys"].index(spec["target"])+1
        slots.append(dict(row, page=number, goal=spec["goal"], limit=spec["limit"],
                          no_numbers=spec.get("no_numbers", False)))
    return slots


def requested_pages(note, selected):
    digits = {c:i for i,c in enumerate("零一二三四五六七八九十")}
    refs = re.findall(r"第\s*(\d+|[一二三四五六七八九十])\s*[页屏张]", note)
    pages = {int(n) if n.isdigit() else digits[n] for n in refs}
    if selected is not None:
        check(type(selected) is int and (not pages or pages == {selected}),
              "所选页和要求里的页码不同，请改一下页码，或取消指定页面。")
        return {selected}
    if not pages and re.search("封面|首屏|首页", note):
        return {1}
    return pages


def words(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def asks_for_clarity(note):
    return bool(re.search(
        r"看不[懂明]|[听聽]不懂|[没沒]看懂|不明白|不理解|[什甚][么麼]意思|啥意思|"
        r"想表[达達]|想[说說][什啥]|不清[楚晰]|太[绕繞]|[说說]人[话話]|[讲講写寫说說]得?(?:清楚|明白)|"
        r"unclear|don['’]?t understand|what (?:do you|does .+?) mean", note,re.I))


def wording(text):
    # Student copy must change, even if the model also returns a new translation.
    return re.findall(r"\w+",words(text).casefold())


def study_years(text):
    """Only pick up time already spent studying, not tuition periods or page numbers."""
    years=set()
    for num in re.findall(r"(?:读|讀|学|學)(?:满|滿|了|过|過|完|中文|汉语|语言|語言|\s)*"
                          r"(\d{1,2}|[一二三四五六七八九十两兩])\s*年",text):
        years.update(deepseek.numbers(num.replace("兩","两")+"年"))
    return years


def asks_to_condense(note):
    compact = re.sub(r"[\s，,、]", "", note)
    return bool(re.search(
        r"(?:一|1)句话.{0,5}(?:一|1)个?(?:画面|页面|屏|页)|"
        r"(?:每|一|1)个?(?:画面|页面|屏|页).{0,6}(?:一|1)句话|"
        r"页数太多|画面太碎|太多页|合并.{0,5}(?:页|屏|画面)|压缩页数", compact))


def reflow(body, state, note, usage):
    check(isinstance(body,list) and body, "请保留至少一页正文。")
    before = poster_copy.body(state)
    pick = poster_copy.pick_number(state)
    locked = set(state.get("locked", []))
    remaining = locked - {1,pick}
    new_locks = locked & {1}
    rows = []
    for index,row in enumerate(body,2):
        if type(row) is dict and set(row)=={"keep"}:
            keep=row["keep"]
            check(type(keep) is int and keep in remaining, "模型引用了无效的锁页，原稿已保留。")
            rows.append(before[keep-2])
            remaining.remove(keep)
            new_locks.add(index)
            continue
        check(isinstance(row,dict) and set(row)=={"en","cn","label"}, "正文页格式不完整，已保留原稿。")
        rows.append(row if row in before else deepseek.checked_row(row,state["source"],{}))
    check(not remaining, "模型未保留所有锁页，原稿未变。请指定要改的其他页面。")
    diff = [dict(page=i,before=a,after=b) for i,(a,b) in
            enumerate(zip_longest(before,rows),2)
            if not a or not b or any(words(a[k])!=words(b[k]) for k in ("en","cn"))]
    check(diff, "这次没有改动，已保留原稿和你的意见。")
    if pick:
        rows.append(state["pages"][pick-1])
        if pick in locked:
            new_locks.add(len(rows)+1)
    return [state["pages"][0], *rows], usage, dict(note=note,changes=diff,locked=sorted(new_locks))


def revise(state, profile, topic, note, selected, interview):
    all_rows = targets(state, profile)
    locked = set(state.get("locked",[]))
    manual = [p for p in state["pages"] if digest(p) in state.get("confirmedRows",[])]
    if manual:
        source = state["source"]+"\n"+"\n".join(p["en"]+" "+p["cn"] for p in manual)
        state = dict(state,source=source)
    can_reflow = selected is None and not state["prepared"]
    pick = poster_copy.pick_number(state)
    condense = can_reflow and len(poster_copy.body(state))>1 and asks_to_condense(note)
    restructure = condense or (can_reflow and bool(re.search(
        r"(?:合并|拆分|拆成|调整顺序|(?:删|去掉|移除|增加|新增|添加|加|补|插入).{0,5}[页屏])",note)))
    requested = requested_pages(note, selected)
    mentions_pick = pick and (pick in requested or re.search(r"推荐页|推荐理由|mr\.?\s*su",note,re.I))
    if restructure:
        check(not mentions_pick,"Mr.Su 推荐独立保留，请点该页「AI 改稿」调整文字。")
        requested = set()
    elif mentions_pick and not requested:
        requested = {pick}
    check(not requested.intersection(locked), "指定的页面已锁定，请先解锁。")
    allowed = {r["page"]:r for r in all_rows if r["page"] not in locked and
               (r["page"]!=pick or pick in requested) and
               (not requested or r["page"] in requested)}
    check(requested <= allowed.keys(), "所选页面是固定内容或页码超出范围。请在可改页点「改这页」。")
    check(allowed or restructure, "所有可改页都已锁定。")
    request = dict(facts=state["source"], topic=topic, feedback=note, allow_reflow=restructure, condense=condense,
                   targets=list(allowed.values()), interview=interview, locked=sorted(locked),manual_facts=manual)
    clarify = not restructure and asks_for_clarity(note) and not re.search(
        r"只[改写看]中文|英文不[改动变]|只[改换]标题|只[改换]页名",note)
    if clarify:
        request["clarify"]=True
    if pick and requested=={pick}:
        request["editing_pick"]=True
        request["previous_page"]=state["pages"][pick-2]
        if not re.search(r"删|去掉|不要|不提|不用|不写|别写|移除",note):
            years=study_years(note) & study_years(state["source"])
            if years:
                request["confirmed_durations"]=[n+"年" for n in sorted(years)]
    if restructure:
        request["targets"] = [r for r in all_rows if r["page"]!=pick and (not condense or r["page"]!=1)]
        request["locked"] = sorted(locked-{pick})
    result, usage = deepseek.poster_response(deepseek.CONDENSE if condense else deepseek.REVISE, request)
    if restructure and set(result)=={"body"}:
        return reflow(result["body"],state,note,usage)
    if clarify and requested and set(result)=={"question"} and usage.get("passes",1)==1:
        # The page and task are known. A second pass may still request a missing fact.
        result={"changes":[]}
    changes = page_changes(result,state,allowed,note,clarify,condense)
    missing = requested - {c["page"] for c in changes}
    if not restructure and (missing or not changes) and usage.get("passes",1)==1:
        # Retry only a completed, ineffective answer. Never retry transport failures.
        retry = {n:t for n,t in allowed.items() if not missing or n in missing}
        second = dict(request,targets=list(retry.values()),rewrite=True)
        result,extra = deepseek.poster_response(deepseek.REVISE,second)
        usage = dict(usage,tokens=usage["tokens"]+extra["tokens"],passes=2)
        changes.extend(page_changes(result,state,retry,note,clarify,False))
    updates = {c["page"]:c["after"] for c in changes}
    check(changes, "这次没有改动。AI 未给出不同的文案，原稿和意见已保留。")
    check(requested <= updates.keys(), "部分指定页没有改动，整份原稿和意见已保留。")
    rows = [updates.get(r["page"], {k:r[k] for k in ("label","en","cn")}) for r in all_rows]
    return rows, usage, dict(note=note, changes=changes)


def page_changes(result,state,allowed,note,clarify,condense):
    if set(result)=={"question"} and isinstance(result["question"],str):
        raise ValueError("这次没有改动，原稿已保留。"+result["question"][:180])
    check(not condense, "这次未能合并正文，已保留原稿和意见。")
    items = result.get("changes")
    check(set(result) == {"changes"} and isinstance(items, list), "改稿格式不完整，已保留原稿。")
    seen, changes = set(), []
    pick = poster_copy.pick_number(state)
    for item in items:
        if pick and isinstance(item,dict) and item.get("page")==pick:
            item={k:v for k,v in item.items() if k not in ("quote","basis")}
        check(type(item) is dict and {"page","en","cn"} <= item.keys() <= {"page","label","en","cn","meaning"},
              "改稿缺少页码或双语文字，已保留原稿。")
        n = item["page"]
        check(type(n) is int and n in allowed and n not in seen, "模型返回的页码不匹配，已保留原稿。")
        seen.add(n)
        target = allowed[n]
        before = {k:target[k] for k in ("label","en","cn")}
        spec = {"limit":target["limit"], "no_numbers":target.get("no_numbers",False)}
        if state["prepared"] or n in (1,pick):
            spec["label"] = target["label"]
        row = dict(en=item["en"], cn=item["cn"], label=spec.get("label",item.get("label",target["label"])))
        try:
            after = deepseek.checked_row(row, state["source"], spec)
        except deepseek.BilingualMismatch as exc:
            if len(items)==1:
                exc.correction=dict(page=n,row=row)
            raise
        visible = ("en",) if n == 0 else ("en","cn")
        if "label" not in spec and re.search("标题|页名|小标", note):
            visible += ("label",)
        if clarify and wording(before["en"])==wording(after["en"]):
            continue
        if any(words(before[k]) != words(after[k]) for k in visible):
            change=dict(page=n,before=before,after=after)
            if clarify and item.get("meaning"):
                try:
                    change["meaning"]=deepseek.checked_text(item["meaning"],160,state["source"])
                except ValueError:
                    # A bad optional aside must not block valid student copy.
                    pass
            changes.append(change)
    return changes
