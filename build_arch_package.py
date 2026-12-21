"""Create and validate an unsigned architecture-independent ALPM package.

All files are data or Python source, so no cross-compiled binaries are needed.
This writer implements the documented PKGINFO v2 metadata and root-owned tar
file layout. It does NOT run pacman, install files or require root.
"""
import gzip
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT=Path(__file__).resolve().parent
VERSION="0.16.0-1"
PKGNAME="desktop-goblin"
DEPS=("gtk3","gtk-layer-shell","python","python-gobject","python-cairo","python-pillow","tesseract","tesseract-data-eng","grim","xorg-xprop","xorg-xwininfo",'pipewire','xdg-desktop-portal','gstreamer','gst-plugins-base','gst-plugin-pipewire')
APP_FILES=("pet.py","pet_logic.py","sprite_bank.py","frame_timing.py","dialogue.py","settings.py","control_panel.py","motion.py","journal.py","screen_watch.py","portal_watch.py","local_game.py","map_watch.py","gestures.py",
           "dialogue.json","character.webp","animation-atlas.png","rage-atlas.png","blush-atlas.png","hobby-atlas.png","expression-atlas.png","social-atlas.png","scout-atlas.png","snack-jump-atlas.png","mood-atlas.png","point-atlas.png","field-atlas.png","mood-v15-atlas.png",
           "animation-frames.json")
FILES={f"usr/lib/desktop-goblin/{name}":(name,0o644) for name in APP_FILES}
FILES.update({
    "usr/bin/desktop-goblin":("desktop-goblin",0o755),
    "usr/share/applications/io.github.desktopgoblin.Yukari.desktop":("desktop-goblin.desktop",0o644),
    "usr/share/icons/hicolor/48x48/apps/desktop-goblin.png":("app-icon-48.png",0o644),
    "usr/share/icons/hicolor/256x256/apps/desktop-goblin.png":("app-icon-256.png",0o644),
    "usr/share/icons/hicolor/512x512/apps/desktop-goblin.png":("app-icon-512.png",0o644),
    "usr/share/doc/desktop-goblin/README.md":("README.md",0o644),
    "usr/share/doc/desktop-goblin/ASSET-PROMPTS.md":("ASSET-PROMPTS.md",0o644),
    "usr/share/licenses/desktop-goblin/ASSET-NOTICE.txt":("ASSET-NOTICE.txt",0o644),
})


def metadata(epoch,size):
    values=[
        f"pkgname = {PKGNAME}",f"pkgbase = {PKGNAME}","xdata = pkgtype=pkg",
        f"pkgver = {VERSION}","pkgdesc = Yukari animated desktop companion and native control panel",
        "url = ",f"builddate = {epoch}","packager = Local unsigned fan-project build",
        f"size = {size}","arch = any","license = custom",
    ]+[f"depend = {dependency}" for dependency in DEPS]+["optdepend = tesseract-data-pol: Polish HUD recognition", "optdepend = xdg-desktop-portal-kde: KDE Plasma window sharing backend", "optdepend = xdg-desktop-portal-gnome: GNOME window sharing backend"]
    return ("\n".join(values)+"\n").encode()


def add_bytes(tar,name,data,mode,epoch,directory=False):
    item=tarfile.TarInfo(name)
    item.uid=item.gid=0
    item.uname=item.gname="root"
    item.mode=mode
    item.mtime=epoch
    if directory:
        item.type=tarfile.DIRTYPE
        item.size=0
        tar.addfile(item)
    else:
        item.size=len(data)
        tar.addfile(item,io.BytesIO(data))


def build(out):
    epoch=int(os.environ.get("SOURCE_DATE_EPOCH",int(time.time())))
    entries={target:((ROOT/source).read_bytes(),mode) for target,(source,mode) in FILES.items()}
    parents=sorted({str(parent) for target in entries for parent in PurePosixPath(target).parents if str(parent)!="."})
    pkginfo=metadata(epoch,sum(len(data) for data,_ in entries.values()))
    mtree=["#mtree","/set uid=0 gid=0 type=file mode=644"]
    for path in parents:
        mtree.append(f"./{path} type=dir mode=755 time={epoch}.0")
    for path,(data,mode) in sorted({".PKGINFO":(pkginfo,0o644),**entries}.items()):
        mtree.append(f"./{path} type=file mode={mode:o} size={len(data)} time={epoch}.0 md5digest={hashlib.md5(data).hexdigest()} sha256digest={hashlib.sha256(data).hexdigest()}")
    mtree_bytes=gzip.compress(("\n".join(mtree)+"\n").encode(),mtime=0)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        archive=Path(tmp)/"package.tar"
        with tarfile.open(archive,"w",format=tarfile.PAX_FORMAT) as tar:
            add_bytes(tar,".PKGINFO",pkginfo,0o644,epoch)
            add_bytes(tar,".MTREE",mtree_bytes,0o644,epoch)
            for path in sorted(set(parents)|set(entries)):
                if path in entries:
                    data,mode=entries[path]
                    add_bytes(tar,path,data,mode,epoch)
                else:
                    add_bytes(tar,path,b"",0o755,epoch,directory=True)
        subprocess.run(["zstd","-q","-19","-f",str(archive),"-o",str(out)],check=True)
    verify(out)
    print(f"Built {out} ({out.stat().st_size} bytes)")


def verify(out):
    subprocess.run(["zstd","-q","-t",str(out)],check=True)
    raw=subprocess.check_output(["zstd","-q","-dc",str(out)])
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as tar:
        members=tar.getmembers()
        assert members[0].name==".PKGINFO"
        assert members[1].name==".MTREE"
        assert all(m.uid==m.gid==0 for m in members)
        assert all(not m.name.startswith("/") and ".." not in PurePosixPath(m.name).parts for m in members)
        assert all(m.isfile() or m.isdir() for m in members)
        actual={m.name for m in members if m.isfile()}
        assert actual==set(FILES)|{".PKGINFO",".MTREE"}
        info=tar.extractfile(".PKGINFO").read().decode()
        assert f"pkgname = {PKGNAME}\n" in info and f"pkgver = {VERSION}\n" in info
        assert "arch = any\n" in info and "xdata = pkgtype=pkg\n" in info
        for target,(source,mode) in FILES.items():
            assert tar.getmember(target).mode==mode
            assert tar.extractfile(target).read()==(ROOT/source).read_bytes()
        assert b"./usr/bin/desktop-goblin" in gzip.decompress(tar.extractfile(".MTREE").read())


if __name__=="__main__":
    path=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT/f"{PKGNAME}-{VERSION}-any.pkg.tar.zst"
    build(path)
