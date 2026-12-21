"""Render a short GIF of the installed animation system without a desktop."""
import io
import math
import sys
import time
from pathlib import Path
from unittest.mock import patch

import cairo
from PIL import Image

from pet import DesktopPet
from pet_logic import PetBrain
from sprite_bank import SpriteBank, frame_for


def main():
    out = Path(sys.argv[1]) if len(sys.argv)>1 else Path("animation-preview.gif")
    height = 265
    pet = DesktopPet.__new__(DesktopPet)
    pet.height=height
    pet.bank=SpriteBank(height)
    pet.width=max(220,pet.bank.max_width+16)
    pet.total_h=pet.bank.max_height+95
    pet.brain=PetBrain(now=0)
    pet.bubble=""
    pet.bubble_until=0
    frames=[]
    times=[]
    width=520
    view_height=390
    sections=(
        ("walking","Walk · four frames",24),
        ("waving","Wave hello",20),
        ("idle","Idle and blink",20),
        ("sitting","Sit and breathe",15),
        ("sleeping","Nap",20),
    )
    now=0.0
    for mood,label,count in sections:
        for i in range(count):
            elapsed=i*0.10 if mood!="idle" else (2.15+i*0.10)
            pet.brain.pose.mood=mood
            pet.brain.pose.face=1
            pet.brain.pose.lift=(2+2*math.sin(elapsed*10) if mood=="walking" else 0)
            pet.set_frame(frame_for(mood,elapsed))
            surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,pet.width,pet.total_h)
            with patch("pet.time.monotonic",return_value=now):
                pet.draw(None,cairo.Context(surface))
            canvas=cairo.ImageSurface(cairo.FORMAT_ARGB32,width,view_height)
            cr=cairo.Context(canvas)
            cr.set_source_rgb(0.13,0.17,0.18)
            cr.paint()
            cr.set_source_rgba(0.37,0.47,0.46,0.65)
            cr.set_line_width(1)
            cr.move_to(16,view_height-28)
            cr.line_to(width-16,view_height-28)
            cr.stroke()
            x=(width-pet.width)/2
            if mood=="walking":
                x=12+(width-pet.width-24)*i/(count-1)
            cr.set_source_surface(surface,x,view_height-30-pet.total_h)
            cr.paint()
            cr.set_source_rgb(0.88,0.92,0.91)
            cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(15)
            cr.move_to(18,25)
            cr.show_text(label)
            memory=io.BytesIO()
            canvas.write_to_png(memory)
            memory.seek(0)
            with Image.open(memory) as image:
                frames.append(image.convert("RGB").quantize(colors=192))
            times.append(100)
            now+=0.1
    frames[0].save(out,save_all=True,append_images=frames[1:],duration=times,
                   loop=0,optimize=True,disposal=2)
    print(f"Preview: {out} ({out.stat().st_size} bytes)")


if __name__=="__main__":
    main()
