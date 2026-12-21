"""Render a preview of the real question-and-blush interaction."""
from io import BytesIO
from pathlib import Path
import random
import sys
from unittest.mock import patch

import cairo
from PIL import Image

from dialogue import DialogueBank
from pet import DesktopPet, BUBBLE_HEIGHT
from pet_logic import PetBrain
from sprite_bank import SpriteBank, frame_for


def main():
    out=Path(sys.argv[1]) if len(sys.argv)>1 else Path("yukari-preview.gif")
    pet=DesktopPet.__new__(DesktopPet)
    pet.height=285
    pet.bank=SpriteBank(pet.height)
    pet.width=max(300,pet.bank.max_width+20)
    pet.total_h=pet.height+BUBBLE_HEIGHT+35
    pet.brain=PetBrain(now=0,rng=random.Random(1))
    pet.last_mood="idle"
    pet.dialogue=DialogueBank(rng=random.Random(2))
    pet.bubble=""
    pet.bubble_until=0
    pet.chatter="normal"
    pet.next_talk=20
    pet.next_question=30
    class Canvas:
        def queue_draw(self): pass
    pet.canvas=Canvas()
    pet.update_input_region=lambda **kwargs:None
    images=[]
    durations=[]

    def render(t,mood,elapsed,caption,duration=110):
        pet.brain.pose.mood=mood
        pet.set_frame(frame_for(mood,elapsed))
        frame=cairo.ImageSurface(cairo.FORMAT_ARGB32,pet.width,pet.total_h)
        with patch("pet.time.monotonic",return_value=t):
            pet.draw(None,cairo.Context(frame))
        width, height=534,490
        scene=cairo.ImageSurface(cairo.FORMAT_ARGB32,width,height)
        cr=cairo.Context(scene)
        cr.set_source_rgb(0.13,0.17,0.18)
        cr.paint()
        cr.set_source_rgba(0.47,0.55,0.53,0.7)
        cr.set_line_width(1)
        cr.move_to(16,height-22)
        cr.line_to(width-16,height-22)
        cr.stroke()
        cr.set_source_surface(frame,(width-pet.width)/2,height-24-pet.total_h)
        cr.paint()
        cr.set_source_rgb(0.91,0.94,0.92)
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(15)
        cr.move_to(18,25)
        cr.show_text(caption)
        stream=BytesIO()
        scene.write_to_png(stream)
        stream.seek(0)
        with Image.open(stream) as image:
            images.append(image.convert("RGB").quantize(colors=192))
        durations.append(duration)

    with patch("pet.time.monotonic",return_value=0):
        pet.say("Akiyama Yukari, reporting in! Ah, no need to be so formal.",3)
    render(0,"idle",0,"Yukari · cheerful desktop scout",1600)
    with patch("pet.time.monotonic",return_value=2):
        pet.say("Oooh! I wish I could show you my model collection.",3)
    for i in range(10):
        render(2+i*.15,"waving",i*.15,"Her favorite hobby",150)
    pet.dialogue.active=next(q for q in pet.dialogue.questions if q.prompt.startswith("Um... was my little tank explanation"))
    pet.dialogue.expires=30
    pet.brain.conversing=True
    render(4,"idle",0,"A question · pick your answer",2200)
    with patch("pet.time.monotonic",return_value=6.2):
        pet.answer_question(0)
    for i in range(32):
        t=6.2+i*.15
        pose=pet.brain.step(t,0.15,300)
        render(t,pose.mood,i*.15,"Compliment selected · bashful reaction",150)
    t=11.2
    pet.brain.step(t,0.1,300)
    with patch("pet.time.monotonic",return_value=t):
        pet.say("Ehehe... I'm glad my enthusiasm isn't too much.",3)
    render(t,"idle",0,"Back to her cheerful self",1900)
    images[0].save(out,save_all=True,append_images=images[1:],duration=durations,loop=0,disposal=2,optimize=True)
    print(f"Saved {out}: {out.stat().st_size} bytes")


if __name__=="__main__":
    main()
