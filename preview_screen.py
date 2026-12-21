"""Render a simulated HUD reaction demo with the actual pet renderer."""
from io import BytesIO
from pathlib import Path
import random
import sys
from unittest.mock import patch

import cairo
from PIL import Image

from dialogue import DialogueBank
from motion import Motion
from pet import DesktopPet, BUBBLE_HEIGHT
from pet_logic import PetBrain
from gestures import HeadpatGesture
from screen_watch import detect_events
from sprite_bank import SpriteBank, frame_for


def main():
    out=Path(sys.argv[1]) if len(sys.argv)>1 else Path("yukari-screen-preview.gif")
    pet=DesktopPet.__new__(DesktopPet)
    pet.height=270
    pet.bank=SpriteBank(pet.height)
    pet.width=max(300,pet.bank.max_width+20)
    pet.total_h=pet.height+BUBBLE_HEIGHT+35
    pet.frame_name="idle"
    pet.set_frame("idle")
    pet.animator=Motion()
    pet.brain=PetBrain(now=0,rng=random.Random(1))
    pet.brain.set_wandering(False,0)
    pet.dialogue=DialogueBank(rng=random.Random(2))
    pet.last_mood="idle"
    pet.animation_started=0.
    pet.last_rage_speech=-1000.
    pet.last_screen_event=""
    pet.chatter="normal"
    pet.bubble=""
    pet.bubble_until=0
    pet.bubble_started=0
    pet.floating_speech=True
    pet.typewriter=True
    pet.smooth_motion=True
    pet.next_talk=100
    pet.next_question=100
    class Canvas:
        def queue_draw(self): pass
    pet.canvas=Canvas()
    pet.update_input_region=lambda **kwargs:None
    images=[]
    step=.05 # 20 FPS GIF; the native renderer targets ~60 FPS.
    t=0.

    def render(title):
        with patch("pet.time.monotonic",return_value=t):
            pet.brain.conversing=pet.active_question() is not None
            pose=pet.brain.step(t,step,300)
            if pose.mood!=pet.last_mood:
                pet.animation_started=t
                pet.last_mood=pose.mood
            elapsed=t-pet.animation_started
            pet.set_frame(frame_for(pose.mood,elapsed))
            pet.animator.change((pet.frame_name,pet.facing()),t)
            pet.animator.update(pose,t,step,elapsed)
            surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,pet.width,pet.total_h)
            pet.draw(None,cairo.Context(surface))
        width,height=390,pet.total_h+54
        scene=cairo.ImageSurface(cairo.FORMAT_ARGB32,width,height)
        cr=cairo.Context(scene)
        cr.set_source_rgb(.075,.12,.10)
        cr.paint()
        cr.set_source_rgb(.14,.23,.18)
        cr.rectangle(14,39,width-28,height-52)
        cr.fill()
        cr.set_source_rgb(.94,.95,.9)
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(15)
        cr.move_to(15,25)
        cr.show_text(title)
        cr.set_source_surface(surface,(width-pet.width)/2,height-pet.total_h-18)
        cr.paint()
        b=BytesIO();scene.write_to_png(b);b.seek(0)
        with Image.open(b) as image:
            images.append(image.convert("RGB").quantize(colors=256))

    def stage(title,duration,action=None):
        nonlocal t
        if action:
            with patch("pet.time.monotonic",return_value=t):
                action()
        for _ in range(round(duration/step)):
            render(title)
            t+=step

    def pat():
        gesture=HeadpatGesture()
        box=(0,0,100,100)
        gesture.observe(30,40,130,140,t,box)
        if gesture.observe(45,40,145,140,t+.05,box):
            pet.perform("headpat")

    def game_event(text):
        # This is simulated HUD text, not live game footage.
        event=detect_events(text)[0]
        pet.react_to_screen(event,preview=True)

    stage("Feed a snack · eating",3.3,lambda:pet.perform("snack"))
    stage("Move the mouse over her head",3.0,pat)
    stage("Jump · crouch, lift, land",.40,lambda:pet.perform("jump"))
    stage("Jump · crouch, lift, land",.75)
    stage("Simulated HUD: Target destroyed",2.8,lambda:game_event("Target destroyed"))
    stage("Simulated HUD: Vehicle lost",2.8,lambda:game_event("Your vehicle has been destroyed"))
    stage("Simulated HUD: Defeat",2.8,lambda:game_event("Defeat"))
    stage("Simulated HUD: Victory",2.8,lambda:game_event("Mission accomplished"))
    images[0].save(out,save_all=True,append_images=images[1:],duration=round(step*1000),loop=0,disposal=2,optimize=True)
    print(f"Saved {out}: {out.stat().st_size} bytes")


if __name__=="__main__":
    main()
