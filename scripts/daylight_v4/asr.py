"""Short voice notes. No recording, temporary URL, or credential is persisted."""
import base64
import http.client
import json
import os

from .base import check

MODEL = "qwen3-asr-flash"
MAX_BYTES = 7_000_000
FORMATS = {"audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp3",
           "audio/flac", "audio/aac"}


def available():
    return bool(os.getenv("DASHSCOPE_API_KEY", "").strip())


def transcribe(blob, mime):
    key = os.getenv("DASHSCOPE_API_KEY", "").strip()
    check(key, "请在本机设置 DASHSCOPE_API_KEY 并重新启动工作台。")
    check(0 < len(blob) <= MAX_BYTES and mime in FORMATS, "请使用不超过 7 MB 的录音。")
    mime = {"audio/x-wav": "audio/wav", "audio/mp3": "audio/mpeg"}.get(mime, mime)
    audio = f"data:{mime};base64," + base64.b64encode(blob).decode("ascii")
    payload = dict(model=MODEL, stream=False, asr_options={"enable_itn": True}, messages=[
        {"role": "user", "content": [{"type": "input_audio", "input_audio": {"data": audio}}]},
    ])
    conn = http.client.HTTPSConnection("dashscope.aliyuncs.com", timeout=75)
    try:
        conn.request("POST", "/compatible-mode/v1/chat/completions", json.dumps(payload).encode(),
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        res = conn.getresponse()
        reasons = {400: "请检查音频格式和时长", 401: "请检查北京地域的百炼密钥",
                   403: "请检查语音识别模型的使用权限", 429: "服务繁忙，稍后再试"}
        check(res.status == 200, f"语音识别失败（{res.status}），" + reasons.get(res.status, "请稍后再试"))
        text = json.loads(res.read(250000))["choices"][0]["message"]["content"]
        check(isinstance(text, str) and text.strip(), "没有听清，请重新录音或打字补充。")
        return text.strip()
    except (OSError, http.client.HTTPException):
        raise ValueError("暂时连不上千问语音服务。录音还在当前页面，可以重试。") from None
    except (TypeError, KeyError, IndexError, json.JSONDecodeError, UnicodeError):
        raise ValueError("没有取得完整识别结果，请重试或直接输入文字。") from None
    finally:
        conn.close()
