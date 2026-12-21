"""Headless tests: run python -m unittest -v test_pet.py."""
import random
import json
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import cairo
from PIL import Image

from pet_logic import PetBrain, cpu_percent, read_cpu_snapshot, ACTIVITIES
from pet import DesktopPet, load_sprite, ASSET, BUBBLE_HEIGHT, animation_interval, alpha_bands
from sprite_bank import SpriteBank, frame_for, SEQUENCES, CHOREOGRAPHIES
from journal import Journal, FieldNotebook
from motion import Motion, paint_character, ease, approach, revealed_lines
from gestures import HeadpatGesture, head_bounds
from map_watch import MapMarks, map_box, parking_x
from local_game import FeedCursor, FeedGate, OwnVehicle, LocalWatcher, LocalGameError, feed_events, fetch_json
from screen_watch import read_hud_contrast, WatchUpdate
from portal_watch import PortalWatcher, PortalSession, PortalError, PipeWireFrames, select_window_stream, rgb_image, rgb_region
from gi.repository import GLib
import threading
from screen_watch import (Window, HudScanner, EventGate, ScreenWatcher, BattleMemory, WT_PRIORITY, EVENTS, detect_events, parse_hyprland, parse_sway, read_hud, mask_overlay)
from unittest.mock import Mock, patch
from PIL import ImageDraw, ImageFont
import shutil
from dialogue import DialogueBank, Question, Choice
from settings import AppSettings, load as load_settings, save as save_settings
from control_panel import PreviewFrames, CSS


class ScreenAndGestureTests(unittest.TestCase):
    def test_hud_phrases_and_priority(self):
        self.assertEqual(detect_events("Target destroyed\nCritical hit\nHit 30"),("destroyed","critical","hit"))
        self.assertEqual(detect_events("Your vehicle has been destroyed"),("lost",))
        self.assertEqual(detect_events("MISSION ACCOMPLISHED"),("victory",))
        self.assertEqual(detect_events("Porażka"),("defeat",))
        self.assertEqual(detect_events("Trafienie krytyczne"),("critical",))
        self.assertEqual(detect_events("RYKOSZET"),("bounce",))
        self.assertEqual(detect_events("Cel zniszczony"),("destroyed",))
        self.assertEqual(detect_events("A browser article about hitting targets"),())

    def test_all_hud_events_and_priority(self):
        fixtures={
            "victory":"Mission accomplished", "defeat":"Defeat", "draw":"Draw",
            "lost":"Your vehicle has been destroyed", "self_fire":"Your vehicle is on fire",
            "god_mode":"God Mode! 1200", "skill":"Skill Matters", "rank":"Rank Does Not Matter",
            "first_strike":"First Strike!", "final_blow":"Final Blow!",
            "multi_strike":"Multi Strike!", "professional":"Professional: x3",
            "shadow":"Shadow Strike Streak x3", "without_miss":"Without a Miss",
            "survivor":"Survivor", "best_squad":"The Best Squad", "adamant":"Adamant",
            "avenger":"Avenger", "eye_for_eye":"Eye for Eye", "base_defender":"Base Defender",
            "base_streak":"Base Capturer Streak", "teamwork":"Teamwork",
            "supporting_fire":"Supporting Fire", "assist_streak":"Assist Streak",
            "intelligence":"According to Intelligence", "rescue":"Help with Repairing",
            "soft_landing":"Soft Landing", "hero":"Heavy Metal Hero",
            "destroyed":"Target destroyed", "air_destroyed":"Aircraft destroyed",
            "naval_destroyed":"Ship destroyed", "base_destroyed":"Base destroyed",
            "capture":"Zone captured", "assist":"Enemy kill assist", "critical":"Critical hit",
            "severe":"Severe damage", "target_fire":"Target set on fire", "bounce":"Ricochet",
            "hit":"Hit 30", "repair_complete":"Repair complete", "repair":"Repairing",
            "ammo_empty":"Out of ammunition", "reload":"Reloading", "respawn":"Select a vehicle",
            "start":"Battle starts in", "results":"Battle results", "research":"Research complete",
            "queue":"Waiting for battle", "test_drive":"Test drive",
        }
        fixtures.update({
            "scouted":"Target scouted","map_ping":"Attention to the map",
            "artillery":"Incoming artillery","air_stall":"Stall warning",
            "air_speed":"Reduce speed","air_engine":"Engine overheated",
            "air_fuel":"Fuel leak","air_pilot":"Pilot knocked out",
            "air_landed":"Landing successful","air_takeoff":"Takeoff successful",
            "air_rearm":"Aircraft rearmed","air_flaps":"Flaps damaged",
            "fire_arrows":"Fire Arrows","surprise":"Surprise!",
            "bomber_nightmare":"Bombers' Nightmare","fighter_nightmare":"Fighters' Nightmare",
            "ground_track":"Track destroyed","ground_barrel":"Gun barrel damaged",
            "ground_engine":"Transmission damaged","ground_crew":"Crew member injured",
            "ground_replenish":"Replenishing ammunition","ground_extinguish":"Fire extinguished",
            "ground_contested":"Zone contested","ground_zone_lost":"Zone lost",
            "ground_undamaged":"Target undamaged","ground_repair_ally":"Repairing ally",
            "air_mode":"Air Realistic Battles","ground_mode":"Ground Realistic Battles",
            "air_missile":"Missile warning","air_radar":"Radar lock warning",
            "air_countermeasures":"Out of countermeasures","air_wing":"Wing damaged",
        })
        fixtures.update({
            "air_oil_leak":"Oil leak","air_coolant_leak":"Coolant leak",
            "air_control_damage":"Elevator damaged","air_fuel_damage":"Fuel tank damaged",
            "ground_breech":"Gun breech damaged","ground_turret":"Turret drive damaged",
            "ground_crew_replenish":"Crew replenishment","ground_optics":"Optics damaged",
            "ground_ammo_rack":"Ammunition rack damaged","ground_team_capture":"An ally captured a zone",
        })
        fixtures.update({
            "air_tail_damage":"Tail damaged","air_prop_damage":"Propeller damaged",
            "air_radiator_damage":"Radiator damaged","air_engine_cooled":"Engine cooled down",
            "air_repair_complete":"Aircraft repaired","ground_vertical_drive":"Vertical drive damaged",
            "ground_crew_replaced":"Crew member replaced","ground_capture_progress":"Capturing zone",
            "ground_ally_repaired":"Ally repaired","ground_driver_replaced":"Driver replaced",
            "ground_tow":"Towing ally","air_bomb_hit":"Bomb hit",
        })
        self.assertEqual(len(fixtures),103)
        self.assertEqual(set(fixtures),set(WT_PRIORITY)-{"map_mark"})
        for event,phrase in fixtures.items():
            with self.subTest(event=event):
                self.assertIn(event,detect_events(phrase))
        self.assertEqual(detect_events("God Mode!\nTarget destroyed"),("god_mode","destroyed"))
        self.assertEqual(detect_events("A professional player was here"),())
        self.assertEqual(detect_events("Supporting\nFire x2"),("supporting_fire",))
        self.assertEqual(detect_events("Pierwsze uderzenie"),("first_strike",))
        self.assertEqual(detect_events("Oko za oko"),("eye_for_eye",))
        self.assertEqual(detect_events("Repairing finished"),("repair_complete",))
        self.assertEqual(detect_events("Your aircraft was destroyed"),("lost",))
        self.assertEqual(detect_events("Target set on fire"),("target_fire",))

    def test_commentary_profiles(self):
        quiet=EventGate("quiet")
        self.assertIsNone(quiet.choose(("hit",),0))
        self.assertIsNone(quiet.choose(("repair",),10))
        self.assertEqual(quiet.choose(("victory",),11),"victory")
        lively=EventGate("lively")
        self.assertEqual(lively.choose(("destroyed",),0),"destroyed")
        self.assertEqual(lively.choose(("first_strike",),1.2),"first_strike")
        normal=EventGate()
        self.assertEqual(normal.choose(("destroyed",),0),"destroyed")
        self.assertIsNone(normal.choose(("first_strike",),1.2))

    def test_battle_memory_and_context_dialogue(self):
        bank=DialogueBank()
        memory=BattleMemory()
        samples=[
            ("destroyed",0,"wt_destroyed"), ("destroyed",9,"wt_chain"),
            ("air_destroyed",18,"wt_chain"), ("bounce",30,"wt_bounce"),
            ("bounce",40,"wt_bounce_again"), ("lost",50,"wt_lost"),
            ("lost",60,"wt_lost_again"), ("repair",70,"wt_repair"),
            ("repair_complete",80,"wt_recovered"), ("defeat",90,"wt_defeat"),
            ("defeat",120,"wt_defeat_again"), ("victory",180,"wt_comeback"),
            ("queue",205,"wt_queue"), ("ambient",250,"wt_ambient_hangar"),
            ("start",280,"wt_start"), ("ambient",320,"wt_ambient"),
        ]
        for event,now,category in samples:
            with self.subTest(event=event,category=category):
                actual,action=memory.choose(event,now)
                self.assertEqual(actual,category)
                self.assertIn(action,ACTIVITIES)
                self.assertGreaterEqual(len(bank.lines[category]),8)
        previous=list(memory.recent)
        self.assertEqual(memory.choose("lost",330,preview=True),("wt_lost","worried"))
        self.assertEqual(list(memory.recent),previous)

    def test_foreground_detection_and_non_game(self):
        win=parse_hyprland({"address":"0xf","class":"aces","title":"War Thunder","at":[20,30],"size":[1920,1080]})
        self.assertTrue(win.is_game())
        self.assertEqual(win.rect,(20,30,1920,1080))
        self.assertFalse(Window("other","firefox","War Thunder").is_game())
        self.assertFalse(Window("other","steam steam","War Thunder").is_game())
        self.assertEqual(Window("x","kitty","fish").context(),"desktop_code")
        sway=parse_sway({"nodes":[{"id":8,"focused":True,"app_id":"steam_app_236390","name":"War Thunder","rect":{"x":0,"y":0,"width":1920,"height":1080}}]})
        self.assertTrue(sway.is_game())

    def test_event_dedupe_and_priority(self):
        gate=EventGate()
        self.assertEqual(gate.choose(("critical","destroyed"),0),"destroyed")
        self.assertIsNone(gate.choose(("critical","destroyed"),5))
        self.assertIsNone(gate.choose(("destroyed",),12))
        gate.choose((),13);gate.choose((),14)
        self.assertEqual(gate.choose(("destroyed",),15),"destroyed")
        self.assertIsNone(gate.choose(("hit",),15.1))
        self.assertEqual(gate.choose(("victory",),17),"victory")

    def test_headpat_motion_only_over_head_and_cooldown(self):
        g=HeadpatGesture()
        box=head_bounds(10,20,100,300)
        self.assertFalse(g.observe(50,200,100,100,0,box))
        for i in range(31):
            x=58+(i%2)*6
            triggered=g.observe(x,50,x,50,i*.1,box)
            self.assertEqual(triggered,i==30)
        self.assertFalse(g.observe(60,50,60,50,3.2,box))
        self.assertFalse(g.observe(60,50,60,50,8,box))
        self.assertFalse(g.observe(60,50,60,50,10,box))
        self.assertFalse(g.observe(60,50,60,50,10.1,box,False))

    def test_headpat_pause_and_body_reset(self):
        g=HeadpatGesture()
        box=head_bounds(10,20,100,300)
        for i in range(20):
            self.assertFalse(g.observe(58+(i%2)*6,50,58+(i%2)*6,50,i*.1,box))
        self.assertGreater(g.progress(1.9),.5)
        self.assertFalse(g.observe(60,100,60,100,2.,box))
        self.assertEqual(g.progress(2.),0)
        for i in range(32):
            self.assertFalse(g.observe(60,50,60,50,3+i*.1,box))
        self.assertEqual(g.progress(6.1),0)
        self.assertNotEqual(head_bounds(0,0,100,300,"point_1",1),head_bounds(0,0,100,300,"point_1",-1))

    def test_screenshot_mask(self):
        im=Image.new("RGB",(200,100),(240,240,240))
        masked=mask_overlay(im,(100,150,200,100),(110,160,40,30))
        self.assertEqual(masked.getpixel((20,20)),(32,32,32))
        self.assertEqual(masked.getpixel((100,80)),(240,240,240))

    def test_actual_ocr_on_synthetic_hud(self):
        if not shutil.which("tesseract"):
            self.skipTest("Tesseract not installed")
        try:
            font=ImageFont.truetype("DejaVuSans-Bold.ttf",48)
        except OSError:
            self.skipTest("Test font unavailable")
        im=Image.new("RGB",(1920,1080),(45,60,48))
        d=ImageDraw.Draw(im)
        d.text((960,340),"Target destroyed",font=font,fill=(245,245,245),anchor="mm")
        d.text((50,1010),"Defeat",font=font,fill=(245,245,245))
        self.assertEqual(read_hud(im),("destroyed",))
        d.text((960,420),"First Strike!",font=font,fill=(245,245,245),anchor="mm")
        self.assertEqual(read_hud(im),("first_strike","destroyed"))

    def test_worker_never_captures_browser(self):
        watcher=ScreenWatcher()
        def stop_after_update(*args,**kwargs): watcher.stop()
        watcher._publish=stop_after_update
        with patch("screen_watch.active_window",return_value=Window("x","firefox","War Thunder")),patch("screen_watch.screenshot") as capture:
            watcher._run()
            capture.assert_not_called()

    def test_focus_change_discards_before_ocr(self):
        watcher=ScreenWatcher()
        win=Window("game","aces","War Thunder",(0,0,1920,1080))
        other=Window("other","firefox","Browser")
        def stop_on_discard(status,*args,**kwargs):
            if "discarded" in status: watcher.stop()
        watcher._publish=stop_on_discard
        with patch("screen_watch.active_window",side_effect=[win,other]),patch("screen_watch.screenshot",return_value=Image.new("RGB",(640,360))),patch("screen_watch.read_hud") as ocr,patch("screen_watch.shutil.which",return_value="/fake/exe"):
            watcher._run()
            ocr.assert_not_called()


class LocalGameTests(unittest.TestCase):
    def row(self,message,id=1,time=15):
        return {"msg":message,"id":id,"time":time,"sender":"","mode":"","enemy":False}

    def test_generic_feed_never_implies_player_kill(self):
        self.assertEqual(feed_events("PlayerOne (Fox) destroyed ZSU-23-4V","damage"),("feed_destroyed",))
        self.assertEqual(feed_events("PlayerOne (Spitfire) set afire Enemy","damage"),("feed_fire",))
        self.assertEqual(feed_events("PlayerOne severely damaged Enemy","damage"),("feed_severe",))
        self.assertEqual(feed_events("Target destroyed","events"),("destroyed",))
        self.assertEqual(feed_events("Your vehicle has been destroyed","damage"),("lost",))
        self.assertEqual(feed_events("Enemy spotted","events"),("scouted",))

    def test_incremental_cursor_baseline_and_restart(self):
        cursor=FeedCursor()
        old=self.row("PlayerOne destroyed PlayerTwo",18)
        baseline={"events":[],"damage":[old]}
        self.assertEqual(cursor.update(baseline,True),((),0,1))
        self.assertEqual(cursor.path(),"/hudmsg?lastEvt=0&lastDmg=18")
        fresh=self.row("PlayerOne set afire PlayerTwo",19)
        self.assertEqual(cursor.update({"events":[],"damage":[fresh]}),(("feed_fire",),1,1))
        self.assertEqual(cursor.update({"events":[],"damage":[fresh]}),((),0,1))
        self.assertEqual(cursor.update({"events":[],"damage":[old,fresh]},True)[0],())
        self.assertEqual(cursor.update({"events":[],"damage":[]},True),((),0,0))
        newer=self.row("PlayerOne destroyed PlayerTwo",1,1)
        self.assertEqual(cursor.update({"events":[],"damage":[newer]})[0],("feed_destroyed",))

    def test_fixed_loopback_paths_only(self):
        with patch("local_game.HTTPConnection") as factory:
            connection=factory.return_value
            response=connection.getresponse.return_value
            response.status=200
            response.read.return_value=b'{"events":[],"damage":[]}'
            self.assertEqual(fetch_json("/hudmsg?lastEvt=0&lastDmg=0"),{"events":[],"damage":[]})
            factory.assert_called_once_with("127.0.0.1",8111,timeout=.60)
            connection.request.assert_called_once()
            connection.close.assert_called_once()
        for bad in ("/map_obj.json","/gamechat","https://example.com","/hudmsg?lastEvt=0&lastDmg=1&x=3"):
            with self.assertRaises(LocalGameError): fetch_json(bad)

    def test_own_vehicle_ground_and_air_transitions(self):
        own=OwnVehicle()
        ground={"valid":True,"army":"tank","type":"test","crew_current":4,"speed":0,"has_speed_warning":0}
        self.assertEqual(own.update(ground,{},0),("vehicle_ready",))
        self.assertEqual(own.mode,"ground")
        self.assertEqual(own.update({**ground,"crew_current":3,"speed":10}, {},30),("ground_crew","ground_moving"))
        self.assertEqual(own.update({**ground,"crew_current":3,"speed":10,"has_speed_warning":1},{},31),("ground_speed",))
        air={"valid":True,"army":"air","type":"test_air"}
        self.assertEqual(own.update(air,{"valid":True,"gear, %":100},32),("vehicle_ready",))
        self.assertEqual(own.update(air,{"valid":True,"gear, %":0},33),("air_gear_up",))
        self.assertEqual(own.update(air,{"valid":True,"gear, %":100},34),("air_gear_down",))
        own.update({"valid":False},{},35);own.update({"valid":False},{},36)
        self.assertFalse(own.active)

    def test_feed_gate_important_event_priority_and_cooldown(self):
        gate=FeedGate()
        self.assertEqual(gate.offer(("feed_destroyed","victory"),0,"lively"),"victory")
        self.assertIsNone(gate.offer((),1,"lively"))
        self.assertEqual(gate.offer((),3,"lively"),"feed_destroyed")
        self.assertIsNone(gate.offer(("feed_destroyed",),4,"lively"))

    def test_local_worker_reacts_without_capture(self):
        watcher=LocalWatcher("lively")
        result={"events":[],"damage":[]}
        indicator={"valid":True,"army":"tank","type":"test","speed":0,"crew_current":3}
        events=[]
        original=watcher._publish
        def publish(status,event="",game=False):
            events.append((status,event,game))
            original(status,event,game)
            if event: watcher.stop()
        watcher._publish=publish
        with patch("local_game.fetch_json",side_effect=[result,indicator]):
            watcher._run()
        self.assertTrue(watcher.finished)
        self.assertEqual(events[-1][1],"vehicle_ready")
        self.assertIn("Connected to War Thunder",events[-1][0])
        self.assertTrue(events[-1][2])
        self.assertTrue(watcher.instrument_valid)

    def test_instruments_work_even_when_hud_endpoint_unavailable(self):
        watcher=LocalWatcher("lively")
        indicator={"valid":True,"army":"tank","type":"test","crew_current":3}
        original=watcher._publish
        def publish(status,event="",game=False):
            original(status,event,game)
            if event: watcher.stop()
        watcher._publish=publish
        with patch("local_game.fetch_json",side_effect=[LocalGameError("unavailable"),indicator]):
            watcher._run()
        last=watcher.poll()[-1]
        self.assertEqual(last.event,"vehicle_ready")
        self.assertIn("HUD feed unavailable",last.status)
        self.assertTrue(last.game_focused)

    def test_capture_check_is_one_shot(self):
        watcher=ScreenWatcher()
        image=Image.new("RGB",(800,450),(200,225,230))
        watcher.sample_preview(image)
        self.assertIsNone(watcher.take_preview())
        watcher.request_preview()
        watcher.sample_preview(image)
        from io import BytesIO
        with Image.open(BytesIO(watcher.take_preview())) as preview:
            self.assertLessEqual(preview.width,550)
            self.assertEqual(preview.getpixel((0,0)),(200,225,230))
        watcher.sample_preview(image)
        self.assertIsNone(watcher.take_preview())

    def test_ocr_timeout_does_not_stop_capture(self):
        import subprocess
        scanner=HudScanner()
        image=Image.new("RGB",(640,360),(130,140,130))
        read=Mock(side_effect=[subprocess.TimeoutExpired("tesseract",4),("destroyed",)])
        self.assertEqual(scanner.scan(image,"eng",0,("ground",False,"right","medium"),ocr=read),())
        self.assertIn("timed out",scanner.ocr_error)
        self.assertEqual(scanner.scan(image,"eng",1,("ground",False,"right","medium"),ocr=read),("destroyed",))
        self.assertEqual(scanner.ocr_error,"")
        self.assertEqual(scanner.ocr_runs,2)

    def test_contrast_ocr_real_engine(self):
        if not shutil.which("tesseract"): self.skipTest("Tesseract unavailable")
        try: font=ImageFont.truetype("DejaVuSans-Bold.ttf",48)
        except OSError: self.skipTest("Test font unavailable")
        image=Image.new("RGB",(1920,1080),(52,68,58))
        ImageDraw.Draw(image).text((960,410),"Target destroyed",font=font,fill=(245,245,245),anchor="mm")
        self.assertIn("destroyed",read_hud_contrast(image))
        scanner=HudScanner()
        scanner.scan(image,"eng",0,("ground",False,"right","medium"),ocr=Mock(return_value=()),secondary=Mock(return_value=("destroyed",)))
        self.assertEqual(scanner.frames,1);self.assertEqual(scanner.ocr_runs,2);self.assertEqual(scanner.matches,1)
        self.assertIn("Target destroyed",scanner.status("Watching"))

class MinimapTests(unittest.TestCase):
    def make_frame(self,marks=(),side="right",size="medium"):
        image=Image.new("RGB",(960,540),(40,55,42))
        bx,by,ex,ey=map_box(*image.size,side,size)
        draw=ImageDraw.Draw(image)
        draw.rectangle((bx,by,ex,ey),fill=(83,93,76))
        for x,y in marks:
            a=bx+round(x*(ex-bx));b=by+round(y*(ey-by))
            draw.ellipse((a-3,b-3,a+3,b+3),fill=(235,32,28))
        return image

    def test_require_new_persistent_mark_not_old_mark(self):
        tracker=MapMarks()
        first=self.make_frame(((.25,.25),))
        second=self.make_frame(((.25,.25),(.66,.65)))
        self.assertFalse(tracker.observe(first,0))
        self.assertFalse(tracker.observe(first,2))
        self.assertFalse(tracker.observe(second,4))
        self.assertTrue(tracker.observe(second,6))
        self.assertFalse(tracker.observe(second,8))
        self.assertFalse(tracker.observe(second,40))

    def test_ignore_marks_outside_minimap_and_recalibrate(self):
        tracker=MapMarks()
        blank=self.make_frame()
        self.assertFalse(tracker.observe(blank,0))
        changed=blank.copy()
        ImageDraw.Draw(changed).ellipse((100,100,109,109),fill=(250,0,0))
        self.assertFalse(tracker.observe(changed,2))
        self.assertFalse(tracker.observe(changed,4))
        self.assertFalse(tracker.observe(self.make_frame(((.55,.55),),side="left"),8,"left"))

    def test_scanner_caches_identical_hud_and_maps_only_ground(self):
        scanner=HudScanner()
        ocr=Mock(return_value=())
        blank=self.make_frame()
        marked=self.make_frame(((.55,.55),))
        self.assertEqual(scanner.scan(blank,"eng",0,("ground",True,"right","medium"),ocr),())
        self.assertEqual(scanner.scan(blank,"eng",1,("ground",True,"right","medium"),ocr),())
        self.assertEqual(ocr.call_count,1)
        self.assertEqual(scanner.scan(marked,"eng",2,("ground",True,"right","medium"),ocr),())
        self.assertEqual(scanner.scan(marked,"eng",4,("ground",True,"right","medium"),ocr),("map_mark",))
        self.assertEqual(scanner.scan(marked,"eng",5,("air",True,"right","medium"),ocr),())
        self.assertEqual(scanner.scan(marked,"eng",9,("air",True,"right","medium"),ocr),())
        # A corner-only map change no longer invalidates the HUD signature.
        self.assertEqual(ocr.call_count,2)
        changed=marked.copy()
        ImageDraw.Draw(changed).rectangle((340,200,600,300),fill="white")
        scanner.scan(changed,"eng",10,("air",False,"right","medium"),ocr)
        self.assertEqual(ocr.call_count,3)

    def test_map_trip_runs_points_returns_while_game_paused(self):
        pet=PetBrain(x=50,now=0)
        pet.set_wandering(False,0)
        pet.game_pause=True
        target=parking_x(1200,700,320,"right","medium")
        self.assertLess(target+320,map_box(1200,700)[0])
        near=parking_x(1200,700,320,"right","medium",140)
        self.assertAlmostEqual(near+320/2+140/2,map_box(1200,700)[0]-14)
        pet.start_map_trip(target,0,1)
        moods=set()
        for i in range(1,850):
            pose=pet.step(i/60,1/60,880)
            moods.add(pose.mood)
            self.assertTrue(0<=pose.x<=880)
        self.assertTrue({"map_running","pointing"}<=moods)
        self.assertFalse(pet.map_phase)
        self.assertAlmostEqual(pet.pose.x,50,delta=2)
        pet.start_map_trip(400,20,-1)
        pet.poke(20.1)
        self.assertFalse(pet.map_phase)

    def test_map_and_air_specific_dialogue(self):
        bank=DialogueBank()
        for key in ("wt_map_mark","wt_scouted","wt_airrb_victory","wt_groundrb_victory","wt_airrb_ambient","wt_groundrb_ambient","pointing"):
            self.assertGreaterEqual(len(bank.lines[key]),4)
        gate=EventGate()
        self.assertEqual(gate.choose(("destroyed",),0),"destroyed")
        self.assertIsNone(gate.choose(("map_mark",),1))
        self.assertEqual(gate.choose((),2),"map_mark")


class PortalTests(unittest.TestCase):
    def test_only_one_window_stream(self):
        self.assertEqual(select_window_stream({"streams":[(42,{"source_type":2,"pipewire-serial":123})]}),(42,123))
        self.assertEqual(select_window_stream({"streams":[(42,{})]}),(42,None))
        for streams in ([],[(42,{"source_type":1})],[(42,{"source_type":4})],[(42,{}),(43,{})],[(0,{})]):
            with self.subTest(streams=streams):
                with self.assertRaises(PortalError):
                    select_window_stream({"streams":streams})

    def test_rgb_frame_padding_and_offset(self):
        raw=b"xx"+bytes((255,0,0,0,255,0,99,99,0,0,255,255,255,255))
        image=rgb_image(2,2,8,raw,offset=2)
        self.assertEqual(list(image.getdata()),[(255,0,0),(0,255,0),(0,0,255),(255,255,255)])
        with self.assertRaises(PortalError):
            rgb_image(2,2,8,b"short")

    def test_rgb_region_matches_full_frame_and_copies_fewer_rows(self):
        width,height,stride,offset=5,8,17,3
        raw=bytes((i%256 for i in range(offset+stride*height)))
        buf=Mock()
        buf.get_size.return_value=len(raw)
        buf.extract_dup.side_effect=lambda start,length:raw[start:start+length]
        crop=rgb_region(buf,width,height,stride,offset,(2,4,5,7))
        self.assertEqual(crop.tobytes(),rgb_image(width,height,stride,raw,offset).crop((2,4,5,7)).tobytes())
        buf.extract_dup.assert_called_once_with(offset+4*stride,3*stride)

    def test_select_sources_requests_window_only_and_no_persistence(self):
        portal=PortalSession(threading.Event())
        portal.bus=Mock()
        portal.bus.get_unique_name.return_value=":1.55"
        portal.property=Mock(side_effect=[3,4])
        portal.request=Mock(side_effect=[{"session_handle":"/session/test"},{},{"streams":[(44,{"source_type":2})]}])
        fdlist=Mock()
        fdlist.get.return_value=17
        portal.bus.call_with_unix_fd_list_sync.return_value=(GLib.Variant("(h)",(0,)),fdlist)
        self.assertEqual(portal.open(),(44,None,17))
        select=portal.request.call_args_list[1].args
        self.assertEqual(select[0],"SelectSources")
        self.assertEqual(select[3]["types"].unpack(),2)
        self.assertFalse(select[3]["multiple"].unpack())
        self.assertEqual(select[3]["persist_mode"].unpack(),0)

    def test_portal_refuses_monitor_only_backend(self):
        portal=PortalSession(threading.Event())
        portal.bus=Mock()
        portal.property=Mock(return_value=1)
        portal.request=Mock()
        with self.assertRaises(PortalError):
            portal.open()
        portal.request.assert_not_called()

    def test_response_arriving_before_method_reply(self):
        portal=PortalSession(threading.Event())
        portal.bus=Mock()
        portal.bus.get_unique_name.return_value=":1.55"
        def call(path,iface,method,params,*args):
            token=params.unpack()[-1]["handle_token"]
            request_path="/org/freedesktop/portal/desktop/request/1_55/"+token
            portal.responses[request_path]=(0,{"answer":42})
            return GLib.Variant("(o)",(request_path,))
        portal.call=call
        self.assertEqual(portal.request("Start","(a{sv})",(),{}),{"answer":42})
        self.assertIsNone(portal.pending)

    def test_cancelled_portal_never_reads_ocr(self):
        watcher=PortalWatcher()
        with patch("portal_watch.shutil.which",return_value="/fake/tesseract"),patch("portal_watch.PipeWireFrames.load",return_value=(None,None)),patch("portal_watch.PortalSession") as portal,patch("portal_watch.read_hud") as ocr:
            portal.return_value.__enter__.return_value.open.side_effect=PortalError("Window sharing cancelled.")
            watcher._run()
            ocr.assert_not_called()
            self.assertTrue(watcher.finished.is_set())
            self.assertEqual(watcher.poll()[-1].status,"Window sharing cancelled.")

    def test_shared_window_frame_triggers_real_reaction_pipeline(self):
        watcher=PortalWatcher()
        im=Image.new("RGB",(640,360))
        with patch("portal_watch.shutil.which",return_value="/fake/tesseract"),patch("portal_watch.PipeWireFrames") as frames,patch("portal_watch.PortalSession") as session,patch("portal_watch.read_hud",return_value=("god_mode","destroyed")) as ocr:
            portal=session.return_value.__enter__.return_value
            portal.open.return_value=(42,None,19)
            portal.closed=False
            frames.return_value.frame.return_value=im
            publish=watcher._publish
            def handle(status,event="",game=False):
                publish(status,event,game)
                if event=="god_mode": watcher.stop()
            watcher._publish=handle
            watcher._run()
            ocr.assert_called_once_with(im,"eng")
            frames.return_value.close.assert_called_once()
            self.assertTrue(watcher.finished.is_set())
            self.assertEqual(watcher.poll()[-1].event,"god_mode")

    def test_change_profile_does_not_restart_explicit_share(self):
        pet=DesktopPet.__new__(DesktopPet)
        pet.screen_watcher=PortalWatcher()
        pet.screen_language="eng"
        pet.screen_interval=2.
        pet.screen_profile="normal"
        pet.notify_settings=Mock()
        pet.restart_screen_watch=Mock()
        pet.set_screen_profile("lively")
        self.assertEqual(pet.screen_watcher.config,("eng",2.,"lively"))
        pet.restart_screen_watch.assert_not_called()


class MotionTests(unittest.TestCase):
    def test_blending_and_reduced_motion(self):
        motion=Motion()
        motion.change(("walk_1",1),10)
        self.assertAlmostEqual(motion.blend(10),0)
        self.assertAlmostEqual(motion.blend(10+.085/2),.5)
        self.assertEqual(motion.blend(11),1)
        motion.change(("walk_2",1),11)
        motion.enabled=False
        self.assertEqual(motion.blend(11),1)

    def test_eased_scalar_and_typewriter(self):
        self.assertEqual(ease(-1),0)
        self.assertEqual(ease(2),1)
        self.assertAlmostEqual(ease(.5),.5)
        self.assertGreater(approach(0,10,.1),0)
        self.assertLess(approach(0,10,.1),10)
        self.assertAlmostEqual(approach(0,10,.2),approach(approach(0,10,.1),10,.1))
        self.assertEqual(revealed_lines(["Hello","there"],.1,rate=20),["He",""])
        self.assertEqual(revealed_lines(["Hello","there"],0,False),["Hello","there"])

    def test_crossfade_renders_actual_frames(self):
        bank=SpriteBank(200)
        motion=Motion()
        motion.change(("pat_1",1),5)
        canvas=cairo.ImageSurface(cairo.FORMAT_ARGB32,300,230)
        paint_character(cairo.Context(canvas),bank,motion,5+.0425,150,225)
        image=Image.frombuffer("RGBA",(300,230),bytes(canvas.get_data()),"raw","BGRA",0,1)
        self.assertEqual(image.getpixel((0,0))[3],0)
        self.assertGreater(image.getpixel((150,150))[3],100)


class BrainTests(unittest.TestCase):
    def test_walking_and_bounds(self):
        pet=PetBrain(x=50,now=0,rng=random.Random(3))
        start=pet.pose.x
        for n in range(1,181):
            pose=pet.step(n/30,1/30,100)
            self.assertGreaterEqual(pose.x,0)
            self.assertLessEqual(pose.x,100)
        self.assertNotEqual(start,pet.pose.x)

    def test_stationary(self):
        pet=PetBrain(x=50,now=0)
        pet.set_wandering(False,0)
        for t in range(20):
            self.assertEqual(pet.step(t,0.03,100).x,50)

    def test_hop_then_nap(self):
        pet=PetBrain(now=0)
        pet.interact(1)
        self.assertGreater(pet.step(1.3,0.03,100).lift,20)
        self.assertEqual(pet.pose.mood,"happy")
        pet.nap(True,2)
        self.assertEqual(pet.step(3,0.03,100).mood,"sleeping")
        pet.nap(False,4)
        self.assertNotEqual(pet.step(4,0.03,100).mood,"sleeping")

    def test_automatic_nap_and_wake(self):
        pet=PetBrain(now=0)
        self.assertEqual(pet.step(181,0.03,100).mood,"sleeping")
        pet.interact(182)
        self.assertEqual(pet.step(182.2,0.03,100).mood,"happy")

    def test_busy_and_drag(self):
        pet=PetBrain(now=0)
        pet.cpu=90
        self.assertEqual(pet.step(1,0.03,100).mood,"busy")
        pet.dragging=True
        self.assertEqual(pet.step(1.2,0.03,100).mood,"dragging")

    def test_wave_gesture_duration(self):
        pet=PetBrain(now=0)
        pet.wave(1)
        self.assertEqual(pet.step(1.1,0.03,100).mood,"waving")
        self.assertEqual(pet.step(2.9,0.03,100).mood,"waving")
        self.assertNotEqual(pet.step(3.1,0.03,100).mood,"waving")

    def test_sitting_and_wake(self):
        pet=PetBrain(now=0)
        pet.sit(True,2)
        self.assertEqual(pet.step(3,0.03,100).mood,"sitting")
        pet.sit(False,4)
        self.assertEqual(pet.step(4.1,0.03,100).mood,"idle")
        self.assertEqual(pet.step(65,0.03,100).mood,"sitting")
        self.assertEqual(pet.step(185,0.03,100).mood,"sleeping")

    def test_frame_timing(self):
        self.assertEqual([frame_for("walking", t) for t in (0,0.2,0.4,0.6,0.8)],
                         ["walk_1","walk_2","walk_3","walk_4","walk_1"])
        self.assertEqual([frame_for("waving",t) for t in (0,0.2,0.4,0.6)],
                         ["wave_1","wave_2","wave_1","wave_3"])
        self.assertEqual(frame_for("idle",3.3),"blink")
        self.assertEqual(frame_for("idle",3.5),"idle")
        self.assertEqual(frame_for("sitting",0),"sit")
        self.assertEqual(frame_for("sleeping",0),"sleep")
        self.assertEqual([frame_for("rage",t) for t in (0,0.2,0.4,0.6)],
                         ["rage_1","rage_2","rage_3","rage_4"])
        self.assertEqual([frame_for("blushing",t) for t in (0,0.7,1.3,1.9,2.6)],
                         ["blush_1","blush_2","blush_3","blush_2","blush_4"])

    def test_rapid_pokes_trigger_rage_and_cooldown(self):
        pet=PetBrain(now=0)
        for t in (0.1,0.4,0.7,1.0):
            self.assertNotEqual(pet.poke(t),"rage")
        self.assertEqual(pet.poke(1.3),"rage")
        self.assertEqual(pet.step(1.5,0.03,100).mood,"rage")
        self.assertEqual(pet.poke(2.0),"rage")
        self.assertEqual(pet.step(9.9,0.03,100).mood,"rage")
        self.assertNotEqual(pet.step(10.1,0.03,100).mood,"rage")

    def test_blush_cooldown_and_pokes(self):
        pet=PetBrain(now=0)
        pet.blush(1)
        self.assertEqual(pet.step(1.1,0.03,100).mood,"blushing")
        self.assertEqual(pet.poke(1.3),"blush")
        self.assertEqual(pet.step(4.0,0.03,100).mood,"blushing")
        self.assertNotEqual(pet.step(6.0,0.03,100).mood,"blushing")
        pet.blush(10)
        for t in (10.1,10.2,10.3,10.4):
            self.assertEqual(pet.poke(t),"blush")
        self.assertEqual(pet.poke(10.5),"rage")
        self.assertEqual(pet.step(10.6,0.03,100).mood,"rage")

    def test_spaced_pokes_never_trigger_rage(self):
        pet=PetBrain(now=0)
        for t in range(0,40,5):
            self.assertEqual(pet.poke(t),"click")

    def test_conversation_pauses_movement(self):
        pet=PetBrain(x=50,now=0)
        pet.conversing=True
        for t in range(10):
            self.assertEqual(pet.step(t,0.04,100).x,50)
        self.assertEqual(len(pet.pokes),0)

    def test_jump_has_three_dedicated_poses(self):
        self.assertEqual([frame_for("happy",t) for t in (0,.25,.6)],["jump_crouch","jump_air","jump_land"])

    def test_game_focus_pauses_patrol(self):
        brain=PetBrain(x=50,now=0)
        brain.game_pause=True
        for i in range(120):
            self.assertEqual(brain.step(i*.1,.1,400).x,50)
        self.assertTrue(brain.wandering)

    def test_activity_timing(self):
        for action,(mood,duration) in ACTIVITIES.items():
            pet=PetBrain(now=0)
            self.assertTrue(pet.start_activity(action,1))
            self.assertEqual(pet.step(1.1,0.03,100).mood,mood)
            self.assertNotEqual(pet.step(1+duration+.01,0.03,100).mood,mood)
            if mood in CHOREOGRAPHIES:
                loop,sequence=CHOREOGRAPHIES[mood]
                elapsed=0.
                for name,hold in sequence:
                    self.assertEqual(frame_for(mood,elapsed+hold/2),name)
                    elapsed+=hold
                self.assertEqual(frame_for(mood,elapsed+.01),sequence[0 if loop else -1][0])
            else:
                names,interval=SEQUENCES[mood]
                self.assertEqual(set(frame_for(mood,(i+.1)*interval) for i in range(len(names))),set(names))

    def test_auto_activity_does_not_reset_idle_timer(self):
        pet=PetBrain(now=0)
        pet.start_activity("tea",20,automatic=True)
        self.assertEqual(pet.last_touch,0)
        self.assertEqual(pet.step(21,.03,100).mood,"tea")
        self.assertEqual(pet.step(176,.03,100).mood,"yawning")
        self.assertEqual(pet.step(181,.03,100).mood,"sleeping")

    def test_idle_rest_can_be_disabled(self):
        pet=PetBrain(now=0)
        pet.idle_rest=False
        pet.set_wandering(False,0)
        self.assertEqual(pet.step(190,.03,100).mood,"idle")
        pet.nap(True,191)
        self.assertEqual(pet.step(192,.03,100).mood,"sleeping")

    def test_active_conversation_delays_automatic_sleep(self):
        pet=PetBrain(now=0)
        pet.conversing=True
        self.assertEqual(pet.step(181,.03,100).mood,"sitting")
        pet.conversing=False
        self.assertEqual(pet.step(182,.03,100).mood,"sleeping")

    def test_cpu_arithmetic(self):
        self.assertEqual(cpu_percent((100,40),(200,65)),75)
        self.assertEqual(cpu_percent((100,40),(100,40)),0)
        self.assertEqual(cpu_percent((100,40),(200,170)),0)
        self.assertEqual(cpu_percent((100,40),(200,30)),100)

    def test_proc_parser(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"stat"
            path.write_text("cpu  10 5 5 75 5 0 0 0 7 8\n")
            self.assertEqual(read_cpu_snapshot(path),(100,80))


class DialogueTests(unittest.TestCase):
    def test_dialogue_inventory_and_shuffle(self):
        bank=DialogueBank(rng=random.Random(3))
        self.assertEqual(sum(len(x) for x in bank.lines.values()),2202)
        self.assertEqual(len(bank.questions),166)
        self.assertGreaterEqual(len(bank.lines["tank"]),25)
        self.assertGreaterEqual(len(bank.lines["blush"]),24)
        values=[bank.say("idle") for _ in bank.lines["idle"]]
        self.assertEqual(len(values),len(set(values)))
        self.assertNotEqual(values[-1],bank.say("idle"))

    def test_two_choices_and_expiration(self):
        bank=DialogueBank(rng=random.Random(4))
        q=bank.ask(1)
        self.assertEqual(len(q.choices),2)
        self.assertEqual(bank.answer(1,2),q.choices[1])
        self.assertIsNone(bank.current(2))
        bank.ask(3)
        self.assertIsNone(bank.answer(0,29))

    def test_mixed_question_pool(self):
        bank=DialogueBank(rng=random.Random(3))
        roots=[q for q in bank.questions if not q.followup_only]
        self.assertEqual(len(roots),152)
        seen=[bank.ask(i) for i in range(len(roots))]
        self.assertEqual(set(seen),set(roots))
        self.assertEqual({q.topic for q in seen},{"general","hobby","romantic"})
        self.assertTrue(any(c.reaction=="blush" for q in seen for c in q.choices))
        self.assertEqual(sum(q.topic=="romantic" for q in seen),48)
        self.assertNotEqual(seen[-1],bank.ask(len(roots)))

    def test_followup_branches(self):
        bank=DialogueBank(rng=random.Random(3))
        followups=[q for q in bank.questions if q.followup_only]
        self.assertEqual(len(followups),14)
        targets=set()
        for question in bank.questions:
            for choice in question.choices:
                if choice.followup:
                    targets.add(choice.followup)
                    self.assertTrue(bank.by_key[choice.followup].followup_only)
        self.assertEqual(targets,{q.key for q in followups})
        root=bank.by_key["model_or_book"]
        for i in (0,1):
            bank._activate(root,1)
            choice=bank.answer(i,2)
            self.assertTrue(bank.schedule_followup(choice.followup,6))
            self.assertIsNone(bank.advance(5.9))
            self.assertEqual(bank.advance(6).key,choice.followup)
        bank.cancel()
        self.assertIsNone(bank.advance(7))

    def test_followup_cancelled_by_new_question(self):
        bank=DialogueBank()
        bank.schedule_followup("model_colors",5)
        bank.ask(2)
        self.assertIsNone(bank.pending)

    def test_custom_content_and_invalid_action(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"custom.json"
            path.write_text(json.dumps({"lines":{"idle":["My own phrase!"]},
                "questions":[{"prompt":"Custom?","choices":[{"label":"Yes","reply":"Great","action":"run_shell","reaction":"execute"},
                {"label":"No","reply":"Okay"}]}]}))
            bank=DialogueBank(path)
            self.assertIn("My own phrase!",bank.lines["idle"])
            self.assertEqual(bank.questions[-1].choices[0].action,"none")
            self.assertEqual(bank.questions[-1].choices[0].reaction,"none")
            path.write_text("invalid json")
            bank=DialogueBank(path)
            self.assertIsNotNone(bank.warning)
            self.assertGreater(len(bank.questions),0)


class SettingsAndPanelTests(unittest.TestCase):
    def test_settings_validate_and_persist(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"config"/"settings.json"
            self.assertEqual(load_settings(path),AppSettings())
            wanted=AppSettings(480,"chatty",False,False,False,False,False,False,False,False,True,"desktop","pol",4.0,"lively","ground",False,"left","large")
            save_settings(wanted,path)
            self.assertEqual(load_settings(path),wanted)
            path.write_text('{"size":9999,"chatter":"unknown","wandering":"yes","overlay_visible":false}')
            self.assertEqual(load_settings(path),AppSettings(600,"normal",True,False))
            path.write_text("invalid")
            self.assertEqual(load_settings(path),AppSettings())

    def test_session_journal_bounded_and_clear(self):
        journal=Journal(capacity=2)
        journal.append("Yukari","First")
        journal.append("You","Second")
        journal.append("Yukari","Third")
        self.assertEqual([e.message for e in journal.newest()],["Third","Second"])
        revision=journal.revision
        journal.clear()
        self.assertEqual(journal.newest(),[])
        self.assertGreater(journal.revision,revision)

    def test_control_panel_css_and_all_preview_pixbufs(self):
        from gi.repository import Gtk
        css=Gtk.CssProvider()
        css.load_from_data(CSS)
        preview=PreviewFrames()
        for name in preview.bank.frames:
            for facing in ([1,-1] if name.startswith("walk") else [1]):
                with self.subTest(frame=name,facing=facing):
                    pixbuf=preview.get(name,facing)
                    self.assertEqual((pixbuf.get_width(),pixbuf.get_height()),(242,286))
                    self.assertIs(preview.get(name,facing),pixbuf)


class RendererTests(unittest.TestCase):
    def make_mock(self):
        pet=DesktopPet.__new__(DesktopPet)
        pet.height=360
        pet.sprite,pet.alpha_rows=load_sprite(pet.height)
        pet.sprite_w=pet.sprite.get_width()
        pet.width=220
        pet.total_h=455
        pet.brain=PetBrain(now=time.monotonic())
        pet.bubble="Hi! Right-click me."
        pet.bubble_until=time.monotonic()+2
        pet.region_key=None
        return pet

    def test_original_asset(self):
        with Image.open(ASSET) as asset:
            self.assertEqual(asset.size,(384,960))
            self.assertEqual(asset.mode,"RGBA")

    def test_transparent_render_and_bubble(self):
        pet=self.make_mock()
        frame=cairo.ImageSurface(cairo.FORMAT_ARGB32,pet.width,pet.total_h)
        pet.draw(None,cairo.Context(frame))
        with TemporaryDirectory() as temp:
            path=Path(temp)/"render.png"
            frame.write_to_png(str(path))
            with Image.open(path) as image:
                self.assertEqual(image.getpixel((0,0))[3],0)
                self.assertGreater(image.getpixel((110,70))[3],0)
                self.assertGreater(image.getpixel((110,230))[3],0)
                self.assertEqual(image.getpixel((1,230))[3],0)

    def test_all_new_animation_frames_render(self):
        pet = self.make_mock()
        bank = SpriteBank(pet.height)
        pet.bank=bank
        pet.width=max(220,bank.max_width+16)
        self.assertEqual(len(bank.frames),69)
        self.assertEqual(bank["sit"].height,274)
        self.assertEqual(bank["sleep"].height,238)
        for name,frame in bank.frames.items():
            with self.subTest(frame=name):
                self.assertGreater(len(frame.rows),100)
                pet.set_frame(name)
                pet.brain.pose.mood="blushing" if name.startswith("blush") else "rage" if name.startswith("rage") else "sleeping" if name=="sleep" else "sitting" if name=="sit" else "walking" if name.startswith("walk") else "idle"
                pet.brain.pose.face=-1
                canvas=cairo.ImageSurface(cairo.FORMAT_ARGB32,pet.width,pet.total_h)
                pet.draw(None,cairo.Context(canvas))
                with TemporaryDirectory() as temp:
                    path=Path(temp)/"frame.png"
                    canvas.write_to_png(str(path))
                    with Image.open(path) as image:
                        self.assertEqual(image.getpixel((0,0))[3],0)
                        self.assertIsNotNone(image.getchannel("A").getbbox())

    def test_question_buttons_render_and_only_answers_hit(self):
        pet=self.make_mock()
        pet.width=300
        pet.total_h=pet.height+BUBBLE_HEIGHT+35
        pet.dialogue=DialogueBank(rng=random.Random(1))
        pet.dialogue.active=Question("Tea or hot chocolate?",(Choice("Tea","Lovely!"),Choice("Hot chocolate","Cozy!")))
        pet.dialogue.expires=time.monotonic()+25
        self.assertEqual(len(pet.answer_boxes()),2)
        for i,(x,y,w,h) in enumerate(pet.answer_boxes()):
            self.assertEqual(pet.choice_at(x+w/2,y+h/2),i)
        self.assertIsNone(pet.choice_at(0,0))
        class NativeWindow:
            def input_shape_combine_region(self,region,x,y):
                self.region=region
        class MockWindow:
            def __init__(self):
                self.native=NativeWindow()
            def get_realized(self):
                return True
            def get_window(self):
                return self.native
        pet.window=MockWindow()
        pet.update_input_region(force=True)
        for x,y,w,h in pet.answer_boxes():
            self.assertTrue(pet.window.native.region.contains_point(int(x+w/2),int(y+h/2)))
        self.assertFalse(pet.window.native.region.contains_point(0,0))
        frame=cairo.ImageSurface(cairo.FORMAT_ARGB32,pet.width,pet.total_h)
        pet.draw(None,cairo.Context(frame))
        with TemporaryDirectory() as temp:
            path=Path(temp)/"question.png"
            frame.write_to_png(str(path))
            with Image.open(path) as image:
                for x,y,w,h in pet.answer_boxes():
                    self.assertGreater(image.getpixel((int(x+w/2),int(y+h/2)))[3],0)
        pet.dialogue.cancel()
        self.assertEqual(pet.answer_boxes(),())
        pet.update_input_region()
        self.assertFalse(pet.window.native.region.contains_point(int(pet.width/2),50))

    def test_question_layout_fits_all_prompts_and_answers(self):
        pet=self.make_mock()
        pet.width=300
        pet.total_h=pet.height+BUBBLE_HEIGHT+35
        pet.dialogue=DialogueBank()
        for question in pet.dialogue.questions:
            with self.subTest(question=question.prompt):
                pet.dialogue._activate(question,time.monotonic())
                (x,y,w,h),lines,boxes,answers=pet.question_layout()
                self.assertGreaterEqual(y,0)
                self.assertLessEqual(y+h+9,pet.total_h-pet.sprite.get_height())
                self.assertEqual(len(boxes),2)
                for i,(bx,by,bw,bh) in enumerate(boxes):
                    self.assertLessEqual(by+bh,y+h)
                    self.assertEqual(pet.choice_at(bx+bw/2,by+bh/2),i)
                self.assertLess(boxes[0][1]+boxes[0][3],boxes[1][1])

    def test_choice_actions_do_not_poke(self):
        pet=self.make_mock()
        pet.last_mood="idle"
        pet.dialogue=DialogueBank()
        pet.brain.conversing=True
        pet.dialogue.active=Question("Shall I stay?",(Choice("Stay","Okay!","wander_off"),Choice("Walk","Onward!","wander_on")))
        pet.dialogue.expires=time.monotonic()+25
        class Canvas:
            def queue_draw(self): pass
        pet.canvas=Canvas()
        pet.update_input_region=lambda **kwargs:None
        self.assertTrue(pet.answer_question(0))
        self.assertFalse(pet.brain.wandering)
        self.assertEqual(len(pet.brain.pokes),0)
        self.assertEqual(pet.bubble,"Okay!")
        self.assertFalse(pet.brain.conversing)

    def test_compliment_response_triggers_blush(self):
        pet=self.make_mock()
        pet.dialogue=DialogueBank()
        pet.brain.conversing=True
        pet.dialogue.active=Question("Was my explanation useful?",(
            Choice("You're amazing!","E-eh?! Thank you!",reaction="blush"),
            Choice("Yes, it helped","Splendid!")))
        pet.dialogue.expires=time.monotonic()+25
        class Canvas:
            def queue_draw(self): pass
        pet.canvas=Canvas()
        pet.update_input_region=lambda **kwargs:None
        self.assertTrue(pet.answer_question(0))
        self.assertEqual(pet.brain.step(time.monotonic(),0.03,300).mood,"blushing")
        self.assertEqual(pet.bubble,"E-eh?! Thank you!")
        self.assertFalse(pet.brain.conversing)
        self.assertEqual(len(pet.brain.pokes),0)

    def test_control_panel_actions_share_pet_state(self):
        pet=self.make_mock()
        pet.dialogue=DialogueBank(rng=random.Random(1))
        pet.last_mood="idle"
        pet.chatter="normal"
        pet.last_rage_speech=0
        class Canvas:
            def queue_draw(self): pass
        pet.canvas=Canvas()
        pet.update_input_region=lambda **kwargs:None
        pet.journal=Journal()
        self.assertTrue(pet.perform("ask"))
        self.assertIsNotNone(pet.active_question())
        # Select a known shy question to verify the reaction deterministically.
        romantic=next(q for q in pet.dialogue.questions if q.topic=="romantic" and not q.followup_only)
        pet.dialogue._activate(romantic,time.monotonic())
        choice=next(i for i,c in enumerate(romantic.choices) if c.reaction=="blush")
        self.assertTrue(pet.answer_question(choice))
        self.assertEqual([e.speaker for e in pet.journal.newest()[:2]],["Yukari","You"])
        self.assertEqual(pet.brain.step(time.monotonic(),0.03,300).mood,"blushing")
        self.assertIsNone(pet.active_question())
        for action,(mood,_) in ACTIVITIES.items():
            pet.perform(action,gesture_verified=action=="headpat")
            self.assertEqual(pet.brain.step(time.monotonic(),0.03,300).mood,mood)
        pet.perform("tank")
        self.assertEqual(pet.brain.step(time.monotonic(),0.03,300).mood,"waving")
        for _ in range(5):
            pet.perform("poke")
        self.assertEqual(pet.brain.step(time.monotonic(),0.03,300).mood,"rage")
        self.assertEqual(pet.active_question().key,"rage_context")
        self.assertTrue(pet.answer_question(0))
        self.assertIsNone(pet.active_question())
        self.assertEqual(pet.brain.step(time.monotonic(),0.03,300).mood,"reconciled")
        self.assertFalse(pet.perform("sorry"))
        self.assertFalse(pet.perform("headpat"))

    def test_screen_reactions_choose_matching_animation_and_speech(self):
        pet=self.make_mock()
        pet.dialogue=DialogueBank()
        class Canvas:
            def queue_draw(self): pass
        pet.canvas=Canvas()
        for event,(label,action) in EVENTS.items():
            self.assertTrue(pet.react_to_screen(event,preview=True))
            self.assertEqual(pet.brain.step(time.monotonic(),.03,300).mood,ACTIVITIES[action][0])
            self.assertIn(pet.bubble,pet.dialogue.lines["wt_"+event])
            self.assertEqual(pet.last_screen_event,"Test: "+label)
        self.assertFalse(pet.react_to_screen("unrecognized",preview=True))

    def test_game_reaction_cancels_stale_question_and_direct_duplicate(self):
        pet=self.make_mock()
        pet.dialogue=DialogueBank()
        pet.dialogue.ask(time.monotonic())
        self.assertIsNotNone(pet.active_question())
        pet.canvas=type("Canvas",(),{"queue_draw":lambda self:None})()
        pet.game_focused=False
        pet.screen_watcher=Mock()
        pet.local_watcher=Mock()
        pet.local_watcher.instrument_valid=True
        pet.local_watcher.scanner.mode="ground"
        pet.rb_mode="ground"
        pet.overlay_visible=False
        pet.next_screen_poll=0.
        pet.capture_game_active=False
        pet.local_game_active=False
        t=time.monotonic()
        pet.screen_watcher.poll.return_value=[WatchUpdate("screen", "destroyed", t,True)]
        pet.local_watcher.poll.return_value=[WatchUpdate("direct", "destroyed", t,True)]
        pet.poll_screen(t)
        self.assertIsNone(pet.active_question())
        self.assertEqual(pet.screen_reactions_delivered,1)
        self.assertEqual(pet.last_screen_event,"Target destroyed")
        pet.poll_screen(t+1)
        self.assertEqual(pet.screen_reactions_delivered,1)

    def test_pet_answer_schedules_followup_after_reply(self):
        pet=self.make_mock()
        pet.dialogue=DialogueBank()
        pet.chatter="normal"
        pet.last_mood="idle"
        pet.journal=Journal()
        pet.dialogue._activate(pet.dialogue.by_key["model_or_book"],time.monotonic())
        class Canvas:
            def queue_draw(self): pass
        pet.canvas=Canvas()
        pet.update_input_region=lambda **kwargs:None
        self.assertTrue(pet.answer_question(0))
        self.assertIsNotNone(pet.dialogue.pending)
        target,when=pet.dialogue.pending
        self.assertGreater(when,pet.bubble_until)
        self.assertIsNone(pet.dialogue.advance(when-.01))
        self.assertTrue(pet._begin_question(pet.dialogue.advance(when),when))
        self.assertEqual(pet.active_question(),target)
        self.assertTrue(pet.brain.conversing)

    def test_input_region_leaves_corners_clear(self):
        pet=self.make_mock()
        class NativeWindow:
            def input_shape_combine_region(self,region,x,y):
                self.region=region
        class MockWindow:
            def __init__(self):
                self.native=NativeWindow()
            def get_realized(self):
                return True
            def get_window(self):
                return self.native
        pet.window=MockWindow()
        pet.update_input_region(force=True)
        region=pet.window.native.region
        self.assertFalse(region.contains_point(0,0))
        self.assertFalse(region.contains_point(0,250))
        self.assertTrue(region.contains_point(110,230))
        self.assertGreater(region.num_rectangles(),1)


class GameplayPerformanceTests(unittest.TestCase):
    def test_idle_active_and_desktop_frame_caps(self):
        self.assertEqual(animation_interval("gaming",True,True,"idle"),50)
        self.assertEqual(animation_interval("gaming",True,True,"map_running"),33)
        self.assertEqual(animation_interval("gaming",False,True),16)
        self.assertEqual(animation_interval("gaming",True,False),125)
        self.assertEqual(animation_interval("gaming",True,True,interactive=True),16)
        self.assertEqual(animation_interval("balanced",True,True,"idle"),33)
        self.assertEqual(animation_interval("smooth",True,True,"idle"),16)

    def test_old_settings_migrate_to_gameplay_defaults(self):
        settings=AppSettings.from_mapping({"rb_mode":"ground","size":420})
        self.assertEqual((settings.performance_profile,settings.visual_processing),("gaming","auto"))
        self.assertEqual(settings.size,420)
        self.assertEqual(settings.rb_mode,"ground")
        self.assertEqual(AppSettings.from_mapping({"performance_profile":"bogus"}).performance_profile,"gaming")
        self.assertEqual(AppSettings.from_mapping({"performance_profile":"smooth","visual_processing":"full"}).visual_processing,"full")

    def test_visual_policy_uses_direct_data_and_restores_ocr_on_disconnect(self):
        watcher=ScreenWatcher()
        self.assertEqual(watcher.visual_strategy(),("full","auto"))
        watcher.set_visual_policy(True,"ground","auto")
        self.assertEqual(watcher.visual_strategy(),("map","ground"))
        watcher.set_visual_policy(True,"air","auto")
        self.assertEqual(watcher.visual_strategy(),("idle","air"))
        watcher.set_visual_policy(True,"air","full")
        self.assertEqual(watcher.visual_strategy(),("full","air"))
        watcher.set_visual_policy(False,"air","auto")
        self.assertEqual(watcher.visual_strategy(),("full","air"))
        watcher.set_visual_policy(True,"auto","auto")
        self.assertEqual(watcher.visual_strategy(),("full","auto"))
        watcher.battle_config=("ground",True,"right","medium")
        self.assertEqual(watcher.visual_strategy(),("map","ground"))
        watcher.battle_config=("ground",False,"right","medium")
        self.assertEqual(watcher.visual_strategy(),("idle","ground"))

    def test_minimap_only_skips_both_ocr_passes_and_retains_new_mark(self):
        scanner=HudScanner()
        first=MinimapTests().make_frame()
        marked=MinimapTests().make_frame(((.54,.55),))
        ocr=Mock(return_value=("destroyed",))
        secondary=Mock()
        config=("auto",True,"right","medium")
        for t,frame,expected in ((0,first,()),(2,marked,()),(4,marked,("map_mark",))):
            self.assertEqual(scanner.scan(frame.crop(map_box(*frame.size)) if t else frame,"eng",t,config,ocr=ocr,secondary=secondary,
                strategy="map",mode_hint="ground",map_frame_size=frame.size if t else None),expected)
        ocr.assert_not_called();secondary.assert_not_called()
        self.assertEqual(scanner.ocr_runs,0)
        self.assertIn("OCR paused",scanner.status("Watching"))
        self.assertEqual(scanner.scan(marked,"eng",6,config,ocr=ocr,secondary=secondary),("destroyed",))
        ocr.assert_called_once()

    def test_air_idle_does_not_run_map_or_ocr(self):
        scanner=HudScanner()
        scanner.map_marks.observe=Mock()
        ocr=Mock()
        secondary=Mock()
        self.assertEqual(scanner.scan(Image.new("RGB",(1920,1080)),"eng",0,("auto",True,"right","medium"),
            ocr=ocr,secondary=secondary,strategy="idle",mode_hint="air"),())
        ocr.assert_not_called();secondary.assert_not_called()
        scanner.map_marks.observe.assert_not_called()

    def test_portal_idle_never_copies_shared_frames_and_resumes(self):
        watcher=PortalWatcher()
        watcher.set_visual_policy(True,"air","auto")
        original=watcher._publish
        def publish(status,event="",game=False):
            original(status,event,game)
            if "sharing idle" in status:
                watcher.set_visual_policy(False,"auto","auto")
            if event: watcher.stop()
        watcher._publish=publish
        with patch("portal_watch.shutil.which",return_value="/fake/tesseract"),patch("portal_watch.PipeWireFrames") as frames,patch("portal_watch.PortalSession") as session,patch("portal_watch.read_hud",return_value=("destroyed",)) as ocr:
            portal=session.return_value.__enter__.return_value
            portal.closed=False
            portal.open.return_value=(1,None,10)
            source=frames.return_value
            source.frame.return_value=Image.new("RGB",(640,360))
            watcher._run()
            self.assertEqual(source.set_conversion.call_args_list[0].args,(False,))
            self.assertEqual(source.set_conversion.call_args_list[-1].args,(True,))
            source.frame.assert_called_once()
            ocr.assert_called_once()
            self.assertIn("sharing idle",watcher.poll()[-2].status)

    def test_optional_valve_pauses_and_reopens_conversion(self):
        frames=PipeWireFrames.__new__(PipeWireFrames)
        frames.convert_enabled=True
        frames.valve=Mock();frames.sink=Mock()
        frames.set_conversion(False)
        frames.set_conversion(False)
        frames.valve.set_property.assert_called_once_with("drop",True)
        frames.set_conversion(True)
        frames.valve.set_property.assert_called_with("drop",False)
        frames.sink.emit.assert_called_once_with("try-pull-sample",0)

    def test_alpha_bands_cache_preserves_mirrored_geometry(self):
        rows=((0,2,9),(1,3,11),(4,1,7))
        self.assertEqual(alpha_bands(rows,20,1),((0,2,11),(1,1,7)))
        self.assertEqual(alpha_bands(rows,20,-1),((0,9,18),(1,13,19)))
        self.assertIs(alpha_bands(rows,20,1),alpha_bands(rows,20,1))


class FieldUpdateTests(unittest.TestCase):
    def test_notebook_throttled_save_and_reset(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"notes.json"
            notebook=FieldNotebook(path)
            notebook.record("interactions",0,"fistbump")
            notebook.record("interactions",2,"fistbump")
            notebook.record("answers",3)
            notebook.record("game_reactions",4)
            self.assertFalse(notebook.flush(14.9))
            self.assertFalse(path.exists())
            self.assertTrue(notebook.flush(15))
            self.assertEqual(json.loads(path.read_text()),{"interactions":2,"answers":1,"game_reactions":1,"actions":{"fistbump":2}})
            saved=FieldNotebook(path)
            self.assertEqual(saved.favorite(),"fistbump")
            saved.clear(16)
            self.assertEqual(FieldNotebook(path).counts,{"interactions":0,"answers":0,"game_reactions":0})

    def test_notebook_rejects_non_whitelisted_data(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"notes.json"
            path.write_text(json.dumps({"interactions":-5,"answers":"yes","game_reactions":4,"actions":{"headpat":3,"private text":9}}))
            notebook=FieldNotebook(path)
            self.assertEqual(notebook.counts,{"interactions":0,"answers":0,"game_reactions":4})
            self.assertEqual(notebook.actions,{"headpat":3})

    def test_air_instrument_transitions_debounce_and_no_startup_spam(self):
        vehicle=OwnVehicle()
        air={"valid":True,"army":"air","type":"test_plane"}
        state={"valid":True,"Vy, m/s":0,"flaps, %":0,"throttle 1, %":45}
        self.assertEqual(vehicle.update(air,state,0),("vehicle_ready",))
        high={**state,"Vy, m/s":12,"flaps, %":25,"throttle 1, %":100}
        self.assertEqual(vehicle.update(air,high,2),())
        self.assertEqual(vehicle.update(air,high,4),("air_climb","air_flaps_down","air_power_up"))
        self.assertEqual(vehicle.update(air,high,6),())
        self.assertEqual(vehicle.update(air,state,8),())
        self.assertEqual(vehicle.update(air,state,10),("air_level","air_flaps_up"))
        self.assertEqual(vehicle.update(air,{**state,"Vy, m/s":-10},12),())
        self.assertEqual(vehicle.update(air,{**state,"Vy, m/s":-10},14),("air_descent",))

    def test_ground_motion_and_recovery(self):
        vehicle=OwnVehicle()
        tank={"valid":True,"army":"tank","type":"tank_test","speed":0,"crew_current":3,"has_speed_warning":0}
        self.assertEqual(vehicle.update(tank,{},0),("vehicle_ready",))
        reverse={**tank,"speed":-10,"crew_current":2,"has_speed_warning":1}
        self.assertEqual(vehicle.update(reverse,{},30),("ground_crew","ground_moving","ground_speed"))
        self.assertEqual(vehicle.update(reverse,{},32),("ground_reverse",))
        self.assertEqual(vehicle.update(tank,{},34),("ground_crew_recovered","ground_warning_clear"))
        self.assertEqual(vehicle.update(tank,{},36),("ground_stopped",))

    def test_missing_air_fields_do_not_generate_instrument_events(self):
        vehicle=OwnVehicle()
        air={"valid":True,"army":"air","type":"test_plane"}
        vehicle.update(air,{"valid":True},0)
        self.assertEqual(vehicle.update(air,{"valid":True,"Vy, m/s":"not a number","flaps, %":-1},2),())
        self.assertEqual(vehicle.update(air,{"valid":True,"Vy, m/s":10},4),())
        self.assertEqual(vehicle.update(air,{"valid":True,"Vy, m/s":10},6),())

    def test_new_visible_damage_phrases_available_in_direct_feed(self):
        for phrase,code in (("Gun breech damaged","ground_breech"),("Oil leak","air_oil_leak"),("Crew replenishment","ground_crew_replenish")):
            self.assertIn(code,feed_events(phrase,"damage"))

    def test_battle_memory_new_context_reactions(self):
        memory=BattleMemory()
        memory.choose("assist",0)
        self.assertEqual(memory.choose("teamwork",10),("wt_team_chain","fistbump"))
        memory.choose("ground_speed",20)
        self.assertEqual(memory.choose("ground_warning_clear",28),("wt_ground_relief","relief"))
        memory.choose("air_gear_up",40)
        self.assertEqual(memory.choose("air_gear_down",70),("wt_air_return","salute"))

    def test_automatic_nap_suspended_in_battle(self):
        p=PetBrain(now=0)
        p.game_pause=True
        self.assertEqual(p.step(300,.1,500).mood,"idle")
        p.nap(True,301)
        self.assertEqual(p.step(302,.1,500).mood,"sleeping")

    def test_shy_answer_can_resume_activity_after_blush(self):
        brain=PetBrain(now=0)
        brain.blush(1)
        brain.after_blush="bookclub"
        self.assertEqual(brain.step(2,.03,300).mood,"blushing")
        self.assertEqual(brain.step(6,.03,300).mood,"bookclub")
        brain.blush(7)
        brain.after_blush="study"
        brain.start_activity("tea",8)
        self.assertEqual(brain.step(12,.03,300).mood,"tea")

    def test_reaction_queue_keeps_second_distinct_alert_and_counts_only_actual_reactions(self):
        pet=RendererTests().make_mock()
        pet.dialogue=DialogueBank()
        pet.canvas=Mock()
        pet.game_focused=False
        pet.screen_watcher=Mock()
        pet.local_watcher=Mock()
        pet.local_watcher.instrument_valid=True
        pet.local_watcher.scanner.mode="ground"
        pet.rb_mode="ground"
        pet.overlay_visible=False
        pet.next_screen_poll=0.
        pet.capture_game_active=False
        pet.local_game_active=False
        pet.screen_profile="normal"
        t=time.monotonic()
        pet.screen_watcher.poll.side_effect=[[WatchUpdate("screen","critical",t,True)],[],[]]
        pet.local_watcher.poll.side_effect=[[WatchUpdate("direct","destroyed",t,True)],[],[]]
        with TemporaryDirectory() as tmp:
            pet.notebook=FieldNotebook(Path(tmp)/"notebook.json")
            pet.poll_screen(t)
            self.assertEqual(pet.last_screen_event,"Target destroyed")
            self.assertEqual(pet.notebook.counts["game_reactions"],1)
            pet.poll_screen(t+.5)
            self.assertEqual(pet.notebook.counts["game_reactions"],1)
            pet.poll_screen(t+2)
            self.assertEqual(pet.last_screen_event,"Critical hit")
            self.assertEqual(pet.notebook.counts["game_reactions"],2)
            pet.react_to_screen("victory",preview=True)
            self.assertEqual(pet.notebook.counts["game_reactions"],2)


class ReliabilityTests(unittest.TestCase):
    def test_player_matching_does_not_read_into_other_names(self):
        line="[TAG] Alice (Fox) destroyed Bob (T-34 (1942))"
        self.assertEqual(feed_events(line,"damage","Alice"),("destroyed",))
        self.assertEqual(feed_events(line,"damage","Bob"),("lost",))
        self.assertEqual(feed_events(line,"damage","Ali"),("feed_destroyed",))
        self.assertEqual(feed_events(line,"damage"),("feed_destroyed",))
        self.assertEqual(feed_events("Jan (I-16) zestrzelił Adam (I-15)","damage","Jan"),("own_shot_down",))
        self.assertEqual(feed_events("Pilot (A) shot down Someone (B)","events"),("feed_shot_down",))
        self.assertEqual(feed_events("X (A) critically damaged Y (C)","damage","y"),("own_critical_taken",))
        self.assertEqual(feed_events("X (A) set afire Y (C)","damage","Y"),("own_fire_hit",))
        self.assertEqual(feed_events("Target destroyed +150","events"),("destroyed",))
        self.assertEqual(feed_events("Track damaged","damage"),("ground_track",))
        self.assertEqual(feed_events("Our team has captured zone A","events"),("feed_ally_zone",))
        self.assertEqual(feed_events("WrOga drużyna przejęła strefę","events"),("feed_enemy_zone",))

    def test_objective_transitions_only(self):
        from local_game import MissionTracker
        m=MissionTracker()
        def payload(state):
            return dict(status="running",objectives=[dict(text="Capture A",status=state,primary=True)])
        self.assertEqual(m.update(payload("completed")),())
        self.assertEqual(m.update(payload("in_progress")),())
        self.assertEqual(m.update(payload("completed")),("objective_complete",))
        self.assertEqual(m.update(payload("completed")),())
        self.assertNotIn("Capture A",repr(m.previous))
        self.assertEqual(m.update(dict(status="running",objectives=None)),())
        self.assertEqual(m.update(payload("failed")),())
        self.assertEqual(m.update(payload("in_progress")),())
        self.assertEqual(m.update(payload("failed")),("objective_failed",))

    def test_feed_burst_excludes_chat_and_old_rows(self):
        cur=FeedCursor()
        cur.update(dict(events=[],damage=[]),True)
        rows=[dict(id=i,msg="Name (Fox) destroyed XYZ") for i in range(1,3)]
        rows.append(dict(id=3,msg="Mission accomplished",sender="User",mode="all"))
        self.assertEqual(cur.update(dict(damage=rows),True)[0],("feed_burst",))
        self.assertEqual(cur.update(dict(damage=rows),True)[0],())
        self.assertNotIn("Name",repr(cur.seen))

    def test_empty_hud_cannot_silence_screen(self):
        pet=DesktopPet.__new__(DesktopPet)
        pet.screen_watcher=ScreenWatcher()
        local=pet.local_watcher=LocalWatcher()
        local.hud_available=local.instrument_valid=True
        local.scanner.mode="air"
        pet.sync_visual_policy()
        self.assertEqual(pet.screen_watcher.visual_strategy(),("full","air"))
        local.last_hud_match=time.monotonic()
        pet.sync_visual_policy()
        self.assertEqual(pet.screen_watcher.visual_strategy(),("idle","air"))
        local.last_hud_match-=16
        pet.sync_visual_policy()
        self.assertEqual(pet.screen_watcher.visual_strategy(),("full","air"))

    def test_direct_mode_releases_screen_and_keeps_connected_feed(self):
        pet=RendererTests().make_mock()
        pet.screen_watcher=watcher=Mock()
        pet.screen_enabled=True
        pet.local_watcher=direct=LocalWatcher()
        pet.play_without_capture()
        watcher.stop.assert_called_once()
        self.assertFalse(pet.screen_enabled)
        self.assertIsNone(pet.screen_watcher)
        self.assertIs(pet.local_watcher,direct)
        self.assertEqual(pet.performance_profile,"gaming")

    def test_feed_prefers_battle_over_motion(self):
        gate=FeedGate()
        self.assertEqual(gate.offer(("ground_reverse","feed_fire","ground_stopped"),0,"normal"),"feed_fire")
        self.assertIsNone(gate.offer((),4,"normal"))

    def test_delayed_ocr_and_map_only(self):
        from screen_watch import scan_delay
        self.assertEqual(scan_delay(2,1.5,"auto"),6.)
        self.assertEqual(scan_delay(2,1.5,"full"),.5)
        w=ScreenWatcher()
        w.set_visual_policy(False,"auto","map")
        self.assertEqual(w.visual_strategy(),("map","ground"))

    def test_listener_handles_flat_wayland_root_and_holds_pose(self):
        from types import SimpleNamespace
        from gestures import sprite_rect
        pet=RendererTests().make_mock()
        pet.bank=SpriteBank(360)
        pet.set_frame("walk_3")
        pet.animator=Motion(current=("walk_3",1))
        pet.headpat_gesture=HeadpatGesture()
        pet.preview_pat=HeadpatGesture()
        pet.dialogue=DialogueBank()
        pet.canvas=Mock()
        pet.mouse_headpats=pet.overlay_visible=True
        pet.grab=pet.menu=None
        pet.last_mood="walking"
        pet.brain.pose.x=50
        pet.game_focused=True
        pet.performance_profile="gaming"
        pet.last_cpu_poll=pet.last_tick=start=time.monotonic()
        pet.poll_screen=Mock()
        rect=sprite_rect(pet.frame,pet.width/2,pet.total_h-2,pet.animator)
        x,y,w,h=head_bounds(*rect,"walk_3",1)
        for i in range(32):
            t=start+i*.1
            event=SimpleNamespace(x=x+w/2+(-1)**i*5,y=y+h/2,x_root=42,y_root=42,state=0)
            with patch("pet.time.monotonic",return_value=t):
                pet.motion(None,event)
                if i<30:
                    pet.tick()
                    self.assertEqual(pet.brain.pose.x,50)
                    self.assertEqual(pet.frame_name,"walk_3")
        self.assertEqual(pet.brain.activity_name,"patted")
        self.assertIn(pet.bubble,pet.dialogue.lines["patted"])

    def test_preview_uses_actual_sprite_position_and_rejects_body(self):
        from types import SimpleNamespace
        from control_panel import ControlPanel
        from gestures import sprite_rect
        pet=RendererTests().make_mock()
        pet.bank=SpriteBank(360)
        pet.set_frame("idle")
        pet.animator=Motion(squash=1.012,lift=6,sway=2)
        pet.headpat_gesture=HeadpatGesture()
        pet.preview_pat=HeadpatGesture()
        pet.dialogue=DialogueBank()
        pet.canvas=Mock()
        pet.mouse_headpats=True
        pet.grab=pet.menu=None
        panel=SimpleNamespace(pet=pet,preview_press=None,preview_pat=pet.preview_pat,live_preview=True,refresh=Mock())
        widget=Mock()
        widget.get_allocation.return_value=SimpleNamespace(width=300,height=286)
        rect=sprite_rect(pet.frame,150,283,pet.animator,min(250/360,282/pet.bank.max_width))
        x,y,w,h=head_bounds(*rect)
        start=time.monotonic()
        for i in range(80):
            event=SimpleNamespace(x=x+w/2+(-1)**i*3,y=y+(130 if i<40 else h/2),x_root=0,y_root=0,state=0)
            with patch("pet.time.monotonic",return_value=start+i*.1):
                ControlPanel.preview_moved(panel,widget,event)
            if i<70: self.assertNotEqual(pet.brain.activity_name,"patted")
        self.assertEqual(pet.brain.activity_name,"patted")
        panel.refresh.assert_called_once()

    def test_fresh_events_survive_partial_connection(self):
        worker=LocalWatcher("lively")
        worker.nickname="Alice"
        clock=[50.]
        updates=[]
        def fetch(path):
            if path=="/indicators": return {"valid":False}
            if path=="/mission.json": raise LocalGameError()
            rows=[] if clock[0]<51 else [dict(id=1,msg="Alice (A) shot down Bob (B)")]
            return {"events":[],"damage":rows}
        def wait(delay):
            clock[0]+=delay
            if clock[0]>56: worker.stop()
        worker.stop_event.wait=wait
        with patch("local_game.time.monotonic",side_effect=lambda:clock[0]),patch("local_game.fetch_json",side_effect=fetch):
            worker._run()
        updates=worker.poll()
        self.assertEqual(sum(u.event=="own_shot_down" for u in updates),1)
        self.assertFalse(any("Alice" in u.status or "Bob" in u.status for u in updates))


if __name__=="__main__":
    unittest.main()
