"""Shared feed, artwork, headpat and Windows control checks without a display."""
from unittest.mock import Mock, patch
from unittest import TestCase
import time
import json
from pathlib import Path

from dialogue import DialogueBank
from frame_timing import frame_for
from gestures import HeadpatGesture,head_bounds
from local_game import FeedCursor,FeedGate,LocalWatcher,feed_events,MissionTracker
from pet_logic import PetBrain,ACTIVITIES
from screen_watch import EVENTS,BattleMemory
from windows_pet import Artwork,Companion,rub,ROOT,GROUND,W
from PIL import Image

class CrossPlatformTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.art=Artwork()

    def test_art_and_gesture_all_poses(self):
        for name in ["idle",*self.art.manifest]:
            for face in ((-1,1) if name.startswith(("point_","walk_")) else (1,)):
                with self.subTest(name=name,face=face):
                    im=self.art.frame(name,face)
                    pose=(name,face,(W-im.width)//2,GROUND-im.height)
                    x,y,w,h=head_bounds(*pose[2:],*im.size,name,face)
                    pat=HeadpatGesture()
                    for i in range(32):
                        self.assertFalse(rub(pat,self.art,pose,x+w/2+(-1)**i*3,GROUND-30,i/10))
                    for i in range(31):
                        self.assertEqual(rub(pat,self.art,pose,x+w/2+(-1)**i*3,y+h/2,4+i/10),i==30)

    def test_shared_motion(self):
        for action,(mood,duration) in ACTIVITIES.items():
            for i in range(21):
                self.assertIn(frame_for(mood,duration*i/20),["idle",*self.art.manifest])

    def test_shared_feed(self):
        c=FeedCursor()
        self.assertEqual(c.update({"events":[],"damage":[]},True),((),0,0))
        data={"damage":[{"id":11,"msg":"[TAG] Jan (A) zniszczył Beta (B)"}]}
        self.assertEqual(c.update(data,nick="Jan")[0],("destroyed",))
        self.assertEqual(c.update(data,nick="Jan")[0],())
        self.assertEqual(feed_events("Alpha (A) shot down Beta (B)","damage"),("feed_shot_down",))
        self.assertEqual(feed_events("Alpha (A) shot down Beta (B)","damage","Beta"),("lost",))
        self.assertEqual(FeedGate().offer(["air_climb","feed_shot_down"],1.,"normal"),"feed_shot_down")

    def test_dialogue_and_previews(self):
        app=Companion.__new__(Companion)
        app.brain=PetBrain(now=time.monotonic())
        app.bank=DialogueBank()
        app.mode=Mock()
        app.mode.get.return_value="Auto"
        app.show_pet=Mock()
        app.show_pet.get.return_value=False
        app.watcher=None
        app.memory=BattleMemory()
        app.say=Mock()
        for code in EVENTS:
            self.assertTrue(app.bank.lines["wt_"+code])
            app.react(code,True)
            self.assertIn(app.say.call_args.args[0],app.bank.lines["wt_"+code])
        self.assertEqual(len(app.bank.questions),166)

    def test_windows_pokes_and_answers(self):
        a=Companion.__new__(Companion)
        a.brain=PetBrain(now=time.monotonic())
        a.bank=DialogueBank()
        a.pat=HeadpatGesture()
        a.stats=Mock()
        a.stats.action_names.return_value=set()
        a.say=Mock()
        a.record=Mock()
        a.speech="Please stop!"
        for _ in range(5): a.act("poke")
        self.assertEqual(a.context.key,"rage")
        a.answer(0)
        self.assertEqual(a.brain.activity_name,"reconciled")
        a.act("ask")
        self.assertEqual(len(a.question(time.monotonic()).choices),2)

    def test_windows_package_assets(self):
        with Image.open(ROOT/"Yukari.ico") as im:
            self.assertGreaterEqual(im.width,128)
        self.assertEqual(len(self.art.manifest),68)
        self.assertTrue((ROOT/"Start Yukari.cmd").is_file())
