# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置。

用法：
    uv run python scripts/build_exe.py            # 生成 dist/LedgerLite/（推荐，启动快）
    uv run python scripts/build_exe.py --onefile  # 生成单文件 dist/LedgerLite.exe

设计要点：
- 只把「只读资源」打进包里（schema.sql、图标）；用户数据永远写在 exe 同级目录，
  见 src/config.py 的 frozen 分支，保证绿色版/便携。
- 排除 tkinter / PyQt5 / pytest 等无用大件，减小体积。
"""

import os
from pathlib import Path

ROOT = Path(SPECPATH).resolve()  # noqa: F821 - PyInstaller 注入
ONEFILE = os.environ.get("LEDGERLITE_ONEFILE", "0") == "1"
ICON = ROOT / "assets" / "app.ico"

datas = [
    (str(ROOT / "src" / "db" / "schema.sql"), "src/db"),
]
if ICON.exists():
    datas.append((str(ICON), "assets"))

a = Analysis(  # noqa: F821
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "matplotlib.backends.backend_qtagg",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "PyQt5",
        "PySide2",
        "PySide6",
        "pytest",
        "IPython",
        "notebook",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)  # noqa: F821

exe_kwargs = dict(
    name="LedgerLite",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # 窗口程序；自检结果写入 logs/selftest.log
    icon=str(ICON) if ICON.exists() else None,
)

if ONEFILE:
    exe = EXE(  # noqa: F821
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        runtime_tmpdir=None,
        **exe_kwargs,
    )
else:
    exe = EXE(  # noqa: F821
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        **exe_kwargs,
    )
    coll = COLLECT(  # noqa: F821
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="LedgerLite",
    )
