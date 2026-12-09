"""One-command CPU regression test runner for colab_factory (Windows, Linux, Colab)."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
FACTORY_ROOT = TESTS_DIR.parent

# Auto-detect WinGet FFmpeg on Windows if missing from PATH
_WINGET_LINKS = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links"
if not shutil.which("ffmpeg") and (_WINGET_LINKS / "ffmpeg.exe").exists():
    os.environ["PATH"] = f"{_WINGET_LINKS}{os.pathsep}{os.environ.get('PATH', '')}"


def main() -> int:
    ff = shutil.which("ffmpeg")
    fp = shutil.which("ffprobe")
    ff_ver = "MISSING"
    if ff:
        ff_ver = subprocess.run([ff, "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    print("=== AI CONTENT STUDIO — CPU REGRESSION RUNNER ===")
    print(f"Python  : {platform.python_version()} ({sys.executable})")
    print(f"Platform: {platform.platform()}")
    print(f"FFmpeg  : {ff_ver}")
    print(f"ffprobe : {fp or 'MISSING'}")
    print(f"Tests   : {TESTS_DIR}")
    print("=" * 50)

    extra_args = sys.argv[1:]
    has_target = any(not a.startswith("-") for a in extra_args)
    targets = [] if has_target else [str(TESTS_DIR)]
    cmd = [sys.executable, "-B", "-m", "pytest", "-v", "--tb=short", *targets, *extra_args]
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{FACTORY_ROOT}{os.pathsep}{TESTS_DIR}{os.pathsep}{env.get('PYTHONPATH', '')}"
    proc = subprocess.run(cmd, env=env)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
