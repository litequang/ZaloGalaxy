"""Bounded raw-copy experiment; independent of the archive and scan checkpoints."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys


def atomic_json(path, value):
    pending = path.with_suffix(path.suffix + ".part")
    pending.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    pending.replace(path)


def validate(manifest, phone):
    folder = manifest.get("folder", "")
    if manifest.get("schema") != 1 or not re.fullmatch(
            r"/storage/emulated/0/Android/data/com\.zing\.zalo/files/zalo/picture/group/group_\d+", folder):
        raise ValueError("Manifest chưa có thư mục nhóm đã xác minh.")
    if hashlib.sha256(phone.serial.encode()).hexdigest() != manifest.get("device_sha256"):
        raise ValueError("Thiết bị khác với bằng chứng nguồn; không sao chép.")
    title = manifest.get("title", "")
    if not isinstance(title, str) or not 1 <= len(title) <= 200:
        raise ValueError("Manifest chưa có tên nhóm.")
    files = manifest.get("files", [])
    seen = set()
    for item in files:
        remote = item.get("path", "")
        name = PurePosixPath(remote)
        if (str(name.parent) != folder or remote in seen or "\0" in remote or
                "\n" in remote or "\r" in remote or not re.fullmatch(r"[A-Za-z0-9_.-]+", name.name) or
                name.suffix.lower() not in {".jxl", ".jpg", ".jpeg", ".png", ".webp"} or
                type(item.get("bytes")) is not int or not 0 < item["bytes"] <= 45 * 1024**2 or
                type(item.get("mtime")) is not int):
            raise ValueError("Danh sách tệp nguồn không hợp lệ.")
        seen.add(remote)
    proofs = manifest.get("proofs", [])
    confirmed = {p.get("path") for p in proofs if p.get("path") in seen and
                 p.get("kind") == "ui-export-pixel-match" and p.get("same_size") is True and
                 isinstance(p.get("mean_abs_error"), (int, float)) and 0 <= p["mean_abs_error"] < 2}
    if len(confirmed) < 2:
        raise ValueError("Cần hai tệp khác nhau khớp ảnh xuất từ đúng nhóm trước khi thử copy nhánh.")


def remote_stat(phone, path):
    try:
        size, modified = phone.call("shell", "stat", "-c", "%s:%Y", path).decode().strip().split(":")
        return int(size), int(modified)
    except (ValueError, UnicodeError) as error:
        raise ValueError("Chưa đọc được metadata chính xác của tệp nguồn.") from error


def copy_sample(phone, manifest, destination, limit=10, stop=None):
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Lượt khảo sát chỉ cho phép 1–20 tệp.")
    validate(manifest, phone)
    destination = Path(destination).resolve()
    if destination.is_relative_to(Path(__file__).resolve().parent):
        raise ValueError("Kho thô phải nằm ngoài Git.")
    phone.inspect(manifest["title"])
    destination.mkdir(parents=True, exist_ok=True)
    raw_dir = destination / "raw"
    raw_dir.mkdir(exist_ok=True)
    journal = destination / "progress.json"
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    state = json.loads(journal.read_text(encoding="utf-8")) if journal.exists() else dict(
        schema=1, manifest_sha256=digest, files={}, status="ready")
    if state.get("manifest_sha256") != digest:
        raise ValueError("Manifest đã thay đổi; giữ nguyên lượt cũ để đối chiếu.")
    atomic_json(destination / "source-manifest.json", manifest)
    state["status"] = "running"
    atomic_json(journal, state)
    copied = reused = 0
    try:
        for item in manifest["files"][:limit]:
            if stop and stop():
                state["status"] = "paused"
                break
            path = item["path"]
            expected = (item["bytes"], item["mtime"])
            if remote_stat(phone, path) != expected:
                raise ValueError("Tệp nguồn đã thay đổi; giữ tiến độ để đối chiếu.")
            prior = state["files"].get(path)
            if prior:
                if (not re.fullmatch(r"[a-f0-9]{64}\.(?:jxl|jpg|jpeg|png|webp)", prior.get("name", "")) or
                        not prior["name"].startswith(prior.get("sha256", "") + ".")):
                    raise ValueError("Nhật ký tệp thô không hợp lệ; giữ nguyên để đối chiếu.")
                local = raw_dir / prior["name"]
                if not local.is_file() or hashlib.sha256(local.read_bytes()).hexdigest() != prior["sha256"]:
                    raise ValueError("Tệp thô đã thay đổi; không ghi đè bản cũ.")
                reused += 1
                continue
            pending = destination / "current-file.part"
            phone.call("pull", path, str(pending))
            data = pending.read_bytes()
            if len(data) != item["bytes"] or remote_stat(phone, path) != expected:
                raise ValueError("Nguồn thay đổi hoặc USB ngắt giữa tệp; chưa ghi nhận hoàn tất.")
            from PIL import Image
            if PurePosixPath(path).suffix.lower() == ".jxl":
                try:
                    import pillow_jxl  # noqa: F401; optional research decoder
                except ImportError as error:
                    raise ValueError("Cài tools/android/requirements-research.txt để đọc JXL.") from error
            with Image.open(pending) as image:
                if image.width * image.height > 55_000_000:
                    raise ValueError("Tệp vượt giới hạn kiểm tra ảnh mẫu.")
                image.load()
                width, height, kind = image.width, image.height, image.format
            sha = hashlib.sha256(data).hexdigest()
            name = sha + PurePosixPath(path).suffix.lower()
            final = raw_dir / name
            if final.exists():
                if hashlib.sha256(final.read_bytes()).hexdigest() != sha:
                    raise ValueError("Kho thô không khớp hash; không ghi đè.")
            else:
                pending.replace(final)
            state["files"][path] = dict(name=name, sha256=sha, bytes=len(data), width=width, height=height,
                                       format=kind, file_modified_epoch=item["mtime"], sent_at="",
                                       quality="cache-unverified", text_link_state="unlinked")
            copied += 1
            atomic_json(journal, state)
        else:
            state["status"] = "sample-complete"
        atomic_json(journal, state)
    except Exception:
        state["status"] = "interrupted"
        atomic_json(journal, state)
        raise
    return dict(status=state["status"], copied=copied, reused=reused, total=len(state["files"]))


if __name__ == "__main__":
    import android
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Thử copy thô 1–20 ảnh từ manifest nhóm đã xác minh.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    try:
        phone = android.Phone()
        from tools.android.ui_dump import capture
        phone.hierarchy = lambda: capture(phone)
        result = copy_sample(phone, json.loads(args.manifest.read_text(encoding="utf-8")), args.destination, args.limit)
        print(json.dumps(result))
    except Exception as error:
        print(str(error) if isinstance(error, ValueError) else "Lượt copy đã dừng; giữ tệp và tiến độ để đối chiếu.", file=sys.stderr)
        raise SystemExit(1)
