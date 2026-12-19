"""Run a single-user Daylight desk on loopback. No external web server or SDK."""
import argparse
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from secrets import token_urlsafe
import shutil
import threading
import webbrowser

from daylight_v4 import asr, desk_covers
from daylight_v4.base import ROOT, read
from daylight_v4.desk import Desk

WEB = ROOT / "scripts/desk"


class LocalServer(ThreadingHTTPServer):
    def __init__(self, app, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host
        self.token = token_urlsafe(32)
        self.app = app
        self.lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, status, mime, size):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        if size is not None:
            self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
                         "base-uri 'none'; object-src 'none'; form-action 'none'")

    def reply(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.respond(status, "application/json; charset=utf-8", len(data))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        server = self.server
        if self.headers.get("Host") != server.host:
            return self.send_error(403)
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if self.path == "/state":
            with server.lock:
                return self.reply(dict(server.app.status(), token=server.token))
        if self.path in ("/", "/desk.css", "/desk.js", "/voice.js", "/editor.js", "/editor.css","/covers.js","/covers.css","/page-views.js","/page-views.css"):
            file = WEB/("index.html" if self.path == "/" else self.path[1:])
        else:
            file = server.app.files.get(self.path.removeprefix("/files/")) if self.path.startswith("/files/") else None
        if not file or not file.is_file():
            return self.send_error(404)
        mime = {".js":"text/javascript", ".css":"text/css", ".html":"text/html"}.get(file.suffix)
        mime = mime or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        self.respond(200, mime, file.stat().st_size)
        if file.suffix in {".zip", ".md"}:
            self.send_header("Content-Disposition", f'attachment; filename="{file.name}"')
        self.end_headers()
        with file.open("rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def do_POST(self):
        server = self.server
        audio = self.path == "/transcribe"
        photo = self.path == "/cover-photo"
        mime = self.headers.get_content_type()
        if (self.path not in ("/action", "/chat", "/transcribe","/cover-photo") or self.headers.get("Host") != server.host
                or self.headers.get("Origin") != server.origin
                or self.headers.get("X-Desk") != server.token
                or mime not in (asr.FORMATS if audio else {"image/jpeg","image/png","image/webp"} if photo else {"application/json"})):
            return self.send_error(403)
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= (asr.MAX_BYTES if audio else desk_covers.LIMIT if photo else 64000):
                return self.send_error(413)
            self.connection.settimeout(20)
            body = self.rfile.read(length)
            data = body if audio or photo else json.loads(body)
        except (ValueError, TypeError, OSError, RecursionError):
            return self.send_error(400)
        if not server.lock.acquire(blocking=False):
            return self.reply({"error": "正在处理另一个请求，请稍后刷新。"}, 409)
        stream = self.path == "/chat"
        def event(**value):
            self.wfile.write((json.dumps(value,ensure_ascii=False)+"\n").encode())
            self.wfile.flush()
        try:
            if audio:
                result = {"text": asr.transcribe(data, mime)}
            elif photo:
                result=server.app.act(dict(action="cover-photo",photo=data,scene=self.headers.get("X-Scene"),
                                           revision=self.headers.get("X-Revision")))
            elif stream:
                if not isinstance(data, dict) or data.get("action") not in ("start", "answer"):
                    return self.send_error(400)
                self.respond(200, "application/x-ndjson; charset=utf-8", None)
                self.send_header("Connection","close")
                self.end_headers()
                result = server.app.act(data, lambda text, phase="reply": event(text=text,phase=phase))
            else:
                result = server.app.act(data)
        except ValueError as exc:
            if stream:
                return event(error=str(exc)[:280])
            error = {"error":str(exc)[:280]}
            if getattr(exc, "correction", None):
                error["correction"] = exc.correction
            return self.reply(error, 422)
        except Exception as exc:
            message = f"本机处理失败（{type(exc).__name__}），请检查项目配置及素材。"
            if stream:
                return event(error=message)
            return self.reply({"error":message}, 500)
        finally:
            server.lock.release()
        if stream:
            event(state=result)
        else:
            self.reply(result)


def main():
    parser = argparse.ArgumentParser(description="Mr.Su 动态海报 · 本机工作台")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--latest", action="store_true", help="恢复本机上一份有项目配置的待审稿")
    parser.add_argument("--resume-chat", metavar="ID", help="恢复指定的近期访谈或待审稿")
    parser.add_argument("--review",action="store_true",help="恢复项目时停在逐页图文审稿")
    parser.add_argument("--recover-feedback",nargs=3,metavar=("DRAFT","REVISION","PAGE"),
                        help="升级时在同一标签页恢复旧版待审稿未发送的意见")
    args = parser.parse_args()
    os.chdir(ROOT)
    presets = sorted((ROOT/"work").glob("*/poster-desk.json"))
    preset = read(presets[0]) if len(presets) == 1 else None
    app = Desk(preset)
    if args.resume_chat:
        app.act(dict(action="resume-chat", chat=args.resume_chat, revision=app.state["revision"]))
        if args.review and app.state["step"]==3:
            app.enter_review()
    elif args.latest:
        app.resume_latest()
    if args.recover_feedback:
        draft,revision,page=args.recover_feedback
        if draft!=app.run or not page.isdecimal() or int(page) not in app.status()["editable"]:
            parser.error("反馈对应的草稿或页码已变化。")
        # The old note itself stays in this browser tab. Never reuse its revision for writes.
        app.state["recoverFeedback"]=dict(draft=draft,revision=revision,page=int(page))
    try:
        server = LocalServer(app, args.port)
    except OSError:
        if not args.open:
            raise
        # Only reopen a matching desk. Never send user data to an occupied port.
        client = http.client.HTTPConnection("127.0.0.1", args.port, timeout=3)
        try:
            client.request("GET", "/state")
            data = json.loads(client.getresponse().read(150000))
            if data.get("steps") == app.status()["steps"] and data.get("token"):
                webbrowser.open(f"http://127.0.0.1:{args.port}/")
                return
        finally:
            client.close()
        raise
    with server:
        print(server.origin, flush=True)
        if args.open:
            webbrowser.open(server.origin)
        server.serve_forever()


if __name__ == "__main__":
    main()
