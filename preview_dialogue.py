"""Headlessly render a GIF showing the real question and rage drawing code."""
from io import BytesIO
from pathlib import Path
import random
import sys
from unittest.mock import patch

import cairo
from PIL import Image

from dialogue import Choice, DialogueBank, Question
from pet import DesktopPet, BUBBLE_HEIGHT
from pet_logic import PetBrain
from sprite_bank import SpriteBank, frame_for


def main():
    out=Path(sys.argv[1]) if len(sys.argv)>1 else Path("dialogue-preview.gif")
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

    pet.dialogue.active=Question("Can I sit down for a while?",(Choice("Of course!","Ahh, thank you.","sit"),Choice("Let's keep walking","All right, onward!","wander_on")))
    pet.dialogue.expires=25
    pet.brain.conversing=True
    render(0,"idle",0,"Conversation · click either answer",1900)
    with patch("pet.time.monotonic",return_value=2):
        pet.answer_question(0)
    render(2,"sitting",0,"Answer selected · she sits down",1800)
    pet.brain.sit(False,4)
    for i in range(5):
        t=4.0+i*0.45
        reaction=pet.brain.poke(t)
        if reaction!="rage":
            with patch("pet.time.monotonic",return_value=t):
                pet.speak("click")
            render(t,"waving",0,f"Rapid pokes · {i+1}/5",400)
        else:
            with patch("pet.time.monotonic",return_value=t):
                pet.say("HEY! I'm not a button!",5)
            rage_at=t
    for i in range(30):
        t=rage_at+i*0.12
        pet.brain.step(t,0.12,300)
        render(t,"rage",i*0.12,"Tantrum · stop poking for 5 seconds",120)
    t=rage_at+5.1
    pet.brain.step(t,0.1,300)
    with patch("pet.time.monotonic",return_value=t):
        pet.speak("calm")
    render(t,"idle",0,"Cooldown · friends again",1700)
    images[0].save(out,save_all=True,append_images=images[1:],duration=durations,loop=0,disposal=2,optimize=True)
    print(f"Saved {out}: {out.stat().st_size} bytes")


if __name__=="__main__":
    main()
