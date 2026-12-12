# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Bitwarden Organizer.
#
#   BWO_BUILD_MODE=onefile (default) -> dist/BitwardenOrganizer.exe
#   BWO_BUILD_MODE=onedir            -> dist/BitwardenOrganizer/BitwardenOrganizer.exe
#
# Build:  pyinstaller --noconfirm --clean BitwardenOrganizer.spec

import os
import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve()  # noqa: F821 - provided by PyInstaller
MODE = os.environ.get("BWO_BUILD_MODE", "onefile").lower()
NAME = "BitwardenOrganizer"

version_text = (ROOT / "app" / "version.py").read_text(encoding="utf-8")
VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', version_text).group(1)

datas = [
    (str(ROOT / "app" / "resources" / "icon.png"), "app/resources"),
    (str(ROOT / "app" / "resources" / "icon.ico"), "app/resources"),
    (str(ROOT / "app" / "resources" / "sample_vault.json"), "app/resources"),
    (str(ROOT / "app" / "resources" / "changelog.json"), "app/resources"),
]

# Qt modules that are never used - excluded to keep the binary small.
excludes = [
    "tkinter", "unittest", "pydoc_data", "test",
    "PySide6.QtNetwork", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebChannel", "PySide6.QtWebSockets", "PySide6.QtQml", "PySide6.QtQuick",
    "PySide6.QtQuickWidgets", "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
    "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtDesigner",
    "PySide6.QtHelp", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtRemoteObjects",
    "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtNfc", "PySide6.QtScxml",
    "PySide6.QtSpatialAudio", "PySide6.QtTextToSpeech", "PySide6.QtHttpServer",
]


def windows_version_info():
    if sys.platform != "win32":
        return None
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct,
        VSVersionInfo,
    )
    nums = tuple(int(x) for x in re.findall(r"\d+", VERSION)[:3]) + (0,)
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=nums, prodvers=nums, mask=0x3F, flags=0x0, OS=0x40004,
                          fileType=0x1, subtype=0x0, date=(0, 0)),
        kids=[
            StringFileInfo([StringTable("040904B0", [
                StringStruct("CompanyName", "Bitwarden Organizer"),
                StringStruct("FileDescription", "Bitwarden Organizer"),
                StringStruct("FileVersion", VERSION),
                StringStruct("InternalName", NAME),
                StringStruct("OriginalFilename", f"{NAME}.exe"),
                StringStruct("ProductName", "Bitwarden Organizer"),
                StringStruct("ProductVersion", VERSION),
            ])]),
            VarFileInfo([VarStruct("Translation", [1033, 1200])]),
        ],
    )


a = Analysis(  # noqa: F821
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=["PySide6.QtSvg", "bsdiff4"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)  # noqa: F821

common = dict(
    name=NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # GUI application: no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "app" / "resources" / "icon.ico"),
    version=windows_version_info(),
)

if MODE == "onedir":
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **common)  # noqa: F821
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=NAME)  # noqa: F821
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], runtime_tmpdir=None, **common)  # noqa: F821
