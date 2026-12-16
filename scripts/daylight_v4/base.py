"""Small shared helpers. Work is local and each published artifact is write-once."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json
import re
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RATIOS = {"3x4": 480, "9x16": 640}
FPS = 30
SIGNOFF = "I am Mr.Su, Secure your best admission in China!"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def slug(value):
    check(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][\w-]{0,63}", value, re.ASCII),
          f"编号只能使用英文字母、数字、下划线和短横线，收到 {value!r}")
    check(not re.fullmatch(r"CON|PRN|AUX|NUL|COM\d|LPT\d", value, re.I), f"保留名称 {value}")
    return value


def require(obj, *keys):
    missing = [k for k in keys if not str(obj.get(k) or "").strip()]
    check(not missing, f"缺少字段 {'、'.join(missing)}")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        if not isinstance(data, str):
            data = json.dumps(data, ensure_ascii=False, indent=2)
        f.write(data.rstrip() + "\n")
    return path


def digest(data):
    return sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def sha(path):
    with Path(path).open("rb") as f:
        h = sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def within(path, parent):
    p = Path(path).resolve()
    check(p.is_relative_to(Path(parent).resolve()), f"路径超出指定目录 {path}")
    return p


@contextmanager
def fresh(target):
    """Publish only after every check succeeds. Never reuse an existing directory."""
    target = Path(target).absolute()
    check(not target.exists(), f"已存在，保留原文件，请换新目录或版本号 {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "files"
        stage.mkdir()
        yield stage
        check(not target.exists(), f"不覆盖已有输出 {target}")
        stage.rename(target)


def pairs(rows):
    for key, value in rows.items():
        yield slug(key), value
