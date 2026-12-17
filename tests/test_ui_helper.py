"""Synthetic regression tests for the optional Android XML exporter."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import hashlib
import json
import shlex
import zipfile

from tools.android import ui_dump


class UiHelper(unittest.TestCase):
    def bundle(self, root):
        archive = root / "zg-ui-dump.zip"
        with zipfile.ZipFile(archive, "w") as dest:
            dest.writestr("classes.dex", b"synthetic dex fixture")
        manifest = dict(schema=1, sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                        source_sha256=hashlib.sha256(Path(ui_dump.__file__).with_name("ZgUiDump.java").read_bytes()).hexdigest())
        (root / "helper.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_capture_cache_shell_quoting_and_failure(self):
        class Phone:
            def __init__(self): self.calls = []
            def call(self, *args):
                self.calls.append(args)
                return b'<hierarchy><node text="synthetic"/></hierarchy>'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.bundle(root)
            phone = Phone()
            query = "synthetic ' ; $(not-a-command)"
            raw = ui_dump.capture(phone, root, search=query)
            self.assertIn(b"synthetic", raw)
            self.assertEqual(phone.calls[0][0], "push")
            self.assertEqual(shlex.split(phone.calls[-1][1])[-2:], ["--set-search", query])
            ui_dump.capture(phone, root)
            self.assertEqual(sum(c[0] == "push" for c in phone.calls), 1)
            previous = len(phone.calls)
            with self.assertRaises(ValueError): ui_dump.capture(phone, root, search="bad\0query")
            self.assertEqual(len(phone.calls), previous)
            (root / "zg-ui-dump.zip").write_bytes(b"changed")
            with self.assertRaises(ValueError): ui_dump.capture(phone, root)
            self.assertEqual(len(phone.calls), previous)

    def test_partial_dump_is_rejected(self):
        class Phone:
            def call(self, *args): return b'<hierarchy><node text="synthetic"/>'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.bundle(root)
            with self.assertRaisesRegex(ValueError, "hoàn chỉnh"):
                ui_dump.capture(Phone(), root)

    @unittest.skipUnless(shutil.which("javac"), "Optional helper tests need a JDK")
    def test_xml_invalid_characters_and_search_restriction(self):
        javac = Path(shutil.which("javac"))
        java = javac.with_name("java.exe" if javac.suffix == ".exe" else "java")
        source = Path(__file__).resolve().parents[1] / "tools/android/ZgUiDump.java"
        harness = r'''
public final class HelperChecks {
    private static void same(String expected, String actual) {
        if (!expected.equals(actual)) throw new AssertionError("XML mismatch");
    }
    public static void main(String[] args) throws Exception {
        same("A\ufffdB\ufffdC\ufffdD\ufffd", ZgUiDump.xml("A\0B\1C\u000bD\ud800"));
        same("&amp;&lt;&gt;&quot;&#9;&#10;&#13;", ZgUiDump.xml("&<>\"\t\n\r"));
        same("Ảnh \ud83d\ude00", ZgUiDump.xml("Ảnh \ud83d\ude00"));
        java.lang.reflect.Method attr = ZgUiDump.class.getDeclaredMethod(
                "attr", StringBuilder.class, String.class, Object.class);
        attr.setAccessible(true);
        StringBuilder node = new StringBuilder();
        attr.invoke(null, node, "text", "A\0B\ud800");
        String original = java.util.Base64.getEncoder().encodeToString(
                new byte[]{0,65,0,0,0,66,(byte)0xd8,0});
        if (!node.toString().contains("zg-original-text-utf16be=\"" + original + "\""))
            throw new AssertionError("Original invalid characters were not preserved");
        if (!ZgUiDump.isSearchId("com.zing.zalo:id/searchEditTxt")) throw new AssertionError();
        if (!ZgUiDump.isSearchId("com.zing.zalo:id/edit_search")) throw new AssertionError();
        for (String id : new String[]{"com.zing.zalo:id/chatinput_text", "other:id/edit_search",
                "com.zing.zalo:id/edit_search_extra", "", "edit_search"}) {
            if (ZgUiDump.isSearchId(id)) throw new AssertionError("Unsafe input target");
        }
    }
}
'''
        with tempfile.TemporaryDirectory(prefix="zg-ui-test-") as temporary:
            root = Path(temporary)
            test = root / "HelperChecks.java"
            test.write_text(harness, encoding="utf-8")
            compiled = subprocess.run([str(javac), "--release", "8", "-encoding", "UTF-8",
                                       "-Xlint:-options", "-d", str(root), str(source), str(test)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            ran = subprocess.run([str(java), "-cp", str(root), "HelperChecks"], capture_output=True, text=True)
            self.assertEqual(ran.returncode, 0, ran.stderr)
