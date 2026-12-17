"""Save from the verified Zalo viewer and read only the newly created MediaStore item."""
import hashlib
import json
import re
import shlex
import time
from datetime import date, datetime, timedelta
from io import BytesIO
from xml.etree import ElementTree

from PIL import Image

import android
import archive as ar

IMAGE_LABEL = re.compile(r"^\[Hình ảnh\]", re.I | re.M)


def ui(phone):
    raw = phone.hierarchy()
    start, end = raw.find(b"<hierarchy"), raw.rfind(b"</hierarchy>")
    if start < 0 or end < start:
        raise ValueError("Không đọc được trình xem ảnh Zalo.")
    root = ElementTree.fromstring(raw[start:end+12])
    nodes = [n for n in root.iter("node") if n.get("package") == android.PACKAGE]
    android.reject_interruptions(nodes)
    return nodes


def resource(nodes, rid, required=True):
    found = [n for n in nodes if n.get("resource-id", "").split("/")[-1] == rid]
    if len(found) == 1:
        return found[0]
    if required:
        raise ValueError("Chưa thấy điều khiển "+rid+". Dừng để đối chiếu trên điện thoại.")


def tap(phone, node):
    bounds = android.BOUNDS.fullmatch(node.get("bounds", ""))
    if not bounds or node.get("enabled") == "false":
        raise ValueError("Không tìm được vùng điều khiển ảnh đang hiển thị.")
    x,y,r,b = map(int,bounds.groups())
    if r <= x or b <= y:
        raise ValueError("Điều khiển ảnh không nằm trên màn hình.")
    phone.call("shell","input","tap",str((x+r)//2),str((y+b)//2))


def media_ids(phone, epoch):
    # A narrow time window around this one save action; no gallery enumeration.
    where = shlex.quote(f"date_added>={epoch-2} AND date_added<={epoch+120}")
    raw = phone.call("shell", "content query --uri content://media/external/images/media "
                     "--projection _id --where " + where).decode(errors="replace")
    if "Error" in raw or "Exception" in raw:
        raise ValueError("Android chưa cho đọc tệp vừa lưu. Kiểm tra quyền truy cập trên máy.")
    return sorted(set(re.findall(r"_id=(\d+)",raw)))


def metadata(nodes, source, phone):
    sender = resource(nodes,"action_bar_title").get("text","").strip()
    subtitle = resource(nodes,"action_bar_subtitle").get("text","").strip()
    caption_node = resource(nodes,"tv_caption",False)
    caption = caption_node.get("text","").strip() if caption_node is not None else ""
    times = [m.group() for m in android.CLOCK.finditer(subtitle)]
    dates = android.DATE.findall(subtitle)
    origin = "viewer-explicit"
    day = ""
    if len(set(dates)) == 1:
        try:
            day = datetime.strptime(dates[0],"%d/%m/%Y").date().isoformat()
        except ValueError:
            pass
    if not day:
        day = android.message_day(source.get("text",""))
        origin = "message-explicit"
    if not day and any(s in subtitle.casefold() for s in ("hôm nay","hôm qua")):
        # Resolve an explicit relative label against the device's local calendar.
        # Never substitute the computer clock for a missing send time.
        device_day = date.fromisoformat(phone.call("shell","date","+%Y-%m-%d").decode().strip())
        day = (device_day-timedelta(days=int("hôm qua" in subtitle.casefold()))).isoformat()
        origin = "viewer-relative-device-date"
    return dict(sender=sender,day=day,at=times[0] if len(set(times))==1 else "",
                note=caption,date_source=origin if day else "unknown",subtitle=subtitle)


def journal(key, value=None):
    with ar.connect() as db:
        if value is not None:
            db.execute("insert or replace into exports(key,payload) values(?,?)",
                       (key,json.dumps(value,ensure_ascii=False)))
        row = db.execute("select payload from exports where key=?",(key,)).fetchone()
        return json.loads(row[0]) if row else None


def restore(phone,title,run,last):
    nodes = ui(phone)
    if resource(nodes,"photo_origin_view",False) is None:
        return
    with ar.connect() as db:
        states = [json.loads(row[0]) for row in db.execute("select payload from exports")]
    matches = []
    for state in states:
        if state.get("scope") == [run,last] and state.get("source"):
            if metadata(nodes,state["source"],phone) == state.get("info"):
                matches.append(state)
    if len(matches) != 1:
        raise ValueError("Đang mở trình xem ảnh ngoài bước có thể khôi phục. Quay lại đúng nhóm rồi Quét tiếp.")
    tap(phone,resource(nodes,"home"))
    phone.inspect(title)


def collect(phone, title, source, key, scope=None):
    state = journal(key)
    if state and state.get("result"):
        if not ar.media_path(state["result"]["image"]["name"]).is_file():
            raise ValueError("Tệp đã lấy bị thiếu trên máy. Khôi phục bản sao lưu trước khi quét tiếp.")
        # A prior interrupted operation may have left the viewer open.
        nodes = ui(phone)
        if resource(nodes,"photo_origin_view",False) is not None:
            tap(phone,resource(nodes,"home"))
        phone.inspect(title)
        return state["result"]
    nodes = ui(phone)
    if resource(nodes,"photo_origin_view",False) is not None and not state:
        raise ValueError("Chưa xác minh ảnh đang mở thuộc bước này. Quay lại nhóm để quét tiếp.")
    if resource(nodes,"photo_origin_view",False) is None:
        visible, _, _ = phone.inspect(title)
        found = [n for n in visible if n["box"] == source["box"] and n["text"] == source["text"]]
        if len(found) != 1 or not IMAGE_LABEL.search(found[0]["text"]):
            raise ValueError("Ảnh nguồn đã thay đổi. Giữ mốc và mở lại đúng vị trí.")
        x,y,r,b = found[0]["box"]
        phone.call("shell","input","tap",str((x+r)//2),str((y+b)//2))
        nodes = ui(phone)
    resource(nodes,"photo_origin_view")
    resource(nodes,"menu_photo_download")
    info = metadata(nodes,source,phone)
    # The viewer must describe the same caption as the accessible source bubble.
    match = IMAGE_LABEL.search(source["text"])
    remaining = source["text"][match.end():].splitlines() if match else []
    tail = remaining[0].strip() if remaining else ""
    normalize = lambda text: re.sub(r"\s+"," ",text).strip()
    if tail and normalize(info["note"]) != normalize(tail):
        raise ValueError("Chú thích trình xem không khớp ảnh nguồn. Dừng để tránh ghép nhầm.")
    if state and state.get("info") != info:
        raise ValueError("Trình xem đã đổi ảnh so với lần lưu trước. Không tải thêm.")
    if not state:
        hd = resource(nodes,"view_hd_image",False)
        if hd is not None:
            tap(phone,hd)
            nodes = ui(phone)
            resource(nodes,"photo_origin_view")
            if metadata(nodes,source,phone) != info:
                raise ValueError("Ảnh vừa đổi khi yêu cầu HD. Dừng trước khi lưu.")
        epoch = int(phone.call("shell","date","+%s").strip())
        state = dict(info=info,epoch=epoch,before=media_ids(phone,epoch),scope=scope,source=source,
                     quality="hd-requested" if hd is not None else "zalo-available")
        # Persist intent before the phone save. Retrying recovers this exact save.
        journal(key,state)
        tap(phone,resource(nodes,"menu_photo_download"))
    if not state.get("uri"):
        fresh = []
        for _ in range(10):
            fresh = sorted(set(media_ids(phone,state["epoch"]))-set(state["before"]))
            if fresh:
                break
            time.sleep(.6)
        if len(fresh) != 1:
            raise ValueError("Chưa xác định được duy nhất tệp Zalo vừa lưu. Mốc giữ nguyên; không tự lưu lại hay chọn ảnh khác.")
        state["uri"] = "content://media/external/images/media/"+fresh[0]
        journal(key,state)
    provenance = phone.call("shell", "content query --uri "+shlex.quote(state["uri"])+
                            " --projection relative_path:owner_package_name").decode(errors="replace")
    if ("owner_package_name=com.zing.zalo" not in provenance or
            not re.search(r"relative_path=(?:Pictures|DCIM|Download)/Zalo/?(?:,|$)",provenance,re.I)):
        raise ValueError("Tệp mới không xác minh được là ảnh do Zalo lưu. Không gắn tệp vào lệnh.")
    raw = phone.call("exec-out","content","read","--uri",state["uri"])
    if len(raw) > 45*1024**2:
        raise ValueError("Ảnh vượt giới hạn 45 MB; giữ nguyên tệp trên điện thoại.")
    image = Image.open(BytesIO(raw))
    if image.width*image.height > 55_000_000:
        raise ValueError("Ảnh vượt giới hạn 55 megapixel; giữ nguyên tệp trên điện thoại.")
    image.load()
    saved = dict(name=ar.store(raw),kind="file",width=image.width,height=image.height,
                 bytes=len(raw),source="zalo-save",quality=state["quality"],
                 sha256=hashlib.sha256(raw).hexdigest())
    nodes = ui(phone)
    if metadata(nodes,source,phone) != info:
        raise ValueError("Trình xem đã đổi trong lúc lấy tệp. Giữ nhật ký để đối chiếu, chưa gắn vào lệnh.")
    result = dict(**info,image=saved)
    state["result"] = result
    journal(key,state)
    tap(phone,resource(nodes,"home"))
    phone.inspect(title)
    return result
