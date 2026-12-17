import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

import android
import archive as ar


def viewport(offset=0):
    page = Image.new("RGB",(600,2800),"#eceff1")
    draw = ImageDraw.Draw(page)
    for i in range(18):
        y = 8+i*155
        draw.rectangle((35+i*17%140,y,556-i*4,y+110),fill=(30+i*9,100+i*6,205-i*10))
        draw.ellipse((240,y+12,310,y+82),fill="white")
    return page.crop((0,940-offset,600,1940-offset))


class Phone:
    def __init__(self,*screens):
        self.frames = iter(screens)
        self.swipes = 0

    def capture(self,title):
        im = next(self.frames)
        if im is None:
            raise ValueError("USB")
        return im, []

    def scroll(self,title,size):
        self.swipes += 1


class Archive(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = patch.object(ar,"ROOT",Path(tmp.name))
        p.start()
        self.addCleanup(p.stop)
        ar.setup()
        with ar.connect() as db:
            db.execute("insert into runs(title) values('Test')")

    def data(self,**params):
        with ar.connect() as db:
            return ar.query(db,params)

    def test_interrupted_after_swipe(self):
        a,b = viewport(), viewport(300)
        ar.scan(1,Phone(a))
        with self.assertRaisesRegex(ValueError,"USB"):
            ar.scan(1,Phone(a,None))
        ar.setup()
        self.assertEqual(self.data()['runs'][0]['total'],1)
        phone = Phone(b)
        ar.scan(1,phone)
        self.assertEqual(phone.swipes,0)
        self.assertEqual(self.data()['total'],2)
        self.assertEqual(self.data()['runs'][0]['last'],2)
        with ar.connect() as db:
            self.assertEqual(len(ar.context(db,1)),2)

    def test_resume_stationary(self):
        ar.scan(1,Phone(viewport()))
        phone = Phone(viewport(),viewport(300))
        ar.scan(1,phone)
        self.assertEqual(phone.swipes,1)
        self.assertEqual(self.data()['total'],2)

    def test_mismatch_and_end(self):
        a = viewport()
        ar.scan(1,Phone(a))
        for phone in [Phone(a,a),Phone(viewport(780)),Phone(viewport(-300))]:
            with self.assertRaises(ValueError):
                ar.scan(1,phone)
        self.assertEqual(self.data()['total'],1)
        self.assertEqual(self.data()['runs'][0]['last'],1)

    def test_rollback(self):
        ar.scan(1,Phone(viewport()))
        with patch.object(ar,"save",side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                ar.scan(1,Phone(viewport(300)))
        self.assertEqual(self.data()['runs'][0]['last'],1)
        ar.scan(1,Phone(viewport(300)))
        self.assertEqual(self.data()['total'],2)

    def test_search_and_revision(self):
        ar.scan(1,Phone(viewport()))
        item = self.data()['items'][0]
        self.assertEqual(item['day']+item['at'],"")
        item.update(day="2025-06-22",at="19:00",sender="Đức",note="Màu đỏ",draft=False)
        with ar.connect() as db:
            ar.save(db,item)
        with ar.connect() as db, self.assertRaises(ValueError):
            ar.save(db,item)
        self.assertEqual(self.data(q="duc mau do",start="2025-06-22",end="2025-06-22")['total'],1)
        self.assertEqual(self.data(start="2025-06-23")['total'],0)
        self.assertEqual(self.data(draft="1")['total'],0)
        with self.assertRaises(ValueError):
            ar.media_path("../archive.sqlite")

    def test_album(self):
        def node(box,text=""):
            return dict(kind="TextView" if text else "ImageView",rid="",box=box,text=text)
        images = [node([30,200,280,500]),node([282,200,532,500])]
        before = node([30,150,510,190],"Xanh và đỏ")
        after = node([30,510,510,550],"Giao sớm")
        for caption in [before,after]:
            got = android.propose([caption,*images],600,1000)
            self.assertEqual(len(got),1)
            self.assertEqual(len(got[0]["boxes"]),2)
            self.assertEqual(got[0]["note"],caption["text"])
        self.assertFalse(android.propose([before,*images,after],600,1000)[0]["note"])

    def test_temporary_dump_cleanup(self):
        phone = android.Phone.__new__(android.Phone)
        with patch.object(phone, "call", side_effect=[b"No tty", b"done", b"bad xml", b""]) as call:
            with self.assertRaises(ValueError):
                phone.inspect("Test")
            dump, read, cleanup = [c.args for c in call.call_args_list[1:]]
            self.assertRegex(dump[-1],r"^/data/local/tmp/zg-[0-9a-f]{32}[.]xml$")
            self.assertEqual(read,("exec-out","cat",dump[-1]))
            self.assertEqual(cleanup,("shell","rm","-f",dump[-1]))

    def test_group_match(self):
        xml = b'''<hierarchy><node package="com.zing.zalo" bounds="[0,0][600,1000]">
        <node text="Test" package="com.zing.zalo" bounds="[70,20][500,100]"/>
        <node class="android.widget.EditText" package="com.zing.zalo" bounds="[20,930][480,990]"/>
        </node></hierarchy>'''
        self.assertEqual(android.parse(xml,"Test")[1:],(600,1000))
        for raw,title in [(xml,"Other"),(xml.replace(b"EditText",b"Button"),"Test"),
                          (xml.replace(b"com.zing.zalo",b"other"),"Test")]:
            with self.assertRaises(ValueError):
                android.parse(raw,title)
