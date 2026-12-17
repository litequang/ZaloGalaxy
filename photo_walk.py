"""Persistent, one-photo-at-a-time retrieval from the authorized chat viewer."""
import json
import re
import threading

import android
import archive as ar
import zalo_export as ze


def journal_key(key):
    if not isinstance(key,str) or not re.fullmatch(r"[a-f0-9-]{16,80}",key):
        raise ValueError("Mã phiên lấy ảnh không hợp lệ.")
    return "photo-walk/"+key


def pending(title):
    with ar.connect() as db:
        rows=db.execute("select key,payload from exports where key like 'photo-walk/%'").fetchall()
    return [dict(key=row["key"].split("/",1)[1],source=s["source"],mode="walk",scan_mode=s.get("mode","viewer"))
            for row in rows for s in [json.loads(row["payload"])]
            if s.get("title")==title and s.get("phase")!="boundary"]


def start_state(phone,title,source,key):
    with ar.connect() as db:
        locked=db.execute("select title from runs where last is not null limit 1").fetchone()
        if locked and locked[0]!=title:
            raise ValueError("Phiên ảnh không thuộc nhóm đã lưu.")
    nodes,w,h=phone.inspect(title)
    proposal=next((g for g in android.propose(nodes,w,h) if g.get("source")==source),None)
    if proposal is None:
        raise ValueError("Điểm bắt đầu đã đổi. Mở đúng hội thoại và đọc lại tin ảnh.")
    x,y,r,b=source["box"]
    phone.call("shell","input","tap",str((x+r)//2),str((y+b)//2))
    info=ze.viewer_info(phone,source)
    index,total=ze.viewer_position(phone)
    state=dict(type="photo-walk",title=title,source=source,index=index,total=total,
               first_index=index,info=info,current_source=source,phase="save",records={},
               new=0,reused=0,evidence=dict(source=source,candidates=proposal["candidates"],
                                           uncertain=True,origin="photo-walk"),seed={})
    # Reuse only a proven occurrence in the same anchored pager, never a hash alone.
    with ar.connect() as db:
        for row in db.execute("select payload from exports where key like 'photo-stream/%'"):
            previous=json.loads(row[0])
            if (previous.get("title")==title and previous.get("source")==source and
                    previous.get("anchor")==info and previous.get("first_index")==index and
                    previous.get("total")==total and previous.get("order_ids")):
                for item,order in zip(previous["result"]["items"],previous["order_ids"]):
                    if db.execute("select 1 from orders where id=?",(order,)).fetchone():
                        state["seed"][str(item["image"]["gallery_index"])]=dict(item=item,order=order)
    ze.journal(key,state)
    return state


def step(phone,title,source,key):
    key=journal_key(key)
    state=ze.journal(key) or start_state(phone,title,source,key)
    if state.get("type")!="photo-walk" or state["title"]!=title or state["source"]!=source:
        raise ValueError("Nguồn phiên lấy ảnh đã thay đổi. Giữ phiên cũ để nối tiếp.")
    if state["phase"]=="boundary":
        return state
    nodes=ze.ui(phone)
    ze.resource(nodes,"photo_origin_view")
    index=state["index"]
    if state["phase"]=="moving":
        position,total=ze.viewer_position(phone)
        if total!=state["total"] or position not in (index,index-1):
            raise ValueError("Danh sách ảnh không khớp mốc đang chuyển. Giữ tiến độ.")
        if position==index-1:
            state.update(index=position,phase="save",current_source=dict(text=""))
            state["info"]=ze.viewer_info(phone,state["current_source"])
            ze.journal(key,state)
        else:
            state["phase"]="advance"
    if state["phase"]=="advance":
        if ze.metadata(ze.ui(phone),state["current_source"],phone)!=state["info"]:
            raise ValueError("Ảnh trên điện thoại đã đổi ngoài phiên. Giữ mốc để đối chiếu.")
        state["phase"]="moving"
        ze.journal(key,state)
        moved=ze.move_viewer(phone,-1)
        if moved!=dict(before=index,index=index-1,total=state["total"]):
            raise ValueError("Zalo chưa chuyển đúng một ảnh cũ. Giữ mốc, không bỏ qua ảnh.")
        state.update(index=index-1,phase="save",current_source=dict(text=""))
        state["info"]=ze.viewer_info(phone,state["current_source"])
        ze.journal(key,state)
    index=state["index"]
    if ze.metadata(ze.ui(phone),state["current_source"],phone)!=state["info"]:
        raise ValueError("Thông tin ảnh đang mở không khớp mốc. Không lưu sang vị trí khác.")
    seed=state["seed"].get(str(index))
    if seed and all(seed["item"].get(k)==state["info"].get(k) for k in state["info"]):
        item=seed["item"]
        if not ar.media_path(item["image"]["name"]).is_file():
            raise ValueError("Tệp đã nhập trước bị thiếu. Khôi phục bản sao trước khi lấy tiếp.")
    else:
        seed=None
        item=ze.collect(phone,title,state["current_source"],key+"/"+str(index),
                        opened=True,stay=True,expected=state["info"])
    image=dict(item["image"],gallery_index=index,gallery_loaded_count=state["total"],
               grouping="independent-photo",text_link_state="caption-present" if item["note"] else "awaiting-text")
    image["message"]={k:item[k] for k in ("day","at","sender","note","date_source","subtitle")}
    image["evidence"]=[state["evidence"] if index==state["first_index"] else dict(
        source=dict(text=item["subtitle"]),candidates=[],uncertain=True,origin="photo-walk")]
    with ar.connect() as db:
        db.execute("begin immediate")
        current=json.loads(db.execute("select payload from exports where key=?",(key,)).fetchone()[0])
        if str(index) not in current["records"]:
            order=seed["order"] if seed else ar.save(db,dict(images=[image],day=item["day"],at=item["at"],
                                                             sender=item["sender"],note=item["note"],draft=True))
            current["records"][str(index)]=dict(id=order,missing_day=not bool(item["day"]))
            current["reused" if seed else "new"]+=1
        current["phase"]="boundary" if index==0 else "advance"
        db.execute("update exports set payload=? where key=?",(json.dumps(current,ensure_ascii=False),key))
    return current


def conversation_step(phone,title,source,key,stop=None):
    key=journal_key(key)
    state=ze.journal(key)
    if state is None:
        for attempt in range(6):
            nodes,w,h=phone.inspect(title)
            proposals=android.propose(nodes,w,h)
            clipped=[g for g in proposals if g.get("source") and
                     g["source"]["box"][3]>=g["viewport"][3]-2 and
                     g["source"]["box"][3]-g["source"]["box"][1]<(g["viewport"][3]-g["viewport"][1])*.18]
            if not clipped:break
            if attempt==5 or not hasattr(phone,"scroll_newer"):
                raise ValueError("Tin ảnh bắt đầu bị cắt ở mép dưới. Cuộn để thấy ảnh rõ hơn rồi chạy tiếp.")
            phone.scroll_newer(title,(w,h))
        with ar.connect() as db:
            locked=db.execute("select title from runs where last is not null limit 1").fetchone()
            if locked and locked[0]!=title:
                raise ValueError("Kho không thuộc nhóm đang mở.")
            run=db.execute("insert into runs(title) values(?)",(title,)).lastrowid
        state=dict(type="photo-walk",mode="conversation",title=title,source=source,run=run,
                   phase="advance",records={},new=0,reused=0,frames=0)
        ze.journal(key,state)
    if state["title"]!=title or state["source"]!=source or state.get("mode")!="conversation":
        raise ValueError("Phiên hội thoại không khớp nguồn đã chọn.")
    result=ar.scan(state["run"],phone,files=True,**(dict(stop=stop) if stop is not None else {}))
    with ar.connect() as db:
        rows=db.execute("select distinct orders.id,orders.day,orders.images from orders join observations "
                        "on orders.id=observations.order_id join frames on frames.id=observations.frame "
                        "where frames.run=? and frames.id>?",(state["run"],state.get("synced_frame",0))).fetchall()
        frames=db.execute("select count(*) from frames where run=?",(state["run"],)).fetchone()[0]
        observations=db.execute("select count(*) from observations join frames on frames.id=observations.frame where frames.run=?",(state["run"],)).fetchone()[0]
    for row in rows:
        for i,image in enumerate(json.loads(row["images"])):
            state["records"][str(row["id"])+"/"+str(i)]=dict(id=row["id"],missing_day=not bool(row["day"]))
    state["new"]=len({r["id"] for r in state["records"].values()})
    state["reused"]=observations-state["new"]
    state["frames"]=frames
    state["synced_frame"]=result["frame"]
    ze.journal(key,state)
    return state


class Job:
    def __init__(self,device_lock):
        self.device_lock=device_lock
        self.lock=threading.Lock()
        self.stop=threading.Event()
        self.key=None
        self.running=False
        self.error=""
        self.mode="viewer"
        self.max_steps=None

    def snapshot(self):
        with self.lock:
            key,running,error=self.key,self.running,self.error
        state=ze.journal(journal_key(key)) if key else None
        pending_files=0
        if state and state.get("mode")=="conversation":
            with ar.connect() as db:
                last=db.execute("select last from runs where id=?",(state["run"],)).fetchone()[0]
                pending_files=sum(1 for row in db.execute("select payload from exports where key like 'cohort/%'")
                                  for item in [json.loads(row[0])]
                                  if item.get("scope")==[state["run"],last] and item.get("result"))
        return dict(key=key,running=running,stopping=running and self.stop.is_set(),error=error,
                    count=len(state.get("records",{})) if state else 0,
                    new=state.get("new",0) if state else 0,reused=state.get("reused",0) if state else 0,
                    missing_day=sum(r["missing_day"] for r in state.get("records",{}).values()) if state else 0,
                    mode=state.get("mode","viewer") if state else self.mode,
                    frames=state.get("frames",0) if state else 0,
                    pending_files=pending_files,
                    boundary=bool(state and state["phase"]=="boundary"))

    def start(self,title,source,key,mode="viewer",max_steps=None):
        journal_key(key)
        state=ze.journal(journal_key(key))
        mode=state.get("mode",mode) if state else mode
        if mode not in ("viewer","conversation"):
            raise ValueError("Chế độ quét không hợp lệ.")
        if max_steps is not None and (not isinstance(max_steps,int) or not 1<=max_steps<=3):
            raise ValueError("Giới hạn kiểm tra phải từ 1 đến 3 bước.")
        if not title or len(title)>200:
            raise ValueError("Nhập đúng tên nhóm trước khi lấy ảnh.")
        with self.lock:
            if self.running:
                raise ValueError("Đang lấy ảnh. Tạm dừng phiên hiện tại trước.")
            if not self.device_lock.acquire(False):
                raise ValueError("Một thao tác khác đang dùng điện thoại.")
            self.key,self.running,self.error=key,True,""
            self.mode=mode
            self.max_steps=max_steps
            self.stop.clear()
        threading.Thread(target=self.run,args=(title,source,key),daemon=True).start()
        return self.snapshot()

    def run(self,title,source,key):
        try:
            phone=android.Phone()
            completed=0
            while not self.stop.is_set():
                state=(conversation_step(phone,title,source,key,stop=self.stop) if self.mode=="conversation"
                       else step(phone,title,source,key))
                completed+=1
                if state["phase"]=="boundary" or (self.max_steps is not None and completed>=self.max_steps):
                    break
        except ar.ScanPaused:
            pass
        except Exception as exc:
            with self.lock:
                self.error=str(exc) if isinstance(exc,ValueError) else "Lỗi đọc/ghi. Mốc đã lưu vẫn được giữ."
        finally:
            with self.lock:
                self.running=False
            self.device_lock.release()

    def pause(self):
        self.stop.set()
        return self.snapshot()
