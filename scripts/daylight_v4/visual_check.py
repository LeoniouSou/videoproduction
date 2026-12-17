"""Local source screening for Daylight. No identity recognition or face storage."""
from pathlib import Path
import re

from .base import check
from .library import local
from .story import protect


VIEWS = {"backs": "集体背影", "hands": "手部动作", "distant": "不露脸的远景"}


def scene_label(choice, key, school):
    """The editor verifies what is pictured. Labels are public, even on an anonymous topic."""
    label = choice.get("label_en")
    check(isinstance(label, str) and re.search("[A-Za-z]", label)
          and label == label.strip() and re.fullmatch(r"[A-Za-z0-9 &.,'’()\-–]+", label),
          f"{key} 请用 label_en 填写简短英文场景名，如 West Gate 或 Reading Room")
    protect(label, school)
    return label


def detector():
    try:
        import cv2
    except ImportError as exc:
        raise ValueError("请安装 requirements-daylight.txt 中的 OpenCV 后再检查人物") from exc
    models = Path(cv2.data.haarcascades)
    detectors = tuple(cv2.CascadeClassifier(str(models / f"haarcascade_frontalface_{name}.xml"))
                      for name in ("default", "alt2"))
    check(all(not model.empty() for model in detectors), "人脸检测器加载失败，请检查 OpenCV 安装")
    return detectors


def face_flag(source, preview, detectors):
    """A second, larger view helps catch small faces at the far end of a classroom."""
    import cv2
    normal, distant = detectors
    if len(normal.detectMultiScale(preview, scaleFactor=1.1, minNeighbors=6, minSize=(32, 32))):
        return True
    scale = min(2.0, 1920 / max(source.shape))
    large = cv2.resize(source, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    return bool(len(distant.detectMultiScale(large, scaleFactor=1.08, minNeighbors=7,
                                             minSize=(20, 20))))


def samples(row):
    """Check the actual still and also the selected motion interval, not the brand layers."""
    import cv2
    import numpy as np
    from PIL import Image, ImageOps
    with Image.open(local(row)) as image:
        yield "静帧", np.asarray(ImageOps.exif_transpose(image).convert("L"))
    clip = row.get("clip")
    if not clip:
        return
    vid = cv2.VideoCapture(str(local(row, True)))
    try:
        fps = vid.get(cv2.CAP_PROP_FPS)
        check(vid.isOpened() and fps > 0, f"{row['id']} 无法检查视频")
        first = round(clip["start"] * fps)
        last = max(first, round(clip["end"] * fps) - 1)
        every = max(1, round(fps / 4))
        if first:
            check(vid.set(cv2.CAP_PROP_POS_FRAMES, first), f"{row['id']} 无法定位入点")
        for i in range(first, last + 1):
            check(vid.grab(), f"{row['id']} 视频区间无法解码")
            if (i - first) % every == 0 or i == last:
                ok, frame = vid.retrieve()
                check(ok, f"{row['id']} 抽帧失败")
                yield f"{i / fps:.2f}s", cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    finally:
        vid.release()


def check_reuse(job):
    """Stored filenames start with a content hash. A rename or new ID is not a new shot."""
    used = {}
    for n, page in enumerate(job["pages"], 1):
        for key in page["media"]:
            row = job["sources"][key]
            identities = [("素材编号", key), ("图片", Path(row["file"]).stem)]
            if row.get("clip"):
                identities.append(("视频", Path(row["clip"]["file"]).stem))
                if row.get("original"):
                    identities.append(("原片", row["original"]))
            for token in identities:
                check(token not in used, f"第 {n} 页 {key} 与第 {used.get(token)} 页重复使用同一{token[0]}")
                used[token] = n


def fingerprint(gray):
    """Small scene descriptors stay in memory and are discarded after each review."""
    import cv2
    scale = min(1, 640 / max(gray.shape))
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    points, features = cv2.ORB_create(nfeatures=450).detectAndCompute(small, None)
    thumb = cv2.resize(small, (32, 32), interpolation=cv2.INTER_AREA)
    return thumb, points, features


def same_shot(a, b):
    """Look for the same photo after resizing, recompression or reframing."""
    import cv2
    import numpy as np
    if cv2.absdiff(a[0], b[0]).mean() < 2 and a[0].std() > 8:
        return True
    if a[2] is None or b[2] is None or min(len(a[2]), len(b[2])) < 16:
        return False
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(a[2], b[2], k=2)
    good = [m for m, n in pairs if m.distance < .72 * n.distance]
    if len(good) < 16:
        return False
    src = np.float32([a[1][m.queryIdx].pt for m in good])
    dst = np.float32([b[1][m.trainIdx].pt for m in good])
    _, mask = cv2.estimateAffinePartial2D(src, dst, ransacReprojThreshold=3)
    if mask is None or mask.sum() < max(16, .65 * len(good)):
        return False
    # A common corner badge alone should not count as a repeated frame.
    return all(cv2.contourArea(cv2.convexHull(points[mask.ravel() > 0])) > 2500
               for points in (src, dst))


def scan(row, detectors, previous):
    import cv2
    hits = []
    views = []
    # Do not count the representative still or a held shot as a replay.
    cuts = []
    count = 0
    for point, source in samples(row):
        count += 1
        gray = source
        scale = min(1, 1000 / max(source.shape))
        if scale < 1:
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if face_flag(source, gray, detectors):
            hits.append(point)
        view = fingerprint(gray)
        if point != "静帧":
            thumb = view[0]
            if not cuts or cv2.absdiff(thumb, cuts[-1][1]).mean() > 35:
                for start, earlier in cuts[:-1]:
                    if thumb.std() > 8 and cv2.absdiff(thumb, earlier).mean() < 3:
                        raise ValueError(f"{row['id']} 片段内 {point} 与 {start} 疑似重复镜头")
                cuts.append((point, thumb))
        if views and cv2.absdiff(view[0], views[-1][1][0]).mean() < 3:
            continue
        for label, other in previous:
            check(not same_shot(view, other), f"{row['id']} {point} 与 {label} 疑似重复镜头，请换素材")
        views.append((row["id"] + " " + point, view))
    previous.extend(views)
    return {"samples": count, "flags": hits}


def inspect(job, review):
    """Check the editor's visual rationale and flag suspected faces in campus footage."""
    check(isinstance(review, dict), "缺少 visual_review，请按 references/daylight-tools.md 核对配图")
    check_reuse(job)
    cover = job["pages"][0]["media"][0]
    decisions = review.get("assets")
    check(isinstance(decisions, dict) and set(decisions) == set(job["sources"]),
          "visual_review.assets 必须逐项覆盖本版实际使用的素材")
    check(review.get("focus") in ("program", "housing") and
          isinstance(review.get("cover_reason"), str) and review["cover_reason"].strip(),
          "请记录主推项目或房型，以及去掉价格后首图为什么仍能吸引学生")
    detectors = detector()
    results, errors, previous = {}, [], []
    for key, row in job["sources"].items():
        choice = decisions[key]
        check(isinstance(choice, dict), f"{key} 缺少人物与场景核对")
        scene_label(choice, key, job["school"])
        kind, people, view = choice.get("kind"), choice.get("people"), choice.get("view")
        check(kind in ("campus", "city", "study", "housing", "detail", "illustration", "life"),
              f"{key} 请核对画面类型")
        if key == cover:
            if kind in ("detail", "illustration") or re.search(
                    r"床头|床铺特写|枕头|局部特写|headboard|pillow|bedside", row["scene"], re.I):
                errors.append(f"{key} 局部或示意图不能代表整条招生项目，请换能看清环境的实景封面")
            elif review["focus"] != "housing" and (kind == "housing" or re.search(
                    r"宿舍|床位|双人间|dorm|twin room", row["scene"], re.I)):
                errors.append(f"{key} 项目封面不能只展示住宿，请用校园、城市或教学场景")
            if people == "unidentifiable" and (kind != "campus" or view != "distant"):
                errors.append(f"{key} 首帧和海报以校园景观为主，人物只可作不露脸的远景点缀")
        elif not isinstance(choice.get("benefit"), str) or not choice["benefit"].strip():
            errors.append(f"{key} 请用 benefit 说明学生从这张图能多看到什么具体好处")
        if people == "unidentifiable":
            if not isinstance(view, str) or view not in VIEWS:
                errors.append(f"{key} 请核实不露脸的拍摄角度 view（backs、hands 或 distant）")
        elif people != "none" or view is not None:
            errors.append(f"{key} 校园素材请用无人或不露脸的场景，不用教师或学生正脸及个人特写")
        result = results[key] = scan(row, detectors, previous)
        if result["flags"]:
            explanation = choice.get("false_positive")
            if people != "none" or not isinstance(explanation, str) or not explanation.strip():
                errors.append(f"{key} 疑似人脸（{', '.join(result['flags'][:3])}），请复核讲台、屏幕、路人和倒影，换用不露脸的画面")
    check(not errors, "配图检查未通过\n" + "\n".join(errors))
    return {**review, "scan": results}
