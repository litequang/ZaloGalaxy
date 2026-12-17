import hashlib
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import bulk_transfer as bt


class FakeProcess:
    def __init__(self, data):
        self.stdin, self.stdout, self.stderr = BytesIO(), BytesIO(data), BytesIO()
        self.returncode = None
    def poll(self): return self.returncode
    def wait(self, timeout=None):
        if self.returncode is None: self.returncode = 0
        return self.returncode
    def terminate(self): self.returncode = -15
    def kill(self): self.returncode = -9


class Transfer(unittest.TestCase):
    def fixture(self):
        root = "/storage/emulated/0/Android/data/com.zing.zalo/files/zalo/picture/group/group_123456789"
        files = [dict(path=root+"/one.jxl", bytes=5, mtime=100),
                 dict(path=root+"/two.jxl", bytes=5, mtime=100)]
        data = {item["path"]: b"same!" for item in files}
        phone = SimpleNamespace(adb="synthetic-adb", serial="synthetic-device")
        phone.inspect = lambda title: self.assertEqual(title, "Synthetic group")
        manifest = dict(schema=1, title="Synthetic group", folder=root,
                        device_sha256=hashlib.sha256(phone.serial.encode()).hexdigest(), files=files,
                        proofs=[dict(path=item["path"], kind="ui-export-pixel-match", same_size=True,
                                     mean_abs_error=.3) for item in files])
        return phone, manifest, data

    def archive(self, items, data, extra=False):
        output = BytesIO()
        with tarfile.open(fileobj=output, mode="w") as archive:
            for item in items:
                member = tarfile.TarInfo(item["path"].lstrip("/"))
                member.size, member.mtime = len(data[item["path"]]), item["mtime"]
                archive.addfile(member, BytesIO(data[item["path"]]))
            if extra:
                archive.addfile(tarfile.TarInfo("outside-allowlist"))
        return output.getvalue()

    def patches(self, manifest, data):
        def popen(*args, **kwargs): return FakeProcess(self.archive(manifest["files"], data))
        def hashes(phone, items): return {i["path"]: hashlib.sha256(data[i["path"]]).hexdigest() for i in items}
        return patch.object(bt.subprocess, "Popen", side_effect=popen), patch.object(bt, "remote_audit", side_effect=hashes)

    def test_full_transfer_deduplicates_bytes_and_reuses_without_tar(self):
        phone, manifest, data = self.fixture()
        popen, hashes = self.patches(manifest, data)
        with tempfile.TemporaryDirectory() as temporary, popen as received, hashes:
            destination = Path(temporary)
            result = bt.transfer(phone, manifest, destination)
            self.assertEqual((result["status"], result["copied"], result["verified"]), ("complete", 2, 2))
            self.assertEqual(received.call_args[0][0][3:5], ["exec-out", "tar"])
            self.assertEqual(received.call_args[0][0][9:], [i['path'].lstrip('/') for i in manifest['files']])
            self.assertEqual(bt.audit(manifest, destination)["unique_blobs"], 1)
            self.assertEqual(bt.audit(manifest, destination)["unknown_send_times"], 2)
            received.reset_mock()
            result = bt.transfer(phone, manifest, destination)
            self.assertEqual((result["copied"], result["reused"]), (0, 2))
            received.assert_not_called()

    def test_pause_between_files_and_resume_staged_file(self):
        phone, manifest, data = self.fixture()
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            def paused():
                with closing(sqlite3.connect(destination/"transfer.sqlite")) as db:
                    return db.execute("select count(*) from sources").fetchone()[0] >= 1
            with patch.object(bt.subprocess, "Popen", return_value=FakeProcess(self.archive(manifest["files"],data))), \
                    patch.object(bt, "remote_audit", side_effect=lambda p,items:{i['path']:hashlib.sha256(data[i['path']]).hexdigest() for i in items}):
                result = bt.transfer(phone, manifest, destination, stop=paused)
                self.assertEqual((result["status"], result["verified"]), ("paused", 1))
            remaining = manifest["files"][1:]
            with patch.object(bt.subprocess, "Popen", return_value=FakeProcess(self.archive(remaining,data))), \
                    patch.object(bt, "remote_audit", side_effect=lambda p,items:{i['path']:hashlib.sha256(data[i['path']]).hexdigest() for i in items}):
                result = bt.transfer(phone, manifest, destination)
                self.assertEqual((result["status"], result["copied"], result["reused"]), ("complete", 1, 1))

    def test_hash_mismatch_keeps_raw_unverified_then_recovers(self):
        phone, manifest, data = self.fixture()
        popen, hashes = self.patches(manifest, data)
        with tempfile.TemporaryDirectory() as temporary, popen, \
                patch.object(bt, "remote_audit", return_value={i["path"]:"0"*64 for i in manifest["files"]}):
            destination = Path(temporary)
            with self.assertRaisesRegex(bt.TransferError, "Hash"):
                bt.transfer(phone, manifest, destination)
            with closing(sqlite3.connect(destination/"transfer.sqlite")) as db:
                self.assertEqual(db.execute("select count(*) from sources where state='complete'").fetchone()[0], 0)
                self.assertEqual(db.execute("select count(*) from sources").fetchone()[0], 2)
                self.assertEqual(db.execute("select count(*) from meta where key like 'rejected/%'").fetchone()[0], 2)
            retry, _ = self.patches(manifest, data)
            with retry, hashes:
                self.assertEqual(bt.transfer(phone, manifest, destination)["copied"], 2)
                self.assertEqual(bt.audit(manifest,destination)['sources'],2)

    def test_extra_tar_member_is_rejected_without_losing_staged_files(self):
        phone, manifest, data = self.fixture()
        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(bt.subprocess, "Popen", return_value=FakeProcess(self.archive(manifest["files"],data,True))):
            destination=Path(temporary)
            with self.assertRaisesRegex(bt.TransferError, "allowlist"):
                bt.transfer(phone, manifest, destination)
            self.assertFalse((destination/"outside-allowlist").exists())
            with closing(sqlite3.connect(destination/"transfer.sqlite")) as db:
                self.assertEqual(db.execute("select count(*) from sources").fetchone()[0], 2)

    def test_remote_audit_exact_set_metadata_and_hash(self):
        phone, manifest, data = self.fixture()
        lines=[]
        for item in manifest["files"]:
            lines += [hashlib.sha256(data[item["path"]]).hexdigest()+"  "+item["path"],
                      f'ZGSTAT:{item["bytes"]}:{item["mtime"]}:{item["path"]}']
        response=SimpleNamespace(returncode=0,stderr=b"",stdout='\n'.join(lines).encode())
        with patch.object(bt.subprocess,"run",return_value=response):
            self.assertEqual(len(bt.remote_audit(phone,manifest["files"])),2)
            response.stdout += b'\nZGSTAT:5:100:/outside'
            with self.assertRaises(bt.TransferError):bt.remote_audit(phone,manifest["files"])

    def test_changed_snapshot_retains_previous_version(self):
        phone, manifest, data=self.fixture()
        popen, hashes=self.patches(manifest,data)
        with tempfile.TemporaryDirectory() as temporary, popen, hashes:
            destination=Path(temporary)
            bt.transfer(phone,manifest,destination)
            new=json.loads(json.dumps(manifest));new['files'][1]['mtime']=101
            data[new['files'][1]['path']]=b'new!!'
            with patch.object(bt.subprocess,'Popen',return_value=FakeProcess(self.archive(new['files'][1:],data))):
                self.assertEqual(bt.transfer(phone,new,destination)['copied'],1)
            with closing(sqlite3.connect(destination/'transfer.sqlite')) as db:
                self.assertEqual(db.execute('select count(*) from sources').fetchone()[0],3)
            self.assertEqual(bt.audit(new,destination)['sources'],2)

    def test_long_paths_split_below_windows_command_limit(self):
        phone, manifest, data = self.fixture()
        items = [dict(path=manifest['folder']+'/'+str(n)+'x'*240+'.jxl',bytes=5,mtime=100) for n in range(200)]
        grouped = list(bt.batches(phone, items, 200))
        self.assertGreater(len(grouped), 1)
        self.assertEqual([i for batch in grouped for i in batch], items)
        for batch in grouped:
            self.assertLess(sum(len(i['path'])+1 for i in batch), 24000)

    def test_truncated_stream_keeps_finished_file_and_resumes_only_missing(self):
        phone, manifest, data = self.fixture()
        truncated = self.archive(manifest['files'], data)[:1538]
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            with patch.object(bt.subprocess, 'Popen', return_value=FakeProcess(truncated)):
                with self.assertRaises(tarfile.ReadError):
                    bt.transfer(phone, manifest, destination)
            with closing(sqlite3.connect(destination/'transfer.sqlite')) as db:
                self.assertEqual(db.execute('select count(*) from sources').fetchone()[0], 1)
            remaining = manifest['files'][1:]
            with patch.object(bt.subprocess,'Popen',return_value=FakeProcess(self.archive(remaining,data))), \
                    patch.object(bt,'remote_audit',side_effect=lambda p,items:{i['path']:hashlib.sha256(data[i['path']]).hexdigest() for i in items}):
                result = bt.transfer(phone, manifest, destination)
                self.assertEqual((result['copied'],result['reused']), (1,1))
                self.assertTrue(bt.audit(manifest,destination)['local_hashes_ok'])
