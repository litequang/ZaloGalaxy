import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
import bulk_probe


class Phone:
    serial = "synthetic-device"
    def __init__(self, data):
        self.data = data
        self.pulls = 0
        self.fail_at = None
        self.wrong_group = False
    def inspect(self, title):
        if title != "Synthetic group" or self.wrong_group: raise ValueError("wrong group")
    def call(self, *args):
        if args[0] == "pull":
            self.pulls += 1
            data = self.data[args[1]]
            if self.pulls == self.fail_at:
                Path(args[2]).write_bytes(data[:len(data)//2])
                raise ValueError("USB interrupted")
            Path(args[2]).write_bytes(data)
            return b""
        if args[:4] == ("shell", "stat", "-c", "%s:%Y"):
            return f"{len(self.data[args[4]])}:100".encode()
        raise AssertionError(args)


class BulkProbe(unittest.TestCase):
    def fixture(self):
        raw = BytesIO()
        Image.new("RGB", (24, 16), "#325a91").save(raw, "PNG")
        folder = "/storage/emulated/0/Android/data/com.zing.zalo/files/zalo/picture/group/group_123456789"
        paths = [folder + "/one.png", folder + "/two.png"]
        phone = Phone({p: raw.getvalue() for p in paths})
        manifest = dict(schema=1, folder=folder, title="Synthetic group",
                        device_sha256=hashlib.sha256(phone.serial.encode()).hexdigest(),
                        files=[dict(path=p, bytes=len(raw.getvalue()), mtime=100) for p in paths],
                        proofs=[dict(path=p, kind="ui-export-pixel-match", same_size=True,
                                     mean_abs_error=.3) for p in paths])
        return phone, manifest

    def test_resume_keeps_occurrences_and_unknown_send_time(self):
        phone, manifest = self.fixture()
        phone.fail_at = 2
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(ValueError, "USB"):
                bulk_probe.copy_sample(phone, manifest, root)
            state = json.loads((root / "progress.json").read_text())
            self.assertEqual(state["status"], "interrupted")
            self.assertEqual(len(state["files"]), 1)
            phone.fail_at = None
            result = bulk_probe.copy_sample(phone, manifest, root)
            self.assertEqual(result, dict(status="sample-complete", copied=1, reused=1, total=2))
            state = json.loads((root / "progress.json").read_text())
            self.assertEqual(len(list((root / "raw").iterdir())), 1)
            for record in state["files"].values():
                self.assertEqual(record["sent_at"], "")
                self.assertEqual(record["file_modified_epoch"], 100)
            before = phone.pulls
            self.assertEqual(bulk_probe.copy_sample(phone, manifest, root)["reused"], 2)
            self.assertEqual(phone.pulls, before)

    def test_group_device_proofs_and_parent_are_required(self):
        for mutation in ("group", "device", "proofs", "path"):
            phone, manifest = self.fixture()
            if mutation == "group": phone.wrong_group = True
            if mutation == "device": manifest["device_sha256"] = "wrong"
            if mutation == "proofs": manifest["proofs"] = manifest["proofs"][:1]
            if mutation == "path": manifest["files"][1]["path"] = manifest["folder"] + "/../elsewhere.png"
            with tempfile.TemporaryDirectory() as temporary:
                with self.assertRaises(ValueError): bulk_probe.copy_sample(phone, manifest, temporary)
                self.assertEqual(phone.pulls, 0)

    def test_pause_and_source_change_preserve_finished_files(self):
        phone, manifest = self.fixture()
        with tempfile.TemporaryDirectory() as temporary:
            result = bulk_probe.copy_sample(phone, manifest, temporary, stop=lambda: phone.pulls == 1)
            self.assertEqual(result["status"], "paused")
            self.assertEqual(result["total"], 1)
            phone.data[manifest["files"][1]["path"]] = b"changed"
            with self.assertRaises(ValueError): bulk_probe.copy_sample(phone, manifest, temporary)
            state = json.loads((Path(temporary) / "progress.json").read_text())
            self.assertEqual(len(state["files"]), 1)
            self.assertEqual(phone.pulls, 1)

    def test_changed_local_file_is_not_overwritten(self):
        phone, manifest = self.fixture()
        with tempfile.TemporaryDirectory() as temporary:
            bulk_probe.copy_sample(phone, manifest, temporary)
            local = next((Path(temporary) / "raw").iterdir())
            local.write_bytes(b"changed locally")
            with self.assertRaises(ValueError): bulk_probe.copy_sample(phone, manifest, temporary)
            self.assertEqual(local.read_bytes(), b"changed locally")
            self.assertEqual(phone.pulls, 2)
