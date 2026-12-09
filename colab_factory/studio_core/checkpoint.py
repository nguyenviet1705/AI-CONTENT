"""Quản lý Checkpoint v2 có fingerprint theo stage, xác thực artifact/digest và một writer mỗi job."""

from __future__ import annotations

import atexit
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import threading
import time
from typing import Any, Dict, Iterable, Iterator, List, Optional
import uuid
import weakref

from .colab_env import MediaValidationError, _infer_media_kind, validate_media

SCHEMA_VERSION = 2

_PATH_LOCKS_GUARD = threading.Lock()
_PATH_LOCKS: Dict[str, threading.Lock] = {}


def _get_path_lock(path: Path) -> threading.Lock:
    key = str(path.resolve())
    with _PATH_LOCKS_GUARD:
        lock = _PATH_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _PATH_LOCKS[key] = lock
        return lock


@contextmanager
def _checkpoint_commit_lock(ckpt_path: Path, timeout_sec: float = 15.0) -> Iterator[None]:
    """Khóa commit ngắn hạn (cross-thread + cross-process trên FS cục bộ) bao trọn read-check-replace của _save()."""
    thread_lock = _get_path_lock(ckpt_path)
    if not thread_lock.acquire(timeout=timeout_sec):
        raise ConcurrentCheckpointError(
            f"Quá thời gian chờ khóa commit nội tiến trình cho '{ckpt_path.name}'."
        )
    lock_file = ckpt_path.parent / f".{ckpt_path.name}.commit.lock"
    fh = None
    os_locked = False
    try:
        ckpt_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fh = open(lock_file, "a+b")
            fh.seek(0, os.SEEK_END)
            if fh.tell() == 0:
                fh.write(b"0")
                fh.flush()
            fh.seek(0)
            if os.name == "nt":
                import msvcrt

                deadline = time.monotonic() + timeout_sec
                while True:
                    try:
                        fh.seek(0)
                        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                        os_locked = True
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            raise ConcurrentCheckpointError(
                                f"Quá thời gian chờ khóa commit OS cho '{ckpt_path.name}'."
                            )
                        time.sleep(0.01)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                os_locked = True
        except ConcurrentCheckpointError:
            raise
        except OSError:
            # Một số filesystem mạng không hỗ trợ flock; vẫn giữ thread_lock + kiểm revision nguyên tử
            os_locked = False
        yield
    finally:
        if fh is not None:
            try:
                if os_locked:
                    if os.name == "nt":
                        import msvcrt

                        fh.seek(0)
                        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl

                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                fh.close()
            except OSError:
                pass
        thread_lock.release()


class JobLockedError(RuntimeError):
    """Job đang được giữ khóa ghi bởi một phiên writer khác."""


class ConcurrentCheckpointError(RuntimeError):
    """Phát hiện file checkpoint trên đĩa đã bị phiên khác cập nhật kể từ lần đọc gần nhất."""


class StaleTranslationError(RuntimeError):
    """Video nguồn hoặc transcript ASR đã thay đổi nhưng bản dịch/lồng tiếng vẫn thuộc nguồn cũ."""


def hash_file(path: str | Path) -> str:
    """Tính SHA-256 nội dung file theo block 1 MiB (trả 'MISSING' nếu file không tồn tại)."""
    p = Path(path)
    if not p.exists() or not p.is_file():
        return "MISSING"
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_voice_spec(voice_spec: str, voice_samples_dir: Optional[Path] = None) -> str:
    """Nếu voice_spec trỏ tới file giọng mẫu clone thì trả SHA-256 file, ngược lại trả 'PRESET'."""
    if not voice_spec:
        return "PRESET"
    p = Path(voice_spec)
    if p.exists() and p.is_file():
        return hash_file(p)
    if voice_samples_dir is not None:
        cand = voice_samples_dir / voice_spec
        if cand.exists() and cand.is_file():
            return hash_file(cand)
    return "PRESET"


def compute_fingerprint(payload: Any) -> str:
    """Băm canonical SHA-256 cho payload (sort key của dict, GIỮ NGUYÊN THỨ TỰ phần tử trong list)."""
    envelope = {"fp_version": SCHEMA_VERSION, "payload": payload}
    canonical = json.dumps(envelope, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class JobWriterLock:
    """Khóa độc quyền một writer mỗi job trên filesystem cục bộ (KHÔNG dùng TTL tự thu hồi).

    Lưu ý phạm vi: Đã kiểm chứng trên filesystem cục bộ; hành vi đa phiên trên Google Drive FUSE
    chỉ công bố sau khi chạy thực nghiệm E1.
    """

    def __init__(self, job_dir: str | Path, lock_name: str = ".job.lock") -> None:
        self.job_dir = Path(job_dir)
        self.lock_path = self.job_dir / lock_name
        self.token = uuid.uuid4().hex
        self._acquired = False

    @classmethod
    def read_lock_info(cls, job_dir: str | Path, lock_name: str = ".job.lock") -> Optional[Dict[str, Any]]:
        lock_path = Path(job_dir) / lock_name
        if not lock_path.exists():
            return None
        raw = lock_path.read_text(encoding="utf-8", errors="replace").strip()
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {"raw": raw}
        except Exception:
            return {"raw": raw}

    @classmethod
    def clear_stale_lock(
        cls,
        job_dir: str | Path,
        lock_name: str = ".job.lock",
        confirm: bool = False,
    ) -> bool:
        """Gỡ khóa thủ công sau khi người dùng xác nhận phiên cũ đã dừng hẳn (KHÔNG tự thu hồi theo TTL)."""
        if not confirm:
            raise ValueError("clear_stale_lock() yêu cầu confirm=True để xác nhận gỡ khóa thủ công.")
        lock_path = Path(job_dir) / lock_name
        if not lock_path.exists():
            return False
        holder = cls.read_lock_info(job_dir, lock_name=lock_name)
        print(f"[LOCK] Đang gỡ khóa thủ công {lock_path} (holder cũ: {holder}).")
        lock_path.unlink(missing_ok=True)
        return True

    def acquire(self) -> "JobWriterLock":
        self.job_dir.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                "pid": os.getpid(),
                "host": socket.gethostname(),
                "token": self.token,
                "acquired_at": datetime.now(timezone.utc).isoformat(),
            },
            ensure_ascii=False,
        ).encode("utf-8")
        try:
            fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as exc:
            holder = ""
            try:
                holder = self.lock_path.read_text(encoding="utf-8", errors="replace").strip()
            except Exception:
                pass
            raise JobLockedError(
                f"Job '{self.job_dir.name}' đang có writer khác hoạt động ({self.lock_path.name}: {holder}). "
                f"Chỉ chạy 1 phiên mỗi job; nếu chắc chắn phiên cũ đã dừng hẳn, hãy bật FORCE_UNLOCK_JOB=True "
                f"hoặc xóa thủ công {self.lock_path}."
            ) from exc
        try:
            os.write(fd, payload)
            os.fsync(fd)
        finally:
            os.close(fd)
        self._acquired = True
        return self

    def release(self) -> None:
        if not self._acquired:
            return
        try:
            if self.lock_path.exists():
                raw = self.lock_path.read_text(encoding="utf-8", errors="replace")
                if self.token in raw:
                    self.lock_path.unlink(missing_ok=True)
        finally:
            self._acquired = False

    def __enter__(self) -> "JobWriterLock":
        return self.acquire()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


def _empty_v2_state() -> Dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "revision": 0,
        "steps": {},
        "meta": {},
        "updated_at": "",
    }


def _is_valid_shape(data: Any) -> bool:
    return (
        isinstance(data, dict)
        and isinstance(data.get("steps"), dict)
        and isinstance(data.get("meta"), dict)
    )


def _is_non_bool_nonneg_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_valid_v2_outputs(outputs: Any) -> bool:
    if not isinstance(outputs, list):
        return False
    for entry in outputs:
        if not isinstance(entry, dict):
            return False
        path_val = entry.get("path")
        sha_val = entry.get("sha256")
        size_val = entry.get("size")
        if not isinstance(path_val, str) or not path_val.strip():
            return False
        if not isinstance(sha_val, str):
            return False
        if not _is_non_bool_nonneg_int(size_val):
            return False
    return True


def _is_valid_v2_state(data: Any) -> bool:
    if not _is_valid_shape(data):
        return False
    if data.get("schema_version") != SCHEMA_VERSION:
        return False
    if not _is_non_bool_nonneg_int(data.get("revision")):
        return False
    for step_k, step_v in data["steps"].items():
        if not isinstance(step_k, str) or not isinstance(step_v, dict):
            return False
        if not _is_valid_v2_outputs(step_v.get("outputs", [])):
            return False
    return True


def _release_lock_ref(lock_ref: "weakref.ref[JobWriterLock]") -> None:
    lock = lock_ref()
    if lock is not None:
        try:
            lock.release()
        except Exception:
            pass


class JobCheckpoint:
    """Lưu trạng thái từng bước (Schema v2) với fingerprint, digest artifact và chống mất cập nhật."""

    def __init__(
        self,
        job_dir: str | Path,
        filename: str = "checkpoint.json",
        claim_writer: bool = False,
        force_unlock: bool = False,
        writer_lock: Optional[JobWriterLock] = None,
        lock_name: str = ".job.lock",
    ) -> None:
        self.job_dir = Path(job_dir)
        self.job_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.job_dir / filename
        self._lock_name = lock_name
        self._writer_lock: Optional[JobWriterLock] = writer_lock
        self._owns_writer_lock: bool = False

        if claim_writer:
            if force_unlock:
                JobWriterLock.clear_stale_lock(self.job_dir, lock_name=lock_name, confirm=True)
            lock = JobWriterLock(self.job_dir, lock_name=lock_name)
            lock.acquire()
            self._writer_lock = lock
            self._owns_writer_lock = True
            atexit.register(_release_lock_ref, weakref.ref(lock))

        self._loaded_revision: int = 0
        self.state: Dict[str, Any] = self._load()

    @property
    def has_writer_lock(self) -> bool:
        return self._writer_lock is not None and self._writer_lock._acquired

    def release_lock(self) -> None:
        """Giải phóng khóa writer của job này (an toàn khi gọi nhiều lần)."""
        if self._owns_writer_lock and self._writer_lock is not None:
            self._writer_lock.release()
            self._owns_writer_lock = False

    def __enter__(self) -> "JobCheckpoint":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release_lock()

    def _quarantine_corrupt_file(self, suffix_tag: str = "corrupt") -> Optional[Path]:
        """Di chuyển file checkpoint hỏng sang bản sao lưu .corrupt.* để đĩa sạch và không kẹt revision cũ."""
        if not self.path.exists():
            return None
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest = self.job_dir / f"{self.path.name}.{suffix_tag}.{ts}_{uuid.uuid4().hex[:6]}"
        os.replace(self.path, dest)
        return dest

    def _load(self) -> Dict[str, Any]:
        if not self.path.exists():
            self._loaded_revision = 0
            return _empty_v2_state()
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as exc:
            bak = self._quarantine_corrupt_file("corrupt")
            print(f"[CHECKPOINT] Cảnh báo file JSON hỏng ({exc}); đã cách ly -> {bak.name if bak else 'N/A'} và khởi tạo mới.")
            self._loaded_revision = 0
            return _empty_v2_state()

        if not _is_valid_shape(data):
            bak = self._quarantine_corrupt_file("corrupt")
            print(f"[CHECKPOINT] Cảnh báo cấu trúc checkpoint không hợp lệ; đã cách ly -> {bak.name if bak else 'N/A'} và khởi tạo mới.")
            self._loaded_revision = 0
            return _empty_v2_state()

        ver = data.get("schema_version")
        if ver != SCHEMA_VERSION:
            # Bảo toàn checkpoint v1 để phục hồi; các bước v1 đánh dấu needs_reverify (không tự nhận done)
            v1_backup = self.job_dir / "checkpoint.v1.backup.json"
            if not v1_backup.exists():
                shutil.copy2(self.path, v1_backup)
            print(
                f"[CHECKPOINT] Phát hiện checkpoint phiên bản cũ (v{ver or 1}). "
                f"Đã giữ bản sao tại {v1_backup.name}; mọi bước cũ cần xác thực lại theo fingerprint v2."
            )
            migrated = _empty_v2_state()
            migrated["meta"] = dict(data.get("meta", {}))
            for step_k, step_v in data.get("steps", {}).items():
                if isinstance(step_v, dict):
                    migrated["steps"][step_k] = {
                        "status": "needs_reverify",
                        "legacy_v1": True,
                        "fingerprint": None,
                        "outputs": [],
                        "info": step_v.get("info", {}),
                        "completed_at": step_v.get("completed_at", ""),
                    }
            self._loaded_revision = 0
            return migrated

        if not _is_valid_v2_state(data):
            bak = self._quarantine_corrupt_file("corrupt")
            print(
                f"[CHECKPOINT] Cảnh báo schema v2 lỗi trường nội bộ (revision âm hoặc outputs hỏng); "
                f"đã cách ly -> {bak.name if bak else 'N/A'} và khởi tạo mới."
            )
            self._loaded_revision = 0
            return _empty_v2_state()

        self._loaded_revision = int(data["revision"])
        return data

    def _read_disk_revision(self) -> Optional[int]:
        if not self.path.exists():
            return 0
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not _is_valid_shape(data) or data.get("schema_version") != SCHEMA_VERSION:
            return 0
        if not _is_valid_v2_state(data):
            return None
        return int(data["revision"])

    def _assert_writer_authorized(self) -> None:
        lock_path = self.job_dir / self._lock_name
        if not lock_path.exists():
            return
        raw = lock_path.read_text(encoding="utf-8", errors="replace")
        if self._writer_lock is None or not self._writer_lock._acquired or self._writer_lock.token not in raw:
            raise JobLockedError(
                f"Từ chối ghi checkpoint '{self.path.name}': job '{self.job_dir.name}' đang bị khóa bởi writer khác "
                f"({self._lock_name}: {raw.strip()})."
            )

    def _save(self) -> None:
        with _checkpoint_commit_lock(self.path):
            self._assert_writer_authorized()
            disk_rev = self._read_disk_revision()
            if disk_rev is not None and disk_rev != self._loaded_revision:
                raise ConcurrentCheckpointError(
                    f"Xung đột ghi checkpoint '{self.path.name}': bản trên đĩa có revision={disk_rev}, "
                    f"khác với snapshot phiên này (revision={self._loaded_revision}). "
                    f"Hủy ghi để bảo toàn cập nhật từ phiên kia."
                )
            next_rev = self._loaded_revision + 1
            self.state["schema_version"] = SCHEMA_VERSION
            self.state["revision"] = next_rev
            self.state["updated_at"] = datetime.now(timezone.utc).isoformat()

            tmp = self.job_dir / f".{self.path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self.state, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.path)
                self._loaded_revision = next_rev
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise

    def _rel_path_str(self, fpath: str | Path) -> str:
        p = Path(fpath)
        try:
            return p.resolve().relative_to(self.job_dir.resolve()).as_posix()
        except ValueError:
            return str(p.resolve())

    def _resolve_recorded_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else (self.job_dir / p)

    def get_step_fingerprint(self, step_name: str) -> Optional[str]:
        step = self.state.get("steps", {}).get(step_name)
        if isinstance(step, dict) and step.get("status") == "done":
            return step.get("fingerprint")
        return None

    def is_done(
        self,
        step_name: str,
        verify_files: Optional[Iterable[str | Path]] = None,
        fingerprint: Optional[str] = None,
    ) -> bool:
        """Trả về True chỉ khi status=='done', khớp fingerprint, đủ outputs, đúng digest SHA-256 và hợp lệ media."""
        step = self.state.get("steps", {}).get(step_name)
        if not isinstance(step, dict) or step.get("status") != "done":
            return False

        recorded_fp = step.get("fingerprint")
        if fingerprint is not None and recorded_fp != fingerprint:
            print(f"[CHECKPOINT] Cache miss '{step_name}': đầu vào hoặc cấu hình đã thay đổi.")
            return False

        recorded_outputs = step.get("outputs")
        if not isinstance(recorded_outputs, list):
            return False

        recorded_map: Dict[str, Dict[str, Any]] = {}
        for entry in recorded_outputs:
            if not isinstance(entry, dict):
                return False
            path_val = entry.get("path")
            sha_val = entry.get("sha256")
            size_val = entry.get("size")
            if not isinstance(path_val, str) or not path_val.strip() or not isinstance(sha_val, str):
                return False
            if not _is_non_bool_nonneg_int(size_val):
                return False
            p = self._resolve_recorded_path(path_val)
            if not p.exists() or not p.is_file():
                print(f"[CHECKPOINT] Cache miss '{step_name}': thiếu artifact '{path_val}'.")
                return False
            actual_size = p.stat().st_size
            if actual_size != size_val:
                print(f"[CHECKPOINT] Cache miss '{step_name}': thay đổi kích thước '{path_val}'.")
                return False
            actual_sha = hash_file(p)
            if actual_sha != sha_val:
                print(f"[CHECKPOINT] Cache miss '{step_name}': thay đổi nội dung (SHA-256) '{path_val}'.")
                return False
            try:
                validate_media(p, kind=entry.get("kind", "auto"))
            except MediaValidationError as exc:
                print(f"[CHECKPOINT] Cache miss '{step_name}': artifact không đạt hợp đồng media ({exc}).")
                return False
            recorded_map[str(p.resolve())] = entry

        if verify_files is not None:
            for fpath in verify_files:
                p = Path(fpath)
                if not p.is_absolute():
                    p = self.job_dir / p
                resolved = str(p.resolve())
                if resolved not in recorded_map:
                    print(f"[CHECKPOINT] Cache miss '{step_name}': thiếu file yêu cầu '{p.name}' trong record.")
                    return False

        return True

    def mark_done(
        self,
        step_name: str,
        outputs: Optional[List[str | Path]] = None,
        info: Optional[dict] = None,
        fingerprint: Optional[str] = None,
    ) -> None:
        """Xác thực toàn bộ artifact đầu ra, ghi SHA-256 digest & fingerprint rồi lưu nguyên tử."""
        records: List[Dict[str, Any]] = []
        for fpath in (outputs or []):
            p = Path(fpath)
            if not p.is_absolute():
                p = self.job_dir / p
            kind = _infer_media_kind(p)
            validate_media(p, kind=kind)
            records.append(
                {
                    "path": self._rel_path_str(p),
                    "kind": kind,
                    "size": p.stat().st_size,
                    "sha256": hash_file(p),
                }
            )

        self.state.setdefault("steps", {})[step_name] = {
            "status": "done",
            "fingerprint": fingerprint,
            "outputs": records,
            "info": info or {},
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save()
        fp_tag = f" [fp={fingerprint[:10]}]" if fingerprint else ""
        print(f"[CHECKPOINT] ✓ Hoàn tất & đã lưu bước '{step_name}'{fp_tag} -> {self.path.name}")

    def set_meta(self, key: str, value: Any) -> None:
        self.state.setdefault("meta", {})[key] = value
        self._save()

    def get_meta(self, key: str, default: Any = None) -> Any:
        return self.state.get("meta", {}).get(key, default)

    def reset_step(self, step_name: str) -> None:
        if step_name in self.state.get("steps", {}):
            del self.state["steps"][step_name]
            self._save()
            print(f"[CHECKPOINT] Đã reset bước '{step_name}' để chạy lại.")

    def summary(self) -> None:
        print(f"=== TRẠNG THÁI JOB: {self.job_dir.name} (schema v{self.state.get('schema_version', 1)}) ===")
        steps = self.state.get("steps", {})
        if not steps:
            print("  (Chưa có bước nào hoàn tất)")
            return
        for k, v in steps.items():
            if not isinstance(v, dict):
                continue
            ok = self.is_done(k)
            mark = "✓" if ok else "!"
            print(f"  [{mark}] {k}: {v.get('status')} ({str(v.get('completed_at', ''))[:19]})")
