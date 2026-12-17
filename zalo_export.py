"""Save from the verified Zalo viewer and read only the newly created MediaStore item."""
import hashlib
import json
import re
import shlex
import subprocess
import time
from datetime import date, datetime, timedelta
from io import BytesIO
from xml.etree import ElementTree

from PIL import Image

import android
import archive as ar
import send_date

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
        if not day:
            day=source.get("_context_day","")
            origin=source.get("_context_origin","message-explicit")
    relative=re.search(r"hôm|ngày\s*trước",subtitle,re.I)
    backtrack=source.get("_resolve_dates") and re.search(r"thứ|chủ\s*nhật|\bcn\b|\d{1,2}/\d{1,2}",subtitle,re.I)
    if not day and (relative or backtrack):
        device_day = date.fromisoformat(source.get("_captured_day") or phone.call("shell","date","+%Y-%m-%d").decode().strip())
        anchor=source.get("_date_anchor",{})
        day,origin=send_date.resolve(subtitle,device_day.isoformat(),anchor.get("day",""),anchor.get("at",""))
    return dict(sender=sender,day=day,at=times[0] if len(set(times))==1 else "",
                note=caption,date_source=origin if day else "unknown",subtitle=subtitle)


def journal(key, value=None):
    with ar.connect() as db:
        if value is not None:
            db.execute("insert or replace into exports(key,payload) values(?,?)",
                       (key,json.dumps(value,ensure_ascii=False)))
        row = db.execute("select payload from exports where key=?",(key,)).fetchone()
        return json.loads(row[0]) if row else None


def same_info(first,second):
    # Resolution provenance may improve across versions without changing the message.
    return (first is not None and second is not None and
            {k:v for k,v in first.items() if k!="date_source"}==
            {k:v for k,v in second.items() if k!="date_source"})


def restore(phone,title,run,last):
    nodes = ui(phone)
    if resource(nodes,"photo_origin_view",False) is None:
        return
    with ar.connect() as db:
        states = [json.loads(row[0]) for row in db.execute("select payload from exports")]
    matches = []
    for state in states:
        if state.get("scope") == [run,last] and state.get("source"):
            actual=metadata(nodes,state.get("active_source",state["source"]),phone)
            if actual == state.get("active",state.get("info")):
                matches.append(state)
    if not matches:
        raise ValueError("Đang mở trình xem ảnh ngoài bước có thể khôi phục. Quay lại đúng nhóm rồi Quét tiếp.")
    tap(phone,resource(nodes,"home"))
    phone.inspect(title)


def collect(phone, title, source, key, scope=None, opened=False, stay=False, expected=None, verify_cardinality=False):
    """opened requires independently verified viewer metadata; stay keeps it open for an album."""
    state = journal(key)
    if state and state.get("result") and (not verify_cardinality or state.get("cardinality_verified")):
        if not ar.media_path(state["result"]["image"]["name"]).is_file():
            raise ValueError("Tệp đã lấy bị thiếu trên máy. Khôi phục bản sao lưu trước khi quét tiếp.")
        # A prior interrupted operation may have left the viewer open.
        nodes = ui(phone)
        if opened:
            if expected is None or not same_info(state.get("info"),expected) or metadata(nodes,source,phone) != expected:
                raise ValueError("Ảnh đang mở không khớp lần lấy tệp đã xác minh.")
            if not stay:
                tap(phone,resource(nodes,"home"))
                phone.inspect(title)
            return dict(state["result"],date_source=expected["date_source"])
        if resource(nodes,"photo_origin_view",False) is not None:
            tap(phone,resource(nodes,"home"))
        phone.inspect(title)
        return state["result"]
    nodes = ui(phone)
    if resource(nodes,"photo_origin_view",False) is not None and not state and not (
            opened and expected is not None and metadata(nodes,source,phone) == expected):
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
    if expected is not None and info != expected:
        raise ValueError("Thông tin ảnh không khớp trang album đã đối chiếu.")
    # The viewer must describe the same caption as the accessible source bubble.
    match = IMAGE_LABEL.search(source["text"])
    remaining = source["text"][match.end():].splitlines() if match else []
    tail = remaining[0].strip() if remaining else ""
    normalize = lambda text: re.sub(r"\s+"," ",text).strip()
    if tail and normalize(info["note"]) != normalize(tail):
        raise ValueError("Chú thích trình xem không khớp ảnh nguồn. Dừng để tránh ghép nhầm.")
    if state and not same_info(state.get("info"),info):
        raise ValueError("Trình xem đã đổi ảnh so với lần lưu trước. Không tải thêm.")
    if verify_cardinality and (not state or not state.get("cardinality_verified")):
        if not verify_single(phone,source,info):
            tap(phone,resource(ui(phone),"home"))
            phone.inspect(title)
            raise ValueError("Có nhiều ảnh cùng thời điểm gửi. Dùng Thử lấy một tin nhiều ảnh để xác nhận số lượng; không lấy một ảnh rồi coi là đủ.")
        nodes=ui(phone)
        if state:
            state["cardinality_verified"]=True
            journal(key,state)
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
                     cardinality_verified=verify_cardinality,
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
    if source.get("_resolve_dates"):
        saved["date_resolution"]=dict(captured_day=source.get("_captured_day",""),
                                      anchor=source.get("_date_anchor",{}),
                                      context_day=source.get("_context_day",""),source=info["date_source"])
    nodes = ui(phone)
    if metadata(nodes,source,phone) != info:
        raise ValueError("Trình xem đã đổi trong lúc lấy tệp. Giữ nhật ký để đối chiếu, chưa gắn vào lệnh.")
    result = dict(**info,image=saved)
    state["result"] = result
    journal(key,state)
    if not stay:
        tap(phone,resource(nodes,"home"))
        phone.inspect(title)
    return result


def pager_events(raw):
    """Only numeric pager positions; never return event text or customer labels."""
    result = []
    for line in raw.decode(errors="replace").splitlines():
        if "TYPE_VIEW_SCROLLED" not in line or "ClassName: androidx.viewpager.widget.ViewPager;" not in line:
            continue
        values = {}
        for name in ("ItemCount","FromIndex","ToIndex"):
            match = re.search(r"\b"+name+r": (-?\d+)(?:;|\])",line)
            if match:
                values[name] = int(match[1])
        if (len(values)==3 and values["ItemCount"]>0 and
                0<=values["FromIndex"]==values["ToIndex"]<values["ItemCount"]):
            result.append(dict(index=values["ToIndex"],total=values["ItemCount"]))
    return result


def move_viewer(phone, direction):
    """Observe Android's page index, including adjacent byte-identical photos."""
    if direction not in (-1,1):
        raise ValueError("Hướng chuyển ảnh không hợp lệ.")
    nodes = ui(phone)
    resource(nodes,"photo_origin_view")
    box = android.BOUNDS.fullmatch(resource(nodes,"media_view_pager").get("bounds",""))
    if not box:
        raise ValueError("Không xác định được vùng chuyển ảnh.")
    x,y,r,b = map(int,box.groups())
    def focus():
        raw = phone.call("shell","dumpsys","window").decode(errors="replace")
        return next((line for line in raw.splitlines() if "mCurrentFocus=" in line),"")
    before = focus()
    proc = subprocess.Popen([phone.adb,"-s",phone.serial,"shell","timeout","8","uiautomator","events"],
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        time.sleep(2)
        if not before or focus()!=before:
            raise ValueError("Màn hình vừa đổi trước khi chuyển ảnh. Dừng và giữ nhật ký.")
        left,right = x+(r-x)//4,x+3*(r-x)//4
        phone.call("shell","input","swipe",str(right if direction==1 else left),str((y+b)//2),
                   str(left if direction==1 else right),str((y+b)//2),"650")
        raw,_ = proc.communicate(timeout=12)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.communicate()
    nodes = ui(phone)
    resource(nodes,"photo_origin_view")
    events = pager_events(raw)
    if not events:
        raise ValueError("Android chưa trả chỉ số trang ảnh. Không suy thứ tự bằng hash ảnh.")
    first,last = events[0],events[-1]
    if first["total"]!=last["total"] or last["index"]-first["index"] not in (0,direction):
        raise ValueError("Chỉ số ảnh thay đổi ngoài một bước. Dừng để đối chiếu album.")
    if first["index"]==last["index"] and not (
            direction==-1 and last["index"]==0 or direction==1 and last["index"]==last["total"]-1):
        raise ValueError("Chưa xác nhận chuyển ảnh. Không ghi lại cùng trang thành ảnh tiếp theo.")
    return dict(before=first["index"],index=last["index"],total=last["total"])


def verify_single(phone,source,info):
    """Ambiguous same-time neighbors require an explicit multi-image sample."""
    for direction in (1,-1):
        step=move_viewer(phone,direction)
        if step["index"]==step["before"]:
            continue
        neighbor=metadata(ui(phone),source,phone)
        back=move_viewer(phone,-direction)
        if back["index"]!=step["before"] or back["total"]!=step["total"]:
            raise ValueError("Chưa quay lại được ảnh nguồn sau đối chiếu số lượng.")
        if metadata(ui(phone),source,phone)!=info:
            raise ValueError("Thông tin ảnh nguồn thay đổi khi đối chiếu ảnh kề.")
        if neighbor["sender"]==info["sender"] and neighbor["subtitle"]==info["subtitle"]:
            return False
    return True


def collect_message_photos(phone,title,source,key,scope,stop=None):
    """Retrieve the whole adjacent send-time cohort, preserving uncertain grouping."""
    state=journal(key)
    if state and state.get("result"):
        nodes=ui(phone)
        if resource(nodes,"photo_origin_view",False) is not None:
            if metadata(nodes,state["active_source"],phone)!=state["active"]:
                raise ValueError("Ảnh đang mở khác mốc của tin đang lấy.")
            tap(phone,resource(nodes,"home"))
        phone.inspect(title)
        return state["result"]
    captured=(state or {}).get("source",{}).get("_captured_day")
    source=dict(source,_captured_day=captured or phone.call("shell","date","+%Y-%m-%d").decode().strip())
    nodes=ui(phone)
    if resource(nodes,"photo_origin_view",False) is not None:
        if not state or not state.get("active") or metadata(nodes,state["active_source"],phone)!=state["active"]:
            raise ValueError("Quay về đúng hội thoại để nối tin đang lấy dở.")
        tap(phone,resource(nodes,"home"))
    visible,_,_=phone.inspect(title)
    found=[n for n in visible if n["box"]==source["box"] and n["text"]==source["text"]]
    if len(found)!=1 or not IMAGE_LABEL.search(found[0]["text"]):
        raise ValueError("Tin ảnh nguồn đã đổi. Giữ mốc để đối chiếu.")
    x,y,r,b=found[0]["box"]
    phone.call("shell","input","tap",str((x+r)//2),str((y+b)//2))
    anchor=viewer_info(phone,source)
    if source.get("_context_at") and source["_context_at"]!=anchor["at"]:
        raise ValueError("Giờ trình xem không khớp tin ảnh trong hội thoại. Giữ mốc.")
    label=IMAGE_LABEL.search(source["text"])
    lines=source["text"][label.end():].splitlines() if label else []
    tail=lines[0].strip() if lines else ""
    if tail and re.sub(r"\s+"," ",tail)!=re.sub(r"\s+"," ",anchor["note"]).strip():
        raise ValueError("Chú thích trình xem không khớp tin ảnh nguồn. Giữ mốc.")
    if state and state.get("anchor")!=anchor:
        raise ValueError("Thông tin tin ảnh đã đổi từ lần lấy trước.")
    state=dict(type="message-photos",scope=scope,source=source,anchor=anchor,
               active=anchor,active_source=source)
    journal(key,state)
    context=dict(text="",_resolve_dates=True,_context_day=anchor["day"],
                 _context_origin=anchor["date_source"],_captured_day=source["_captured_day"],
                 _date_anchor=dict(day=anchor["day"],at=anchor["at"]))
    def same(info):
        return all(info[k]==anchor[k] for k in ("sender","subtitle","at"))
    first,total=None,None
    for _ in range(100):
        if stop is not None and stop.is_set():
            raise ar.ScanPaused()
        moved=move_viewer(phone,-1)
        total=moved["total"]
        if moved["index"]==moved["before"]:
            first=moved["index"];break
        info=viewer_info(phone,context)
        state.update(active=info,active_source=context);journal(key,state)
        if not same(info):
            back=move_viewer(phone,1)
            if back["index"]!=moved["before"] or back["total"]!=total:
                raise ValueError("Chưa trở lại được tin ảnh nguồn.")
            first=back["index"];break
    if first is None:
        raise ValueError("Nhóm cùng thời điểm vượt 100 ảnh. Giữ mốc để kiểm tra.")
    cohort=hashlib.sha256(json.dumps([scope,total,first,anchor["sender"],anchor["subtitle"]],ensure_ascii=False).encode()).hexdigest()
    results=[]
    for position in range(100):
        info=viewer_info(phone,context)
        state.update(active=info,active_source=context);journal(key,state)
        if not same(info):
            raise ValueError("Ảnh đang mở không thuộc mốc thời gian đang lấy.")
        result=collect(phone,title,context,"cohort/"+cohort+"/"+str(first+position),
                       opened=True,stay=True,expected=info,scope=scope)
        result["image"].update(gallery_index=first+position,gallery_loaded_count=total,
                               grouping="sender-time-cohort",grouping_uncertain=True)
        result["image"]["message"]={k:result[k] for k in ("day","at","sender","note","date_source","subtitle")}
        results.append(result)
        if stop is not None and stop.is_set():
            raise ar.ScanPaused()
        moved=move_viewer(phone,1)
        if moved["before"]!=first+position or moved["total"]!=total:
            raise ValueError("Danh sách ảnh thay đổi trong lúc lấy tin. Giữ mốc.")
        if moved["index"]==moved["before"]:
            break
        neighbor=viewer_info(phone,context)
        state.update(active=neighbor,active_source=context);journal(key,state)
        if not same(neighbor):
            # The boundary is already observed. Leave via the verified home button;
            # another swipe can reindex a pager that lazily loads older photos.
            break
    else:
        raise ValueError("Nhóm cùng thời điểm vượt 100 ảnh. Giữ các tệp đã lấy.")
    info=viewer_info(phone,context)
    result=dict(**anchor,items=results,cohort_id=cohort)
    state.update(active=info,active_source=context,result=result)
    journal(key,state)
    tap(phone,resource(ui(phone),"home"))
    phone.inspect(title)
    return result


def viewer_info(phone, source):
    """A newly opened library page can briefly expose only a page counter."""
    for attempt in range(4):
        nodes=ui(phone)
        resource(nodes,"photo_origin_view")
        info=metadata(nodes,source,phone)
        if info["sender"] and info["at"]:
            return info
        if attempt<3:
            time.sleep(.6)
    raise ValueError("Trình xem chưa có người gửi và giờ gửi. Giữ lượt thử, không dùng bộ đếm ảnh làm thời gian.")


def viewer_position(phone):
    step=move_viewer(phone,-1)
    if step["index"]!=step["before"]:
        back=move_viewer(phone,1)
        if back["index"]!=step["before"] or back["total"]!=step["total"]:
            raise ValueError("Chưa trở lại được ảnh sau khi đối chiếu chỉ số trang.")
    return step["before"],step["total"]


def collect_photo_stream(phone,title,source,count,key):
    """Bounded independent photos from a verified chat viewer, with no album inference."""
    if not 1<=count<=10:
        raise ValueError("Lượt thử lấy từ 1 đến 10 ảnh, không phải số ảnh trong album.")
    state=journal(key)
    if not state or state.get("type")!="photo-stream" or state.get("title")!=title or state.get("source")!=source or state.get("count")!=count:
        raise ValueError("Lượt lấy ảnh chưa có nguồn hội thoại đã xác minh.")
    if state.get("result"):
        return state["result"]
    nodes=ui(phone)
    if resource(nodes,"photo_origin_view",False) is not None:
        active=state.get("active")
        known=active and metadata(nodes,state["active_source"],phone)==active
        if not known and state.get("moving"):
            position,total=viewer_position(phone)
            moving=state["moving"]
            known=total==moving["total"] and position in (moving["from"],moving["to"])
        if not known:
            raise ValueError("Ảnh đang mở chưa khớp lượt lấy dở. Quay về đúng hội thoại để thử lại.")
        tap(phone,resource(ui(phone),"home"))
    visible,_,_=phone.inspect(title)
    found=[n for n in visible if n["text"]==source["text"] and n["kind"]==source["kind"]]
    if len(found)!=1 or not IMAGE_LABEL.search(found[0]["text"]):
        raise ValueError("Không thấy duy nhất tin ảnh bắt đầu trong đúng hội thoại. Giữ lượt thử.")
    x,y,r,b=found[0]["box"]
    phone.call("shell","input","tap",str((x+r)//2),str((y+b)//2))
    info=viewer_info(phone,source)
    if state.get("anchor") and state["anchor"]!=info:
        raise ValueError("Ảnh bắt đầu đã đổi từ lần lấy trước.")
    state.update(anchor=info,active=info,active_source=source)
    journal(key,state)
    first,total=viewer_position(phone)
    if state.get("first_index",first)!=first or state.get("total",total)!=total:
        raise ValueError("Danh sách ảnh đã đổi. Giữ các tệp đã lấy, chưa nối lượt qua vị trí khác.")
    state.update(first_index=first,total=total)
    journal(key,state)
    results=[]
    for offset in range(count):
        index=first-offset
        current_source=source if offset==0 else dict(text="")
        info=viewer_info(phone,current_source)
        state.update(active=info,active_source=current_source)
        state.pop("moving",None)
        journal(key,state)
        result=collect(phone,title,current_source,key+"/"+str(index),
                       opened=True,stay=True,expected=info)
        result["image"].update(gallery_index=index,gallery_loaded_count=total,
                               grouping="independent-photo",stream_position=offset+1)
        results.append(result)
        state["items"]=results
        journal(key,state)
        if offset==count-1 or index==0:
            break
        state["moving"]=dict(**{"from":index},to=index-1,total=total)
        journal(key,state)
        step=move_viewer(phone,-1)
        if step!=dict(before=index,index=index-1,total=total):
            raise ValueError("Chỉ số trang không khớp một bước. Giữ tệp và lượt lấy dở.")
    state.pop("moving",None)
    state["result"]=dict(items=results,count=len(results),first_index=first,
                          loaded_boundary=first-len(results)+1==0)
    journal(key,state)
    tap(phone,resource(ui(phone),"home"))
    phone.inspect(title)
    return state["result"]


def collect_confirmed_album(phone,title,source,count,key):
    """Small operator-confirmed sample, not an inferred album count for bulk scans."""
    if not 2<=count<=10:
        raise ValueError("Lượt thử cần số ảnh xác nhận từ 2 đến 10.")
    state = journal(key) or dict(type="selected-album",source=source,count=count)
    if state.get("source")!=source or state.get("count")!=count:
        raise ValueError("Mẫu album đã thay đổi. Giữ nguyên mẫu khi thử lại.")
    if state.get("result"):
        return state["result"]
    nodes = ui(phone)
    if resource(nodes,"photo_origin_view",False) is not None:
        if not state.get("info") or metadata(nodes,source,phone)!=state["info"]:
            raise ValueError("Ảnh đang mở chưa được xác minh cho mẫu này. Quay lại hội thoại để thử.")
        tap(phone,resource(nodes,"home"))
    visible,_,_ = phone.inspect(title)
    found = [n for n in visible if n["text"]==source["text"] and n["kind"]==source["kind"]]
    if len(found)!=1 or not IMAGE_LABEL.search(found[0]["text"]):
        raise ValueError("Không xác định được duy nhất tin ảnh mẫu trong đúng nhóm.")
    x,y,r,b = found[0]["box"]
    phone.call("shell","input","tap",str((x+r)//2),str((y+b)//2))
    nodes = ui(phone)
    info = metadata(nodes,source,phone)
    if state.get("info") and state["info"]!=info:
        raise ValueError("Ảnh mẫu không khớp lần thử trước.")
    state["info"] = info
    journal(key,state)
    def same_message(value):
        return value["sender"]==info["sender"] and value["subtitle"]==info["subtitle"]
    # The center of a merged bubble may open any tile. Find the beginning
    # using native pager indices, then verify the operator-confirmed boundary.
    first_index,total = None,None
    for _ in range(count):
        step = move_viewer(phone,-1)
        total = step["total"]
        if step["index"]==step["before"]:
            first_index=step["index"]
            break
        prior = metadata(ui(phone),source,phone)
        if not same_message(prior):
            back = move_viewer(phone,1)
            if back["index"]!=step["before"] or back["total"]!=total:
                raise ValueError("Không trở lại được đầu cặp ảnh đã chọn.")
            first_index=back["index"]
            break
    if first_index is None:
        raise ValueError("Có thêm ảnh cùng nhãn thời gian trước mẫu. Chưa xác minh được ranh giới album.")
    if state.get("first_index") not in (None,first_index) or state.get("total") not in (None,total):
        raise ValueError("Danh sách ảnh đã đổi từ lần thử trước. Giữ tệp đã lấy, chưa ghép vào lệnh.")
    state.update(first_index=first_index,total=total)
    journal(key,state)
    results = []
    for position in range(count):
        current = metadata(ui(phone),source,phone)
        if not same_message(current):
            if position>0:
                back=move_viewer(phone,-1)
                if back["index"]!=first_index+position-1 or back["total"]!=total:
                    raise ValueError("Chưa quay lại được mẫu sau khi gặp thời điểm gửi khác.")
            raise ValueError("Chưa đủ số ảnh đã xác nhận trước khi sang thời điểm gửi khác.")
        result = collect(phone,title,source,key+"/"+str(first_index+position),
                         opened=True,stay=True,expected=current)
        result["image"].update(album_position=position+1,album_count=count,
                               gallery_index=first_index+position,album_count_source="operator-confirmed")
        results.append(result)
        step = move_viewer(phone,1)
        if step["before"]!=first_index+position or step["total"]!=total:
            raise ValueError("Thứ tự trang ảnh không khớp mẫu đã ghi.")
        if position<count-1 and step["index"]!=first_index+position+1:
            raise ValueError("Đã hết ảnh trước khi đủ số lượng được xác nhận.")
        if position==count-1:
            if step["index"]!=step["before"]:
                if same_message(metadata(ui(phone),source,phone)):
                    raise ValueError("Còn ảnh cùng thời điểm sau mẫu. Chưa thể xác nhận đủ album.")
                back=move_viewer(phone,-1)
                if back["index"]!=first_index+position or back["total"]!=total:
                    raise ValueError("Chưa quay lại được ảnh cuối của mẫu.")
    state["result"] = dict(items=results,source=source,count=count,first_index=first_index,
                           count_source="operator-confirmed",grouping="operator-confirmed-time-boundary")
    journal(key,state)
    tap(phone,resource(ui(phone),"home"))
    phone.inspect(title)
    return state["result"]
