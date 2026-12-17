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


def reject_interruptions(nodes):
    if any(n.get("package") == PACKAGE and
           n.get("resource-id","").split("/")[-1] == "call_main_frame" for n in nodes):
        raise ValueError("Zalo đang có cuộc gọi. Xử lý cuộc gọi rồi mở lại đúng nhóm để quét tiếp. Mốc đã lưu vẫn được giữ.")


def message_day(text):
    marker = re.search(r"^\[Hình ảnh\]",text,re.M|re.I)
    prefix = text[:marker.start()] if marker else ""
    days = set()
    for line in prefix.splitlines():
        if re.fullmatch(r"(?:(?:[01]\d|2[0-3]):[0-5]\d\s+)?\d{1,2}/\d{1,2}/\d{4}",line.strip()):
            match = DATE.search(line)
            try:
                days.add(datetime.strptime(match[1],"%d/%m/%Y").date().isoformat())
            except ValueError:
                pass
    return next(iter(days)) if len(days)==1 else ""


def parse(raw, title):
    start = raw.find(b"<hierarchy")
    end = raw.rfind(b"</hierarchy>")
    if start < 0 or end < start:
        raise ValueError("Android chưa trả về giao diện. Mở khóa và giữ yên màn hình.")
    root = ElementTree.fromstring(raw[start:end + len(b"</hierarchy>")])
    reject_interruptions(root.iter("node"))
    nodes = []
    def visit(n, path=(), message=""):
        m = BOUNDS.fullmatch(n.get("bounds", ""))
        rid = n.get("resource-id", "").split("/")[-1]
        # An explicit bubble is a boundary; never group the conversation list.
        if re.fullmatch(r"(?:message|msg|chat)_(?:bubble|item|content)|album_(?:bubble|content|item)", rid, re.I):
            message = ".".join(map(str, path))
        if m and n.get("package") == PACKAGE:
            nodes.append(dict(box=list(map(int, m.groups())),
                              text=(n.get("text") or n.get("content-desc") or "").strip(),
                              rid=rid, message=message,
                              kind=n.get("class", "").split(".")[-1]))
        for i, child in enumerate(n):
            visit(child, (*path, i), message)
    visit(root)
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
    chat = next((n["box"] for n in nodes if n["rid"] == "chatlinelist"), None)
    top, bottom = (chat[1],chat[3]) if chat else (max(header["box"][3], .085*h), .91*h)
    visible = [n for n in nodes if n["box"][1] >= top
               and n["box"][3] <= bottom and n["kind"] != "EditText"]
    return sorted(visible, key=lambda n: (n["box"][1], n["box"][0])), w, h


def propose(nodes, w, h):
    """Tentative matches only. Keep all candidates on the source frame."""
    nodes = sorted(nodes, key=lambda n: (n["box"][1], n["box"][0]))
    albums, lines, dates, clocks, senders = [], [], [], [], []
    image_nodes = []
    for n in nodes:
        x, y, r, b = n["box"]
        t = n["text"]
        rid = n["rid"].lower()
        merged_photo = n["kind"] == "ViewGroup" and re.search(r"^\[Hình ảnh\]", t, re.M | re.I)
        if (merged_photo or (r-x > .185*w and b-y > .05*h and b-y < .80*h
                and (n["kind"] in ("ImageView", "PhotoView") or
                     re.search("photo|thumbnail|image_content|img_content", rid)))):
            if any(x >= a["box"][0] and y >= a["box"][1] and
                   r <= a["box"][2] and b <= a["box"][3] for a in image_nodes):
                continue
            image_nodes.append(n)
            if n.get("message") and any(a["message"] == n["message"] for a in albums):
                next(a for a in albums if a["message"] == n["message"])["boxes"].append(n["box"])
            elif albums and not n.get("message") and not albums[-1]["message"] and abs(albums[-1]["boxes"][0][1]-y) < h*.025:
                if not any(x < box[2] and r > box[0] for box in albums[-1]["boxes"]):
                    albums[-1]["boxes"].append(n["box"])
            else:
                albums.append(dict(boxes=[n["box"]], message=n.get("message", "")))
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
                lines.append(dict(box=n["box"], text=t, message=n.get("message", "")))
    result = []
    viewport = next((n["box"] for n in nodes if n["rid"] == "chatlinelist"), [0,int(.155*h),w,int(.91*h)])
    for i, album in enumerate(albums):
        boxes = sorted(album["boxes"], key=lambda box: (box[1], box[0]))
        y, b = boxes[0][1], max(a[3] for a in boxes)
        lo = max(a[3] for a in albums[i-1]["boxes"]) if i else 0
        hi = albums[i+1]["boxes"][0][1] if i+1 < len(albums) else h
        nearby = []
        for line in lines:
            top, end = line["box"][1], line["box"][3]
            same = bool(album["message"] and album["message"] == line["message"])
            if same or (lo <= top < hi and max(y-end, top-b, 0) <= .115*h):
                nearby.append(dict(**line, relation="caption" if same else "before" if end <= y else "after" if top >= b else "nearby"))
        nearby.sort(key=lambda line: (line["box"][1], line["box"][0]))
        captions = list(dict.fromkeys(line["text"] for line in nearby))
        explicit = list(dict.fromkeys(line["text"] for line in nearby if line["relation"] == "caption"))
        hours = {t for top, t in clocks if lo <= top < hi and y-.035*h <= top <= b+.07*h}
        source = next((n for n in image_nodes if n["box"] == boxes[0]), None)
        source_times = {line.strip() for line in (source or {}).get("text","").splitlines()
                        if CLOCK.fullmatch(line.strip())}
        if source_times:
            hours = source_times
        result.append(dict(boxes=boxes, candidates=nearby, viewport=viewport,
                           source=source,
                           uncertain=not bool(explicit) or len(captions) != len(explicit),
                           note="\n".join(explicit) if explicit else captions[0] if len(captions) == 1 else "",
                           day=message_day((source or {}).get("text","")) or
                               next((t for top,t in reversed(dates) if top <= y), ""),
                           at=next(iter(hours)) if len(hours) == 1 else "",
                           sender=next((t for top,t in reversed(senders) if lo <= top <= y), "")))
    return result


def alignment_details(old, new, old_nodes=None, new_nodes=None):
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
        return dict(state="same", dy=0)
    if old_nodes and new_nodes:
        def unique(nodes):
            grouped={}
            for n in nodes:
                if len(n.get("text",""))>8 and n.get("kind") in ("ViewGroup","TextView"):
                    grouped.setdefault((n["kind"],n["text"]),[]).append(n)
            return {k:v[0] for k,v in grouped.items() if len(v)==1}
        left_nodes,right_nodes=unique(old_nodes),unique(new_nodes)
        old_chat=next((n["box"] for n in old_nodes if n["rid"]=="chatlinelist"),[0,old.height*.155,old.width,old.height*.91])
        new_chat=next((n["box"] for n in new_nodes if n["rid"]=="chatlinelist"),old_chat)
        shifts=set()
        for key,one in left_nodes.items():
            two=right_nodes.get(key)
            if not two:continue
            for edge in (1,3):
                if (old_chat[1]+2<one["box"][edge]<old_chat[3]-2 and
                        new_chat[1]+2<two["box"][edge]<new_chat[3]-2):
                    shifts.add(two["box"][edge]-one["box"][edge])
        verified=[]
        for dy in shifts:
            if not .02*old.height<=dy<=.7*old.height:continue
            top=int(max(old_chat[1],new_chat[1]-dy))
            bottom=int(min(old_chat[3],new_chat[3]-dy))
            if bottom-top<old.height*.2:continue
            prior=old.crop((5,top,old.width-5,bottom)).convert("L")
            current=new.crop((5,top+dy,new.width-5,bottom+dy)).convert("L")
            if ImageStat.Stat(prior).stddev[0]>=12 and distance(prior,current)<6:
                verified.append(dy)
        if verified and max(verified)-min(verified)<=3:
            return dict(state="older",dy=sum(verified)/len(verified))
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
            return dict(state="older", dy=shift*old.height/320)
    return None


def alignment(old, new):
    match = alignment_details(old, new)
    return match["state"] if match else None


class Phone:
    def __init__(self):
        self.adb = shutil.which("adb") or next((str(p) for p in [
            Path(__file__).parent / "platform-tools/adb.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Android/Sdk/platform-tools/adb.exe"
        ] if p.is_file()), None)
        if not self.adb:
            raise ValueError("Thiếu ADB. Đặt platform-tools bên cạnh Start.cmd hoặc thêm vào PATH.")
        rows = [r.split() for r in self.call("devices").decode().splitlines()[1:] if r.strip()]
        if any(len(r) > 1 and r[1] == "unauthorized" for r in rows):
            raise ValueError("Điện thoại chưa cấp quyền ADB. Mở khóa và chấp nhận Gỡ lỗi USB trên điện thoại.")
        devices = [r[0] for r in rows if len(r) > 1 and r[1] == "device"]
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

    def hierarchy(self):
        if not getattr(self, "_use_local_dump", False):
            raw = self.call("exec-out", "uiautomator", "dump", "/dev/tty")
            if b"</hierarchy>" in raw:
                return raw
            self._use_local_dump = True
        # Some Android builds have no controlling tty under exec-out. Limit
        # the fallback to our unique file in the shell account's temp area.
        path = "/data/local/tmp/zg-" + secrets.token_hex(16) + ".xml"
        try:
            self.call("shell", "uiautomator", "dump", path)
            raw = self.call("exec-out", "cat", path)
        finally:
            self.call("shell", "rm", "-f", path)
        return raw

    def inspect(self, title):
        return parse(self.hierarchy(), title)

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
        chat = next((n["box"] for n in nodes if n["rid"] == "chatlinelist"), None)
        top, bottom = (chat[1],chat[3]) if chat else (int(.155*h), int(.91*h))
        img.paste("white", (0,0,img.width,int(top)))
        img.paste("white", (0,int(bottom),img.width,img.height))
        if ImageStat.Stat(img.crop((0,int(.15*h),w,int(.8*h))).convert("L")).stddev[0] < 6:
            raise ValueError("Màn hình trống hoặc bị chặn chụp. Dừng quét.")
        return img, nodes

    def scroll(self, title, size):
        self._scroll(title,size,True)

    def scroll_newer(self,title,size):
        self._scroll(title,size,False)

    def _scroll(self,title,size,older):
        nodes, w, h = self.inspect(title)
        chats = [n["box"] for n in nodes if n["rid"] == "chatlinelist"]
        if (w, h) != tuple(size) or len(chats) != 1:
            raise ValueError("Vùng hội thoại hoặc kích thước đã thay đổi. Giữ mốc, không cuộn.")
        left, top, right, bottom = chats[0]
        if not (0 <= left < right <= w and 0 <= top < bottom <= h) or bottom-top < 200:
            raise ValueError("Chưa xác minh được vùng cuộn hội thoại. Giữ mốc.")
        # A long swipe can fling past the overlap needed for deduplication.
        # Stay inside the observed chat viewport and move slowly by 15%.
        x = (left+right)//2
        start = top + (bottom-top)*38//100
        end = top + (bottom-top)*53//100
        if not older:start,end=end,start
        self.call("shell", "input", "swipe", str(x), str(start),
                  str(x), str(end), "1200")
        time.sleep(1.4)
