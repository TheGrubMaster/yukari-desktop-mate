"""Generate a contact-sheet animation using the app's actual pose sequences."""
from io import BytesIO
from pathlib import Path
import math
import sys

import cairo
from PIL import Image
from sprite_bank import SpriteBank, frame_for


def main():
    out=Path(sys.argv[1]) if len(sys.argv)>1 else Path("yukari-activities.gif")
    bank=SpriteBank(230)
    activities=(("reading","Reading"),("tea","Tea break"),("modeling","Model building"),
                ("saluting","Salute"),("cheering","Cheering"),("yawning","Stretch & yawn"))
    frames=[]
    for i in range(28):
        t=i*.18
        surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,768,650)
        cr=cairo.Context(surface)
        cr.set_source_rgb(.075,.12,.10)
        cr.paint()
        cr.set_source_rgb(.94,.95,.9)
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(23)
        cr.move_to(16,31)
        cr.show_text("Yukari · New activities")
        for idx,(mood,name) in enumerate(activities):
            x=16+(idx%3)*250
            y=50+(idx//3)*294
            cr.set_source_rgb(.14,.23,.18)
            cr.rectangle(x,y,236,280)
            cr.fill()
            frame=bank[frame_for(mood,t)]
            cr.save()
            cr.translate(x+118,y+244)
            cr.scale(max(9,frame.width*.24),2.6)
            cr.set_source_rgba(0,0,0,.3)
            cr.arc(0,0,1,0,math.tau)
            cr.fill()
            cr.restore()
            lift=3+3*math.sin(t*7) if mood=="cheering" else 0
            cr.set_source_surface(frame.surface,x+(236-frame.width)/2,y+243-frame.height-lift)
            cr.paint()
            cr.set_source_rgb(.91,.94,.87)
            cr.set_font_size(15)
            extent=cr.text_extents(name)
            cr.move_to(x+118-extent.width/2-extent.x_bearing,y+267)
            cr.show_text(name)
        buf=BytesIO()
        surface.write_to_png(buf)
        buf.seek(0)
        with Image.open(buf) as image:
            frames.append(image.convert("RGB").quantize(colors=256))
    frames[0].save(out,save_all=True,append_images=frames[1:],duration=180,loop=0,disposal=2,optimize=True)
    print(f"Saved {out} ({out.stat().st_size} bytes)")


if __name__=="__main__":
    main()
