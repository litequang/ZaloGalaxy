import threading
import unittest
from unittest.mock import patch

import archive as ar
import photo_walk as walk
import zalo_export as ze
import test_archive as archive_fixture
import test_scanner as scanner_fixture


class Walk(unittest.TestCase):
    setUp=archive_fixture.Archive.setUp
    data=archive_fixture.Archive.data

    def phone(self):
        return scanner_fixture.Scanner.pair_phone(self)

    @staticmethod
    def move(phone,direction):
        before=phone.page
        phone.page=max(0,phone.page+direction)
        return dict(before=before,index=phone.page,total=45)

    def test_walk_saves_each_position_once_and_stops_at_loaded_boundary(self):
        phone=self.phone()
        with patch.object(ze,"move_viewer",side_effect=self.move):
            states=[walk.step(phone,"Test",phone.source,"a"*32) for _ in range(13)]
            final=walk.step(phone,"Test",phone.source,"a"*32)
        self.assertEqual(final["phase"],"boundary")
        self.assertEqual(final["new"],13)
        self.assertEqual(len(final["records"]),13)
        self.assertEqual(phone.saves,13)
        self.assertEqual(self.data()["total"],13)
        self.assertEqual(len(states[0]["records"]),1)
        self.assertIsNone(self.data()["runs"][0]["last"])

    def test_usb_after_save_and_after_navigation_preserves_cursor(self):
        phone=self.phone(); phone.disconnect=True; calls=0
        def move(device,direction):
            nonlocal calls
            value=self.move(device,direction); calls+=1
            if calls==3:
                raise ValueError("USB after swipe")
            return value
        with patch.object(ze,"move_viewer",side_effect=move):
            with self.assertRaisesRegex(ValueError,"USB"):
                walk.step(phone,"Test",phone.source,"b"*32)
            first=walk.step(phone,"Test",phone.source,"b"*32)
            self.assertEqual(first["index"],12)
            with self.assertRaisesRegex(ValueError,"USB after swipe"):
                walk.step(phone,"Test",phone.source,"b"*32)
            second=walk.step(phone,"Test",phone.source,"b"*32)
        self.assertEqual(second["index"],11)
        self.assertEqual(len(second["records"]),2)
        self.assertEqual(phone.saves,2)
        self.assertEqual(self.data()["total"],2)

    def test_database_failure_does_not_repeat_phone_save(self):
        phone=self.phone()
        with patch.object(ze,"move_viewer",side_effect=self.move):
            with patch.object(ar,"save",side_effect=ValueError("disk")):
                with self.assertRaisesRegex(ValueError,"disk"):
                    walk.step(phone,"Test",phone.source,"c"*32)
            state=walk.step(phone,"Test",phone.source,"c"*32)
        self.assertEqual(phone.saves,1)
        self.assertEqual(state["new"],1)
        self.assertEqual(self.data()["total"],1)

    def test_reuses_proven_sample_occurrences_without_resaving(self):
        phone=self.phone()
        with patch.object(ze,"move_viewer",side_effect=self.move):
            ar.import_photo_stream("Test",phone.source,3,"d"*32,phone)
            for _ in range(3):
                state=walk.step(phone,"Test",phone.source,"e"*32)
        self.assertEqual(state["new"],0)
        self.assertEqual(state["reused"],3)
        self.assertEqual(phone.saves,3)
        self.assertEqual(self.data()["total"],3)

    def test_pager_changed_or_manual_jump_keeps_saved_cursor(self):
        phone=self.phone()
        with patch.object(ze,"move_viewer",side_effect=self.move):
            walk.step(phone,"Test",phone.source,"f"*32)
            phone.page=13  # Same sender, caption and send label as page 12.
            with self.assertRaisesRegex(ValueError,"chuyển đúng"):
                walk.step(phone,"Test",phone.source,"f"*32)
        self.assertEqual(self.data()["total"],1)
        state=ze.journal(walk.journal_key("f"*32))
        self.assertEqual(state["index"],12)
        self.assertEqual(len(state["records"]),1)

    def test_wrong_group_does_not_tap_or_save(self):
        phone=self.phone()
        with patch.object(phone,"inspect",side_effect=ValueError("wrong group")),patch.object(phone,"call") as call:
            with self.assertRaisesRegex(ValueError,"wrong group"):
                walk.step(phone,"Test",phone.source,"1"*32)
        call.assert_not_called()
        self.assertEqual(self.data()["total"],0)

    def test_conversation_mode_uses_existing_scan_and_resumes_same_run(self):
        phone=self.phone(); calls=[]
        def scan(run,device,files):
            calls.append(run)
            with ar.connect() as db:
                photo=ar.store(archive_fixture.viewport(len(calls)*100))
                frame=db.execute("insert into frames(run,photo,nodes) values(?,?,?)",(run,photo,"[]")).lastrowid
                db.execute("update runs set last=? where id=?",(frame,run))
            return dict(frame=frame,count=0,reused=0)
        with patch.object(ar,"scan",side_effect=scan):
            first=walk.conversation_step(phone,"Test",dict(kind="conversation"),"4"*32)
            again=walk.conversation_step(phone,"Test",dict(kind="conversation"),"4"*32)
        self.assertEqual(first["run"],again["run"])
        self.assertEqual(calls,[first["run"],first["run"]])
        self.assertEqual(again["frames"],2)
        self.assertEqual(again["mode"],"conversation")

    def test_background_trial_limit_stops_without_losing_resume_key(self):
        lock=threading.Lock();job=walk.Job(lock);finished=threading.Event();calls=[]
        original=job.run
        def run(*args):
            try:original(*args)
            finally:finished.set()
        def scan(*args,**kwargs):
            calls.append(args);return dict(phase="advance")
        with patch.object(walk.android,"Phone",return_value=object()),patch.object(walk,"conversation_step",side_effect=scan),patch.object(job,"run",side_effect=run):
            job.start("Test",dict(kind="conversation"),"5"*32,mode="conversation",max_steps=3)
            self.assertTrue(finished.wait(3))
        self.assertEqual(len(calls),3)
        self.assertEqual(job.snapshot()["key"],"5"*32)
        self.assertFalse(lock.locked())

    def test_conversation_pause_is_not_reported_as_failure(self):
        lock=threading.Lock();job=walk.Job(lock);finished=threading.Event()
        original=job.run
        def run(*args):
            try:original(*args)
            finally:finished.set()
        with patch.object(walk.android,"Phone",return_value=object()),patch.object(walk,"conversation_step",side_effect=ar.ScanPaused),patch.object(job,"run",side_effect=run):
            job.start("Test",dict(kind="conversation"),"6"*32,mode="conversation")
            self.assertTrue(finished.wait(3))
        self.assertFalse(job.snapshot()["running"])
        self.assertEqual(job.snapshot()["error"],"")
        self.assertFalse(lock.locked())

    def test_conversation_pending_file_visible_and_retry_finishes_same_run(self):
        phone=self.phone();stop=threading.Event();collect=ze.collect;key="7"*32
        def save_then_pause(*args,**kwargs):
            result=collect(*args,**kwargs);stop.set();return result
        with patch.object(ze,"move_viewer",side_effect=self.move):
            with patch.object(ze,"collect",side_effect=save_then_pause):
                with self.assertRaises(ar.ScanPaused):
                    walk.conversation_step(phone,"Test",dict(kind="conversation"),key,stop=stop)
            job=walk.Job(threading.Lock());job.key=key
            status=job.snapshot()
            self.assertEqual(status["pending_files"],1)
            self.assertEqual(status["frames"],0)
            self.assertEqual(status["count"],0)
            stop.clear()
            state=walk.conversation_step(phone,"Test",dict(kind="conversation"),key,stop=stop)
        self.assertEqual(phone.saves,2)
        self.assertEqual(state["frames"],1)
        self.assertEqual(job.snapshot()["pending_files"],0)

    def test_background_pause_finishes_one_image_and_releases_device(self):
        lock=threading.Lock(); job=walk.Job(lock)
        entered=threading.Event(); release=threading.Event(); finished=threading.Event(); calls=[]
        def step(*args):
            calls.append(args); entered.set()
            self.assertTrue(release.wait(3))
            return dict(phase="advance")
        original=job.run
        def run(*args):
            try: original(*args)
            finally: finished.set()
        with patch.object(walk.android,"Phone",return_value=object()),patch.object(walk,"step",side_effect=step),patch.object(job,"run",side_effect=run):
            job.start("Test",{},"2"*32)
            self.assertTrue(entered.wait(3))
            self.assertTrue(job.pause()["stopping"])
            with self.assertRaisesRegex(ValueError,"Đang lấy ảnh"):
                job.start("Test",{},"3"*32)
            release.set()
            self.assertTrue(finished.wait(3))
        self.assertEqual(len(calls),1)
        self.assertFalse(job.snapshot()["running"])
        self.assertFalse(lock.locked())
