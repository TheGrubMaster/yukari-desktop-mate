"""Reproducible file lists for the Windows ZIP, combined source ZIP and publish staging."""
from pathlib import Path
import argparse
import hashlib
import re
import shlex
import shutil
import zipfile
import os

from build_arch_package import build, VERSION

ROOT=Path(__file__).resolve().parent
VERSION_NAME=VERSION.rsplit("-",1)[0]
BASE="desktop-goblin-"+VERSION_NAME
WIN="Yukari-Windows-"+VERSION_NAME
WIN_EXTRA=["windows_pet.py","build_windows.py","requirements-windows.txt","Start Yukari.cmd","Build EXE.cmd",
           "WINDOWS.md","Yukari.ico","test_portable.py"]
COMMON=["dialogue.py","dialogue.json","screen_watch.py","local_game.py","journal.py","settings.py",
        "frame_timing.py","gestures.py","map_watch.py","pet_logic.py","animation-frames.json","character.webp",
        "app-icon-256.png","ASSET-NOTICE.txt","ASSET-PROMPTS.md"]

def file_lists():
    spec=(ROOT/"PKGBUILD").read_text(encoding="utf-8")
    files=shlex.split(re.search(r"^source=\((.*)\)$",spec,re.M).group(1))
    hashes=shlex.split(re.search(r"sha256sums=\((.*?)\)",spec,re.S).group(1))
    if len(files)!=len(hashes): raise ValueError("Incomplete source checksums")
    for path,sha in zip(files,hashes):
        if "/" in path or hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=sha:
            raise ValueError("Review PKGBUILD checksum for "+path)
    windows=WIN_EXTRA+COMMON+[f for f in files if f.endswith("atlas.png")]
    sources=files+WIN_EXTRA+[".gitignore",".github/workflows/windows.yml","PKGBUILD","publish-github.sh","release.py"]
    return sorted(set(windows)),sorted(set(sources))

def archive(path,folder,files):
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for name in files: z.write(ROOT/name,folder+"/"+name)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(files)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=ROOT/"dist")
    parser.add_argument("--stage",type=Path)
    args=parser.parse_args()
    windows,sources=file_lists()
    out=args.out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    if args.stage:
        for name in sources:
            target=args.stage/name
            if (ROOT/name).is_symlink() or target.is_symlink() or not target.resolve().is_relative_to(args.stage.resolve()):
                raise ValueError("Unsafe path: "+name)
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/name,target)
            os.chmod(target,0o755 if name in ("desktop-goblin","publish-github.sh","pet.py") else 0o644)
    archive(out/(WIN+".zip"),WIN,windows)
    archive(out/(BASE+"-source.zip"),BASE,sources)
    build(out/f"desktop-goblin-{VERSION}-any.pkg.tar.zst")

if __name__=="__main__":
    main()
