"""Run on Windows with Pillow and PyInstaller installed."""
from pathlib import Path
import subprocess
import sys
import os

ROOT=Path(__file__).resolve().parent

def build():
    if sys.platform!="win32":
        raise SystemExit("Build on Windows, or run the Windows build workflow in GitHub Actions.")
    os.chdir(ROOT)
    from PyInstaller.__main__ import run
    assets=["dialogue.json","animation-frames.json","character.webp","app-icon-256.png","ASSET-NOTICE.txt"]
    assets+=[p.name for p in sorted(ROOT.glob("*atlas.png"))]
    run(["--noconfirm","--clean","--onefile","--windowed","--name=Yukari","--icon=Yukari.ico",
         *("--add-data="+p+":." for p in assets),"windows_pet.py"])
    app=ROOT/"dist"/"Yukari.exe"
    subprocess.run([str(app),"--self-test"],timeout=60,check=True)
    subprocess.run([str(app),"--smoke-test"],timeout=60,check=True)

if __name__=="__main__":
    build()
