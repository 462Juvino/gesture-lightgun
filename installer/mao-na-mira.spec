# PyInstaller: gera MaoNaMira.exe (Windows) / MaoNaMira (Linux), sem CMD.
from PyInstaller.utils.hooks import collect_all
datas, binaries, hidden = [], [], []
for pkg in ("mediapipe", "cv2"):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hidden += h
a = Analysis(["../gesture_lightgun/__main__.py"], pathex=[".."],
             binaries=binaries, datas=datas, hiddenimports=hidden)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="MaoNaMira",
          console=False, onefile=True)
