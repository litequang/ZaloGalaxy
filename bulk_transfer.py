"""Copy every file in a verified group manifest; leave the legacy archive intact."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import threading
import time

from bulk_probe import atomic_json, validate


class TransferError(ValueError):
    pass


def source_key(item):
    return hashlib.sha256(json.dumps([item["path"], item["bytes"], item["mtime"]]).encode()).hexdigest()


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024**2), b""):
            digest.update(block)
    return digest.hexdigest()


@contextmanager
def exclusive(destination):
    with (destination / "transfer.lock").open("a+b") as lock:
        lock.seek(0, 2)
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            try: msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error: raise TransferError("Kho thô đang có tiến trình copy khác.") from error
        else:
            import fcntl
            try: fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error: raise TransferError("Kho thô đang có tiến trình copy khác.") from error
        try:
            yield
        finally:
            lock.seek(0)
            if os.name == "nt": msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else: fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def connect(destination, manifest):
    database = sqlite3.connect(destination / "transfer.sqlite")
    database.row_factory = sqlite3.Row
    version = database.execute("pragma user_version").fetchone()[0]
    if version not in (0, 1):
        database.close()
        raise TransferError("Phiên bản kho thô chưa được hỗ trợ; không đổi dữ liệu.")
    database.execute("pragma journal_mode=WAL")
    database.execute("pragma synchronous=FULL")
    database.executescript("""
        create table if not exists meta(key text primary key, value text not null);
        create table if not exists sources(
            id text primary key, path text not null, bytes integer not null, mtime integer not null,
            sha256 text not null, blob text not null, state text not null,
            sent_at text not null default '', quality text not null default 'cache-unverified',
            verified_at integer);
        pragma user_version=1;
    """)
    scope = json.dumps({k: manifest[k] for k in ("title", "folder", "device_sha256")}, sort_keys=True)
    prior = database.execute("select value from meta where key='scope'").fetchone()
    if prior and prior[0] != scope:
        database.close()
        raise TransferError("Kho này thuộc nguồn khác; không ghi đè hoặc đặt lại tiến độ.")
    with database:
        database.execute("insert or ignore into meta values('scope',?)", (scope,))
    return database


def inventory(phone, manifest):
    """Refresh only the already verified directory, never the shared media library."""
    validate(manifest, phone)
    command = ("set -o pipefail\nfind " + shlex.quote(manifest["folder"]) +
               " -maxdepth 1 -type f -print0 | xargs -0 -n 100 stat -c '%s|%Y|%n'")
    raw = phone.call("shell", command).decode("utf-8")
    files = []
    for line in raw.splitlines():
        fields = line.split("|", 2)
        if len(fields) != 3 or not fields[0].isdigit() or not fields[1].isdigit():
            raise TransferError("Danh sách nguồn chưa đọc đầy đủ; không bỏ qua dòng lỗi.")
        files.append(dict(path=fields[2], bytes=int(fields[0]), mtime=int(fields[1])))
    result = dict(manifest, files=sorted(files, key=lambda item: item["path"]))
    validate(result, phone)
    return result


def remote_audit(phone, items):
    """Read exact paths only. Bind transferred bytes to source hash and post-copy stat."""
    if not items: return {}
    paths = " ".join(shlex.quote(item["path"]) for item in items)
    script = "set -e\nsha256sum " + paths + "\nstat -c 'ZGSTAT:%s:%Y:%n' " + paths + "\n"
    result = subprocess.run([phone.adb, "-s", phone.serial, "shell", "sh"],
                            input=script.encode(), capture_output=True, timeout=90)
    if result.returncode or result.stderr:
        raise TransferError("Chưa kiểm tra được nguồn sau copy; giữ tệp và tiến độ để nối.")
    hashes, metadata = {}, {}
    for line in result.stdout.decode("utf-8").splitlines():
        if line.startswith("ZGSTAT:"):
            fields = line.split(":", 3)
            if len(fields) != 4 or not fields[1].isdigit() or not fields[2].isdigit():
                raise TransferError("Metadata sau copy không hợp lệ.")
            if fields[3] in metadata: raise TransferError("Metadata nguồn bị lặp.")
            metadata[fields[3]] = (int(fields[1]), int(fields[2]))
        else:
            fields = line.split(None, 1)
            if len(fields) != 2 or len(fields[0]) != 64 or any(c not in "0123456789abcdef" for c in fields[0]):
                raise TransferError("Hash nguồn chưa đọc đầy đủ.")
            path = fields[1].lstrip(" *")
            if path in hashes: raise TransferError("Hash nguồn bị lặp.")
            hashes[path] = fields[0]
    expected = {item["path"] for item in items}
    if set(hashes) != expected or set(metadata) != expected:
        raise TransferError("Thiếu hoặc thừa kết quả kiểm tra nguồn; không tự chọn thay thế.")
    for item in items:
        if metadata[item["path"]] != (item["bytes"], item["mtime"]):
            raise TransferError("Tệp nguồn đổi trong lúc copy; giữ bản thô và lập lại snapshot.")
    return hashes


def stage_member(member, stream, item, destination, database):
    if not member.isfile() or member.size != item["bytes"] or member.mtime != item["mtime"]:
        raise TransferError("Header nguồn không khớp manifest; chưa ghi nhận tệp hoàn tất.")
    key = source_key(item)
    pending = destination / "parts" / (key + ".part")
    digest, count = hashlib.sha256(), 0
    with pending.open("wb") as output:
        while True:
            block = stream.read(1024**2)
            if not block: break
            count += len(block)
            if count > item["bytes"]: raise TransferError("Tệp dài hơn manifest.")
            output.write(block)
            digest.update(block)
        output.flush()
        os.fsync(output.fileno())
    if count != item["bytes"]: raise TransferError("Tệp bị ngắt giữa chừng; giữ phần thô chưa hoàn tất.")
    sha = digest.hexdigest()
    blob = sha + PurePosixPath(item["path"]).suffix.lower()
    final = destination / "raw" / blob
    if final.exists():
        if final.stat().st_size != count or file_hash(final) != sha:
            raise TransferError("Blob cũ bị thay đổi; không ghi đè.")
    else:
        pending.replace(final)
    with database:
        database.execute("""insert into sources(id,path,bytes,mtime,sha256,blob,state)
                            values(?,?,?,?,?,?,'staged')
                            on conflict(id) do update set sha256=excluded.sha256,
                            blob=excluded.blob,state='staged',verified_at=null
                            where sources.state='source-mismatch'""",
                         (key, item["path"], count, item["mtime"], sha, blob))


def receive_tar(phone, items, destination, database, stop=None):
    allowed = {item["path"].lstrip("/"): item for item in items}
    # Explicit, validated paths: exec-out streams bytes without stdin/PTY quirks.
    command = [phone.adb, "-s", phone.serial, "exec-out", "tar", "-C", "/", "-cf", "-"] + list(allowed)
    proc = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    seen, paused = set(), False
    errors = bytearray()
    def drain_errors():
        for block in iter(lambda: proc.stderr.read(4096), b""):
            if len(errors) < 65536: errors.extend(block[:65536-len(errors)])
    reader = threading.Thread(target=drain_errors, daemon=True)
    reader.start()
    def expire():
        if proc.poll() is None: proc.terminate()
    timer = threading.Timer(90, expire)
    timer.daemon = True
    timer.start()
    try:
        with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
            for member in archive:
                if member.name not in allowed or member.name in seen:
                    raise TransferError("Luồng tar có thành viên ngoài allowlist hoặc bị lặp.")
                with archive.extractfile(member) if member.isfile() else _invalid_member() as content:
                    stage_member(member, content, allowed[member.name], destination, database)
                seen.add(member.name)
                if stop and stop():
                    paused = True
                    break
        if paused:
            proc.terminate()
        else:
            # Drain padding so adb can close even for many tiny files.
            for _ in iter(lambda: proc.stdout.read(65536), b""): pass
        proc.wait(timeout=20)
        reader.join(timeout=5)
        if not paused and (proc.returncode or errors or seen != set(allowed)):
            raise TransferError("Luồng copy chưa đầy đủ; giữ các tệp đã nhận để nối.")
        return paused
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        reader.join(timeout=5)
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream and not stream.closed: stream.close()


@contextmanager
def _invalid_member():
    raise TransferError("Không chép symlink hoặc thư mục từ luồng tar.")
    yield


def local_rows(database, items, destination):
    result = {}
    for item in items:
        row = database.execute("select * from sources where id=?", (source_key(item),)).fetchone()
        if row and row["state"] == "source-mismatch":
            continue
        if row:
            blob = row["blob"]
            if (blob != row["sha256"] + PurePosixPath(item["path"]).suffix.lower() or
                    len(row["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in row["sha256"])):
                raise TransferError("Nhật ký blob không hợp lệ; giữ nguyên để đối chiếu.")
            path = destination / "raw" / blob
            if not path.is_file() or path.stat().st_size != item["bytes"] or file_hash(path) != row["sha256"]:
                raise TransferError("Tệp thô cũ thiếu hoặc bị thay đổi; không ghi đè.")
            result[item["path"]] = row
    return result


def batches(phone, items, limit):
    """Stay below Windows CreateProcess limits even with long source filenames."""
    current = []
    prefix = [phone.adb, "-s", phone.serial, "exec-out", "tar", "-C", "/", "-cf", "-"]
    for item in items:
        candidate = current + [item]
        length = len(subprocess.list2cmdline(prefix + [i["path"].lstrip("/") for i in candidate]))
        if current and (len(candidate) > limit or length > 24000):
            yield current
            current = []
        current.append(item)
    if current: yield current


def transfer(phone, manifest, destination, batch_size=100, stop=None, progress=None):
    validate(manifest, phone)
    if type(batch_size) is not int or not 1 <= batch_size <= 200:
        raise TransferError("Kích thước lô phải từ 1 đến 200.")
    destination = Path(destination).resolve()
    if destination.is_relative_to(Path(__file__).resolve().parent):
        raise TransferError("Kho thô phải nằm ngoài Git.")
    phone.inspect(manifest["title"])
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("raw", "parts", "snapshots"): (destination / name).mkdir(exist_ok=True)
    with exclusive(destination):
        database = connect(destination, manifest)
        try:
            snapshot = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
            atomic_json(destination / "snapshots" / (snapshot + ".json"), manifest)
            items = manifest["files"]
            remaining = sum(item["bytes"] for item in items if not database.execute(
                "select 1 from sources where id=?", (source_key(item),)).fetchone())
            if shutil.disk_usage(destination).free < remaining + 128 * 1024**2:
                raise TransferError("Ổ đĩa chưa đủ chỗ cho toàn bộ tệp còn lại.")
            summary = dict(status="running", total=len(items), verified=0, copied=0, reused=0,
                           source_bytes=sum(item["bytes"] for item in items), verified_bytes=0)
            def report():
                atomic_json(destination / "progress.json", summary)
                if progress: progress(dict(summary))
            report()
            try:
                for batch in batches(phone, items, batch_size):
                    if stop and stop(): summary["status"] = "paused"; break
                    prior = local_rows(database, batch, destination)
                    missing = [item for item in batch if item["path"] not in prior]
                    paused = receive_tar(phone, missing, destination, database, stop) if missing else False
                    received = local_rows(database, batch, destination)
                    available = [item for item in batch if item["path"] in received]
                    source_hashes = remote_audit(phone, available)
                    mismatched = [row for path, row in received.items() if source_hashes[path] != row["sha256"]]
                    if mismatched:
                        # Retain the prior bytes and full attempt record before allowing a retry.
                        with database:
                            for row in mismatched:
                                database.execute("insert or ignore into meta values(?,?)",
                                                 ('rejected/'+row['id']+'/'+row['sha256'], json.dumps(dict(row))))
                                database.execute("update sources set state='source-mismatch' where id=?", (row['id'],))
                        raise TransferError("Hash điện thoại và tệp thô không khớp; không đánh dấu hoàn tất.")
                    with database:
                        database.executemany("update sources set state='complete',verified_at=? where id=?",
                                             [(int(time.time()), source_key(item)) for item in available])
                    summary["verified"] += len(available)
                    summary["copied"] += len(available) - len(prior)
                    summary["reused"] += len(prior)
                    summary["verified_bytes"] += sum(item["bytes"] for item in available)
                    report()
                    if paused: summary["status"] = "paused"; break
                else:
                    summary["status"] = "complete"
                report()
            except BaseException:
                summary["status"] = "interrupted"
                report()
                raise
            return summary
        finally:
            database.close()


def audit(manifest, destination):
    destination = Path(destination)
    with closing(sqlite3.connect(destination / "transfer.sqlite")) as database:
        database.row_factory = sqlite3.Row
        verified = local_rows(database, manifest["files"], destination)
        if len(verified) != len(manifest["files"]) or any(r["state"] != "complete" for r in verified.values()):
            raise TransferError("Kho thô chưa đủ tệp được xác minh.")
        blobs = {r["blob"]: r["bytes"] for r in verified.values()}
        return dict(sources=len(verified), unique_blobs=len(blobs),
                    source_bytes=sum(r["bytes"] for r in verified.values()), unique_bytes=sum(blobs.values()),
                    local_hashes_ok=True, unknown_send_times=sum(not r["sent_at"] for r in verified.values()))


if __name__ == "__main__":
    import android
    from tools.android.ui_dump import capture
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chép toàn bộ allowlist của nhánh nhóm đã xác minh.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--all", action="store_true", required=True)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    try:
        phone = android.Phone()
        phone.hierarchy = lambda: capture(phone)
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        if args.refresh: manifest = inventory(phone, manifest)
        pause_file = args.destination / "pause.request"
        started = time.monotonic()
        def emit(value): print(json.dumps(value), flush=True)
        result = transfer(phone, manifest, args.destination, args.batch_size, pause_file.exists, emit)
        if result["status"] == "complete":
            verified = audit(manifest, args.destination)
            atomic_json(args.destination / "audit.json", verified)
            emit(dict(audit=verified, seconds=round(time.monotonic()-started, 2)))
    except Exception as error:
        print(str(error) if isinstance(error, ValueError) else "Copy bị ngắt; giữ kho thô và tiến độ để nối lại.", file=sys.stderr)
        raise SystemExit(1)
