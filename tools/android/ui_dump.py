"""Optional local UI research helper; never prints device UI text."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import sys
from xml.etree import ElementTree
import zipfile


def default_directory():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ZaloGalaxy/tools/ui-dump"


def capture(phone, directory=None, search=None):
    if search is not None and (not isinstance(search, str) or len(search) > 200 or "\0" in search):
        raise ValueError("Truy vấn tìm kiếm không hợp lệ.")
    directory = Path(directory) if directory else default_directory()
    bundle = directory / "zg-ui-dump.zip"
    try:
        manifest = json.loads((directory / "helper.json").read_text(encoding="utf-8"))
        digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
        source_digest = hashlib.sha256(Path(__file__).with_name("ZgUiDump.java").read_bytes()).hexdigest()
        if manifest.get("schema") != 1 or manifest.get("sha256") != digest or manifest.get("source_sha256") != source_digest:
            raise ValueError()
        with zipfile.ZipFile(bundle) as archive:
            if archive.namelist() != ["classes.dex"] or archive.getinfo("classes.dex").file_size > 1024**2:
                raise ValueError()
    except (OSError, ValueError, zipfile.BadZipFile, KeyError) as error:
        raise ValueError("Dựng lại helper bằng python -m tools.android.build_ui_helper.") from error
    remote = "/data/local/tmp/zg-ui-dump-" + digest[:16] + ".jar"
    if getattr(phone, "_zg_helper_digest", None) != digest:
        phone.call("push", str(bundle), remote)
        phone._zg_helper_digest = digest
    command = ("CLASSPATH=/system/framework/android.test.runner.jar:/system/framework/uiautomator.jar:"
               + remote + " app_process /system/bin ZgUiDump")
    if search is not None:
        command += " --set-search " + shlex.quote(search)
    raw = phone.call("shell", command)
    start, end = raw.find(b"<hierarchy"), raw.rfind(b"</hierarchy>")
    try:
        if start < 0 or end < start or len(raw) > 8 * 1024**2:
            raise ValueError()
        root = ElementTree.fromstring(raw[start:end + 12])
        if root.tag != "hierarchy" or not list(root):
            raise ValueError()
    except (ValueError, ElementTree.ParseError) as error:
        raise ValueError("Helper chưa trả cây giao diện hoàn chỉnh; không điều hướng tiếp.") from error
    return raw


if __name__ == "__main__":
    import android
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Đọc UI qua ADB cục bộ; giữ XML riêng trên máy.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--set-search", help="Chỉ nhập vào ô tìm kiếm Zalo đang được chọn; không nhập ô chat.")
    args = parser.parse_args()
    target = args.output.resolve()
    repository = Path(__file__).resolve().parents[2]
    if target.is_relative_to(repository):
        parser.error("Lưu dump ngoài kho Git công khai.")
    try:
        raw = capture(android.Phone(), search=args.set_search)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".part")
        temporary.write_bytes(raw)
        temporary.replace(target)
        print("Đã lưu giao diện cục bộ. Không đưa XML hoặc ảnh thật lên GitHub.")
    except Exception as error:
        print(str(error) if isinstance(error, ValueError) else "Không đọc được giao diện; không điều hướng tiếp.", file=sys.stderr)
        raise SystemExit(1)
