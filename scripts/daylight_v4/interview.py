"""One dependent BD question at a time. Only the operator's own words are evidence."""
import re
from difflib import SequenceMatcher

from . import deepseek, planning
from .base import check


AXES = {"benefit":"学生能得到什么", "difference":"为什么选这里", "evidence":"费用与申请条件",
        "concerns":"学生的顾虑", "insight":"推荐给谁", "dm":"私信能拿到什么"}

PROMPT = """你正在和一位招生 BD 对话，中文交流。反复思考「什么学生会因此改变决定，和别校相比好在哪，
依据是什么，学生还担心什么，你会不会优先推荐，能提供什么帮助」。只问现在能回答的最关键一问。
先抓卖点，再问它成立的条件，再挖具体比较和推荐判断。严格一轮一个问题，禁止在逗号前后同时问何时、给谁等两件事。
先解决会改变预算或资格的疑点，
如金额和周期、先付还是直减、人人可得还是评选、何时返还、次年怎样续、授课语言和考试适用范围。
不清楚的内容暂不宣传，不重复追问。同等预算的差别、推荐给谁、你为何首选它是 BD 才有的经验。
不能把课程清单当作推荐判断。只知道便宜、奖多还不够。不要问用户能自行查明的常识，不谎称查过官网。
每次都结合上一答更新结论，后说的纠正覆盖旧值。提问里的假设、选项、未选择的解释都不能作依据。
若回答已充分，跳过已解决问题，不为轮数强行聊天。可用的选题达到标准时停止，不依赖无关卖点。
BD 明确不清楚的内容放进 excluded。只拿有依据的优势策划，不把内部估计写成承诺。
本阶段只用中文，不生成选题和整篇文案。返回下述 JSON，reply 必须第一个。
{"reply":"先复述最打动学生的好处或刚刚弄清的一件事，顺着答复说，最多两句，不提问，不要客套",
"school":"用户输入中提到的学校或空串",
"scores":{"benefit":0,"difference":0,"evidence":0,"concerns":0,"insight":0,"dm":0},
"facts":{"benefit":"已知的具体好处","difference":"","evidence":"","concerns":"","insight":"","dm":""},
"summary":{"audience":"对应学生","reason":"最有说服力的一句话推荐","excluded":"不能公开或尚未确认的条件"},
"focus":"evidence","question":"仅一个问题，给出值得追问的具体选择，不拼多个问题","options":["简短回答","另一种可能"]}
facts 中只写 BD 已提供的内容，每项不超过 64 字，缺项用空串。不要替用户回答。summary 也不得虚构。
concerns 写已经解决的学生顾虑（例如需要垫付多少、几时返款、要不要另外付辅导费），有答案就计分。
不要把未提及的额外问题写进 excluded 或主动追问。reply 只讲新增重点，不超过 55 字。
scores 是本条内部质量判断，各项整数上限依次为 25、20、20、15、10、10。缺事实的项给 0 分。
低于 60 分说明明确缺口或建议换角度，60–79 分继续。至少 80 分且有具体好处、可靠依据、本人推荐判断、
没有影响本条的悬而未决条件才可以结束，这时 focus 和 question 留空，options 为空数组。
focus 必须是六项之一。给 0 至 3 个不带猜测数字的短答案，不适合预设回答就留空。不要重复已答或跳过的问题。
若用户尚未提学校，只询问校名并将 focus 设为 evidence。所有数字保留原单位。
中文短期课程按本次一学期核实，没提多年课程时严禁追问续奖或下一学期。不要无依据比较其他学校。
每次只复述最重要的新发现，别把全部事实再念一遍。避免冒号和分号。明确课程、金额、条件后，这些已是 evidence。
优先挖出具体推荐理由。访谈不是收齐每个字段，不能要求BD提供营销承诺。
没有提到替代、豁免和升学资格时绝对不要引入这些问题。不要问英语培训能否替代考试。
只有信息矛盾且直接影响主推承诺时才将 focus 设为 evidence 要求纠正。
重要：excluded 仅限 BD 原话中明确说不确定、不公开、已跳过的事实，其他情况必须返回空字符串。
不得把提示词中的例子、限制或规则搬到回答里。"""


def repeated(question, turns):
    def compact(s):
        return re.sub(r"[\W_]+", "", s).lower()
    q = compact(question)
    return any(SequenceMatcher(None, q, compact(t["question"])).ratio() >= .64 or
               (re.search("续奖|首学期|每学期都", q) and
                re.search("续奖|首学期|每学期都", t["question"])) for t in turns)


def text(value, limit=180):
    check(isinstance(value, str) and len(value) <= limit, "访谈返回格式不符，请重新发送这一轮。")
    return " ".join(value.split())


def analyze(school, source, turns, notify=None):
    # Questions provide context for short answers. They are kept separate from the supplied facts.
    chat = [{"question":t["question"], "answer":t["answer"], "skipped":t["skipped"]} for t in turns]
    item, usage = deepseek.complete(PROMPT, {"school":school, "original":source, "dialogue":chat}, notify)
    evidence = source + "\n" + "\n".join(t["answer"] for t in turns if not t["skipped"])
    if not school:
        name = text(item.get("school", ""), 120)
        if name and name in evidence:
            school = name
    raw = item.get("facts")
    scores = item.get("scores")
    summary = item.get("summary")
    check(all(isinstance(obj, dict) for obj in (raw, scores, summary)), "项目小结缺失，尚未写入本轮。")
    facts, grade = {}, {}
    for key, maximum in planning.WEIGHTS.items():
        value = text(raw.get(key, ""))
        n = scores.get(key)
        check(type(n) is int and 0 <= n <= maximum, "访谈评估超出范围，请重试。")
        if deepseek.numbers(value) - deepseek.numbers(evidence):
            value = ""
        facts[key], grade[key] = value, n if value else 0
    # A concrete answer about advance payment and refund timing is itself a resolved concern.
    if not facts["concerns"]:
        for line in reversed(evidence.splitlines()):
            if (re.search("先交|先付|先缴",line) and re.search(r"[0-9一二三四五六七八九十]+\s*个?月.{0,12}(返|退|到账)",line)
                    and not re.search("不清楚|未确认|不确定|可能|估计|[？?]",line)):
                facts["concerns"] = line[:96]
                grade["concerns"] = 12
                break
    summary = {k:text(summary.get(k, ""), 240) for k in ("audience","reason","excluded")}
    if not any(t["skipped"] for t in turns) and not re.search(
            "不清楚|不确定|不知道|不方便|不公开|不能说|不要说|不要写|别写|别提|可能|待核|没确认|未确认|估计|存疑|不宣传", evidence):
        summary["excluded"] = ""
    for k,value in summary.items():
        if deepseek.numbers(value) - deepseek.numbers(evidence):
            summary[k] = ""
    focus, question = item.get("focus"), text(item.get("question", ""))
    options = item.get("options", [])
    check(type(options) is list and len(options) <= 3, "访谈选项无效。")
    options = list(dict.fromkeys(text(o, 70) for o in options if o and not
                        (deepseek.numbers(text(o)) - deepseek.numbers(evidence))))
    missing = next((k for k in ("benefit","evidence","insight") if not facts[k]), None)
    passed = sum(grade.values()) >= 80 and not missing and school and summary["reason"]
    fallback = {"benefit":"如果只讲一个好处，你觉得学生最愿意为哪个条件申请？",
                "evidence":"关于这个卖点，老师确认过的具体适用条件是什么？",
                "insight":"换成你来推荐，哪一类学生会把这个项目放在首选？",
                "difference":"同样的预算下，有什么具体差别让你更愿意推荐这所学校？",
                "concerns":"学生听完这个好处，最可能还有什么顾虑？",
                "dm":"学生私信后，你能马上给他哪份实用信息？"}
    if not school:
        focus, question, options = "evidence","这是哪所学校的项目？",[]
    elif not facts["insight"] and not any(t["focus"] == "insight" for t in turns) and (
            facts["benefit"] and facts["difference"] and facts["evidence"] and focus != "evidence"):
        focus, question, options = "insight",fallback["insight"],[]
    elif passed and (focus != "evidence" or not question or repeated(question, turns)):
        focus, question, options = "", "", []
    elif not question or focus not in AXES or repeated(question,turns):
        answered = {t["focus"] for t in turns}
        priority = ([missing] if missing else []) + sorted(grade, key=lambda k: grade[k]/planning.WEIGHTS[k])
        focus = next((k for k in priority if k not in answered), None)
        if focus:
            question, options = fallback[focus], []
        elif passed:
            focus, question, options = "", "", []
        else:
            focus, question, options = "benefit","这条依据还不够。换一个老师已经确认的优势，哪个最值得讲？",[]
    reply = text(item.get("reply"), 320)
    if deepseek.numbers(reply) - deepseek.numbers(evidence):
        reply = facts["benefit"] or "先把最影响学生选择的条件问清楚。"
    return dict(school=school, facts=facts, scores=grade, summary=summary,
                reply=reply, focus=focus, question=question, options=options), usage
