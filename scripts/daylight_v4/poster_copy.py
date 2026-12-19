"""Rules for student-facing poster text. Keep the editorial recommendation independent."""
import re
from .base import check

PICK = "Mr.Su 推荐"
HEADING = "Mr.Su’s Pick"
WORD_LIMIT = 12


def is_pick(row):
    return row.get("label") == PICK


def pick_number(state):
    if not state.get("prepared") and len(state.get("pages",[])) >= 4 and is_pick(state["pages"][-3]):
        return len(state["pages"])-2
    return None


def body(state):
    return state["pages"][1:-3] if pick_number(state) else state["pages"][1:-2]


def count(text):
    return sum(bool(re.search(r"[a-z0-9]",token,re.I)) for token in text.split())


def compact_line(text):
    """Use poster notation for rates and lists, without cutting text or amounts."""
    if count(text)<=WORD_LIMIT:
        return text
    text=re.sub(r"(\d) per (semester|year|month|day)\b",r"\1/\2",text,flags=re.I)
    if count(text)>WORD_LIMIT:
        text=re.sub(r"\b(bachelor[’']s) or (master[’']s)\b",r"\1 / \2",text,flags=re.I)
    return text


def concise_error(row):
    if not isinstance(row,dict) or not isinstance(row.get("en"),str):
        return ""
    en = row["en"]
    if count(en)>WORD_LIMIT:
        return f"英文 {count(en)} 词，精简至 {WORD_LIMIT} 词以内"
    if re.search(r"\b(?:you|students) can\b|\bapply to continue\b|^\s*after\b[^.]*\bapply\b|^\s*apply (?:for|to)\b",en,re.I):
        return "去掉口播式引导，直接列项目、费用或条件"
    return ""


def basis(quote,source):
    def compact(value):
        return re.sub(r"[\W_]+","",value).casefold()
    return (isinstance(quote,str) and 3<=len(compact(quote)) and len(quote)<=180
            and compact(quote) in compact(source))


def issues(data,source,initial,*,template=False):
    """Only inspect newly generated copy. A keep marker is never sent for rewriting."""
    if "question" in data:
        return {}
    errors = {}
    if initial:
        pick=data.get("recommendation")
        if not isinstance(pick,dict) or not basis(pick.get("quote"),source):
            errors["recommendation"]="缺少独立推荐或 quote 不是 BD 原话。请逐字摘取原话。"
        elif not all(isinstance(pick.get(k),str) and pick[k].strip() for k in ("en","cn")):
            errors["recommendation"]="请补全双语推荐。"
        elif problem:=concise_error(pick):
            errors["recommendation"]=problem
    for key,row in fields(data).items():
        if key=="recommendation":
            continue
        if "changes" not in data and not template:
            check(not re.search(r"mr\.?\s*su|苏老师推荐|^推荐$",str(row.get("label","")),re.I),
                  "Mr.Su 推荐不能与正文重复，原稿已保留。")
        if problem:=concise_error(row):
            errors[key]=problem
    return errors


def fields(data):
    rows = data.get("pages",data.get("body",data.get("changes",[])))
    if not isinstance(rows,list):
        return {}
    out = {f"p{i}":r for i,r in enumerate(rows,1) if isinstance(r,dict) and "keep" not in r}
    if isinstance(data.get("recommendation"),dict):
        out["recommendation"]=data["recommendation"]
    return out



def verify(rows):
    check(len(rows)>=2 and is_pick(rows[-1]) and not any(is_pick(r) for r in rows[:-1]),
          "正文后必须单独保留一页 Mr.Su 推荐。原稿已保留。")


def markdown(page, prefix=""):
    heading=HEADING+" · "+PICK if is_pick(page) else page["label"]
    en=page["en"].replace("\n","  \n")
    cn=page["cn"].replace("\n","  \n")
    return f"## {prefix}{heading}\n\n{en}\n\n{cn}"
