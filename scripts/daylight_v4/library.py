"""School-specific media catalogue. Originals are copied once by content hash."""
from pathlib import Path
import os
import shutil
from .base import ROOT, check, pairs, read, require, sha, slug, within, write

IMAGE = {".png", ".jpg", ".jpeg", ".webp"}
MOVIE = {".mp4", ".mov", ".webm"}

# A script can reserve a visual slot before a photo exists. This token is never
# serialized and cannot be supplied as an asset ID by a JSON design file.
PLANNED_SHOT = object()


def library(school):
    return within(ROOT / "work" / slug(school) / "library", ROOT / "work")


def store(folder, src, kinds):
    ext = src.suffix.lower()
    check(src.is_file() and ext in kinds, f"请提供有效本地素材 {src}")
    if kinds == IMAGE:
        from PIL import Image
        with Image.open(src) as im:
            im.verify()
    key = sha(src)
    target = within(folder / "objects" / (key + ext), folder)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with src.open("rb") as raw, target.open("xb") as f:
            shutil.copyfileobj(raw, f)
    check(sha(target) == key, f"素材损坏 {target.name}")
    return target.name


def ingest(path):
    manifest = read(path)
    school = slug(manifest["school"])
    folder = library(school)
    written = []
    for key, row in pairs(manifest["items"]):
        require(row, "file", "scene", "publisher", "source", "campus")
        check(type(row.get("anonymous")) is bool and type(row.get("cover")) is bool,
              f"{key} 请记录校名隐藏检查和封面适用性")
        data = {**row, "school": school, "id": key, "rights": row.get("rights") or "未注明"}
        data["file"] = store(folder, path.parent / row["file"], IMAGE)
        if row.get("clip"):
            clip = row["clip"]
            check(0 <= clip["start"] < clip["end"] and clip["start"] <= clip["still"] <= clip["end"],
                  f"{key} 原片入点、出点或代表帧时间无效")
            data["clip"] = {**clip, "file": store(folder, path.parent / clip["file"], MOVIE)}
        record = within(folder / f"{key}.json", folder)
        if record.exists():
            check(read(record) == data, f"保留已有素材 {key}，改用新编号")
        else:
            write(record, data)
        written.append(key)
    return written


def inventory(school):
    result = []
    for file in sorted(library(school).glob("*.json")):
        row = read(file)
        check(row["school"] == school, f"素材学校不匹配 {file}")
        result.append(row)
    return result


def local(row, clip=False):
    filename = row["clip"]["file"] if clip else row["file"]
    return within(library(row["school"]) / "objects" / filename, library(row["school"]) / "objects")


def asset(school, key, cover=False):
    if key is PLANNED_SHOT:
        return None
    sid = school["id"]
    row = read(within(library(sid) / f"{slug(key)}.json", library(sid)))
    check(row["school"] == sid and row["id"] == key, f"素材归属错误 {key}")
    check(not row.get("excluded"), f"该用途已排除 {key}")
    check(school.get("public") or row["anonymous"], f"可能露出校名或校徽 {key}")
    check(not cover or row["cover"], f"请为首帧选择以环境为主、适合封面的实景 {key}")
    for is_clip in ([False, True] if row.get("clip") else [False]):
        p = local(row, is_clip)
        check(p.is_file() and sha(p) == p.stem, f"缺少素材或内容已改动 {key}")
    return row


def brand():
    design = Path(os.getenv("MRSU_DESIGN", "D:/mr-su.com设计系统/daylight")).resolve()
    audio = Path(os.getenv("MRSU_AUDIO", ROOT / "output/daylight-02")).resolve()
    end = Path(os.getenv("MRSU_SIGNOFF", ROOT / "output/daylight-04")).resolve()
    files = {"font": design / "fonts/manrope-latin.woff2",
             "logo": design / "assets/Logos/mrsu-lockup-h-ink.png",
             "avatar": design / "assets/Portraits/mrsu-avatar-photo.jpg"}
    for key in ("loop", "score", "signature"):
        files[key] = audio / f"Daylight-{key}.wav"
    for ratio in ("3x4", "9x16"):
        files[ratio] = end / f"Signoff-{ratio}.png"
        files[ratio + "_clip"] = end / f"MrSu-signoff-v4-{ratio}.mp4"
    return files


def brand_hashes():
    paths = brand()
    missing = [str(p) for p in paths.values() if not p.is_file()]
    check(not missing, "缺少品牌文件\n" + "\n".join(missing))
    return {k: sha(p) for k, p in paths.items()}


def ffmpeg():
    binary = os.getenv("FFMPEG") or shutil.which("ffmpeg")
    if not binary:
        from imageio_ffmpeg import get_ffmpeg_exe
        binary = get_ffmpeg_exe()
    return binary


def browser(pl):
    chrome = os.getenv("MRSU_CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        for path in ("C:/Program Files/Google/Chrome/Application/chrome.exe",
                     "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
                     "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
            if Path(path).is_file():
                chrome = path
                break
    return pl.chromium.launch(executable_path=chrome or None, headless=True, args=[
        "--allow-file-access-from-files", "--force-color-profile=srgb", "--hide-scrollbars"])
