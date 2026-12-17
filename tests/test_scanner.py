import io
import json
import sqlite3
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from contextlib import closing

from PIL import Image

import android
import archive as ar
import zalo_export as ze
import test_archive as fixture
from test_archive import Phone, viewport


def node(box, text="", kind="TextView", message="", rid=""):
    return dict(box=box,text=text,kind=kind,message=message,rid=rid)


class Scroll(unittest.TestCase):
    def test_newer_scroll_reveals_bottom_using_live_chat_bounds(self):
        phone=object.__new__(android.Phone)
        chat=node([40,200,560,900],rid="chatlinelist")
        with patch.object(phone,"inspect",return_value=([chat],600,1000)),patch.object(phone,"call") as call,patch.object(android.time,"sleep"):
            phone.scroll_newer("Test",(600,1000))
        call.assert_called_once_with("shell","input","swipe","300","571","300","466","1200")

    def test_unique_node_anchor_requires_matching_overlap_pixels(self):
        old_node=node([40,350,450,450],"[Hình ảnh]Synthetic unique label","ViewGroup")
        new_node=dict(old_node,box=[40,380,450,480])
        self.assertEqual(android.alignment_details(viewport(),viewport(30),[old_node],[new_node]),dict(state="older",dy=30))
        self.assertIsNone(android.alignment_details(viewport(),viewport(-300),[old_node],[new_node]))

    def test_slow_short_scroll_uses_live_chat_bounds(self):
        phone = object.__new__(android.Phone)
        chat = node([40, 200, 560, 900], rid="chatlinelist")
        with patch.object(phone,"inspect",return_value=([chat],600,1000)) as inspect, \
                patch.object(phone,"call") as call, patch.object(android.time,"sleep"):
            phone.scroll("Test",(600,1000))
        inspect.assert_called_once_with("Test")
        call.assert_called_once_with("shell","input","swipe","300","466","300","571","1200")

    def test_changed_or_unverified_viewport_never_swipes(self):
        phone = object.__new__(android.Phone)
        valid = node([0, 200, 600, 900], rid="chatlinelist")
        cases = [([],600,1000), ([valid,valid],600,1000), ([valid],600,1100),
                 ([node([0,-1,600,900],rid="chatlinelist")],600,1000),
                 ([node([0,200,600,300],rid="chatlinelist")],600,1000)]
        for state in cases:
            with self.subTest(state=state), patch.object(phone,"inspect",return_value=state), \
                    patch.object(phone,"call") as call:
                with self.assertRaises(ValueError):
                    phone.scroll("Test",(600,1000))
                call.assert_not_called()
        with patch.object(phone,"inspect",side_effect=ValueError("Wrong group")), \
                patch.object(phone,"call") as call:
            with self.assertRaisesRegex(ValueError,"Wrong group"):
                phone.scroll("Test",(600,1000))
            call.assert_not_called()


class ExportPhone:
    """Synthetic Zalo viewer and MediaStore, with a disconnect after save."""
    def __init__(self):
        self.source = node([30,200,530,450],"11/12/2025\n[Hình ảnh]Mực đỏ\n09:20","ViewGroup")
        self.mode = "chat"
        self.saves = 0
        self.disconnect = False
        self.hd = False
        image = io.BytesIO()
        Image.new("RGB",(900,700),"red").save(image,"PNG")
        self.raw = image.getvalue()

    def inspect(self,title):
        if self.mode != "chat":
            raise ValueError("not in chat")
        return [self.source],600,1000

    def capture(self,title):
        return viewport(), self.inspect(title)[0]

    def hierarchy(self):
        root = ET.Element("hierarchy")
        ET.SubElement(root,"node",{"package":android.PACKAGE})
        if self.mode == "viewer":
            for rid,text,box in [
                ("photo_origin_view","","[0,0][600,1000]"),
                ("action_bar_title","Thợ A","[10,10][200,40]"),
                ("action_bar_subtitle","09:20 11/12/2025","[10,40][250,70]"),
                ("tv_caption","Mực đỏ","[10,800][400,850]"),
                ("view_hd_image","HD","[10,900][50,940]"),
                ("menu_photo_download","","[400,10][450,60]"),
                ("home","","[0,10][50,60]")]:
                ET.SubElement(root,"node",{"resource-id":"com.zing.zalo:id/"+rid,
                    "package":android.PACKAGE,"text":text,"bounds":box,"enabled":"true"})
        return ET.tostring(root)

    def call(self,*args):
        if args[:3] == ("shell","input","tap"):
            x,y = map(int,args[3:])
            if self.mode == "chat":
                self.mode = "viewer"
            elif x > 400:
                self.saves += 1
            elif y > 900:
                self.hd = True
            else:
                self.mode = "chat"
            return b""
        if args[:3] == ("shell","date","+%s"):
            return b"2000000000"
        if args[:3] == ("shell","date","+%Y-%m-%d"):
            return b"2025-12-15"
        if args[0] == "shell" and args[1].startswith("content query"):
            if "--projection relative_path:owner_package_name" in args[1]:
                return b"Row: 0 relative_path=Pictures/Zalo/, owner_package_name=com.zing.zalo"
            if self.saves and self.disconnect:
                self.disconnect = False
                raise ValueError("USB")
            return "\n".join("Row: %d _id=%d"%(i,81+i) for i in range(self.saves)).encode() if self.saves else b"No result found."
        if args[:2] == ("exec-out","content"):
            return self.raw
        raise AssertionError(args)


class Scanner(unittest.TestCase):
    def setUp(self):
        fixture.Archive.setUp(self)
        # The base synthetic viewer has one page. Pair cases override this
        # native-device boundary with their own deterministic pager.
        pager=patch.object(ze,"move_viewer",return_value=dict(before=0,index=0,total=1))
        pager.start()
        self.addCleanup(pager.stop)
    data = fixture.Archive.data
    def test_evidence_retains_before_after_and_tag(self):
        before = node([30,150,510,190],"@Thợ in màu xanh")
        photo = node([30,200,530,500],"", "ImageView")
        after = node([30,510,510,550],"Giao sáng mai")
        result = android.propose([after,photo,before],600,1000)[0]
        self.assertEqual([c["relation"] for c in result["candidates"]],["before","after"])
        self.assertEqual([c["text"] for c in result["candidates"]],[before["text"],after["text"]])
        self.assertEqual(result["note"],"")
        self.assertEqual(result["sender"],"")
        self.assertEqual(result["day"],"")

    def test_multirow_album_uses_message_boundary(self):
        photos = [node([30+x*250,200+y*210,275+x*250,400+y*210],
                       kind="ImageView",message="a") for y in range(2) for x in range(2)]
        caption = node([30,625,530,660],"Hai màu",message="a")
        separate = node([30,680,530,900],kind="ImageView",message="b")
        result = android.propose([*photos,caption,separate],600,1000)
        self.assertEqual([len(g["boxes"]) for g in result],[4,1])
        self.assertEqual(result[0]["note"],"Hai màu")
        self.assertEqual(result[0]["candidates"][0]["relation"],"caption")

    def test_same_occurrence_reused_but_same_picture_elsewhere_kept(self):
        class Screens(Phone):
            def __init__(self,*screens):
                super().__init__(*[im for im,_ in screens])
                self.nodes = iter([ns for _,ns in screens])
            def capture(self,title):
                im,_ = super().capture(title)
                return im,next(self.nodes)
        a,b = viewport(),viewport(300)
        first = node([40,200,250,430],kind="ImageView")
        moved = node([40,500,250,730],kind="ImageView")
        another = node([40,200,250,430],kind="ImageView")
        # Same bytes at a different occurrence must remain a distinct order.
        b.paste(a.crop(first["box"]),(40,200))
        ar.scan(1,Screens((a,[first])))
        result = ar.scan(1,Screens((b,[another,moved])))
        self.assertEqual(result["reused"],1)
        self.assertEqual(result["count"],1)
        data = self.data()
        self.assertEqual(data["total"],2)
        self.assertEqual(sorted(len(r["evidence"]) for r in data["items"]),[1,2])

    def test_files_mode_saves_file_and_exact_metadata(self):
        phone = ExportPhone()
        ar.scan(1,phone,files=True)
        item = self.data()["items"][0]
        self.assertEqual((item["day"],item["at"],item["sender"],item["note"]),
                         ("2025-12-11","09:20","Thợ A","Mực đỏ"))
        self.assertEqual(item["images"][0]["kind"],"file")
        self.assertEqual(ar.media_path(item["images"][0]["name"]).read_bytes(),phone.raw)
        self.assertTrue(phone.hd)
        self.assertEqual(self.data()["stats"]["previews"],0)

    def test_order_date_in_caption_is_not_send_day(self):
        phone = ExportPhone()
        phone.mode = "viewer"
        ns = ze.ui(phone)
        ze.resource(ns,"action_bar_subtitle").set("text","09:20 Thứ Hai")
        source = dict(phone.source,text="[Hình ảnh]Hẹn 11/12/2025\n09:20")
        self.assertEqual(ze.metadata(ns,source,phone)["day"],"")

    def test_metadata_resolves_relative_days_and_opted_in_weekday(self):
        phone=ExportPhone();phone.mode="viewer";nodes=ze.ui(phone)
        subtitle=ze.resource(nodes,"action_bar_subtitle")
        source=dict(text="",_resolve_dates=True,_date_anchor=dict(day="2025-12-11",at="09:20"))
        subtitle.set("text","09:20 4 ngày trước")
        self.assertEqual(ze.metadata(nodes,source,phone)["day"],"2025-12-11")
        subtitle.set("text","09:20 Thứ Hai")
        result=ze.metadata(nodes,source,phone)
        self.assertEqual(result["day"],"2025-12-08")
        self.assertEqual(result["date_source"],"viewer-weekday-backtracked")

    def test_date_anchor_survives_viewports_without_photos(self):
        class TextScreens(fixture.Phone):
            def hierarchy(self):
                return b'<hierarchy><node package="com.zing.zalo" /></hierarchy>'
        with ar.connect() as db:
            db.execute("insert into exports values(?,?)",("date-anchor/1/None",json.dumps(dict(day="2024-12-31",at="09:20"))))
        result=ar.scan(1,TextScreens(viewport(),viewport()),files=True)
        with ar.connect() as db:
            anchor=json.loads(db.execute("select payload from exports where key=?",(f"date-anchor/1/{result['frame']}",)).fetchone()[0])
        self.assertEqual(anchor,dict(day="2024-12-31",at="09:20"))

    def test_inferred_day_keeps_provenance_and_phone_calendar_when_retried(self):
        phone=ExportPhone();phone.mode="viewer";nodes=ze.ui(phone)
        subtitle=ze.resource(nodes,"action_bar_subtitle")
        subtitle.set("text","09:20 4 ngày trước")
        source=dict(text="",_resolve_dates=True,_captured_day="2025-12-15")
        with patch.object(phone,"call",side_effect=AssertionError("must use captured phone calendar")):
            self.assertEqual(ze.metadata(nodes,source,phone)["day"],"2025-12-11")
        subtitle.set("text","09:20 Thứ Hai")
        source.update(_context_day="2025-12-08",_context_origin="viewer-weekday-backtracked")
        self.assertEqual(ze.metadata(nodes,source,phone)["date_source"],"viewer-weekday-backtracked")

    def test_incoming_call_blocks_save_even_if_viewer_nodes_remain_visible(self):
        phone = ExportPhone()
        phone.mode = "viewer"
        original = phone.hierarchy
        def interrupted():
            root = ET.fromstring(original())
            ET.SubElement(root,"node",{"package":android.PACKAGE,
                "resource-id":"com.zing.zalo:id/call_main_frame","bounds":"[0,0][600,1000]"})
            return ET.tostring(root)
        phone.hierarchy = interrupted
        with self.assertRaisesRegex(ValueError,"cuộc gọi"):
            ze.collect(phone,"Test",phone.source,"interrupted-by-call")
        self.assertEqual(phone.saves,0)
        self.assertEqual(phone.mode,"viewer")
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_native_pager_uses_global_index_and_ignores_recycler_events(self):
        raw = b"""EventType: TYPE_VIEW_SCROLLED; ClassName: androidx.viewpager.widget.ViewPager; ItemCount: 45; FromIndex: 12; ToIndex: 12;
EventType: TYPE_VIEW_SCROLLED; ClassName: androidx.recyclerview.widget.RecyclerView; ItemCount: 47; FromIndex: 10; ToIndex: 18;
EventType: TYPE_VIEW_SCROLLED; ClassName: androidx.viewpager.widget.ViewPager; ItemCount: 45; FromIndex: 13; ToIndex: 13;"""
        self.assertEqual(ze.pager_events(raw),[dict(index=12,total=45),dict(index=13,total=45)])

    def test_open_viewer_without_verified_metadata_is_rejected(self):
        phone=ExportPhone()
        phone.mode="viewer"
        with self.assertRaises(ValueError):
            ze.collect(phone,"Test",phone.source,"no-verification",opened=True,stay=True)
        self.assertEqual(phone.saves,0)

    def pair_phone(self):
        class Pair(ExportPhone):
            page=12
            def call(self,*args):
                if self.mode=="chat" and args[:3]==("shell","input","tap"):
                    self.page=12
                return super().call(*args)
            def hierarchy(self):
                root=ET.fromstring(super().hierarchy())
                for n in root.iter("node"):
                    if n.get("resource-id","").endswith("/action_bar_subtitle") and self.page not in (12,13):
                        n.set("text","08:00 10/12/2025" if self.page<12 else "10:30 12/12/2025")
                return ET.tostring(root)
        return Pair()

    def test_pair_preserves_identical_files_as_two_positions_and_import_is_idempotent(self):
        phone=self.pair_phone()
        def move(device,direction):
            before=device.page
            device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            first=ar.import_selected_album("Test",phone.source,2,"a"*32,phone)
            second=ar.import_selected_album("Test",phone.source,2,"a"*32,phone)
        self.assertEqual(first["id"],second["id"])
        self.assertTrue(second["reused"])
        self.assertEqual(phone.saves,2)
        item=self.data()["items"][0]
        self.assertEqual(len(item["images"]),2)
        self.assertEqual(item["images"][0]["name"],item["images"][1]["name"])
        self.assertEqual([im["album_position"] for im in item["images"]],[1,2])
        self.assertEqual([im["gallery_index"] for im in item["images"]],[12,13])
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_pair_usb_retry_reuses_saved_file_and_keeps_history_checkpoint(self):
        phone=self.pair_phone()
        phone.disconnect=True
        def move(device,direction):
            before=device.page;device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            with self.assertRaisesRegex(ValueError,"USB"):
                ar.import_selected_album("Test",phone.source,2,"b"*32,phone)
            self.assertEqual(self.data()["total"],0)
            ar.import_selected_album("Test",phone.source,2,"b"*32,phone)
        self.assertEqual(phone.saves,2)
        self.assertEqual(self.data()["total"],1)
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_photo_stream_keeps_same_time_and_identical_files_independent(self):
        phone=self.pair_phone()
        def move(device,direction):
            before=device.page; device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            first=ar.import_photo_stream("Test",phone.source,3,"d"*32,phone)
            again=ar.import_photo_stream("Test",phone.source,3,"d"*32,phone)
        self.assertEqual(first["ids"],again["ids"])
        self.assertTrue(again["reused"])
        self.assertEqual(phone.saves,3)
        self.assertEqual(self.data()["total"],3)
        with ar.connect() as db:
            rows=[dict(r) for r in db.execute("select * from orders order by id")]
        images=[__import__("json").loads(r["images"])[0] for r in rows]
        self.assertEqual([im["gallery_index"] for im in images],[12,11,10])
        self.assertEqual(len({im["name"] for im in images}),1)
        self.assertTrue(all(im["grouping"]=="independent-photo" for im in images))
        self.assertEqual(rows[0]["note"],"Mực đỏ")
        self.assertEqual(images[1]["message"]["subtitle"],"08:00 10/12/2025")
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_photo_stream_usb_after_save_retry_does_not_save_twice(self):
        phone=self.pair_phone(); phone.disconnect=True
        def move(device,direction):
            before=device.page; device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            with self.assertRaisesRegex(ValueError,"USB"):
                ar.import_photo_stream("Test",phone.source,3,"e"*32,phone)
            self.assertEqual(self.data()["total"],0)
            self.assertEqual(len(ar.pending_streams("Test")),1)
            ar.import_photo_stream("Test",phone.source,3,"e"*32,phone)
        self.assertEqual(phone.saves,3)
        self.assertEqual(self.data()["total"],3)
        self.assertEqual(ar.pending_streams("Test"),[])

    def test_photo_stream_loaded_boundary_is_not_claimed_as_full_history(self):
        phone=self.pair_phone()
        def move(device,direction):
            before=device.page; device.page=max(0,device.page+direction)
            return dict(before=before,index=device.page,total=45)
        original=phone.call
        def call(*args):
            value=original(*args)
            if args[:3]==("shell","input","tap") and phone.mode=="viewer" and int(args[3])<400:
                phone.page=1
            return value
        with patch.object(phone,"call",side_effect=call), patch.object(ze,"move_viewer",side_effect=move):
            result=ar.import_photo_stream("Test",phone.source,3,"f"*32,phone)
        self.assertEqual(result["count"],2)
        self.assertTrue(result["loaded_boundary"])

    def test_photo_stream_rejects_page_counter_as_send_time(self):
        phone=self.pair_phone(); phone.mode="viewer"
        original=phone.hierarchy
        def hierarchy():
            root=ET.fromstring(original())
            for n in root.iter("node"):
                if n.get("resource-id","").endswith("/action_bar_subtitle"):
                    n.set("text","1/500 ảnh")
            return ET.tostring(root)
        with patch.object(phone,"hierarchy",side_effect=hierarchy), patch.object(ze.time,"sleep"):
            with self.assertRaisesRegex(ValueError,"bộ đếm"):
                ze.viewer_info(phone,{})
        self.assertEqual(phone.saves,0)

    def test_photo_stream_no_caption_keeps_raw_time_without_inheriting_anchor_day(self):
        phone=self.pair_phone()
        phone.source["text"]="11/12/2025\n[Hình ảnh]\n09:20"
        original=phone.hierarchy
        def hierarchy():
            root=ET.fromstring(original())
            for n in root.iter("node"):
                if n.get("resource-id","").endswith("/tv_caption"):
                    n.set("text","")
                if n.get("resource-id","").endswith("/action_bar_subtitle") and phone.page!=12:
                    n.set("text","08:00 Thứ Hai")
            return ET.tostring(root)
        def move(device,direction):
            before=device.page; device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(phone,"hierarchy",side_effect=hierarchy), patch.object(ze,"move_viewer",side_effect=move):
            result=ar.import_photo_stream("Test",phone.source,3,"1"*32,phone)
        with ar.connect() as db:
            rows=[dict(db.execute("select * from orders where id=?",(i,)).fetchone()) for i in result["ids"]]
        self.assertEqual([r["day"] for r in rows],["2025-12-11","",""])
        self.assertTrue(all(r["note"]=="" for r in rows))
        for row in rows:
            image=__import__("json").loads(row["images"])[0]
            self.assertEqual(image["text_link_state"],"awaiting-text")
            self.assertTrue(image["message"]["subtitle"])

    def test_photo_stream_usb_after_navigation_recovers_known_page_index(self):
        phone=self.pair_phone(); moves=0
        def move(device,direction):
            nonlocal moves
            before=device.page; device.page+=direction; moves+=1
            if moves==3:
                raise ValueError("USB after movement")
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            with self.assertRaisesRegex(ValueError,"USB after movement"):
                ar.import_photo_stream("Test",phone.source,3,"2"*32,phone)
            ar.import_photo_stream("Test",phone.source,3,"2"*32,phone)
        self.assertEqual(phone.saves,3)
        self.assertEqual(self.data()["total"],3)
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_history_scan_collects_both_members_without_operator_count(self):
        phone=self.pair_phone()
        def move(device,direction):
            before=device.page;device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            result=ar.scan(1,phone,files=True)
        self.assertEqual(phone.saves,2)
        self.assertEqual(phone.mode,"chat")
        self.assertEqual(self.data()["total"],1)
        self.assertEqual(len(self.data()["items"][0]["images"]),2)
        self.assertEqual(self.data()["items"][0]["day"],"2025-12-11")
        self.assertEqual(self.data()["runs"][0]["last"],result["frame"])

    def test_cohort_exits_at_observed_boundary_without_redundant_return_swipe(self):
        phone=self.pair_phone();moves=[]
        def move(device,direction):
            if device.page==14 and direction==-1:
                raise AssertionError("must exit to chat rather than swipe back from boundary")
            moves.append(direction);before=device.page;device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            ar.scan(1,phone,files=True)
        self.assertEqual(phone.mode,"chat")
        self.assertEqual(phone.saves,2)

    def test_reusing_file_allows_provenance_improvement_but_rejects_changed_day(self):
        phone=ExportPhone();phone.mode="viewer"
        source=dict(text="",_resolve_dates=True,_context_day="2025-12-11",_context_origin="viewer-weekday-backtracked")
        saved=ze.collect(phone,"Test",source,"provenance-file",opened=True,stay=True,expected=ze.metadata(ze.ui(phone),source,phone))
        state=ze.journal("provenance-file")
        state["info"]["date_source"]="message-explicit"
        ze.journal("provenance-file",state)
        info=ze.metadata(ze.ui(phone),source,phone)
        again=ze.collect(phone,"Test",source,"provenance-file",opened=True,stay=True,expected=info)
        self.assertEqual(again["image"]["name"],saved["image"]["name"])
        self.assertEqual(phone.saves,1)
        with self.assertRaisesRegex(ValueError,"khớp"):
            ze.collect(phone,"Test",source,"provenance-file",opened=True,stay=True,expected=dict(info,day="2025-12-10"))

    def test_history_pair_retry_after_save_keeps_both_files_without_duplicate_save(self):
        phone=self.pair_phone();phone.disconnect=True
        def move(device,direction):
            before=device.page;device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            with self.assertRaisesRegex(ValueError,"USB"):
                ar.scan(1,phone,files=True)
            self.assertIsNone(self.data()["runs"][0]["last"])
            ar.scan(1,phone,files=True)
        self.assertEqual(phone.saves,2)
        self.assertEqual(self.data()["total"],1)
        self.assertEqual(len(self.data()["items"][0]["images"]),2)

    def test_pause_after_first_file_preserves_frame_and_resumes_pair(self):
        import threading
        phone=self.pair_phone();stop=threading.Event();collect=ze.collect
        def move(device,direction):
            before=device.page;device.page+=direction
            return dict(before=before,index=device.page,total=45)
        def save_then_pause(*args,**kwargs):
            result=collect(*args,**kwargs);stop.set();return result
        with patch.object(ze,"move_viewer",side_effect=move):
            with patch.object(ze,"collect",side_effect=save_then_pause):
                with self.assertRaises(ar.ScanPaused):
                    ar.scan(1,phone,files=True,stop=stop)
            self.assertEqual(phone.saves,1)
            self.assertIsNone(self.data()["runs"][0]["last"])
            self.assertEqual(self.data()["total"],0)
            stop.clear()
            ar.scan(1,phone,files=True,stop=stop)
        self.assertEqual(phone.saves,2)
        self.assertEqual(self.data()["total"],1)
        self.assertEqual(len(self.data()["items"][0]["images"]),2)

    def test_wrong_pair_count_keeps_files_but_does_not_create_order(self):
        phone=self.pair_phone()
        def move(device,direction):
            before=device.page;device.page+=direction
            return dict(before=before,index=device.page,total=45)
        with patch.object(ze,"move_viewer",side_effect=move):
            with self.assertRaisesRegex(ValueError,"Chưa đủ"):
                ar.import_selected_album("Test",phone.source,3,"c"*32,phone)
        self.assertEqual(self.data()["total"],0)
        self.assertIsNone(self.data()["runs"][0]["last"])
        with patch.object(ze,"move_viewer",side_effect=move):
            ar.import_selected_album("Test",phone.source,2,"c"*32,phone)
        self.assertEqual(phone.saves,2)
        self.assertEqual(len(self.data()["items"][0]["images"]),2)

    def test_call_overlay_blocks_capture_even_with_group_header_behind_it(self):
        root = ET.Element("hierarchy")
        for rid,text,box,kind in [
                ("actionbar_txtTitle","Test","[70,20][500,100]","TextView"),
                ("chatinput_text","","[20,930][480,990]","EditText"),
                ("call_main_frame","","[0,0][600,1000]","FrameLayout")]:
            ET.SubElement(root,"node",{"package":android.PACKAGE,"resource-id":"com.zing.zalo:id/"+rid,
                "text":text,"bounds":box,"class":"android.widget."+kind})
        with self.assertRaisesRegex(ValueError,"cuộc gọi"):
            android.parse(ET.tostring(root),"Test")

    def test_album_stops_without_claiming_single_image_is_complete(self):
        phone = ExportPhone()
        phone.source["text"] = "[Album]Hai màu\n09:20"
        with self.assertRaisesRegex(ValueError,"Album"):
            ar.scan(1,phone,files=True)
        self.assertEqual(phone.saves,0)
        self.assertEqual(self.data()["total"],0)
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_capture_masks_actual_header_and_composer(self):
        phone = android.Phone.__new__(android.Phone)
        nodes = [node([0,170,600,920],kind="RecyclerView",rid="chatlinelist")]
        image = viewport()
        raw = io.BytesIO()
        image.save(raw,"PNG")
        with patch.object(phone,"inspect",return_value=(nodes,600,1000)), patch.object(phone,"call",return_value=raw.getvalue()):
            captured,_ = phone.capture("Test")
        self.assertEqual(captured.getpixel((100,160)),(255,255,255))
        self.assertEqual(captured.getpixel((100,940)),(255,255,255))
        self.assertEqual(captured.getpixel((100,500)),image.getpixel((100,500)))

    def test_clipped_occurrence_reused_by_shared_edge_and_pixels(self):
        class Screens(Phone):
            def __init__(self,im,source):
                super().__init__(im)
                self.source = source
            def capture(self,title):
                im,_ = super().capture(title)
                return im,[self.source]
        text = "[Hình ảnh]Mực đỏ\n09:20"
        first = node([40,155,250,430],text,"ViewGroup")
        revealed = node([40,200,250,730],text,"ViewGroup")
        ar.scan(1,Screens(viewport(),first))
        result = ar.scan(1,Screens(viewport(300),revealed))
        self.assertEqual(result["reused"],1)
        self.assertEqual(self.data()["total"],1)

    def test_later_date_divider_enriches_only_untouched_draft(self):
        class Screens(Phone):
            def __init__(self,im,source):
                super().__init__(im)
                self.source = source
            def capture(self,title):
                im,_ = super().capture(title)
                return im,[self.source]
        text = "[Hình ảnh]Mực đỏ\n09:20"
        first = node([40,200,250,430],text,"ViewGroup")
        moved = node([40,500,250,730],"11/12/2025\n"+text,"ViewGroup")
        ar.scan(1,Screens(viewport(),first))
        self.assertEqual(self.data()["items"][0]["day"],"")
        result = ar.scan(1,Screens(viewport(300),moved))
        self.assertEqual(result["reused"],1)
        self.assertEqual(self.data()["items"][0]["day"],"2025-12-11")

    def test_new_non_zalo_file_is_rejected(self):
        phone = ExportPhone()
        original = phone.call
        def call(*args):
            if args[0] == "shell" and "--projection relative_path:owner_package_name" in args[1]:
                return b"Row: 0 relative_path=DCIM/Camera/, owner_package_name=com.android.camera"
            return original(*args)
        phone.call = call
        with self.assertRaisesRegex(ValueError,"không xác minh"):
            ar.scan(1,phone,files=True)
        self.assertEqual(self.data()["total"],0)
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_disconnect_after_save_recovers_without_second_phone_save(self):
        phone = ExportPhone()
        phone.disconnect = True
        with self.assertRaisesRegex(ValueError,"USB"):
            ze.collect(phone,"Test",phone.source,"synthetic-key")
        self.assertEqual(phone.saves,1)
        result = ze.collect(phone,"Test",phone.source,"synthetic-key")
        self.assertEqual(result["image"]["kind"],"file")
        self.assertEqual(phone.saves,1)
        self.assertEqual(phone.mode,"chat")

    def test_scan_recovers_viewer_after_usb_disconnect(self):
        phone = ExportPhone()
        phone.disconnect = True
        with self.assertRaisesRegex(ValueError,"USB"):
            ar.scan(1,phone,files=True)
        self.assertIsNone(self.data()["runs"][0]["last"])
        self.assertEqual(phone.mode,"viewer")
        ar.scan(1,phone,files=True)
        self.assertEqual(phone.saves,1)
        self.assertEqual(self.data()["total"],1)

    def test_ambiguous_new_files_do_not_attach_or_advance(self):
        phone = ExportPhone()
        original = phone.call
        def call(*args):
            result = original(*args)
            if args[0] == "shell" and args[1].startswith("content query") and phone.saves:
                return b"Row: 0 _id=81\nRow: 1 _id=82"
            return result
        phone.call = call
        with self.assertRaisesRegex(ValueError,"duy nhất"):
            ar.scan(1,phone,files=True)
        self.assertEqual(self.data()["total"],0)
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_legacy_migration_backup_and_idempotence(self):
        ar.scan(1,Phone(viewport()))
        with ar.connect() as db:
            db.execute("drop table observations")
            db.execute("drop table exports")
            db.execute("pragma user_version=0")
        ar.setup()
        backups = list((ar.ROOT/"backups").glob("*.sqlite"))
        self.assertEqual(len(backups),1)
        with closing(sqlite3.connect(backups[0])) as db:
            self.assertEqual(db.execute("select count(*) from orders").fetchone()[0],1)
            self.assertEqual(db.execute("pragma user_version").fetchone()[0],0)
        self.assertEqual(self.data()["total"],1)
        ar.setup()
        self.assertEqual(len(list((ar.ROOT/"backups").glob("*.sqlite"))),1)


if __name__ == "__main__":
    unittest.main()
