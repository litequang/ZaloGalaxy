import hashlib
import json
import os
import re
import sqlite3
import tempfile
import unicodedata
from contextlib import contextmanager, closing
from datetime import date
from datetime import datetime
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, ImageChops, ImageStat

import android

ROOT = Path(os.environ.get("ZALAGALAXY_HOME") or
            Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ZaloGalaxy")
MEDIA = re.compile(r"[a-f0-9]{64}\.(?:png|jpg|webp)")


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower().replace("đ","d"))
                   if not unicodedata.combining(c))


@contextmanager
def connect():
    ROOT.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(ROOT / "archive.sqlite", timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("pragma foreign_keys=on")
    try:
        with db:
            yield db
    finally:
        db.close()


def setup():
    with connect() as db:
        version = db.execute("pragma user_version").fetchone()[0]
        if version > 2:
            raise ValueError("Kho dùng phiên bản mới hơn. Mở bằng bản ZaloGalaxy mới nhất.")
        existing = db.execute("select 1 from sqlite_master where name='orders'").fetchone()
        if existing and version < 2:
            # sqlite backup includes committed WAL data and leaves the old archive intact.
            folder = ROOT / "backups"
            folder.mkdir(exist_ok=True)
            with closing(sqlite3.connect(folder / ("schema-1-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".sqlite"))) as backup:
                db.backup(backup)
        db.executescript("""
        create table if not exists runs(
         id integer primary key, title text not null, last integer,
         created text default (datetime('now','localtime')));
        create table if not exists frames(
         id integer primary key, run integer references runs, photo text, nodes text,
         unique(run,photo));
        create table if not exists orders(
         id integer primary key, frame integer references frames,
         day text, at text, sender text, note text, images text, draft integer, terms text,
         version integer default 1);
        create index if not exists days on orders(day desc,at desc,id desc);
        create index if not exists sources on orders(frame);
        create table if not exists observations(
         id integer primary key, frame integer not null references frames,
         ordinal integer not null, order_id integer not null references orders,
         payload text not null, unique(frame,ordinal));
        create index if not exists observation_orders on observations(order_id);
        create table if not exists exports(key text primary key, payload text not null);
        pragma user_version=2;
        """)


def media_path(name, thumb=False):
    if not MEDIA.fullmatch(name):
        raise ValueError("Tên ảnh không hợp lệ.")
    return ROOT / ("thumb" if thumb else "media") / name[:2] / (name+".jpg" if thumb else name)


def atomic(path, raw):
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def store(image):
    if isinstance(image, bytes):
        raw = image
        im = Image.open(BytesIO(raw))
        ext = {"PNG":"png","JPEG":"jpg","WEBP":"webp"}.get(im.format)
        if not ext or im.width*im.height > 55_000_000:
            raise ValueError("Chọn PNG, JPG hoặc WebP tối đa 55 megapixel.")
        im = ImageOps.exif_transpose(im)
    else:
        im, ext = image, "png"
        buf = BytesIO()
        im.save(buf,"PNG")
        raw = buf.getvalue()
    name = hashlib.sha256(raw).hexdigest()+"."+ext
    if not media_path(name,True).exists():
        small = im.convert("RGBA")
        small.thumbnail((520,520))
        thumb = Image.new("RGB",small.size,"white")
        thumb.paste(small,mask=small.getchannel("A"))
        out = BytesIO()
        thumb.save(out,"JPEG",quality=85)
        atomic(media_path(name,True),out.getvalue())
    atomic(media_path(name),raw)
    return name


def save(db, obj, frame=None):
    day, at, sender, note = (obj.get(k,"").strip() for k in ("day","at","sender","note"))
    if day and date.fromisoformat(day).isoformat() != day:
        raise ValueError("Kiểm tra ngày gửi.")
    if at and not android.CLOCK.fullmatch(at):
        raise ValueError("Giờ gửi không hợp lệ.")
    draft = int(bool(obj.get("draft")) or not day)
    images = obj["images"]
    if not images or len(images)>100:
        raise ValueError("Mỗi lệnh cần từ 1 đến 100 ảnh.")
    for item in images:
        if not media_path(item["name"]).is_file() or item["kind"] not in ("file","screen","crop"):
            raise ValueError("Ảnh không hợp lệ.")
    fields = (day,at,sender,note,json.dumps(images),draft,fold(sender+" "+note))
    if obj.get("id"):
        cur = db.execute("""update orders set day=?,at=?,sender=?,note=?,images=?,draft=?,
                         terms=?,version=version+1 where id=? and version=?""",
                         (*fields,obj["id"],obj["version"]))
        if not cur.rowcount:
            raise ValueError("Lệnh đã thay đổi. Tải lại trước khi sửa.")
        return obj["id"]
    return db.execute("""insert into orders(day,at,sender,note,images,draft,terms,frame)
                      values(?,?,?,?,?,?,?,?)""", (*fields,frame)).lastrowid


def recent(db):
    return [dict(r) for r in db.execute("""select runs.*,frames.photo,
            (select count(*) from frames f where f.run=runs.id) as total
            from runs left join frames on frames.id=runs.last order by runs.id desc""")]


def match_observation(previous, guess, dy, old, current, used):
    """Match the same on-screen occurrence, never deduplicate orders by file hash."""
    boxes = guess["boxes"]
    if not boxes:
        return None
    tolerance = max(4, current.height * .009)
    matches = []
    for item in previous:
        if item["order_id"] in used:
            continue
        evidence = json.loads(item["payload"])
        source = evidence.get("boxes", [])
        if len(source) != len(boxes):
            continue
        def signature(g):
            text = (g.get("source") or {}).get("text","")
            labels = [re.sub(r"\s+"," ",line).strip() for line in text.splitlines()
                      if re.match(r"^\[Hình ảnh\]",line,re.I)]
            clocks = [line.strip() for line in text.splitlines() if android.CLOCK.fullmatch(line.strip())]
            return labels,clocks
        if signature(evidence) != signature(guess):
            continue
        old_area = evidence.get("viewport",[0,int(.155*old.height),old.width,int(.91*old.height)])
        new_area = guess.get("viewport",[0,int(.155*current.height),current.width,int(.91*current.height)])
        good = True
        for before, after in zip(source, boxes):
            projected = [before[0], before[1]+dy, before[2], before[3]+dy]
            # Clipped bubbles can grow after a scroll. Require a shared visible
            # edge, the same message label/time and matching pixels in overlap.
            anchors = []
            if before[1] > old_area[1]+tolerance and after[1] > new_area[1]+tolerance:
                anchors.append(abs(projected[1]-after[1]) <= tolerance)
            if before[3] < old_area[3]-tolerance and after[3] < new_area[3]-tolerance:
                anchors.append(abs(projected[3]-after[3]) <= tolerance)
            if (not anchors or not all(anchors) or
                    max(abs(projected[k]-after[k]) for k in (0,2)) > tolerance):
                good = False
                break
            left,right = max(projected[0],after[0]),min(projected[2],after[2])
            top = max(projected[1],after[1],old_area[1]+.07*old.height+dy,new_area[1]+.07*current.height)
            bottom = min(projected[3],after[3],old_area[3]+dy,new_area[3])
            if bottom-top < .10*current.height or right <= left:
                good = False
                break
            a = old.crop((left,top-dy,right,bottom-dy)).convert("RGB").resize((80,80))
            b = current.crop((left,top,right,bottom)).convert("RGB").resize((80,80))
            if (max(ImageStat.Stat(a).stddev) < 12 or
                    sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3 > 4.5):
                good = False
                break
        if good:
            matches.append(item["order_id"])
    return matches[0] if len(matches) == 1 else None


class ScanPaused(Exception):
    """A saved file is journaled; the previous frame remains the resume point."""


def scan(run, phone, files=False, stop=None):
    with connect() as db:
        row = db.execute("""select title,last,photo,nodes from runs left join frames
                         on runs.last=frames.id where runs.id=?""",(run,)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy phiên.")
        title, last, prior, prior_nodes = row
        locked = db.execute("select title from runs where last is not null limit 1").fetchone()
        if locked and locked[0] != title:
            raise ValueError("Phiên này không thuộc nhóm đã lưu.")
        previous = [dict(r) for r in db.execute(
            "select order_id,payload from observations where frame=? order by ordinal", (last,))]
    if files:
        import zalo_export
        zalo_export.restore(phone,title,run,last)
    im, nodes = phone.capture(title)
    match, old = None, None
    if prior:
        with Image.open(media_path(prior)) as source:
            old = source.convert("RGB")
        old_nodes=json.loads(prior_nodes)
        match = android.alignment_details(old, im, old_nodes, nodes)
        if match and match["state"] == "same":
            phone.scroll(title, im.size)
            im, nodes = phone.capture(title)
            match = android.alignment_details(old, im, old_nodes, nodes)
        if not match or match["state"] != "older":
            raise ValueError("Chưa khớp mốc hoặc đã tới đầu nhóm. Tìm lại màn hình mốc rồi bấm Quét tiếp.")
    photo = store(im)
    guesses = android.propose(nodes,*im.size)
    if not guesses and not files:
        guesses = [dict(boxes=[],note="")]
    # Save phone files before the frame transaction; the export journal makes
    # completed saves reusable if USB/disk fails before the checkpoint commits.
    prepared, matched = {}, {}
    if files:
        import zalo_export
        if any(re.search(r"^\[(?:album|bộ ảnh|\d+\s+(?:hình\s+)?ảnh)\]",n["text"],re.I|re.M)
               or len(zalo_export.IMAGE_LABEL.findall(n["text"])) > 1 for n in nodes):
            raise ValueError("Album nhiều ảnh này cần xác minh cách chọn từng ảnh trên Zalo. Giữ mốc, không lấy một ảnh rồi coi là đủ album.")
        used = set()
        with connect() as db:
            anchor_row=db.execute("select payload from exports where key=?",(f"date-anchor/{run}/{last}",)).fetchone()
        date_anchor=json.loads(anchor_row[0]) if anchor_row else {}
        deferred=set()
        for ordinal in reversed(range(len(guesses))):
            if stop is not None and stop.is_set():
                raise ScanPaused()
            g=guesses[ordinal]
            existing = match_observation(previous,g,match["dy"],old,im,used) if match else None
            if existing is not None:
                matched[ordinal] = existing
                used.add(existing)
                with connect() as db:
                    known=db.execute("select day,at from orders where id=?",(existing,)).fetchone()
                if known["day"]:date_anchor=dict(day=known["day"],at=known["at"])
                continue
            source = g.get("source")
            if source and (source["box"][1]<=g["viewport"][1]+2 or source["box"][3]>=g["viewport"][3]-2) and (
                    source["box"][3]-source["box"][1]<(g["viewport"][3]-g["viewport"][1])*.18):
                deferred.add(ordinal)
                if g.get("day"):date_anchor=dict(day=g["day"],at=g.get("at",""))
                continue
            if not source or not zalo_export.IMAGE_LABEL.search(source["text"]):
                raise ValueError("Chưa xác minh được vùng ảnh Zalo này. Không thay bằng ảnh chụp màn hình.")
            if len(g["boxes"]) != 1:
                raise ValueError("Album này chưa có đường chọn từng ảnh đã xác minh. Giữ mốc để kiểm tra.")
            key = hashlib.sha256(json.dumps([run,last,ordinal,source["box"],source["text"]],
                                           ensure_ascii=False).encode()).hexdigest()
            export_source=dict(source,_resolve_dates=True,_context_day=g.get("day",""),_context_at=g.get("at",""),_date_anchor=date_anchor)
            result = zalo_export.collect_message_photos(phone,title,export_source,key,scope=[run,last],stop=stop)
            prepared[ordinal] = result
            if result["day"]:date_anchor=dict(day=result["day"],at=result["at"])
        # Returning from every viewer must restore the exact conversation.
        after, after_nodes = phone.capture(title)
        if after_nodes != nodes:
            raise ValueError("Hội thoại đã thay đổi trong lúc lấy ảnh. Tệp đã lấy được giữ cục bộ, mốc chưa đổi.")
        im = after
        photo = store(im)
    with connect() as db:
        db.execute("begin immediate")
        if db.execute("select last from runs where id=?",(run,)).fetchone()[0] != last:
            raise ValueError("Mốc đã thay đổi, vui lòng thử lại.")
        if db.execute("select 1 from frames where run=? and photo=?",(run,photo)).fetchone():
            raise ValueError("Màn hình đã được lưu trong phiên. Kiểm tra mốc.")
        frame = db.execute("insert into frames(run,photo,nodes) values(?,?,?)",
                           (run,photo,json.dumps(nodes,ensure_ascii=False))).lastrowid
        added, reused, used, cohorts = 0, 0, set(), {}
        for ordinal, g in enumerate(guesses):
            if files and ordinal in deferred:continue
            order = matched.get(ordinal) if files else (
                match_observation(previous,g,match["dy"],old,im,used) if match else None)
            if files and ordinal in prepared:
                result=prepared[ordinal]
                g.update({k:result[k] for k in ("day","at","sender","note","date_source")})
                g["images"]=[item["image"] for item in result["items"]]
                if order is None:
                    order=cohorts.get(result["cohort_id"])
            if order is None:
                if files:
                    images = g["images"]
                else:
                    images = [dict(name=store(im.crop(box)),kind="crop") for box in g["boxes"]]
                g.update(images=images or [dict(name=photo,kind="screen")],draft=True)
                order = save(db,g,frame)
                if files:cohorts[prepared[ordinal]["cohort_id"]]=order
                added += 1
            else:
                reused += 1
                # A date divider can become visible only in the next viewport.
                # Enrich untouched drafts only; never overwrite a human edit.
                current = db.execute("select * from orders where id=?",(order,)).fetchone()
                if current["draft"] and current["version"] == 1 and (
                        (not current["day"] and g.get("day")) or (not current["at"] and g.get("at"))):
                    obj = dict(current)
                    obj["images"] = json.loads(obj["images"])
                    obj["day"] = obj["day"] or g.get("day","")
                    obj["at"] = obj["at"] or g.get("at","")
                    save(db,obj)
            used.add(order)
            db.execute("insert into observations(frame,ordinal,order_id,payload) values(?,?,?,?)",
                       (frame,ordinal,order,json.dumps(g,ensure_ascii=False)))
        db.execute("update runs set last=? where id=?",(frame,run))
        if files:
            db.execute("insert or replace into exports(key,payload) values(?,?)",
                       (f"date-anchor/{run}/{frame}",json.dumps(date_anchor)))
        return dict(frame=frame,photo=photo,count=added,reused=reused,deferred=len(deferred) if files else 0)


def query(db, params):
    where, args = ["1=1"], []
    for k, cond in [("start","day>=?"), ("end","day<>'' and day<=?"),
                    ("q","instr(terms,?)"), ("run","frame in (select id from frames where run=?)")]:
        if params.get(k):
            where.append(cond)
            args.append(fold(params[k]))
    if params.get("draft"):
        where.append("draft=1")
    sql = " from orders where "+" and ".join(where)
    total = db.execute("select count(*)"+sql,args).fetchone()[0]
    rows = db.execute("select *"+sql+" order by day desc,at desc,id desc limit 48 offset ?",
                      [*args,max(0,int(params.get("skip",0)))])
    items = [dict(r) for r in rows]
    for item in items:
        item["images"] = json.loads(item["images"])
        del item["terms"]
        item["evidence"] = [dict(frame=r["frame"], **json.loads(r["payload"]))
                            for r in db.execute("select frame,payload from observations where order_id=? order by id",
                                                (item["id"],))]
        if not item["evidence"]:
            item["evidence"] = item["images"][0].get("evidence",[])
    counts = db.execute("""select count(*) as total,
        coalesce(sum(day=''),0) as missing_day, coalesce(sum(at=''),0) as missing_time
        from orders""").fetchone()
    quality = dict(files=0,previews=0)
    attached = set()
    for row in db.execute("select images from orders"):
        for image in json.loads(row[0]):
            attached.add(image["name"])
            quality["files" if image["kind"] == "file" else "previews"] += 1
    pending = set()
    for row in db.execute("select payload from exports"):
        exported = json.loads(row[0]).get("result",{}).get("image",{})
        if exported.get("name") and exported["name"] not in attached:
            pending.add(exported["name"])
    quality["pending_files"] = len(pending)
    return dict(total=total,items=items,runs=recent(db),
                stats=dict(counts, **quality),
                drafts=db.execute("select count(*) from orders where draft=1").fetchone()[0],
                all=db.execute("select count(*) from orders").fetchone()[0])


def import_selected_album(title,source,count,key,phone):
    """Import one explicit sample without moving any history-scan checkpoint."""
    import zalo_export
    if not re.fullmatch(r"[a-f0-9-]{16,80}",key):
        raise ValueError("Mã lượt thử không hợp lệ.")
    with connect() as db:
        locked=db.execute("select title from runs where last is not null limit 1").fetchone()
        if locked and locked[0]!=title:
            raise ValueError("Mẫu không thuộc nhóm đã lưu.")
    journal_key="selected-album/"+key
    state=zalo_export.journal(journal_key)
    if state and state.get("source")!=source:
        raise ValueError("Tin mẫu đã thay đổi so với lượt đang giữ.")
    if state and state.get("count")!=count and not state.get("order_id"):
        if state.get("result") or not 2<=count<=10:
            raise ValueError("Giữ số lượng của mẫu đã hoàn tất trước khi nhập vào kho.")
        state["count"]=count
        zalo_export.journal(journal_key,state)
    if state and state.get("order_id"):
        if state.get("source")!=source or state.get("count")!=count:
            raise ValueError("Mẫu đã thay đổi so với lượt đã lưu.")
        return dict(id=state["order_id"],count=count,reused=True)
    nodes,w,h=phone.inspect(title) if not state else ([],0,0)
    if not state:
        proposals=android.propose(nodes,w,h)
        proposal=next((g for g in proposals if g.get("source")==source),None)
        if proposal is None:
            raise ValueError("Tin ảnh mẫu đã thay đổi. Đọc lại danh sách tin đang thấy.")
        evidence=dict(candidates=proposal["candidates"],source=source,uncertain=True,
                      origin="selected-album",count_source="operator-confirmed")
        zalo_export.journal(journal_key,dict(type="selected-album",title=title,source=source,count=count,evidence=evidence))
    else:
        evidence=state.get("evidence",dict(candidates=[],source=source,uncertain=True,origin="selected-album"))
    result=zalo_export.collect_confirmed_album(phone,title,source,count,journal_key)
    state=zalo_export.journal(journal_key)
    state["evidence"]=evidence
    items=result["items"]
    images=[item["image"] for item in items]
    images[0]["evidence"]=[evidence]
    for image,item in zip(images,items):
        image["message"]={k:item[k] for k in ("day","at","sender","note","date_source","subtitle")}
    def common(field):
        values={item[field] for item in items}
        return next(iter(values)) if len(values)==1 else ""
    note=common("note") or "\n".join("Ảnh "+str(i+1)+": "+item["note"]
                                  for i,item in enumerate(items) if item["note"])
    with connect() as db:
        db.execute("begin immediate")
        current=json.loads(db.execute("select payload from exports where key=?",(journal_key,)).fetchone()[0])
        if current.get("order_id"):
            return dict(id=current["order_id"],count=count,reused=True)
        order=save(db,dict(images=images,day=common("day"),at=common("at"),sender=common("sender"),
                           note=note,draft=True))
        state["order_id"]=order
        db.execute("update exports set payload=? where key=?",(json.dumps(state,ensure_ascii=False),journal_key))
    return dict(id=order,count=count,reused=False)


def pending_albums(title):
    with connect() as db:
        result=[]
        for row in db.execute("select key,payload from exports where key like 'selected-album/%'"):
            value=json.loads(row["payload"])
            if value.get("type")=="selected-album" and value.get("title")==title and not value.get("order_id"):
                result.append(dict(key=row["key"].split("/",1)[1],source=value["source"],count=value["count"]))
        return result


def import_photo_stream(title,source,count,key,phone):
    """Keep one draft per photo; reuse the same operation after an interruption."""
    import zalo_export as ze
    if not re.fullmatch(r"[a-f0-9-]{16,80}",key) or not 1<=count<=10:
        raise ValueError("Lượt thử cần mã hợp lệ và giới hạn từ 1 đến 10 ảnh.")
    with connect() as db:
        locked=db.execute("select title from runs where last is not null limit 1").fetchone()
        if locked and locked[0]!=title:
            raise ValueError("Lượt ảnh không thuộc nhóm đã lưu.")
    journal_key="photo-stream/"+key
    state=ze.journal(journal_key)
    if state and (state.get("source")!=source or state.get("title")!=title or state.get("count")!=count):
        raise ValueError("Nguồn hoặc giới hạn ảnh đã thay đổi so với lượt đang giữ.")
    if state and state.get("order_ids"):
        return dict(ids=state["order_ids"],count=len(state["order_ids"]),reused=True,
                    loaded_boundary=state["result"]["loaded_boundary"])
    if not state:
        nodes,w,h=phone.inspect(title)
        proposal=next((g for g in android.propose(nodes,w,h) if g.get("source")==source),None)
        if proposal is None:
            raise ValueError("Tin ảnh bắt đầu đã đổi. Đọc lại danh sách trong đúng nhóm.")
        state=dict(type="photo-stream",title=title,source=source,count=count,
                   evidence=dict(source=source,candidates=proposal["candidates"],uncertain=True,origin="photo-stream"))
        ze.journal(journal_key,state)
    result=ze.collect_photo_stream(phone,title,source,count,journal_key)
    with connect() as db:
        db.execute("begin immediate")
        state=json.loads(db.execute("select payload from exports where key=?",(journal_key,)).fetchone()[0])
        if state.get("order_ids"):
            return dict(ids=state["order_ids"],count=len(state["order_ids"]),reused=True,
                        loaded_boundary=result["loaded_boundary"])
        orders=[]
        for i,item in enumerate(result["items"]):
            image=dict(item["image"])
            image["message"]={k:item[k] for k in ("day","at","sender","note","date_source","subtitle")}
            image["text_link_state"]="caption-present" if item["note"] else "awaiting-text"
            image["evidence"]=[state["evidence"] if i==0 else dict(
                source=dict(text=item["subtitle"]),candidates=[],uncertain=True,origin="photo-stream")]
            orders.append(save(db,dict(images=[image],day=item["day"],at=item["at"],sender=item["sender"],
                                       note=item["note"],draft=True)))
        state["order_ids"]=orders
        db.execute("update exports set payload=? where key=?",(json.dumps(state,ensure_ascii=False),journal_key))
    return dict(ids=orders,count=len(orders),reused=False,loaded_boundary=result["loaded_boundary"])


def pending_streams(title):
    with connect() as db:
        result=[]
        for row in db.execute("select key,payload from exports where key like 'photo-stream/%'"):
            value=json.loads(row["payload"])
            if value.get("type")=="photo-stream" and value.get("title")==title and not value.get("order_ids"):
                result.append(dict(key=row["key"].split("/",1)[1],source=value["source"],count=value["count"],mode="stream"))
        return result


def context(db, frame):
    src = db.execute("select * from frames where id=?",(frame,)).fetchone()
    if not src:
        raise ValueError("Không tìm thấy mốc.")
    near = [dict(r) for r in db.execute("""select id,photo,nodes from frames where run=?
            and id in (?,(select max(id) from frames where run=? and id<?),
            (select min(id) from frames where run=? and id>?)) order by id desc""",
            (src["run"],frame,src["run"],frame,src["run"],frame))]
    for r in near:
        r["texts"] = [n["text"] for n in json.loads(r.pop("nodes")) if n["text"]]
    return near
