# -*- mode: python ; coding: utf-8 -*-
"""Windows single-file release; resources remain bundled and offline."""
from pathlib import Path
from runpy import run_path
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
    StringTable, VarFileInfo, VarStruct, VSVersionInfo)
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).parent
HERE = ROOT / "arena_audio_detector"
version = run_path(str(HERE / "__init__.py"))["__version__"]
icon = ROOT / "build" / "arena_audio.ico"
icon.parent.mkdir(exist_ok=True)
run_path(str(HERE / "appearance.py"))["artwork"]("wave", 256, "white").save(icon, sizes=[
    (n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
numeric_version = tuple(map(int, version.split("."))) + (0,)
metadata = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numeric_version, prodvers=numeric_version, fileType=1),
    kids=[StringFileInfo([StringTable("040904B0", [
        StringStruct("ProductName", "ArenaAudioDetector"),
        StringStruct("FileDescription", "Arena Audio Detector"),
        StringStruct("ProductVersion", version),
        StringStruct("FileVersion", version),
    ])]), VarFileInfo([VarStruct("Translation", [1033, 1200])])],
)
datas = [(str(ROOT / name), ".") for name in ("LICENSE", "EULA.md")]
datas += [(str(HERE / "config.json"), "."), (str(ROOT / "docs" / "third_party_notices.md"), ".")]
datas += [(str(p), "merchant_templates") for p in sorted((HERE / "merchant_templates").glob("*")) if p.is_file()]
pkg_data, pkg_binaries, pkg_hidden = collect_all("pyaudiowpatch")
a = Analysis([str(HERE / "__main__.py")], pathex=[str(ROOT)],
             binaries=pkg_binaries, datas=datas + pkg_data,
             hiddenimports=["pyaudiowpatch", "sounddevice", "numpy"] + pkg_hidden,
             hookspath=[], hooksconfig={}, runtime_hooks=[],
             excludes=["librosa", "matplotlib", "PyQt5", "PySide2"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name=f"ArenaAudioDetector_v{version}_windows_x64", version=metadata, icon=str(icon), debug=False, strip=False, upx=False,
          console=False, disable_windowed_traceback=False)
