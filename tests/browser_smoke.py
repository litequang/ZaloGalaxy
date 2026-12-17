"""Optional, uses locally installed Playwright and Chromium. Synthetic data only."""
import sys
import tempfile
import threading
import os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from test_archive import viewport
import app
import archive as ar

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    ar.ROOT = Path(tmp)
    srv = app.server()
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    browser = p.chromium.launch(channel="msedge") if os.name=="nt" else p.chromium.launch()
    page = browser.new_page(viewport={"width":1280,"height":800})
    errors=[]
    page.on("pageerror",lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto("http://127.0.0.1:%d%s"%(srv.server_port,app.PREFIX))
    page.wait_for_selector("#empty:visible")
    page.click("#first")
    paths = []
    for i in [0,300]:
        file = Path(tmp)/("%d.png"%i)
        viewport(i).save(file)
        paths.append(str(file))
    page.set_input_files("#files",paths)
    page.wait_for_selector("#strip button:nth-child(2)")
    page.fill("#note","Mực đỏ <a> kiểm tra")
    page.fill("#day","2025-07-19")
    page.fill("#at","09:35")
    page.click("#save")
    page.wait_for_selector(".card")
    page.fill("#q","muc do")
    page.wait_for_timeout(400)
    assert page.locator(".note").inner_text().startswith("Mực đỏ <a>")
    page.click("#scan")
    page.fill("#group","Test")
    from unittest.mock import Mock
    app.android.Phone = Mock(side_effect=ValueError("USB test"))
    page.click("#go")
    page.wait_for_selector("#go:enabled")
    # Pause waits for the in-flight step and prevents a second step in a 3-step run.
    started, release = threading.Event(), threading.Event()
    steps = []
    original_action = app.action
    def delayed_action(endpoint,payload):
        if endpoint == "step":
            steps.append(1)
            started.set()
            if not release.wait(8):
                raise ValueError("Synthetic step timeout")
            return dict(count=1,reused=0)
        return original_action(endpoint,payload)
    app.action = delayed_action
    try:
        page.select_option("#limit","3")
        page.click("#go")
        assert started.wait(3)
        page.click("#pause")
        release.set()
        page.wait_for_selector("#go:enabled")
        assert len(steps)==1
        assert page.inner_text("#detail").startswith("Đã tạm dừng.")
    finally:
        release.set()
        app.action = original_action
    # A failed selected-album request keeps the same operation key for retry.
    import json
    attempts = []
    source = dict(box=[30,200,530,450],kind="ViewGroup",rid="",message="",
                  text="[Hình ảnh]Mẫu giả lập")
    def album_action(endpoint,payload):
        if endpoint=="album_sources":
            return dict(sources=[source],pending=[])
        if endpoint=="album":
            attempts.append(json.loads(payload))
            if len(attempts)==1:
                raise ValueError("USB synthetic")
            return dict(id=1000,count=2,reused=False)
        return original_action(endpoint,payload)
    app.action = album_action
    try:
        page.click("#albumPanel summary")
        page.click("#albumInspect")
        page.wait_for_selector("#albumGo:enabled")
        page.click("#albumGo")
        page.wait_for_selector("#albumGo:enabled")
        assert "USB synthetic" in page.inner_text("#albumStatus")
        page.click("#albumGo")
        page.wait_for_selector("#albumGo:enabled")
        assert "2 ảnh" in page.inner_text("#albumStatus")
        assert attempts[0]["key"]==attempts[1]["key"]
        assert attempts[0]["source"]==source
        assert attempts[1]["count"]==2
    finally:
        app.action = original_action
    photo_attempts=[]
    bulk_attempts=[]
    pending_walks=[]
    walk_status=dict(key=None,running=False,stopping=False,error="",count=0,new=0,reused=0,missing_day=0,boundary=False)
    def photo_action(endpoint,payload):
        if endpoint=="photo_sources":
            return dict(sources=[source],pending=[])
        if endpoint=="photo_sessions":
            return dict(pending=list(pending_walks))
        if endpoint=="photos":
            photo_attempts.append(json.loads(payload))
            if len(photo_attempts)==1:
                raise ValueError("USB photo synthetic")
            return dict(ids=[1001,1002,1003],count=3,reused=False,loaded_boundary=True)
        if endpoint=="photo_start":
            request=json.loads(payload)
            if request.get("mode")=="conversation":
                bulk_attempts.append(request)
                pending_walks[:]=[dict(key=request["key"],source=dict(kind="conversation"),scan_mode="conversation")]
            walk_status.update(key=request["key"],running=True,count=1,new=1,mode=request.get("mode","viewer"),frames=1)
            return dict(walk_status)
        if endpoint=="photo_status":
            return dict(walk_status)
        if endpoint=="photo_pause":
            walk_status.update(running=False)
            return dict(walk_status)
        return original_action(endpoint,payload)
    app.action=photo_action
    try:
        page.click("#photoInspect")
        page.wait_for_selector("#photoGo:enabled")
        page.click("#photoGo")
        page.wait_for_selector("#photoGo:enabled")
        assert "USB photo synthetic" in page.inner_text("#photoStatus")
        page.click("#photoGo")
        page.wait_for_selector("#photoGo:enabled")
        assert "3 ảnh riêng biệt" in page.inner_text("#photoStatus")
        assert "chưa xác nhận hết lịch sử" in page.inner_text("#photoStatus")
        assert photo_attempts[0]["key"]==photo_attempts[1]["key"]
        page.click("#photoAll")
        page.wait_for_selector("#photoPause:enabled")
        assert page.is_disabled("#go")
        assert "Đã ghi mốc 1 ảnh" in page.inner_text("#photoStatus")
        page.click("#photoPause")
        page.wait_for_selector("#photoAll:enabled")
        assert "Đã tạm dừng" in page.inner_text("#photoStatus")
        page.click("#photoBulk")
        page.wait_for_selector("#photoPause:enabled")
        assert bulk_attempts[-1]["max_steps"]==3
        assert "1 màn hình" in page.inner_text("#photoStatus")
        page.click("#photoPause")
        page.wait_for_selector("#photoBulk:enabled")
        # Simulate restarting Python plus reloading the page: resume without ADB inspection.
        walk_status.update(key=None)
        page.reload()
        page.wait_for_selector(".card")
        page.click("#scan")
        page.select_option("#photoBulkLimit","all")
        page.click("#photoBulk")
        page.wait_for_selector("#photoPause:enabled")
        assert bulk_attempts[-1]["key"]==bulk_attempts[-2]["key"]
        assert bulk_attempts[-1]["max_steps"] is None
        page.click("#photoPause")
        page.wait_for_selector("#photoBulk:enabled")
    finally:
        app.action=original_action
    page.click("#closeScan")
    page.click("#all")
    page.click(".card")
    page.keyboard.press("ArrowRight")
    assert page.inner_text("#idx")=="2 / 2"
    page.click("#close")
    page.click("#next")
    page.wait_for_selector("#empty:visible")
    page.click("#prev")
    page.wait_for_selector(".card")
    page.reload()
    page.wait_for_selector(".card")
    assert page.inner_text(".meta").startswith("09:35")
    if len(sys.argv)>1:
        page.screenshot(path=sys.argv[1])
    assert not errors, errors
    browser.close()
    srv.shutdown()
    srv.server_close()
    print("Browser smoke passed")
