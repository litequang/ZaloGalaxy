"""Desktop entry point. Localhost only, with a fresh capability URL per launch."""
import json
import mimetypes
import re
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import android
import archive as ar
import photo_walk

WEB = Path(__file__).parent / "web"
PREFIX = "/" + secrets.token_urlsafe(24) + "/"
device_lock = threading.Lock()
photo_job = photo_walk.Job(device_lock)


def action(endpoint, payload):
    if endpoint == "upload":
        return dict(name=ar.store(payload),kind="file")
    data = json.loads(payload)
    if endpoint=="photo_start":
        return photo_job.start(data.get("title","").strip(),data["source"],data["key"],data.get("mode","viewer"),data.get("max_steps"))
    if endpoint=="photo_pause":
        return photo_job.pause()
    if endpoint=="photo_status":
        return photo_job.snapshot()
    if endpoint=="photo_sessions":
        return dict(pending=photo_walk.pending(data.get("title","").strip()))
    if endpoint in ("album_sources","album","photo_sources","photos"):
        title=data.get("title","").strip()
        if not title or len(title)>200:
            raise ValueError("Nhập đúng tiêu đề nhóm trước khi thử tin nhiều ảnh.")
        with ar.connect() as db:
            locked=db.execute("select title from runs where last is not null limit 1").fetchone()
            if locked and locked[0]!=title:
                raise ValueError("Mẫu không thuộc nhóm đã lưu.")
        if not device_lock.acquire(False):
            raise ValueError("Một cửa sổ khác đang dùng điện thoại.")
        try:
            stream=endpoint in ("photo_sources","photos")
            pending=(photo_walk.pending(title)+ar.pending_streams(title)) if stream else ar.pending_albums(title)
            phone=android.Phone()
            if endpoint=="album":
                return ar.import_selected_album(title,data["source"],int(data["count"]),data["key"],phone)
            if endpoint=="photos":
                return ar.import_photo_stream(title,data["source"],int(data["count"]),data["key"],phone)
            if pending:
                return dict(sources=[],pending=pending)
            nodes,w,h=phone.inspect(title)
            return dict(sources=[g["source"] for g in android.propose(nodes,w,h)
                                 if g.get("source") and re.search(r"^\[Hình ảnh\]",g["source"]["text"],re.M|re.I)],
                        pending=[])
        finally:
            device_lock.release()
    if endpoint == "device":
        if not device_lock.acquire(False):
            raise ValueError("Đang quét. Chờ bước hiện tại hoàn tất trước khi kiểm tra USB.")
        try:
            phone = android.Phone()
            title = data.get("title", "").strip()
            if title:
                nodes, w, h = phone.inspect(title)
                guesses = android.propose(nodes,w,h)
                return dict(connected=True, verified=True, images=sum(len(g["boxes"]) for g in guesses),
                            groups=len(guesses))
            return dict(connected=True, verified=False)
        finally:
            device_lock.release()
    if endpoint == "step":
        if not device_lock.acquire(False):
            raise ValueError("Một cửa sổ khác đang quét.")
        try:
            return ar.scan(int(data["run"]), android.Phone(), files=True)
        finally:
            device_lock.release()
    with ar.connect() as db:
        if endpoint == "run":
            title = data["title"].strip()
            if not title or len(title)>200:
                raise ValueError("Nhập đúng tiêu đề nhóm.")
            prior = db.execute("select title from runs where last is not null limit 1").fetchone()
            if prior and title != prior[0]:
                raise ValueError("Kho đã gắn với một nhóm khác.")
            return dict(id=db.execute("insert into runs(title) values(?)",(title,)).lastrowid)
        if endpoint == "save":
            return dict(id=ar.save(db,data, data.get("frame")))
    raise ValueError("Yêu cầu không hợp lệ.")


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,body,mime,status=200):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' blob:; "
                         "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def route(self):
        u = urlsplit(self.path)
        host = "127.0.0.1:"+str(self.server.server_port)
        if self.headers.get("Host") != host or not u.path.startswith(PREFIX):
            return self.reply(b"Forbidden","text/plain",403)
        name = u.path[len(PREFIX):]
        q = dict(parse_qsl(u.query))
        if self.command == "POST":
            if self.headers.get("Origin") != "http://"+host or self.headers.get("X-Galaxy") != "1":
                return self.reply(b"Forbidden","text/plain",403)
            size = int(self.headers["Content-Length"])
            if not 0<size<=45*1024**2:
                raise ValueError("Tối đa 45 MB mỗi ảnh.")
            result = action(name,self.rfile.read(size))
        elif name in ("list","context"):
            with ar.connect() as db:
                result = ar.query(db,q) if name=="list" else ar.context(db,int(q["frame"]))
        else:
            if name in ("","app.js","style.css"):
                path = WEB / (name or "index.html")
            elif re.fullmatch(r"(?:thumb|media)/[^/]+",name):
                path = ar.media_path(name.split("/")[1], name.startswith("thumb"))
            else:
                return self.reply(b"Missing","text/plain",404)
            mime = {".js":"text/javascript",".css":"text/css",".html":"text/html"}.get(
                path.suffix,mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            return self.reply(path.read_bytes(),mime)
        self.reply(json.dumps(result).encode(),"application/json")

    def do_GET(self):
        try:
            self.route()
        except (ConnectionError, BrokenPipeError):
            pass
        except Exception as e:
            reason = str(e) if isinstance(e, ValueError) else "Lỗi đọc hoặc ghi. Kiểm tra dung lượng, định dạng ảnh và kết nối."
            self.reply(json.dumps(dict(error=reason)).encode(),"application/json",400)

    do_POST = do_GET


def server():
    ar.setup()
    return ThreadingHTTPServer(("127.0.0.1",0),Handler)


if __name__ == "__main__":
    with server() as http:
        url = "http://127.0.0.1:"+str(http.server_port)+PREFIX
        print("ZaloGalaxy  |  Ctrl+C to stop\n"+url,flush=True)
        webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
