"""Build the optional local UI helper. No phone access or app-data changes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile


R8_URL = "https://storage.googleapis.com/r8-releases/raw/8.3.37/r8.jar"


def build(destination):
    source = Path(__file__).with_name("ZgUiDump.java")
    javac = shutil.which("javac")
    if not javac:
        raise ValueError("Cần JDK có javac để dựng bộ đọc giao diện dự phòng.")
    bin_dir = Path(javac).parent
    suffix = ".exe" if os.name == "nt" else ""
    java, jar = bin_dir / ("java" + suffix), bin_dir / ("jar" + suffix)
    destination.mkdir(parents=True, exist_ok=True)
    r8 = destination / "r8-8.3.37.jar"
    if not r8.exists():
        pending = r8.with_suffix(".part")
        urllib.request.urlretrieve(R8_URL, pending)
        with zipfile.ZipFile(pending) as archive:
            if "com/android/tools/r8/D8.class" not in archive.namelist():
                raise ValueError("Tệp công cụ D8 tải về không hợp lệ.")
        pending.replace(r8)
    with tempfile.TemporaryDirectory(prefix="zg-ui-build-") as temporary:
        stage = Path(temporary)
        classes = stage / "classes"
        classes.mkdir()
        subprocess.run([javac, "--release", "8", "-encoding", "UTF-8", "-Xlint:-options",
                        "-d", str(classes), str(source)], check=True)
        inputs, output = stage / "input.jar", stage / "zg-ui-dump.zip"
        subprocess.run([str(jar), "--create", "--file", str(inputs), "-C", str(classes), "."], check=True)
        subprocess.run([str(java), "-cp", str(r8), "com.android.tools.r8.D8", "--release",
                        "--min-api", "26", "--output", str(output), str(inputs)], check=True)
        with zipfile.ZipFile(output) as archive:
            if archive.namelist() != ["classes.dex"]:
                raise ValueError("Kết quả dựng helper không đúng cấu trúc.")
        digest = hashlib.sha256(output.read_bytes()).hexdigest()
        pending = destination / "zg-ui-dump.part"
        shutil.copyfile(output, pending)
        pending.replace(destination / "zg-ui-dump.zip")
        manifest = dict(schema=1, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                        sha256=digest, r8_url=R8_URL)
        pending = destination / "helper.part"
        pending.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        pending.replace(destination / "helper.json")
    return destination


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Dựng bộ đọc UI cục bộ, không cài APK hoặc sửa Zalo.")
    parser.add_argument("--output", type=Path, default=Path(os.environ.get("LOCALAPPDATA", Path.home())) /
                        "ZaloGalaxy/tools/ui-dump")
    args = parser.parse_args()
    build(args.output)
    print("Đã dựng bộ đọc giao diện dự phòng trong thư mục công cụ cục bộ.")
