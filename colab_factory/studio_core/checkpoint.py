"""Quản lý Checkpoint lưu ra Google Drive giúp Colab Free rớt mạng vẫn chạy tiếp mượt mà."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class JobCheckpoint:
    """Lưu trạng thái từng bước của 1 tập/video dưới dạng JSON ghi atomic."""

    def __init__(self, job_dir: str | Path, filename: str = "checkpoint.json") -> None:
        self.job_dir = Path(job_dir)
        self.job_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.job_dir / filename
        self.state: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        if self.path.exists():
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
            except Exception as exc:
                print(f"[CHECKPOINT] Cảnh báo file cũ lỗi ({exc}), khởi tạo lại state mới.")
        return {"steps": {}, "meta": {}, "updated_at": ""}

    def _save(self) -> None:
        self.state["updated_at"] = datetime.now(timezone.utc).isoformat()
        tmp = self.path.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def is_done(self, step_name: str, verify_files: Optional[list[str | Path]] = None) -> bool:
        """Trả về True chỉ khi bước đã xong VÀ toàn bộ file output vẫn còn trên Drive."""
        step = self.state.get("steps", {}).get(step_name)
        if not step or step.get("status") != "done":
            return False
        files_to_check = verify_files if verify_files is not None else step.get("outputs", [])
        for fpath in files_to_check:
            p = Path(fpath)
            if not p.is_absolute():
                p = self.job_dir / p
            if not p.exists() or p.stat().st_size == 0:
                return False
        return True

    def mark_done(self, step_name: str, outputs: Optional[list[str | Path]] = None, info: Optional[dict] = None) -> None:
        rel_outputs = []
        for fpath in (outputs or []):
            p = Path(fpath)
            try:
                rel_outputs.append(str(p.relative_to(self.job_dir)))
            except ValueError:
                rel_outputs.append(str(p))
        self.state.setdefault("steps", {})[step_name] = {
            "status": "done",
            "outputs": rel_outputs,
            "info": info or {},
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save()
        print(f"[CHECKPOINT] ✓ Hoàn tất & đã lưu bước '{step_name}' -> {self.path.name}")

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
        print(f"=== TRẠNG THÁI JOB: {self.job_dir.name} ===")
        steps = self.state.get("steps", {})
        if not steps:
            print("  (Chưa có bước nào hoàn tất)")
            return
        for k, v in steps.items():
            ok = self.is_done(k)
            mark = "✓" if ok else "!"
            print(f"  [{mark}] {k}: {v.get('status')} ({v.get('completed_at', '')[:19]})")
