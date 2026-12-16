"""Local feedback on comparable posts. No logins, publishing or fabricated zeros."""
from datetime import date
import csv
import math
from .base import check, write
from .planning import cell

IDENTITY = ["video_id", "school", "project", "angle", "platform", "account", "post_id", "posted_on"]
METRICS = ["views","retention_3s_pct","avg_seconds","complete_pct","shares","dms","qualified"]
FIELDS = IDENTITY + ["window_h", *METRICS, "notes"]


def template(path, job=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        if job:
            writer.writerow(dict(video_id=job["id"],school=job["school"]["id"],
                                 project=job["project"],angle=job["topic"]["angle"]))
    return path


def collect(paths):
    posts, observed = {}, {}
    for path in paths:
        with path.open(encoding="utf-8-sig",newline="") as f:
            rows = csv.DictReader(f)
            check(rows.fieldnames==FIELDS, f"请使用原始表头 {path}")
            for n,r in enumerate(rows,2):
                where = f"{path} 第 {n} 行"
                check(None not in r and all(v is not None for v in r.values()), f"列数不符 {where}")
                r = {k:v.strip() for k,v in r.items()}
                if not any(r[k] for k in FIELDS[4:]):
                    continue
                check(all(r[k] for k in IDENTITY+["window_h","views"]), f"缺少作品或观察时段 {where}")
                date.fromisoformat(r["posted_on"])
                for k in ["window_h",*METRICS]:
                    s = r[k]
                    if k.endswith("_pct"):
                        s = s.removesuffix("%")
                    v = float(s) if s else None
                    if v is not None:
                        check(math.isfinite(v) and v>=0, f"无效 {k} {where}")
                        if k.endswith("_pct"):
                            check(v<=100, f"百分比请填 0 到 100 {where}")
                        elif k!="avg_seconds":
                            check(v.is_integer(), f"{k} 需要整数 {where}")
                    r[k] = v
                check(r["window_h"]>0, f"观察时长需大于零 {where}")
                if r["qualified"] is not None and r["dms"] is not None:
                    check(r["qualified"]<=r["dms"], f"有效咨询超过去重私信人数 {where}")
                post = tuple(r[k] for k in ("platform","account","post_id"))
                identity = tuple(r[k] for k in ("video_id","posted_on","school","project","angle"))
                check(posts.setdefault(post,identity)==identity, f"同一帖子归属冲突 {where}")
                key = (*post, r["window_h"])
                check(observed.setdefault(key,r)==r, f"同一帖子同一时段有不同数据 {where}")
    return list(observed.values())


def rate(top, bottom, scale=1000):
    return None if top is None or not bottom else top*scale/bottom


def fmt(value,suffix=""):
    if value is None:
        return "—"
    return f"{value:.2f}".rstrip("0").rstrip(".")+suffix


def report(paths, target):
    rows = collect(paths)
    check(rows, "没有实测数据，先保留空表")
    lines = ["# Mr.Su 招生视频复盘", "",
             "每行是单个帖子的累计快照。不同窗口不相加，缺失值或零分母用 — 表示。"
             "先看播放和留存，再看每千播放私信和有效咨询。不同账号和发布时间可能影响表现。",""]
    for platform,hours in sorted({(r["platform"],r["window_h"]) for r in rows}):
        lines += [f"## {cell(platform)} · 发布后 {hours:g} 小时","",
                  "| 视频版本及方向 | 账号及帖子 | 发布日 | 播放 | 3 秒留存 | 均播秒 | 完播 | 分享 | 私信 | 有效咨询 | 千播分享 | 千播私信 | 千播有效 | 私信有效率 |",
                  "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        group = [r for r in rows if (r["platform"],r["window_h"])==(platform,hours)]
        for r in sorted(group,key=lambda r:-r["views"]):
            result = [cell(r["video_id"])+" · "+cell(r["angle"]),
                      cell(r["account"])+" / "+cell(r["post_id"]),r["posted_on"]]
            result += [fmt(r[k],"%" if k.endswith("_pct") else "") for k in METRICS]
            result += [fmt(rate(r[k],r["views"])) for k in ("shares","dms","qualified")]
            result.append(fmt(rate(r["qualified"],r["dms"],100),"%"))
            lines.append("| "+" | ".join(result)+" |")
        lines.append("")
        for r in group:
            if r["notes"]:
                lines.append(f"- {cell(r['post_id'])}　{cell(r['notes'])}")
        if len(group)<2:
            lines.append("暂时只有一条，保留作后续对照。")
        lines.append("")
    return write(target,"\n".join(lines))
