# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build spec for the standalone app.

    pyinstaller planner.spec --noconfirm
    -> dist/<APP_NAME>/<APP_NAME>.exe   (onefile)

Data files (Конечная таблица.xlsm, data/, config.json, output/) live NEXT to
the exe, not inside it — see app/config.py. Only templates/ and static/ are
bundled (they are the immutable UI).
"""
import os

from PyInstaller.utils.hooks import collect_submodules

APP_NAME = "planner"
ROOT = os.getcwd()

hiddenimports = []
for _mod in ("uvicorn", "multipart", "python_multipart", "openpyxl",
             "starlette", "fastapi", "pydantic", "app"):
    try:
        hiddenimports += collect_submodules(_mod)
    except Exception:
        pass

datas = [
    (os.path.join(ROOT, "templates"), "templates"),
    (os.path.join(ROOT, "static"), "static"),
]

a = Analysis(
    [os.path.join(ROOT, "run.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=APP_NAME,
    debug=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
)
