"""Frame atlas loader and deterministic frame timing for the pet."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import cairo
from PIL import Image

ROOT = Path(__file__).resolve().parent
ASSET = ROOT / "character.webp"
ATLAS = ROOT / "animation-atlas.png"
MANIFEST = ROOT / "animation-frames.json"


@dataclass
class Frame:
    surface: cairo.ImageSurface
    rows: list

    @property
    def width(self):
        return self.surface.get_width()

    @property
    def height(self):
        return self.surface.get_height()


def frame_from_image(source, height):
    source = source.convert("RGBA")
    # Ignore tiny near-transparent stray pixels when computing crop bounds.
    bounds = source.getchannel("A").point(lambda p: 255 if p >= 30 else 0).getbbox()
    if not bounds:
        raise ValueError("Sprite frame has no visible pixels.")
    source = source.crop(bounds)
    width = max(1, round(source.width * height / source.height))
    source = source.resize((width, height), Image.Resampling.LANCZOS)
    red, green, blue, alpha_pm = source.convert("RGBa").split()
    channels = (blue, green, red, alpha_pm) if sys.byteorder == "little" else (alpha_pm, red, green, blue)
    pixels = bytearray(Image.merge("RGBA", channels).tobytes())
    surface = cairo.ImageSurface.create_for_data(pixels, cairo.FORMAT_ARGB32, width, height, width * 4)
    rows = []
    alpha = source.getchannel("A").point(lambda p: 255 if p >= 38 else 0)
    for y in range(height):
        bounds = alpha.crop((0, y, width, y+1)).getbbox()
        if bounds:
            rows.append((y, bounds[0], bounds[2]))
    return Frame(surface, rows)


class SpriteBank:
    def __init__(self, height):
        with Image.open(ASSET) as source:
            self.frames = {"idle": frame_from_image(source, height)}
        with MANIFEST.open(encoding="utf-8") as file:
            manifest = json.load(file)
        # Decode and release one sheet at a time (lower peak memory).
        groups={}
        for name,info in manifest.items():
            groups.setdefault(info.get("atlas",ATLAS.name),[]).append((name,info))
        for filename,items in groups.items():
            with Image.open(ROOT / filename) as source:
                sheet=source.convert("RGBA")
                for name,info in items:
                    target_height=max(1,round(height*info.get("height_scale",1.0)))
                    self.frames[name]=frame_from_image(sheet.crop(tuple(info["rect"])),target_height)
                sheet.close()
        self.max_width = max(f.width for f in self.frames.values())
        self.max_height = max(f.height for f in self.frames.values())

    def __getitem__(self, name):
        return self.frames[name]


from frame_timing import SEQUENCES, CHOREOGRAPHIES, frame_for
