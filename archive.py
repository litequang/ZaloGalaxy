import hashlib
import json
import os
import re
import sqlite3
import tempfile
import unicodedata
from contextlib import contextmanager
from datetime import date
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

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


def scan(run, phone):
    with connect() as db:
        row = db.execute("""select title,last,photo from runs left join frames
                         on runs.last=frames.id where runs.id=?""",(run,)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy phiên.")
        title, last, prior = row
        locked = db.execute("select title from runs where last is not null limit 1").fetchone()
        if locked and locked[0] != title:
            raise ValueError("Phiên này không thuộc nhóm đã lưu.")
    im, nodes = phone.capture(title)
    if prior:
        with Image.open(media_path(prior)) as old:
            state = android.alignment(old, im)
            if state == "same":
                phone.scroll(title, im.size)
                im, nodes = phone.capture(title)
                state = android.alignment(old, im)
            if state != "older":
                raise ValueError("Chưa khớp mốc hoặc đã tới đầu nhóm. Tìm lại màn hình mốc rồi bấm Quét tiếp.")
    photo = store(im)
    guesses = android.propose(nodes,*im.size)
    if not guesses:
        guesses = [dict(boxes=[],note="")]
    with connect() as db:
        db.execute("begin immediate")
        if db.execute("select last from runs where id=?",(run,)).fetchone()[0] != last:
            raise ValueError("Mốc đã thay đổi, vui lòng thử lại.")
        if db.execute("select 1 from frames where run=? and photo=?",(run,photo)).fetchone():
            raise ValueError("Màn hình đã được lưu trong phiên. Kiểm tra mốc.")
        frame = db.execute("insert into frames(run,photo,nodes) values(?,?,?)",
                           (run,photo,json.dumps(nodes,ensure_ascii=False))).lastrowid
        for g in guesses:
            images = [dict(name=store(im.crop(box)),kind="crop") for box in g["boxes"]]
            g.update(images=images or [dict(name=photo,kind="screen")],draft=True)
            save(db,g,frame)
        db.execute("update runs set last=? where id=?",(frame,run))
        return dict(frame=frame,photo=photo,count=len(guesses))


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
    return dict(total=total,items=items,runs=recent(db),
                drafts=db.execute("select count(*) from orders where draft=1").fetchone()[0],
                all=db.execute("select count(*) from orders").fetchone()[0])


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
