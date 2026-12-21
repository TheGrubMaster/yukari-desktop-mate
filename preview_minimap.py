"""Simulated Ground RB minimap preview, using the real run/point/return renderer."""
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import random
import sys
from unittest.mock import patch

import cairo
from PIL import Image
from dialogue import DialogueBank
from motion import Motion
from pet import DesktopPet,BUBBLE_HEIGHT
from pet_logic import PetBrain
from screen_watch import BattleMemory
from sprite_bank import SpriteBank,frame_for
from map_watch import map_box,MapMarks

def main():
    out=Path(sys.argv[1]) if len(sys.argv)>1 else Path("minimap-preview.gif")
    width,height=850,480
    pet=DesktopPet.__new__(DesktopPet)
    pet.height=180
    pet.bank=SpriteBank(pet.height)
    pet.width=max(300,pet.bank.max_width+20)
    pet.total_h=pet.bank.max_height+BUBBLE_HEIGHT+35
    pet.frame_name="idle";pet.set_frame("idle")
    pet.animator=Motion()
    pet.brain=PetBrain(x=38,now=0,rng=random.Random(3))
    pet.brain.game_pause=True;pet.brain.set_wandering(False,0)
    pet.dialogue=DialogueBank(rng=random.Random(9))
    pet.battle_memory=BattleMemory()
    pet.last_mood="idle";pet.animation_started=0.
    pet.last_rage_speech=-1000.;pet.last_screen_event=""
    pet.chatter="normal";pet.bubble="";pet.bubble_until=0.;pet.bubble_started=0.
    pet.floating_speech=True;pet.typewriter=True;pet.smooth_motion=True
    pet.next_talk=100;pet.next_question=100
    pet.workarea=SimpleNamespace(width=width,height=height)
    pet.overlay_visible=True;pet.minimap_alerts=True;pet.rb_mode="ground"
    pet.map_side="right";pet.map_size="medium";pet.bottom=12.
    pet.canvas=SimpleNamespace(queue_draw=lambda:None)
    images=[]
    step=1/16
    for i in range(208):
        t=i*step
        if i==16:
            with patch("pet.time.monotonic",return_value=t): pet.react_to_screen("map_mark",preview=True)
        with patch("pet.time.monotonic",return_value=t):
            pose=pet.brain.step(t,step,width-pet.width)
            if pet.last_mood!=pose.mood:
                pet.animation_started=t;pet.last_mood=pose.mood
            elapsed=t-pet.animation_started
            pet.set_frame(frame_for(pose.mood,elapsed))
            pet.animator.change((pet.frame_name,pet.facing()),t)
            pet.animator.update(pose,t,step,elapsed)
            layer=cairo.ImageSurface(cairo.FORMAT_ARGB32,pet.width,pet.total_h)
            pet.draw(None,cairo.Context(layer))
        scene=cairo.ImageSurface(cairo.FORMAT_ARGB32,width,height)
        cr=cairo.Context(scene)
        cr.set_source_rgb(.075,.12,.10);cr.paint()
        cr.set_source_rgb(.11,.18,.15);cr.rectangle(12,44,width-24,height-58);cr.fill()
        cr.set_source_rgb(.94,.95,.90);cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(15);cr.move_to(16,26);cr.show_text("Ground RB · simulated new minimap mark")
        x0,y0,x1,y1=map_box(width,height)
        cr.set_source_rgb(.30,.37,.27);cr.rectangle(x0,y0,x1-x0,y1-y0);cr.fill()
        cr.set_source_rgb(.45,.51,.39);cr.set_line_width(1)
        for k in range(1,6):
            xx=x0+(x1-x0)*k/6;yy=y0+(y1-y0)*k/6
            cr.move_to(xx,y0);cr.line_to(xx,y1);cr.move_to(x0,yy);cr.line_to(x1,yy)
        cr.stroke()
        cr.set_source_rgb(.44,.67,.91);cr.arc(x0+35,y1-45,4,0,6.29);cr.fill()
        cr.set_source_rgb(.89,.18,.17);cr.arc(x1-50,y0+47,5,0,6.29);cr.fill() if i>=16 else cr.new_path()
        cr.set_source_rgb(.92,.94,.87);cr.set_font_size(10);cr.move_to(x0,y0-7);cr.show_text("MINIMAP (SIMULATED)")
        cr.set_source_surface(layer,pose.x,height-pet.total_h-12)
        cr.paint()
        cr.set_source_rgb(.75,.83,.76);cr.set_font_size(13);cr.move_to(16,height-22)
        cr.show_text({"out":"Running toward the minimap","point":"Pointing at the map","return":"Returning to her original spot"}.get(pet.brain.map_phase,"Waiting for a new mark"))
        b=BytesIO();scene.write_to_png(b);b.seek(0)
        images.append(Image.open(b).convert("RGB").quantize(colors=256))
    images[0].save(out,save_all=True,append_images=images[1:],duration=round(1000*step),loop=0,disposal=2,optimize=True)
    print(out,out.stat().st_size)
if __name__=="__main__": main()
