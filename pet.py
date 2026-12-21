#!/usr/bin/env python3
"""A local GTK desktop pet for X11 and Wayland layer-shell compositors."""
import argparse
from functools import lru_cache
import math
from pathlib import Path
import random
import sys
import time

import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Gio
from PIL import Image

from pet_logic import PetBrain, read_cpu_snapshot, cpu_percent, ACTIVITIES
from sprite_bank import SpriteBank, frame_for, frame_from_image
from dialogue import DialogueBank, Question, Choice
from journal import Journal, FieldNotebook
from settings import AppSettings, load as load_settings, save as save_settings
from motion import Motion, paint_character, revealed_lines, ease, approach
from screen_watch import ScreenWatcher, EVENTS, BattleMemory, WT_PRIORITY, LOCAL_EVENTS, MAJOR_EVENTS, REACTION_RANK, FIELD_REPORTS
from gestures import HeadpatGesture, sprite_rect, observe_sprite, head_bounds
from portal_watch import PortalWatcher
from local_game import LocalWatcher
from map_watch import parking_x

ASSET = Path(__file__).resolve().with_name("character.webp")
BUBBLE_HEIGHT = 194
QUESTION_HEIGHT = 184
CHAT_INTERVALS = {"quiet": (0,0), "normal": (18,36), "chatty": (8,18)}


def animation_interval(profile,game_active,visible,mood="idle",interactive=False):
    """Time-based animation stays smooth without a constant 60 Hz wakeup."""
    if not visible: return 125
    if profile=="smooth" or interactive or not game_active: return 16
    if profile=="balanced": return 33
    return 50 if mood in ("idle","sitting","sleeping","busy") else 33


@lru_cache(maxsize=192)
def alpha_bands(rows,width,facing):
    groups={}
    for y,left,right in rows:
        if facing<0: left,right=width-right,width-left
        band=y//4
        if band not in groups: groups[band]=[left,right]
        else:
            groups[band][0]=min(groups[band][0],left)
            groups[band][1]=max(groups[band][1],right)
    return tuple((band,left,right) for band,(left,right) in groups.items())


def load_sprite(height):
    """Old single-frame interface retained for headless rendering checks."""
    with Image.open(ASSET) as source:
        frame = frame_from_image(source, height)
    return frame.surface, frame.rows


def fill_rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def fit_text(cr, text, width):
    """Ellipsize a single line, including unusually long custom phrases."""
    if cr.text_extents(text).x_advance <= width:
        return text
    while text and cr.text_extents(text+"…").x_advance > width:
        text = text[:-1]
    return text+"…"


def wrap_text(cr, text, width, max_lines=4):
    words = text.split()
    lines, line = [], ""
    for word in words:
        trial = (line+" "+word).strip()
        if line and cr.text_extents(trial).x_advance > width:
            lines.append(line)
            line = ""
        if cr.text_extents(word).x_advance > width:
            if line:
                lines.append(line)
                line = ""
            # Break a long indivisible token across lines instead of clipping.
            part=""
            for letter in word:
                if part and cr.text_extents(part+letter).x_advance > width:
                    lines.append(part)
                    part=letter
                else:
                    part+=letter
            line=part
        else:
            line=(line+" "+word).strip()
    if line:
        lines.append(line)
    if len(lines)>max_lines:
        lines=lines[:max_lines]
        lines[-1]=fit_text(cr,lines[-1]+"…",width)
    return lines or [""]


def text_centered(cr, text, x, baseline):
    ext=cr.text_extents(text)
    cr.move_to(x-ext.width/2-ext.x_bearing,baseline)
    cr.show_text(text)


class DesktopPet:
    def __init__(self, height, stationary, chatter="normal", dialogue_path=None, application=None, show_overlay=True, overlay_reason=""):
        self.application=application
        self.overlay_supported=not bool(overlay_reason)
        self.overlay_warning=overlay_reason
        self.overlay_visible=False
        self.window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        if application is not None:
            self.window.set_application(application)
        self.window.set_title("Yukari Akiyama — Desktop Goblin")
        self.window.set_wmclass("desktop-goblin", "DesktopGoblin")
        self.window.set_decorated(False)
        self.window.set_resizable(False)
        self.window.set_app_paintable(True)
        self.window.set_accept_focus(False)
        self.window.set_focus_on_map(False)
        self.window.set_skip_taskbar_hint(True)
        self.window.set_skip_pager_hint(True)

        screen = self.window.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            self.window.set_visual(visual)

        self.display = Gdk.Display.get_default()
        self.is_wayland = "wayland" in self.display.__gtype__.name.lower()
        self.layer = None
        self.monitor = self.display.get_primary_monitor() or self.display.get_monitor(0)
        if self.monitor is None:
            raise RuntimeError("No desktop monitor detected.")
        self.workarea = self.monitor.get_workarea()
        height = min(height,max(140,self.workarea.height-BUBBLE_HEIGHT-50))

        if self.is_wayland:
            try:
                gi.require_version("GtkLayerShell", "0.1")
                from gi.repository import GtkLayerShell
                if not GtkLayerShell.is_supported():
                    raise RuntimeError("Your compositor does not support layer shell.")
                self.layer = GtkLayerShell
            except (ImportError,ValueError,RuntimeError) as error:
                self.overlay_supported=False
                self.overlay_warning="This Wayland compositor does not support layer-shell. Yukari is still available in the control panel."
            if self.layer:
                self.layer.init_for_window(self.window)
                self.layer.set_namespace(self.window, "desktop-goblin")
                self.layer.set_layer(self.window, self.layer.Layer.OVERLAY)
                self.layer.set_monitor(self.window, self.monitor)
                self.layer.set_anchor(self.window, self.layer.Edge.LEFT, True)
                self.layer.set_anchor(self.window, self.layer.Edge.BOTTOM, True)
                self.layer.set_exclusive_zone(self.window,-1)
                self.layer.set_keyboard_mode(self.window,self.layer.KeyboardMode.NONE)
        else:
            self.window.set_keep_above(True)
            self.window.stick()
            self.window.set_type_hint(Gdk.WindowTypeHint.UTILITY)

        self.canvas = Gtk.DrawingArea()
        self.canvas.add_events(Gdk.EventMask.BUTTON_PRESS_MASK |
                               Gdk.EventMask.BUTTON_RELEASE_MASK |
                               Gdk.EventMask.POINTER_MOTION_MASK |
                               Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.window.add(self.canvas)
        self.canvas.connect("draw", self.draw)
        self.canvas.connect("button-press-event", self.press)
        self.canvas.connect("button-release-event", self.release)
        self.canvas.connect("motion-notify-event", self.motion)
        self.canvas.connect("leave-notify-event",self.pointer_left)
        self.window.connect("destroy",lambda *_:application.quit() if application is not None else Gtk.main_quit())
        self.window.connect("realize", lambda *_: self.update_input_region(force=True))

        self.height = height
        self.bank = SpriteBank(height)
        self.frame_name = "idle"
        self.frame = self.bank[self.frame_name]
        self.sprite = self.frame.surface
        self.alpha_rows = self.frame.rows
        self.recalc_size()
        now = time.monotonic()
        self.brain = PetBrain(x=max(0, self.workarea.width - self.width - 30), now=now)
        self.brain.speed = height * 0.36
        self.brain.set_wandering(not stationary, now)
        self.bottom = 12.0
        self.last_tick = now
        self.last_cpu_poll = 0.0
        self.cpu_snapshot = None
        self.dialogue = DialogueBank(dialogue_path)
        if self.dialogue.warning:
            print(self.dialogue.warning, file=sys.stderr)
        settings=getattr(application,"settings",AppSettings())
        self.auto_activities=settings.auto_activities
        self.floating_speech=settings.floating_speech
        self.smooth_motion=settings.smooth_motion
        self.typewriter=settings.typewriter
        self.mouse_headpats=settings.mouse_headpats
        self.headpat_gesture=HeadpatGesture()
        self.preview_pat=HeadpatGesture()
        self.screen_enabled=settings.screen_enabled
        self.screen_mode=settings.screen_mode
        self.screen_language=settings.screen_language
        self.screen_interval=settings.screen_interval
        self.screen_profile=settings.screen_profile
        self.rb_mode=settings.rb_mode
        self.minimap_alerts=settings.minimap_alerts
        self.map_side=settings.map_side
        self.map_size=settings.map_size
        self.performance_profile=settings.performance_profile
        self.visual_processing=settings.visual_processing
        self.map_home_bottom=None
        self.last_render=-1e9
        self.battle_memory=BattleMemory()
        self.screen_watcher=None
        self.local_watcher=None
        self.game_nickname=""
        self.local_status="Off — no local game connection"
        self.capture_game_active=False
        self.local_game_active=False
        self.screen_event_seen={}
        self.pending_screen_events={}
        self.next_reaction_at=0.
        self.screen_reactions_delivered=0
        self.screen_status="Off — no screen capture"
        self.last_screen_event="No reactions yet"
        self.game_focused=False
        self.next_screen_poll=now
        self.animator=Motion(changed_at=now,enabled=self.smooth_motion)
        self.hover_choice=None
        self.brain.idle_rest=settings.idle_rest
        self.next_activity=now+random.uniform(20,35)
        self.journal=Journal()
        self.notebook=FieldNotebook()
        self.chatter = chatter
        self.bubble = self.dialogue.say("startup")
        self._log("Yukari",self.bubble)
        self.bubble_started=now
        self.bubble_until = now + 6
        self.next_talk = now + (12 if chatter=="chatty" else 20)
        self.next_question = now + (18 if chatter=="chatty" else 30)
        self.last_rage_speech = -1000.0
        self.last_mood = "idle"
        self.animation_started = now
        self.grab = None
        self.region_key = None
        self.position_key = None
        self.menu = None
        self.set_overlay_visible(show_overlay,persist=False)
        self.restart_screen_watch()
        self.tick_source=GLib.timeout_add(16,self.scheduled_tick)

    def notify_settings(self):
        app=getattr(self,"application",None)
        if app is not None:
            app.persist()

    def set_overlay_visible(self,enabled,persist=True):
        self.overlay_visible=bool(enabled and self.overlay_supported)
        if self.overlay_visible:
            self.window.show_all()
            self.position(force=True)
            self.update_input_region(force=True)
        else:
            self.window.hide()
        if persist:
            self.notify_settings()

    def set_wandering(self,enabled):
        self.brain.set_wandering(enabled,time.monotonic())
        self.notify_settings()

    def perform(self,action,gesture_verified=False):
        """One shared action path for the pet menu and the control window."""
        now=time.monotonic()
        if action=="headpat" and not gesture_verified:
            return False
        if action=="sorry" and now>=self.brain.rage_until:
            return False
        self.reset_pats()
        if action=="ask":
            return self.show_question(manual=True)
        if action=="panel":
            if self.application is not None:
                self.application.open_panel()
            return
        if action=="quit":
            if self.application is not None:
                self.application.quit()
            else:
                self.window.destroy()
            return
        if action=="surprise":
            action=random.choice(("fistbump","lookout","bookclub","rally","breather","study","ponder","showcase","inspect","gift","tea","dance"))
        self.cancel_question()
        notebook=getattr(self,"notebook",None)
        if notebook is not None and action in notebook.action_names():
            notebook.record("interactions",now,action)
        if action=="poke":
            reaction=self.brain.poke(now)
            if reaction!="rage":
                self.speak(reaction)
            elif now-self.last_rage_speech>=0.9:
                self.last_rage_speech=now
                self.speak("rage")
                self.rage_prompt_dismissed=False
                self.rage_question=Question(self.bubble,(
                    Choice("I'm sorry","Thank you. Let's start over!","none"),
                    Choice("I'll give you space","Okay... just a little quiet time, please.","none")
                ),key="rage_context")
                self.update_input_region(force=True)
        elif action in ACTIVITIES:
            self.brain.start_activity(action,now)
            if action in ("headpat","highfive","gift","snack","fistbump","comfort","breather","relief"):
                self.brain.calm(now)
            self.speak(ACTIVITIES[action][0])
        elif action=="sorry":
            self.brain.calm(now)
            self.brain.start_activity("reconcile",now)
            self.rage_prompt_dismissed=True
            self.speak("sorry")
        elif action=="tank":
            self.brain.wave(now)
            self.speak("tank")
        elif action=="compliment":
            self.brain.blush(now)
            self.speak("blush")
        elif action=="wave":
            self.brain.wave(now)
            self.speak("click")
        elif action=="jump":
            self.brain.interact(now)
            self.speak("jump")
        elif action=="sit":
            seated=self.brain.manual_sit or self.last_mood=="sitting"
            self.brain.sit(not seated,now)
            self.speak("idle" if seated else "sitting")
        elif action=="nap":
            asleep=self.brain.manual_nap or self.last_mood=="sleeping"
            self.brain.nap(not asleep,now)
            self.speak("wake" if asleep else "sleep")
        elif action=="floor":
            self.bottom=12
            self.position(force=True)
            self.speak("floor")

    def recalc_size(self):
        self.sprite_w = self.sprite.get_width()
        self.width = max(300, self.bank.max_width + 20)
        self.total_h = self.bank.max_height + BUBBLE_HEIGHT + 35
        self.window.set_size_request(self.width, self.total_h)
        self.canvas.set_size_request(self.width, self.total_h)
        self.window.resize(self.width, self.total_h)

    def scale(self, height):
        height=min(height,max(140,self.workarea.height-BUBBLE_HEIGHT-50))
        old = self.width
        self.height = height
        self.bank = SpriteBank(height)
        self.brain.speed = height * 0.36
        self.set_frame(self.frame_name)
        self.animator.previous=self.animator.current
        self.recalc_size()
        self.brain.pose.x += (old - self.width) / 2
        self.clamp_position()
        self.position(force=True)
        self.update_input_region(force=True)
        self.canvas.queue_draw()
        self.notify_settings()

    def set_frame(self, name):
        self.frame_name = name
        self.frame = self.bank[name]
        self.sprite = self.frame.surface
        self.alpha_rows = self.frame.rows
        self.sprite_w = self.frame.width

    def facing(self):
        # The front-facing artwork does not change direction.
        return self.brain.pose.face if getattr(self,"frame_name","idle").startswith(("walk_","point_")) else 1

    def clamp_position(self):
        self.brain.pose.x = min(max(0, self.brain.pose.x), max(0, self.workarea.width-self.width))
        self.bottom = min(max(0, self.bottom), max(0, self.workarea.height-self.total_h))

    def position(self, force=False):
        if not getattr(self,"overlay_visible",True):
            return
        self.clamp_position()
        x, bottom = round(self.brain.pose.x), round(self.bottom)
        key = (x, bottom)
        if key == self.position_key and not force:
            return
        self.position_key = key
        if self.layer:
            # Margins are relative to the monitor edge for an overlay surface
            # with exclusive zone -1; keep inside the desktop work area.
            geom = self.monitor.get_geometry()
            left_pad = self.workarea.x - geom.x
            bottom_pad = geom.y + geom.height - (self.workarea.y + self.workarea.height)
            self.layer.set_margin(self.window, self.layer.Edge.LEFT, max(0, x + left_pad))
            self.layer.set_margin(self.window, self.layer.Edge.BOTTOM, max(0, bottom + bottom_pad))
        else:
            self.window.move(self.workarea.x+x, self.workarea.y+self.workarea.height-self.total_h-bottom)

    def sprite_origin(self):
        animator=getattr(self,"animator",None)
        lift=animator.lift if animator else self.brain.pose.lift
        sway=animator.sway if animator else 0
        return (round((self.width-self.sprite_w)/2+sway),
                self.total_h-self.sprite.get_height()-3-round(lift))

    def active_question(self):
        now=time.monotonic()
        if now<getattr(self.brain,"rage_until",0):
            return None if getattr(self,"rage_prompt_dismissed",False) else getattr(self,"rage_question",None)
        dialogue=getattr(self,"dialogue",None)
        return dialogue.current(now) if dialogue else None

    def question_layout(self):
        question=self.active_question()
        if not question:
            return None
        # Stable answer hit targets: anchor to the pose's unanimated top.
        key=(question,self.width,self.total_h,self.sprite.get_height())
        if getattr(self,"question_layout_key",None)==key:
            return self.question_layout_value
        x,w=8,self.width-16
        if not hasattr(self,"measure_context"):
            self.measure_context=cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32,1,1))
        cr=self.measure_context
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(13)
        lines=wrap_text(cr,question.prompt,w-28,3)
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(12)
        answers=[wrap_text(cr,c.label,w-44,2) for c in question.choices]
        sizes=[max(28,12+len(a)*15) for a in answers]
        h=34+len(lines)*17+8+sum(sizes)+5+10
        y=max(4,self.total_h-self.sprite.get_height()-3-h-13)
        top=y+34+len(lines)*17+8
        boxes=((x+10,top,w-20,sizes[0]),(x+10,top+sizes[0]+5,w-20,sizes[1]))
        self.question_layout_key=key
        self.question_layout_value=((x,y,w,h),lines,boxes,answers)
        return self.question_layout_value

    def question_panel(self):
        layout=self.question_layout()
        return layout[0] if layout else (0,0,0,0)

    def answer_boxes(self):
        layout=self.question_layout()
        return layout[2] if layout else ()

    def choice_at(self,x,y):
        for i,(bx,by,bw,bh) in enumerate(self.answer_boxes()):
            if bx<=x<bx+bw and by<=y<by+bh:
                return i
        return None

    def update_input_region(self, force=False):
        if not getattr(self,"overlay_visible",True) or not self.window.get_realized():
            return
        sx, sy = self.sprite_origin()
        bucket=sy//4
        face=self.facing()
        boxes=self.answer_boxes()
        animator=getattr(self,"animator",None)
        previous=animator.previous if animator and animator.blend(time.monotonic())<1 else None
        key=(self.height,getattr(self,"frame_name","idle"),sx//3,bucket,face,boxes,previous)
        if not force and key==self.region_key:
            return
        self.region_key=key
        region=cairo.Region()
        def add_rows(rows,width,height,facing,origin_x,origin_y):
            pad=9 if animator and animator.enabled else 3
            for band,left,right in alpha_bands(tuple(rows),width,facing):
                yy=origin_y+band*4-pad
                region.union(cairo.RectangleInt(round(origin_x+left-pad),round(yy),
                                                right-left+2*pad,4+2*pad+4))
        add_rows(self.alpha_rows,self.sprite_w,self.sprite.get_height(),face,sx,bucket*4)
        if previous is not None:
            frame=self.bank[previous[0]]
            add_rows(frame.rows,frame.width,frame.height,previous[1],
                     (self.width-frame.width)/2+animator.sway,self.total_h-frame.height-3-animator.lift)
        for bx,by,bw,bh in boxes:
            region.union(cairo.RectangleInt(round(bx),round(by),round(bw),round(bh)))
        self.window.get_window().input_shape_combine_region(region, 0, 0)

    def _log(self,speaker,message):
        journal=getattr(self,"journal",None)
        if journal is not None:
            journal.append(speaker,message)

    def set_auto_activities(self,enabled):
        self.auto_activities=bool(enabled)
        self.next_activity=time.monotonic()+random.uniform(20,35)
        self.notify_settings()

    def set_floating_speech(self,enabled):
        self.floating_speech=bool(enabled)
        self.canvas.queue_draw()
        self.notify_settings()

    def set_idle_rest(self,enabled):
        self.brain.idle_rest=bool(enabled)
        self.notify_settings()

    def set_smooth_motion(self,enabled):
        self.smooth_motion=bool(enabled)
        self.animator.enabled=self.smooth_motion
        self.notify_settings()

    def set_typewriter(self,enabled):
        self.typewriter=bool(enabled)
        self.notify_settings()

    def reset_pats(self):
        for gesture in (getattr(self,"headpat_gesture",None),getattr(self,"preview_pat",None)):
            if gesture: gesture.reset()

    def pat_tracking(self,now):
        return any(g is not None and g.tracking(now) for g in
                   (getattr(self,"headpat_gesture",None),getattr(self,"preview_pat",None)))

    def rub_head(self,gesture,frame,rect,event,now):
        held=Gdk.ModifierType.BUTTON1_MASK|Gdk.ModifierType.BUTTON2_MASK|Gdk.ModifierType.BUTTON3_MASK
        enabled=(self.mouse_headpats and not (getattr(event,"state",0)&held)
                 and self.grab is None and self.menu is None and now>=self.brain.rage_until)
        if observe_sprite(gesture,frame,self.frame_name,self.facing(),rect,event.x,event.y,now,enabled):
            self.reset_pats()
            self.headpat_gesture.last_pat=self.preview_pat.last_pat=now
            self.perform("headpat",gesture_verified=True)
            return True
        return False

    def set_mouse_headpats(self,enabled):
        self.mouse_headpats=bool(enabled)
        self.reset_pats()
        self.notify_settings()

    def restart_screen_watch(self):
        if self.screen_watcher is not None:
            self.screen_watcher.stop()
        self.screen_watcher=None
        self.pending_screen_events={}
        self.capture_game_active=False
        self.game_focused=getattr(self,"local_game_active",False)
        self.brain.game_pause=self.game_focused
        if self.screen_enabled:
            self.screen_status="Starting local screen awareness…"
            self.screen_watcher=ScreenWatcher(self.screen_mode,self.screen_language,self.screen_interval,self.screen_profile,self.battle_config())
            self.sync_visual_policy()
            self.screen_watcher.start()
        else:
            self.screen_status="Off — no screen capture"

    def portal_sharing(self):
        watcher=self.screen_watcher
        return isinstance(watcher,PortalWatcher) and not watcher.finished.is_set()

    def toggle_portal_watch(self):
        if self.portal_sharing():
            self.screen_enabled=False
            self.restart_screen_watch()
            self.notify_settings()
            return
        if self.screen_watcher is not None:
            self.screen_watcher.stop()
        # Explicit temporary share, never restored automatically at startup.
        self.screen_enabled=False
        self.capture_game_active=False
        self.game_focused=getattr(self,"local_game_active",False)
        self.brain.game_pause=self.game_focused
        self.screen_status="Preparing window sharing. Choose the War Thunder window, not another app."
        self.screen_watcher=PortalWatcher(self.screen_language,self.screen_interval,self.screen_profile,self.battle_config())
        self.sync_visual_policy()
        self.screen_watcher.start()
        self.notify_settings()

    def local_connected(self):
        watcher=getattr(self,"local_watcher",None)
        return isinstance(watcher,LocalWatcher) and not watcher.finished

    def set_game_nickname(self,name):
        self.game_nickname=name.strip()[:64]
        if self.local_connected(): self.local_watcher.nickname=self.game_nickname

    def play_without_capture(self):
        # Stop any automatic watcher or portal session, including its video
        # producer. No dormant share is needed in this mode.
        self.screen_enabled=False
        self.restart_screen_watch()
        self.performance_profile="gaming"
        if not self.local_connected(): self.toggle_local_watch()
        self.notify_settings()

    def toggle_local_watch(self):
        if self.local_connected():
            self.local_watcher.stop()
            self.local_watcher=None
            self.pending_screen_events={}
            self.local_game_active=False
            self.local_status="Off — no local game connection"
            self.game_focused=getattr(self,"capture_game_active",False)
            self.brain.game_pause=self.game_focused
            self.sync_visual_policy()
            return
        self.local_status="Connecting to War Thunder on this computer…"
        self.local_watcher=LocalWatcher(self.screen_profile,self.battle_config(),self.screen_interval)
        self.local_watcher.nickname=getattr(self,"game_nickname","")
        self.local_watcher.start()

    def update_screen_watch_settings(self):
        if self.local_connected():
            self.local_watcher.configure(self.screen_language,self.screen_interval,self.screen_profile,self.battle_config())
        if self.portal_sharing():
            self.screen_watcher.configure(self.screen_language,self.screen_interval,self.screen_profile,self.battle_config())
        else:
            self.restart_screen_watch()

    def set_screen_enabled(self,enabled):
        self.screen_enabled=bool(enabled)
        self.restart_screen_watch()
        self.notify_settings()

    def set_screen_mode(self,mode):
        if mode in ("war_thunder","desktop") and mode!=self.screen_mode:
            self.screen_mode=mode
            self.update_screen_watch_settings()
            self.notify_settings()

    def set_screen_language(self,language):
        if language in ("eng","pol","eng+pol") and language!=self.screen_language:
            self.screen_language=language
            self.update_screen_watch_settings()
            self.notify_settings()

    def set_screen_interval(self,interval):
        if interval in (1.2,2.0,4.0) and interval!=self.screen_interval:
            self.screen_interval=interval
            self.update_screen_watch_settings()
            self.notify_settings()

    def set_screen_profile(self,profile):
        if profile in ("quiet","normal","lively") and profile!=self.screen_profile:
            self.screen_profile=profile
            self.update_screen_watch_settings()
            self.notify_settings()

    def sync_visual_policy(self):
        watcher=getattr(self,"screen_watcher",None)
        if watcher is None: return
        local=getattr(self,"local_watcher",None)
        available=isinstance(local,LocalWatcher) and local.hud_recent(time.monotonic())
        hint=local.scanner.mode if local is not None and local.instrument_valid else "auto"
        watcher.set_visual_policy(available,hint,getattr(self,"visual_processing","auto"))

    def set_performance_profile(self,value):
        if value in ("gaming","balanced","smooth"):
            self.performance_profile=value
            self.notify_settings()

    def set_visual_processing(self,value):
        if value in ("auto","full","map"):
            self.visual_processing=value
            if value=="map":
                self.rb_mode="ground"
                self.minimap_alerts=True
                self.update_battle_config()
            self.sync_visual_policy()
            self.notify_settings()

    def battle_config(self):
        return (getattr(self,"rb_mode","auto"),getattr(self,"minimap_alerts",True),
                getattr(self,"map_side","right"),getattr(self,"map_size","medium"))

    def set_rb_mode(self,value):
        if value in ("auto","air","ground"):
            self.rb_mode=value
            if value=="air" and getattr(self,"visual_processing","auto")=="map": self.visual_processing="auto"
            self.update_battle_config()

    def set_minimap_alerts(self,value):
        self.minimap_alerts=bool(value)
        if not value:
            if getattr(self,"visual_processing","auto")=="map": self.visual_processing="auto"
            self.brain.cancel_map_trip()
        self.update_battle_config()

    def set_map_side(self,value):
        if value in ("right","left"):
            self.map_side=value
            self.update_battle_config()

    def set_map_size(self,value):
        if value in ("small","medium","large"):
            self.map_size=value
            self.update_battle_config()

    def update_battle_config(self):
        if getattr(self,"screen_watcher",None) is not None:
            self.screen_watcher.battle_config=self.battle_config()
        if self.local_connected():
            self.local_watcher.battle_config=self.battle_config()
        self.sync_visual_policy()
        self.notify_settings()

    def resolved_rb_mode(self):
        mode=getattr(self,"rb_mode","auto")
        if mode!="auto": return mode
        local=getattr(self,"local_watcher",None)
        if local and local.instrument_valid and local.scanner.mode!="auto":
            return local.scanner.mode
        watcher=getattr(self,"screen_watcher",None)
        return watcher.scanner.mode if watcher else "auto"

    def start_minimap_trip(self,now):
        if not (getattr(self,"overlay_visible",False) and getattr(self,"minimap_alerts",True)):
            return False
        side=getattr(self,"map_side","right")
        point_width=max(self.bank["point_1"].width,self.bank["point_2"].width)
        target=parking_x(self.workarea.width,self.workarea.height,self.width,side,getattr(self,"map_size","medium"),point_width)
        self.map_home_bottom=self.bottom
        self.brain.start_map_trip(target,now,1 if side=="right" else -1)
        return True

    def react_to_screen(self,event,preview=False):
        if event not in EVENTS:
            return False
        label,action=EVENTS[event]
        now=time.monotonic()
        if not preview and (self.pat_tracking(now) or self.brain.dragging or self.brain.manual_nap or self.brain.pose.mood=="rage"):
            return False
        if preview or getattr(self,"game_focused",False) or event in MAJOR_EVENTS:
            self.cancel_question()
        elif self.active_question() or self.dialogue.pending:
            return False
        keep_pointing=(not preview and self.brain.map_phase and event not in ("victory","defeat","lost","draw"))
        if keep_pointing and event not in MAJOR_EVENTS and event not in FIELD_REPORTS: return False
        if not preview and self.brain.activity_name=="patted" and now<self.brain.activity_until-1.0: return False
        if not hasattr(self,"battle_memory"):
            self.battle_memory=BattleMemory()
        category,action=self.battle_memory.choose(event,now,preview=preview)
        mode=self.resolved_rb_mode()
        if mode in ("air","ground"):
            specialised="wt_"+mode+"rb_"+category.removeprefix("wt_")
            if specialised in self.dialogue.lines:
                category=specialised
        minimap_event=event in ("scouted","map_ping","map_mark")
        if keep_pointing:
            self.say(self.dialogue.say(category))
        elif minimap_event and (preview or mode=="ground" or event in ("scouted","map_mark")) and self.start_minimap_trip(now):
            self.say(self.dialogue.say(category),8.0)
        else:
            self.brain.start_activity(action,now)
            self.say(self.dialogue.say(category))
        self.last_screen_event=("Test: " if preview else "")+label
        self.next_talk=now+20
        return True

    def poll_screen(self,now):
        local=getattr(self,"local_watcher",None)
        watcher=getattr(self,"screen_watcher",None)
        if (watcher is None and local is None) or now<self.next_screen_poll:
            return
        self.next_screen_poll=now+.25
        self.sync_visual_policy()
        sources=[]
        if watcher is not None:
            rect=None
            if self.overlay_visible:
                rect=(self.workarea.x+round(self.brain.pose.x),
                      self.workarea.y+self.workarea.height-self.total_h-round(self.bottom),self.width,self.total_h)
            watcher.set_overlay_rect(rect)
            updates=watcher.poll()
            if updates:
                self.screen_status=updates[-1].status
                self.capture_game_active=updates[-1].game_focused
                sources.append(updates)
        else:
            self.capture_game_active=False
        if local is not None:
            updates=local.poll()
            if updates:
                self.local_status=updates[-1].status
                self.local_game_active=updates[-1].game_focused
                sources.append(updates)
        else:
            self.local_game_active=False
        was_active=self.game_focused
        self.game_focused=getattr(self,"capture_game_active",False) or getattr(self,"local_game_active",False)
        self.brain.game_pause=self.game_focused
        if self.game_focused and not was_active:
            self.cancel_question()
        if not self.game_focused: self.brain.cancel_map_trip()
        # Short-lived, bounded queue preserves simultaneous distinct events.
        pending=getattr(self,"pending_screen_events",{})
        seen=getattr(self,"screen_event_seen",{})
        seen={k:t for k,t in seen.items() if now-t<20}
        for updates in sources:
            latest=updates[-1]
            for update in reversed(updates):
                if (update.event and now-update.created<5.0 and
                    (not update.game_focused or latest.game_focused)):
                    old=pending.get(update.event)
                    if old is None or update.created>old.created: pending[update.event]=update
        pending={k:u for k,u in pending.items()
                 if now-u.created<(8. if k in MAJOR_EVENTS or k in FIELD_REPORTS else 4.) and
                 (not u.game_focused or self.game_focused) and now-seen.get(k,-1e9)>=5}
        ranked=sorted(pending.values(),key=lambda u:(REACTION_RANK.get(u.event,999),-u.created))[:12]
        pending={u.event:u for u in ranked}
        if ranked:
            due=getattr(self,"next_reaction_at",0.)
            for update in ranked:
                event=update.event
                if event in ("feed_destroyed","feed_shot_down") and any(now-seen.get(x,-1e9)<4 for x in ("destroyed","air_destroyed","naval_destroyed","lost","own_shot_down")):
                    pending.pop(event,None);continue
                if event in ("feed_damage","feed_fire") and any(now-seen.get(x,-1e9)<4 for x in ("hit","critical","severe","target_fire","self_fire")):
                    pending.pop(event,None);continue
                if now<due and event not in ("victory","defeat","lost","draw"): continue
                if self.react_to_screen(event):
                    pending.pop(event,None)
                    seen[event]=now
                    self.screen_reactions_delivered=getattr(self,"screen_reactions_delivered",0)+1
                    self.next_reaction_at=now+{"quiet":3.4,"normal":1.8,"lively":1.1}.get(getattr(self,"screen_profile","normal"),1.8)
                    notebook=getattr(self,"notebook",None)
                    if notebook is not None and update.game_focused: notebook.record("game_reactions",now)
                    break
        self.pending_screen_events=pending
        self.screen_event_seen=seen

    def say(self, text, duration=None):
        self.bubble_started=time.monotonic()
        self.bubble = text
        self._log("Yukari",text)
        hold=max(3.0,min(8.0,1.8+len(text)/13)) if duration is None else duration
        self.bubble_until = time.monotonic()+hold
        self.canvas.queue_draw()

    def speak(self,category):
        self.say(self.dialogue.say(category))

    def set_chatter(self,mode):
        self.chatter=mode
        now=time.monotonic()
        low,high=CHAT_INTERVALS[mode]
        self.next_talk=now+random.uniform(low,high)
        self.next_question=now+(16 if mode=="chatty" else 30)
        self.notify_settings()

    def cancel_question(self):
        self.dialogue.cancel()
        self.brain.conversing=False

    def _begin_question(self,question,now):
        if not question:
            return False
        self.brain.conversing=True
        self.bubble_until=0
        self.next_talk=now+27
        self.next_question=now+random.uniform(32,55) if self.chatter=="chatty" else now+random.uniform(55,100)
        self._log("Yukari",question.prompt)
        self.canvas.queue_draw()
        return True

    def show_question(self,manual=False):
        now=time.monotonic()
        if now<self.brain.rage_until:
            return False
        if manual:
            if self.brain.manual_nap or self.last_mood=="sleeping":
                self.brain.interact(now)
                self.brain.calm(now)
            self.brain.last_touch=now
        return self._begin_question(self.dialogue.ask(now),now)

    def apply_choice(self,action,now):
        self.brain.last_touch=now
        if action=="wander_on":
            self.brain.sit(False,now)
            self.set_wandering(True)
        elif action=="wander_off":
            self.set_wandering(False)
        elif action=="sit":
            self.brain.sit(True,now)
        elif action=="stand":
            self.brain.sit(False,now)
        elif action in ("chatty","normal","quiet"):
            self.set_chatter(action)
        elif action=="wave":
            self.brain.wave(now)
        elif action=="jump":
            self.brain.interact(now)
        elif action in ACTIVITIES and action not in ("headpat","reconcile"):
            self.brain.start_activity(action,now)

    def answer_question(self,index):
        now=time.monotonic()
        context=self.active_question()
        if context and context.key=="rage_context":
            if index not in (0,1): return False
            self.rage_prompt_dismissed=True
            self._log("You",context.choices[index].label)
            notebook=getattr(self,"notebook",None)
            if notebook is not None: notebook.record("answers",now)
            self.brain.conversing=False
            if index==0:
                self.perform("sorry")
            else:
                self.say(context.choices[index].reply)
            self.update_input_region(force=True)
            return True
        choice=self.dialogue.answer(index,now)
        if choice is None:
            return False
        self.brain.conversing=False
        self._log("You",choice.label)
        notebook=getattr(self,"notebook",None)
        if notebook is not None: notebook.record("answers",now)
        self.apply_choice(choice.action,now)
        if choice.reaction=="blush":
            self.brain.blush(now)
            if choice.action in ACTIVITIES: self.brain.after_blush=choice.action
            self.say(choice.reply,max(4.8,min(8.0,1.8+len(choice.reply)/13)))
        else:
            self.say(choice.reply)
        if choice.followup:
            when=self.bubble_until+0.5
            if self.dialogue.schedule_followup(choice.followup,when):
                self.next_talk=when+27
        self.update_input_region(force=True)
        return True

    def bubble_text(self):
        question=self.active_question()
        if question:
            return question.prompt
        if time.monotonic()<self.bubble_until:
            return self.bubble
        if self.brain.pose.mood=="sleeping":
            return "Z z z..."
        return ""

    def bubble_palette(self):
        mood=self.brain.pose.mood
        if mood=="rage":
            return ((.57,.23,.17),(.995,.951,.920),(.39,.13,.09))
        if mood in ("blushing","patted","gifted"):
            return ((.58,.31,.40),(1.,.945,.957),(.35,.15,.23))
        if mood=="worried":
            return ((.56,.36,.19),(.99,.96,.89),(.40,.23,.12))
        if mood=="disappointed":
            return ((.34,.40,.48),(.94,.96,.98),(.22,.27,.34))
        return ((.17,.35,.27),(.988,.981,.945),(.12,.22,.17))

    def bubble_outline(self,cr,bx,by,w,h,angry=False,shy=False):
        accent,paper,ink=self.bubble_palette()
        # Ivory stationery, deep green sailor-collar header and ribbon.
        cr.set_source_rgba(0,0,0,.20)
        fill_rounded(cr,bx+1,by+3,w,h,13)
        cr.fill()
        cr.move_to(bx+w/2-9,by+h-2)
        cr.line_to(bx+w/2,by+h+9)
        cr.line_to(bx+w/2+9,by+h-2)
        cr.close_path()
        cr.set_source_rgb(*paper)
        cr.fill_preserve()
        cr.set_source_rgb(*accent)
        cr.set_line_width(1.6)
        cr.stroke()
        fill_rounded(cr,bx,by,w,h,12)
        cr.set_source_rgb(*paper)
        cr.fill_preserve()
        cr.set_source_rgb(*accent)
        cr.set_line_width(1.6)
        cr.stroke()
        cr.save()
        fill_rounded(cr,bx+1,by+1,w-2,h-2,11)
        cr.clip()
        cr.set_source_rgb(*accent)
        cr.rectangle(bx,by,w,26)
        cr.fill()
        # Two fine cream stripes echo her sailor uniform.
        cr.set_source_rgba(.96,.95,.85,.67)
        cr.rectangle(bx,by+24,w,1)
        cr.fill()
        cr.restore()
        cr.set_source_rgb(.97,.96,.89)
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        cr.move_to(bx+13,by+17.5)
        cr.show_text("Yukari")
        # Small bow mark inspired by the black neck ribbon.
        cx=bx+w-20
        cy=by+13
        cr.set_source_rgb(.15,.16,.15)
        cr.move_to(cx,cy);cr.line_to(cx-8,cy-5);cr.line_to(cx-8,cy+5);cr.close_path()
        cr.move_to(cx,cy);cr.line_to(cx+8,cy-5);cr.line_to(cx+8,cy+5);cr.close_path()
        cr.fill()
        cr.set_source_rgb(.93,.91,.80)
        cr.arc(cx,cy,2.4,0,math.tau)
        cr.fill()

    def draw_question(self,cr,question):
        layout=self.question_layout()
        if not layout:
            return
        (bx,by,w,h),lines,boxes,answer_lines=layout
        self.bubble_outline(cr,bx,by,w,h)
        accent,_,ink=self.bubble_palette()
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(13)
        cr.set_source_rgb(*ink)
        for i,line in enumerate(lines):
            cr.move_to(bx+14,by+42+17*i)
            cr.show_text(line)
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(12)
        for index,((x,y,bw,bh),answer) in enumerate(zip(boxes,answer_lines)):
            hovered=index==getattr(self,"hover_choice",None)
            fill_rounded(cr,x,y,bw,bh,7)
            cr.set_source_rgb(*(accent if hovered else (.885,.927,.865)))
            cr.fill_preserve()
            cr.set_source_rgb(*accent)
            cr.set_line_width(1)
            cr.stroke()
            cr.set_source_rgb(*((1.,1.,.98) if hovered else ink))
            for i,line in enumerate(answer):
                cr.move_to(x+12,y+(bh-len(answer)*15)/2+12+15*i)
                cr.show_text(line)

    def draw_character(self,cr,cx,ground,scale=1.0,now=None):
        now=time.monotonic() if now is None else now
        animator=getattr(self,"animator",None)
        if animator is not None:
            paint_character(cr,self.bank,animator,now,cx,ground,scale)
        else:
            # Supports lightweight headless fixtures.
            cr.save()
            cr.translate(cx,ground-self.brain.pose.lift)
            cr.scale(scale*self.facing(),scale)
            cr.set_source_surface(self.sprite,-self.sprite_w/2,-self.sprite.get_height())
            cr.paint()
            cr.restore()

    def draw(self, widget, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0,0,0,0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        now=time.monotonic()
        self.draw_character(cr,self.width/2,self.total_h-2,now=now)
        gesture=getattr(self,"headpat_gesture",None)
        if gesture and gesture.tracking(now):
            rect=sprite_rect(self.frame,self.width/2,self.total_h-2,self.animator)
            x,y,w,h=head_bounds(*rect,self.frame_name,self.facing())
            # Small progress ring beside the hair, outside the input region.
            cx=min(self.width-12,x+w+12)
            cy=y+h/2
            cr.save()
            cr.set_line_width(3)
            cr.set_source_rgba(.15,.23,.19,.92)
            cr.arc(cx,cy,7,0,math.tau)
            cr.stroke()
            cr.set_source_rgb(1.,.68,.74)
            cr.arc(cx,cy,7,-math.pi/2,-math.pi/2+math.tau*gesture.progress(now))
            cr.stroke()
            cr.restore()
        question=self.active_question()
        if question:
            self.draw_question(cr,question)
            return False
        message=self.bubble_text() if getattr(self,"floating_speech",True) else ""
        if not message:
            return False
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(13)
        w=min(self.width-12,288)
        cache_key=(message,w)
        if getattr(self,"bubble_wrap_key",None)!=cache_key:
            self.bubble_wrap_key=cache_key
            self.bubble_wrap_lines=wrap_text(cr,message,w-28,5)
        lines=self.bubble_wrap_lines
        h=37+len(lines)*17
        bx=(self.width-w)/2
        by=max(4,self.total_h-self.sprite.get_height()-3-h-13)
        started=getattr(self,"bubble_started",now-10)
        elapsed=max(0.,now-started)
        animated=getattr(self,"smooth_motion",False)
        alpha=ease(elapsed/.18) if animated else 1.
        cr.save()
        cr.translate(0,4*(1-alpha))
        cr.push_group()
        self.bubble_outline(cr,bx,by,w,h)
        _,_,ink=self.bubble_palette()
        cr.set_source_rgb(*ink)
        cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(13)
        for i,line in enumerate(revealed_lines(lines,elapsed,getattr(self,"typewriter",False))):
            cr.move_to(bx+14,by+42+17*i)
            cr.show_text(line)
        cr.pop_group_to_source()
        cr.paint_with_alpha(alpha)
        cr.restore()
        return False

    def scheduled_tick(self):
        self.tick_source=None
        self.tick()
        panel=getattr(getattr(self,"application",None),"panel",None)
        visible=self.overlay_visible or (panel is not None and panel.get_visible())
        interval=animation_interval(self.performance_profile,self.game_focused,visible,
                                    self.brain.pose.mood,self.brain.dragging or self.active_question() is not None)
        self.tick_source=GLib.timeout_add(interval,self.scheduled_tick)
        return False

    def tick(self):
        now = time.monotonic()
        dt = now-self.last_tick
        self.last_tick = now
        self.poll_screen(now)
        notebook=getattr(self,"notebook",None)
        if notebook is not None: notebook.flush(now)
        if now-self.last_cpu_poll >= (5.0 if self.game_focused and self.performance_profile=="gaming" else 2.0):
            self.last_cpu_poll = now
            try:
                snapshot = read_cpu_snapshot()
                if self.cpu_snapshot is not None:
                    self.brain.cpu = cpu_percent(self.cpu_snapshot,snapshot)
                self.cpu_snapshot = snapshot
            except (OSError,ValueError):
                pass
            # Handle changes in work area due to display settings/panels.
            self.workarea = self.monitor.get_workarea()
        # A walking sprite used to move out from under the pointer before
        # three seconds elapsed. Keep both views on the same frame and spot.
        if self.pat_tracking(now) and not self.brain.dragging:
            if self.overlay_visible: self.canvas.queue_draw()
            return True
        followup=self.dialogue.advance(now)
        if followup:
            self._begin_question(followup,now)
        self.brain.conversing=self.active_question() is not None
        if (self.auto_activities and not self.game_focused and self.menu is None and not self.brain.conversing
                and self.dialogue.pending is None and self.last_mood in ("idle","sitting")
                and not self.brain.manual_sit and not self.brain.manual_nap
                and now-self.brain.last_touch<165 and now>=self.next_activity and now>self.bubble_until):
            action=random.choice(("read","tea","model","salute","scout","notes","bookclub","study","lookout","breather","ponder","showcase","inspect"))
            self.brain.start_activity(action,now,automatic=True)
            self.next_activity=now+random.uniform(35,60)
            if self.chatter!="quiet":
                self.speak(ACTIVITIES[action][0])
        pose = self.brain.step(now,dt,self.workarea.width-self.width)
        if self.map_home_bottom is not None:
            if self.brain.map_phase in ("out","point"):
                self.bottom=approach(self.bottom,12,dt,7)
            elif self.brain.map_phase=="return":
                self.bottom=approach(self.bottom,self.map_home_bottom,dt,7)
            else:
                self.map_home_bottom=None
        changed=pose.mood!=self.last_mood
        if changed:
            if pose.mood=="busy" and self.chatter!="quiet" and now>self.bubble_until:
                self.speak("busy")
            if (pose.mood=="yawning" and self.chatter!="quiet" and now>self.bubble_until
                    and self.dialogue.pending is None and not self.active_question()):
                self.speak("yawning")
            if pose.mood=="sleeping":
                if self.active_question():
                    self.cancel_question()
                if self.chatter!="quiet" and now>self.bubble_until:
                    self.speak("sleep")
            if self.last_mood=="rage" and pose.mood in ("idle","walking","busy","sitting") and not self.active_question():
                self.brain.calm(now)
                self.speak("calm")
            self.animation_started=now
        self.last_mood=pose.mood
        frame=self.frame_name if pose.mood=="dragging" else frame_for(pose.mood,now-self.animation_started)
        if frame!=self.frame_name:
            self.set_frame(frame)
        self.animator.change((self.frame_name,self.facing()),now)
        self.animator.update(pose,now,dt,now-self.animation_started,self.smooth_motion)
        if (not self.game_focused and self.chatter!="quiet" and self.menu is None and not self.active_question() and self.dialogue.pending is None
                and pose.mood in ("idle","walking","busy","sitting") and now>=self.next_talk):
            if now>self.bubble_until:
                if pose.mood in ("idle","sitting") and now>=self.next_question and self.show_question():
                    pass
                else:
                    if pose.mood=="idle":
                        self.brain.start_activity("talk",now,automatic=True)
                    self.speak("tank" if pose.mood=="idle" and random.random()<0.35 else pose.mood)
                    self.next_talk=now+random.uniform(*CHAT_INTERVALS[self.chatter])
            else:
                self.next_talk=self.bubble_until+0.5
        # Keep the pet still if its menu is open or if it is being dragged.
        if self.overlay_visible:
            self.last_render=now
            if self.menu is None:
                self.position()
            self.update_input_region()
            self.canvas.queue_draw()
        return True

    def press(self, widget, event):
        self.reset_pats()
        if event.button == 3:
            self.open_menu(event)
            return True
        if event.button != 1:
            return False
        if event.type!=Gdk.EventType.BUTTON_PRESS:
            return True
        answer=self.choice_at(event.x,event.y)
        if answer is not None:
            return self.answer_question(answer)
        if self.active_question():
            self.cancel_question()
        self.brain.dragging = True
        self.grab = (event.x,event.y,event.x_root,event.y_root,self.brain.pose.x,self.bottom)
        self.grab_started=time.monotonic()
        self.dragged = False
        return True

    def pointer_left(self,*_):
        self.hover_choice=None
        self.headpat_gesture.reset()
        return False

    def motion(self, widget, event):
        if self.grab is None:
            self.hover_choice=self.choice_at(event.x,event.y)
            rect=sprite_rect(self.frame,self.width/2,self.total_h-2,self.animator)
            self.rub_head(self.headpat_gesture,self.frame,rect,event,time.monotonic())
            return False
        self.headpat_gesture.reset()
        gx,gy,root_x,root_y,start_x,start_bottom = self.grab
        dx,dy = event.x-gx,event.y-gy
        if not self.layer:
            dx,dy = event.x_root-root_x,event.y_root-root_y
        if not self.dragged and math.hypot(dx,dy) < 5:
            return True
        self.dragged = True
        # The local cursor displacement is relative to the current surface.
        # Move the surface so the grabbed point remains under the cursor.
        if self.layer:
            self.brain.pose.x += dx
            self.bottom -= dy
        else:
            self.brain.pose.x = start_x + dx
            self.bottom = start_bottom - dy
        self.position()
        return True

    def release(self, widget, event):
        if event.button != 1 or self.grab is None:
            return False
        self.grab = None
        self.brain.dragging = False
        now=time.monotonic()
        if self.dragged:
            self.brain.interact(now)
            self.speak("drag")
        else:
            self.perform("poke")
        return True

    def open_menu(self,event):
        if self.menu is not None:
            self.menu.popdown()
        menu=Gtk.Menu()
        self.menu=menu
        menu_mood=self.last_mood
        self.brain.dragging=True
        def item(label,callback=None):
            entry=Gtk.MenuItem.new_with_label(label)
            if callback:
                entry.connect("activate",lambda *_:callback())
            else:
                entry.set_sensitive(False)
            menu.append(entry)
            return entry
        item("Yukari Akiyama  ·  CPU {:.0f}%".format(self.brain.cpu))
        menu.append(Gtk.SeparatorMenuItem())
        item("Open control panel",lambda:self.perform("panel"))
        if self.local_connected():
            item("Disconnect local game data",self.toggle_local_watch)
        if self.portal_sharing():
            item("Stop shared game window",self.toggle_portal_watch)
        watch=Gtk.CheckMenuItem.new_with_label("Automatic screen reactions")
        watch.set_active(self.screen_enabled)
        watch.connect("toggled",lambda checked:self.set_screen_enabled(checked.get_active()))
        menu.append(watch)
        menu.append(Gtk.SeparatorMenuItem())
        item("Talk to me",lambda:self.perform("talk"))
        item("Ask question",lambda:self.perform("ask"))
        item("Talk about tanks",lambda:self.perform("tank"))
        item("Compliment Yukari",lambda:self.perform("compliment"))
        item("High five",lambda:self.perform("highfive"))
        item("Give a gift",lambda:self.perform("gift"))
        item("Fist bump",lambda:self.perform("fistbump"))
        item("Encourage Yukari",lambda:self.perform("comfort"))
        item("Surprise me",lambda:self.perform("surprise"))
        item("Think together",lambda:self.perform("ponder"))
        item("Show model tank",lambda:self.perform("showcase"))
        item("Wave hello",lambda:self.perform("wave"))
        item("Jump",lambda:self.perform("jump"))
        seated=self.brain.manual_sit or self.last_mood=="sitting"
        item("Stand up" if seated else "Sit down",lambda:self.perform("sit"))
        item("Feed a snack",lambda:self.perform("snack"))
        activity_item=Gtk.MenuItem.new_with_label("Activities")
        activities=Gtk.Menu()
        for caption,action in (("Read a book","read"),("Drink tea","tea"),("Build a model tank","model"),
                               ("Salute","salute"),("Cheer","cheer"),("Stretch","stretch"),
                               ("Scout with binoculars","scout"),("Take notes","notes"),("Victory dance","dance"),
                               ("Lookout","lookout"),("Read together","bookclub"),("Study field notes","study"),("Pep talk","rally"),("Take a breather","breather"),("Share relief","relief")):
            entry=Gtk.MenuItem.new_with_label(caption)
            entry.connect("activate",lambda _,a=action:self.perform(a))
            activities.append(entry)
        activity_item.set_submenu(activities)
        menu.append(activity_item)
        walk=Gtk.CheckMenuItem.new_with_label("Wander around")
        walk.set_active(self.brain.wandering)
        walk.connect("toggled",lambda checked:self.set_wandering(checked.get_active()))
        menu.append(walk)
        asleep=self.brain.manual_nap or self.last_mood=="sleeping"
        item("Wake up" if asleep else "Take a nap",lambda:self.perform("nap"))
        chatter_item=Gtk.MenuItem.new_with_label("Chatter")
        modes=Gtk.Menu()
        group=None
        for label,mode in (("Quiet (manual only)","quiet"),("Normal","normal"),("Chatty","chatty")):
            entry=Gtk.RadioMenuItem.new_with_label_from_widget(group,label)
            if group is None:
                group=entry
            entry.set_active(mode==self.chatter)
            entry.connect("toggled",lambda widget,m=mode: self.set_chatter(m) if widget.get_active() else None)
            modes.append(entry)
        chatter_item.set_submenu(modes)
        menu.append(chatter_item)
        size_item=Gtk.MenuItem.new_with_label("Size")
        sizes=Gtk.Menu()
        for label,height in (("Tiny · 200 px",200),("Small · 280 px",280),("Medium · 360 px",360),("Large · 480 px",480)):
            size=Gtk.MenuItem.new_with_label(label)
            size.connect("activate",lambda _,h=height:self.scale(h))
            sizes.append(size)
        size_item.set_submenu(sizes)
        menu.append(size_item)
        item("Return to floor",lambda:self.perform("floor"))
        menu.append(Gtk.SeparatorMenuItem())
        item("Quit",lambda:self.perform("quit"))
        menu.connect("deactivate",self.menu_closed)
        menu.show_all()
        menu.popup_at_pointer(event)

    def menu_closed(self,menu):
        self.menu=None
        self.brain.dragging=False


class YukariApplication(Gtk.Application):
    def __init__(self,args):
        super().__init__(application_id="io.github.desktopgoblin.Yukari",flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.args=args
        self.pet=None
        self.panel=None
        self.settings=load_settings()
        self.startup_error=False

    def do_activate(self):
        if self.pet is not None:
            self.open_panel()
            return
        args=self.args
        try:
            self.pet=DesktopPet(
                args.size if args.size is not None else self.settings.size,
                args.stationary or not self.settings.wandering,
                args.chatter or self.settings.chatter,args.dialogue,
                application=self,
                show_overlay=not args.panel_only and (args.pet_only or self.settings.overlay_visible),
                overlay_reason=getattr(args,"overlay_reason",""),
            )
            if not args.pet_only or not self.pet.overlay_supported:
                self.open_panel()
        except (RuntimeError,OSError,ValueError,ImportError,GLib.Error) as error:
            print("Yukari: "+str(error),file=sys.stderr)
            self.startup_error=True
            self.quit()

    def open_panel(self):
        if self.pet is None:
            return
        if self.panel is None:
            from control_panel import ControlPanel
            self.panel=ControlPanel(self,self.pet)
        self.panel.present()

    def persist(self):
        if self.pet is None:
            return
        p=self.pet
        self.settings=AppSettings(p.height,p.chatter,p.brain.wandering,
            p.overlay_visible if p.overlay_supported else self.settings.overlay_visible,
            p.auto_activities,p.floating_speech,p.brain.idle_rest,p.smooth_motion,p.typewriter,
            p.mouse_headpats,p.screen_enabled,p.screen_mode,p.screen_language,p.screen_interval,p.screen_profile,p.rb_mode,p.minimap_alerts,p.map_side,p.map_size,p.performance_profile,p.visual_processing)
        try:
            save_settings(self.settings)
        except OSError as error:
            print("Yukari: could not save settings: "+str(error),file=sys.stderr)

    def close_panel(self):
        if self.pet is not None and self.pet.overlay_visible:
            self.panel.hide()
        else:
            self.quit()

    def do_shutdown(self):
        if self.pet is not None and getattr(self.pet,"notebook",None) is not None:
            self.pet.notebook.flush(time.monotonic(),force=True)
        if self.pet is not None and getattr(self.pet,"local_watcher",None) is not None:
            self.pet.local_watcher.stop()
        if self.pet is not None and self.pet.screen_watcher is not None:
            self.pet.screen_watcher.stop()
        if self.pet is not None and getattr(self.pet,"tick_source",None):
            GLib.source_remove(self.pet.tick_source)
            self.pet.tick_source=None
        Gtk.Application.do_shutdown(self)


def main():
    parser=argparse.ArgumentParser(description="Yukari — a native GTK desktop companion and control panel.")
    parser.add_argument("--size",type=int,default=None,choices=range(140,601),metavar="140–600",help="Sprite height (otherwise use saved settings)")
    parser.add_argument("--stationary",action="store_true",help="Start with autonomous wandering turned off")
    parser.add_argument("--chatter",choices=tuple(CHAT_INTERVALS),default=None,help="Automatic conversation frequency")
    parser.add_argument("--dialogue",type=Path,help="Optional custom dialogue JSON file")
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--pet-only",action="store_true",help="Show only the floating pet at startup")
    modes.add_argument("--panel-only",action="store_true",help="Open the control panel without a floating overlay")
    args=parser.parse_args()
    ok,_=Gtk.init_check([])
    if not ok:
        print("Yukari requires a running graphical Linux desktop.",file=sys.stderr)
        return 1
    try:
        gi.require_foreign("cairo")
    except ImportError:
        # A visible GTK panel remains functional without the foreign Cairo
        # integration; floating overlay drawing uses that integration.
        if not args.panel_only:
            print("Yukari needs PyGObject Cairo integration for the floating overlay (python-gobject and python-cairo on Arch).",file=sys.stderr)
            args.panel_only=True
            args.pet_only=False
        args.overlay_reason="PyGObject Cairo integration is missing. The control panel remains usable; the floating pet needs python-gobject and python-cairo."
    app=YukariApplication(args)
    result=app.run([sys.argv[0]])
    return 1 if app.startup_error else result


if __name__=="__main__":
    sys.exit(main())
