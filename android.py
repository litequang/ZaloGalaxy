"""Read-only Zalo conversation capture, plus small vertical scroll gestures."""
import os
import re
import shutil
import secrets
import subprocess
import time
from datetime import datetime
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image, ImageChops, ImageStat

PACKAGE = "com.zing.zalo"
BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
CLOCK = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
DATE = re.compile(r"\b(\d{1,2}/\d{1,2}/\d{4})\b")


def parse(raw, title):
    start = raw.find(b"<hierarchy")
    end = raw.rfind(b"</hierarchy>")
    if start < 0 or end < start:
        raise ValueError("Android chưa trả về giao diện. Mở khóa và giữ yên màn hình.")
    root = ElementTree.fromstring(raw[start:end + len(b"</hierarchy>")])
    nodes = []
    for n in root.iter("node"):
        m = BOUNDS.fullmatch(n.get("bounds", ""))
        if m and n.get("package") == PACKAGE:
            nodes.append(dict(box=list(map(int, m.groups())),
                              text=(n.get("text") or n.get("content-desc") or "").strip(),
                              rid=n.get("resource-id", "").split("/")[-1],
                              kind=n.get("class", "").split(".")[-1]))
    if not nodes:
        raise ValueError("Không thấy Zalo đang mở.")
    w = max(n["box"][2] for n in nodes)
    h = max(n["box"][3] for n in nodes)
    header = next((n for n in nodes if n["text"] == title and
                   n["box"][3] < h * .155 and n["box"][0] < w * .72), None)
    # A chat-list entry with the same name is not enough.
    composer = any(n["box"][1] > h * .72 and
                   (n["kind"] == "EditText" or
                    re.search("input|composer|chat_edit|edit_chat", n["rid"], re.I) or
                    n["text"].casefold() in ("tin nhắn", "nhập tin nhắn", "message"))
                   for n in nodes)
    if not header or not composer:
        raise ValueError("Không xác minh được tiêu đề nhóm và ô nhắn tin. Kiểm tra tên, đóng bàn phím và mở đúng hội thoại.")
    visible = [n for n in nodes if n["box"][1] >= max(header["box"][3], .085*h)
               and n["box"][3] <= .91*h and n["kind"] != "EditText"]
    return sorted(visible, key=lambda n: (n["box"][1], n["box"][0])), w, h


def propose(nodes, w, h):
    """Tentative matches only. Keep all candidates on the source frame."""
    albums, lines, dates, clocks, senders = [], [], [], [], []
    for n in nodes:
        x, y, r, b = n["box"]
        t = n["text"]
        rid = n["rid"].lower()
        if (r-x > .185*w and b-y > .05*h and b-y < .80*h
                and (n["kind"] in ("ImageView", "PhotoView") or
                     re.search("photo|thumbnail|image_content|img_content", rid))):
            if albums and abs(albums[-1][0][1]-y) < h*.025:
                if not any(x < box[2] and r > box[0] for box in albums[-1]):
                    albums[-1].append(n["box"])
            else:
                albums.append([n["box"]])
        elif t:
            date = DATE.search(t)
            if date and (len(t) <= 10 or "date" in rid or "time" in rid):
                try:
                    dates.append((y, datetime.strptime(date[1], "%d/%m/%Y").date().isoformat()))
                    continue
                except ValueError:
                    pass
            if CLOCK.fullmatch(t):
                clocks.append((y, t))
            elif re.search("sender|author|user_name", rid):
                senders.append((y, t))
            elif len(t) > 3 and t.casefold() not in ("hình ảnh", "tin nhắn", "hôm nay", "hôm qua"):
                lines.append((y, b, t))
    result = []
    for i, boxes in enumerate(albums):
        y, b = boxes[0][1], max(a[3] for a in boxes)
        lo = max(a[3] for a in albums[i-1]) if i else 0
        hi = albums[i+1][0][1] if i+1 < len(albums) else h
        nearby = [(max(y-end, top-b, 0), text) for top, end, text in lines
                  if lo <= top < hi and max(y-end, top-b, 0) <= .115*h]
        captions = list(dict.fromkeys(t for _, t in sorted(nearby)))
        hours = {t for top, t in clocks if lo <= top < hi and y-.035*h <= top <= b+.07*h}
        result.append(dict(boxes=boxes, note=captions[0] if len(captions) == 1 else "",
                           day=next((t for top,t in reversed(dates) if top <= y), ""),
                           at=next(iter(hours)) if len(hours) == 1 else "",
                           sender=next((t for top,t in reversed(senders) if lo <= top <= y), "")))
    return result


def alignment(old, new):
    """Same screen, or evidence that old top is now lower after scrolling back."""
    if old.size != new.size:
        return None
    def mini(im):
        return im.convert("L").resize((80, 320)).crop((3, 44, 77, 272))
    a, b = mini(old), mini(new)
    def distance(one, two):
        return ImageStat.Stat(ImageChops.difference(one, two)).mean[0]
    if ImageStat.Stat(a).stddev[0] < 8:
        return None
    if distance(a, b) < 2.2:
        return "same"
    scores = []
    for shift in range(12, 158):
        prior = a.crop((0, 0, a.width, a.height-shift))
        if ImageStat.Stat(prior).stddev[0] < 12:
            continue
        current = b.crop((0, shift, b.width, b.height))
        scores.append((distance(prior, current), shift))
    if scores:
        score, shift = min(scores)
        competitors = [s for s,k in scores if abs(k-shift) > 6]
        if score < 9 and (not competitors or min(competitors) > score + 2):
            return "older"
    return None


class Phone:
    def __init__(self):
        self.adb = shutil.which("adb") or next((str(p) for p in [
            Path(__file__).parent / "platform-tools/adb.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Android/Sdk/platform-tools/adb.exe"
        ] if p.is_file()), None)
        if not self.adb:
            raise ValueError("Thiếu ADB. Đặt platform-tools bên cạnh Start.cmd hoặc thêm vào PATH.")
        devices = [r.split()[0] for r in self.call("devices").decode().splitlines()
                   if r.endswith("\tdevice")]
        if len(devices) != 1:
            raise ValueError("Cần đúng một thiết bị ADB đã cấp quyền. Kiểm tra USB và màn hình điện thoại.")
        self.serial = devices[0]

    def call(self, *args):
        target = ["-s", self.serial] if hasattr(self, "serial") else []
        try:
            return subprocess.run([self.adb, *target, *args], capture_output=True,
                                  check=True, timeout=24).stdout
        except (subprocess.SubprocessError, OSError) as exc:
            raise ValueError("ADB mất kết nối hoặc quá thời gian. Kiểm tra cáp và quyền USB.") from exc

    def inspect(self, title):
        if not getattr(self, "_use_local_dump", False):
            raw = self.call("exec-out", "uiautomator", "dump", "/dev/tty")
            if b"</hierarchy>" in raw:
                return parse(raw, title)
            self._use_local_dump = True
        # Some Android builds have no controlling tty under exec-out. Limit
        # the fallback to our unique file in the shell account's temp area.
        path = "/data/local/tmp/zg-" + secrets.token_hex(16) + ".xml"
        try:
            self.call("shell", "uiautomator", "dump", path)
            raw = self.call("exec-out", "cat", path)
        finally:
            self.call("shell", "rm", "-f", path)
        return parse(raw, title)

    def capture(self, title):
        before = self.inspect(title)
        data = self.call("exec-out", "screencap", "-p")
        nodes, w, h = self.inspect(title)
        if before != (nodes,w,h):
            raise ValueError("Giao diện vừa thay đổi. Đợi tải xong rồi quét tiếp.")
        img = Image.open(BytesIO(data)).convert("RGB")
        if abs(img.width-w) > .04*w or abs(img.height-h) > .1*h:
            raise ValueError("Kích thước màn hình thay đổi. Chuyển về toàn màn hình dọc.")
        # Remove system bars, group header and composer before persisting.
        img.paste("white", (0,0,img.width,int(.085*h)))
        img.paste("white", (0,int(.91*h),img.width,img.height))
        if ImageStat.Stat(img.crop((0,int(.15*h),w,int(.8*h))).convert("L")).stddev[0] < 6:
            raise ValueError("Màn hình trống hoặc bị chặn chụp. Dừng quét.")
        return img, nodes

    def scroll(self, title, size):
        _, w, h = self.inspect(title)
        self.call("shell", "input", "swipe", str(w//2), str(int(h*.30)),
                  str(w//2), str(int(h*.60)), "780")
        time.sleep(1.4)
