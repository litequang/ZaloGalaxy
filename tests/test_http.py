import io
import json
import threading
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import app
import archive as ar
import test_archive
import unittest

# Use an isolated local archive. Never communicate with the phone.
class Api(unittest.TestCase):
    setUp = test_archive.Archive.setUp

    def test_local(self):
        srv=app.server()
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        host="http://127.0.0.1:%d"%srv.server_port
        def request(path,data=None,origin=host):
            headers={"X-Galaxy":"1","Origin":origin}
            if isinstance(data,dict):
                data=json.dumps(data).encode()
            with urlopen(Request(host+app.PREFIX+path,data,headers),timeout=4) as r:
                return json.load(r) if 'json' in r.headers['Content-Type'] else r.read()
        self.assertIn(b'ZaloGalaxy',request(""))
        self.assertIn(b'function',request("app.js"))
        with self.assertRaises(HTTPError):
            request("run",{"title":"Other"},"https://example.org")
        with self.assertRaises(HTTPError):
            urlopen(host+"/list")
        raw=io.BytesIO()
        test_archive.viewport().save(raw,"PNG")
        image=request("upload",raw.getvalue())
        self.assertEqual(request("media/"+image["name"]),raw.getvalue())
        self.assertTrue(request("thumb/"+image["name"]).startswith(b'\xff\xd8'))
        item=dict(day="2025-06-21",at="10:20",note="Màu đỏ",images=[image])
        request("save",item)
        data=request("list?start=2025-06-21&end=2025-06-21&q=mau+do")
        self.assertEqual(data["items"][0]["note"],item["note"])
        self.assertEqual(request("list?start=2025-06-22")["total"],0)
