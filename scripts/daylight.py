"""Local Daylight commands. Run from the repository root."""
from argparse import ArgumentParser
from pathlib import Path
import json
import sys
from daylight_v4 import copydesk, library, performance, planning, review
from daylight_v4.base import ROOT, check, read, write


def doctor():
    from playwright.sync_api import sync_playwright
    from daylight_v4.production import run
    from daylight_v4.visual_check import detector
    detector()
    library.brand_hashes()
    run(["-version"])
    with sync_playwright() as pl:
        b = library.browser(pl)
        print("Chromium", b.version)
        b.close()
    print("Daylight 字体、字标、头像、配乐与双画幅片尾齐全。",library.ffmpeg())


def main():
    parser = ArgumentParser(description="Mr.Su · 招生选题、动态海报和真人口播稿")
    commands = parser.add_subparsers(dest="cmd",required=True)

    def command(name, description, *fields):
        sub = commands.add_parser(name,help=description,description=description)
        for field in fields:
            sub.add_argument(field,type=str if field in {"school","codes","id"} else Path)
        return sub

    command("doctor","检查本机品牌素材、浏览器和 FFmpeg")
    command("plan","生成选题总览、专业表和简短策划卡","brief","target")
    command("select","根据用户的选题决定保存所选编号","brief","codes","folder")
    command("draft","仅输出双语文字稿，支持动态海报和真人口播","selection","script")
    command("approve-copy","仅按用户明确确认登记对应的文案版本","folder","id")
    command("check-speech","离线核对制作计划和已通过的英文口播","plan")
    command("assets","检索该校的本地素材清单","school")
    command("ingest","归档本校的实景照片及原片","manifest")
    command("cover-options","确认文案后生成带英文图注的封面选图板","copy_folder","options","target")
    p = command("review","生成实际封面、分镜和英文文案","selection","design")
    p.add_argument("--previous",type=Path,help="对比旧版审稿目录")
    command("approve","仅记录用户对整套设计的明确确认","folder","id")
    command("render","只合成已确认的指定版本","folder","target")
    command("template","创建空白复盘表","target")
    p = command("report","按平台和观察时长分组比较实测数据","target")
    p.add_argument("files",nargs="+",type=Path)
    a = parser.parse_args()
    check(Path.cwd().resolve()==ROOT, f"请在项目根目录运行 {ROOT}")
    if a.cmd=="doctor":
        doctor()
    elif a.cmd=="plan":
        print(write(a.target,planning.plan(read(a.brief))))
    elif a.cmd=="select":
        for code in planning.select(read(a.brief),a.codes,a.folder):
            file = a.folder/code/"selected.json"
            print(file,"、".join(read(file)["issues"]) or "可写纯文字稿，确认文案后再制作")
    elif a.cmd=="draft":
        folder = copydesk.draft(a.selection, read(a.script))
        print(read(folder/"record.json")["id"], folder/"copy.md")
    elif a.cmd=="approve-copy":
        print("已记录文案确认",copydesk.approve(a.folder,a.id))
    elif a.cmd=="check-speech":
        print("口播原文校验通过",copydesk.approved_speech(read(a.plan),a.plan.parent))
    elif a.cmd=="assets":
        print(json.dumps(library.inventory(a.school),ensure_ascii=False,indent=2))
    elif a.cmd=="ingest":
        print("已入库或复用",", ".join(library.ingest(a.manifest)))
    elif a.cmd=="cover-options":
        from daylight_v4.cover_options import board
        print(board(a.copy_folder, read(a.options), a.target))
    elif a.cmd=="review":
        folder = review.preview(a.selection,a.design,a.previous)
        print(read(folder/"job.json")["id"],folder/"index.html")
    elif a.cmd=="approve":
        print("已记录",review.approve(a.folder,a.id))
    elif a.cmd=="render":
        from daylight_v4.production import render
        print(render(a.folder,a.target)/"public/index.html")
    elif a.cmd=="template":
        print(performance.template(a.target))
    elif a.cmd=="report":
        print(performance.report(a.files,a.target))


if __name__=="__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, ImportError, TypeError, IndexError) as err:
        print(f"未完成　{err}",file=sys.stderr)
        sys.exit(1)
