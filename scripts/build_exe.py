"""一键打包 Windows exe。

用法::

    uv run python scripts/build_exe.py             # 目录版 dist/LedgerLite/LedgerLite.exe
    uv run python scripts/build_exe.py --onefile   # 单文件 dist/LedgerLite.exe
    uv run python scripts/build_exe.py --no-clean  # 复用上次构建缓存（更快）

打包完成后可直接运行自检：
    dist\\LedgerLite\\LedgerLite.exe --selftest
结果同时写入 exe 同级目录的 logs/selftest.log。
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "ledgerlite.spec"
ICON = ROOT / "assets" / "app.ico"


def ensure_icon() -> None:
    if ICON.exists():
        return
    print("[1/3] 图标不存在，正在生成 …")
    subprocess.run([sys.executable, str(ROOT / "tools" / "make_icon.py")], cwd=ROOT, check=True)


def build(onefile: bool, clean: bool) -> Path:
    env = os.environ.copy()
    env["LEDGERLITE_ONEFILE"] = "1" if onefile else "0"
    command = [sys.executable, "-m", "PyInstaller", str(SPEC), "--noconfirm"]
    if clean:
        command.append("--clean")

    print(f"[2/3] 开始打包（{'单文件' if onefile else '目录'}模式）…")
    started = time.time()
    subprocess.run(command, cwd=ROOT, env=env, check=True)
    print(f"      PyInstaller 完成，用时 {time.time() - started:.1f}s")

    target = (
        ROOT / "dist" / "LedgerLite.exe"
        if onefile
        else ROOT / "dist" / "LedgerLite" / "LedgerLite.exe"
    )
    if not target.exists():
        raise SystemExit(f"打包失败：找不到 {target}")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="打包轻账本为 Windows exe")
    parser.add_argument("--onefile", action="store_true", help="打包成单个 exe（启动稍慢）")
    parser.add_argument("--no-clean", action="store_true", help="不清理 build 缓存")
    args = parser.parse_args()

    ensure_icon()
    target = build(args.onefile, clean=not args.no_clean)

    size_mb = target.stat().st_size / 1024 / 1024
    print("[3/3] 打包完成")
    print(f"      输出：{target}（{size_mb:.1f} MB）")
    print(f"      自检：\"{target}\" --selftest")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
