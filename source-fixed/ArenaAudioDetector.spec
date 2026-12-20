# -*- mode: python ; coding: utf-8 -*-
"""Reproducible local repair build; resources remain bundled and offline."""
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

HERE = Path(SPECPATH)
datas = [(str(p), ".") for p in sorted(HERE.glob("*.wav"))]
datas += [(str(HERE / name), ".") for name in ("config.json", "LICENSE", "EULA.md")]
datas += [(str(p), "env") for p in sorted((HERE / "env").glob("*.wav"))]
datas += [(str(p), "merchant_templates") for p in sorted((HERE / "merchant_templates").glob("*")) if p.is_file()]
pkg_data, pkg_binaries, pkg_hidden = collect_all("pyaudiowpatch")
a = Analysis([str(HERE / "main.py")], pathex=[str(HERE)],
             binaries=pkg_binaries, datas=datas + pkg_data,
             hiddenimports=["pyaudiowpatch", "sounddevice", "numpy"] + pkg_hidden,
             hookspath=[], hooksconfig={}, runtime_hooks=[],
             excludes=["librosa", "matplotlib", "PyQt5", "PySide2"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name="ArenaAudioDetector-Fixed", debug=False, strip=False, upx=False,
          console=False, disable_windowed_traceback=False)
