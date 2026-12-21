"""Native GTK3 control panel for Yukari. Shares the running pet's state."""
from io import BytesIO
import time

import cairo
import gi
gi.require_version("Gtk","3.0")
gi.require_version("Gdk","3.0")
gi.require_version("GdkPixbuf","2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango

from sprite_bank import SpriteBank
from screen_watch import EVENTS, WT_PRIORITY, WT_PREVIEW
from gestures import sprite_rect

CSS = b"""
window.yukari-window, .yukari-root { background-color: #18251f; color: #f3f1e7; }
headerbar.yukari-header { background-image: none; background-color: #20332a; color: #f4f2e7; border-bottom: 1px solid #3b5143; box-shadow: none; }
.yukari-header label { color: #f4f2e7; }
.yukari-root label { color: #f3f1e7; }
.yukari-root .muted { color: #b6c6b9; font-size: 13px; }
.yukari-root .heading { font-size: 24px; font-weight: 700; color: #f3f1e7; }
.yukari-root .section-title { font-size: 15px; font-weight: 700; }
.yukari-root .name { color: #f3f1e7; font-size: 20px; font-weight: 700; }
.yukari-root .stage-card { background-color: #243b30; border: 1px solid #465d4c; border-radius: 16px; }
.yukari-root .section-card { background-color: #22362d; border: 1px solid #3b5143; border-radius: 13px; }
.yukari-root .mood { font-size: 12px; color: #d3e6c8; background: #355340; border: 1px solid #57725c; border-radius: 100px; padding: 5px 10px; }
.yukari-root .speech { color: #eee8d8; background: #1b2b23; border: 1px solid #3b5143; border-radius: 9px; padding: 10px; }
.yukari-root button { background-image:none; background-color:#304b3d; color:#f3f1e7; border:1px solid #526b58; border-radius:8px; padding:9px 11px; box-shadow:none; text-shadow:none; }
.yukari-root button:hover { background-color:#40614e; border-color:#87a087; }
.yukari-root button:active, .yukari-root button:checked { background-color:#bfd2af; color:#18251f; border-color:#d4e5c4; }
.yukari-root button:checked label { color:#18251f; }
.yukari-root button:disabled { opacity:0.48; }
.yukari-root button.accent { background-color:#bed5ae; border-color:#d2e3bf; color:#18251f; font-weight:700; }
.yukari-root button.accent label { color:#18251f; }
.yukari-root button.accent:hover { background-color:#d4e5c5; }
.yukari-root button.rose { background-color:#654753; border-color:#986d7a; color:#ffedf1; }
.yukari-root button.rose:hover { background-color:#805969; }
.yukari-root button.danger { background-color:#52372f; border-color:#8f6457; color:#ffe8de; }
.yukari-root .warning { color:#f0d7a9; background:#443a28; border-radius:9px; padding:10px; }
.yukari-root switch { background-color:#384b40; border:1px solid #69816c; border-radius:20px; }
.yukari-root switch:checked { background-color:#7da276; }
.yukari-root switch slider { background:#f3f1e7; border-radius:20px; }
.yukari-root separator { background-color:#43594a; }
.yukari-root scrolledwindow, .yukari-root viewport { background-color:transparent; }
 .yukari-root .dialogue-card { background:#faf6e9; border:1px solid #799783; border-radius:12px; }
.yukari-root .dialogue-head { background:#315b43; color:#fff9e9; font-weight:700; padding:7px 12px; border-radius:11px 11px 0 0; border-bottom:2px solid #cdd9b9; }
.yukari-root .dialogue-card label.dialogue-text { color:#243b30; font-size:14px; }
.yukari-root .dialogue-card button { background:#dce7d3; color:#1e382b; border-color:#819c83; }
.yukari-root .dialogue-card button label { color:#1e382b; }
.yukari-root .dialogue-card button:hover { background:#bdd4b7; border-color:#476e50; }
.yukari-root .dialogue-shy { background:#fff0f3; border-color:#ba7b90; }
.yukari-root .dialogue-shy .dialogue-head { background:#91546b; }
.yukari-root .dialogue-shy label.dialogue-text { color:#672b41; }
.yukari-root .dialogue-angry { background:#fff0e5; border-color:#b77757; }
.yukari-root .dialogue-angry .dialogue-head { background:#a04e37; }
.yukari-root .dialogue-angry label.dialogue-text { color:#77301e; }
"""

MOODS={
    "idle":"Keeping you company","walking":"On patrol","map_running":"Running to the map","pointing":"Pointing at the map","waving":"Waving hello",
    "happy":"Excited","sleeping":"Napping","sitting":"Resting",
    "rage":"Very grumpy","blushing":"Bashful","busy":"Watching the CPU","dragging":"Being moved",
    "reading":"Reading a tank book","tea":"Tea break","modeling":"Building a model",
    "saluting":"Reporting for duty","cheering":"Cheering","yawning":"Stretching",
    "reconciled":"Making up","pondering":"Lost in thought","showcasing":"Showing her model","inspecting":"Inspecting her model",
    "patted":"Enjoying a headpat","highfiving":"High five!","gifted":"Opening a little gift",
    "scouting":"On reconnaissance","notetaking":"Writing a field report","dancing":"Victory dance",
    "fistbumping":"Fist bump!","comforting":"Comforted","lookout":"Keeping watch","rallying":"Giving a pep talk",
    "bookclub":"Reading together","breathing":"Taking a breather","studying":"Studying field notes","relieved":"Feeling relieved",
    "eating":"Enjoying a snack","talking":"Chatting","worried":"A little worried","disappointed":"Disappointed",
}


def style(widget,name):
    widget.get_style_context().add_class(name)
    return widget


def label(text="",cls=None,wrap=False):
    item=Gtk.Label(label=text)
    item.set_xalign(0)
    if wrap:
        item.set_line_wrap(True)
        item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        item.set_max_width_chars(42)
    if cls:
        style(item,cls)
    return item


def margin(widget,value):
    widget.set_margin_start(value)
    widget.set_margin_end(value)
    widget.set_margin_top(value)
    widget.set_margin_bottom(value)
    return widget


def vbox(gap=8):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=gap)


def hbox(gap=8):
    return Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=gap)


def card(title=None):
    outer=style(vbox(),"section-card")
    inner=margin(vbox(11),14)
    outer.pack_start(inner,True,True,0)
    if title:
        inner.pack_start(label(title,"section-title"),False,False,0)
    return outer,inner


def action_button(text,callback,css=None):
    button=Gtk.Button.new_with_label(text)
    button.connect("clicked",lambda *_:callback())
    if css:
        style(button,css)
    return button


def grid_buttons(entries):
    grid=Gtk.Grid()
    grid.set_column_homogeneous(True)
    grid.set_column_spacing(8)
    grid.set_row_spacing(8)
    for i,button in enumerate(entries):
        button.set_hexpand(True)
        grid.attach(button,i%2,i//2,1,1)
    return grid


class PreviewFrames:
    """Render the existing sprites into fixed-size transparent preview tiles."""
    def __init__(self):
        self.bank=SpriteBank(270)
        self.cache={}

    def get(self,name,face):
        key=(name,face)
        if key in self.cache:
            return self.cache[key]
        frame=self.bank.frames.get(name,self.bank["idle"])
        width,height=242,286
        scene=cairo.ImageSurface(cairo.FORMAT_ARGB32,width,height)
        cr=cairo.Context(scene)
        x=(width-frame.width)/2
        y=height-frame.height-3
        cr.save()
        cr.translate(width/2,height-3)
        cr.scale(max(12,frame.width*.24),2.7)
        cr.set_source_rgba(0,0,0,.24)
        cr.arc(0,0,1,0,2*3.1415926535)
        cr.fill()
        cr.restore()
        if face<0:
            cr.translate(x+frame.width,y)
            cr.scale(-1,1)
        else:
            cr.translate(x,y)
        cr.set_source_surface(frame.surface,0,0)
        cr.paint()
        buf=BytesIO()
        scene.write_to_png(buf)
        loader=GdkPixbuf.PixbufLoader.new_with_type("png")
        loader.write(buf.getvalue())
        loader.close()
        pixbuf=loader.get_pixbuf()
        self.cache[key]=pixbuf
        return pixbuf


class ConversationView:
    def __init__(self,owner,title="Conversation"):
        self.owner=owner
        self.outer=style(vbox(0),"dialogue-card")
        self.outer.pack_start(style(label("Yukari"),"dialogue-head"),False,False,0)
        self.body=margin(vbox(8),10)
        self.outer.pack_start(self.body,False,False,0)
        self.message=label("Standing by, commander.","dialogue-text",True)
        self.message.set_size_request(-1,43)
        self.message.set_max_width_chars(32)
        self.last_state=None
        self.body.pack_start(self.message,False,False,0)
        self.answers=vbox(8)
        self.buttons=[]
        for i in range(2):
            btn=action_button("",lambda index=i:owner.answer(index))
            btn.set_halign(Gtk.Align.FILL)
            child=btn.get_child()
            child.set_line_wrap(True)
            child.set_max_width_chars(30)
            self.buttons.append(btn)
            self.answers.pack_start(btn,False,False,0)
        self.body.pack_start(self.answers,False,False,0)
        self.answers.show_all()
        self.answers.set_no_show_all(True)
        self.answers.hide()

    def update(self,question,message):
        pet=self.owner.pet
        mood=pet.brain.pose.mood
        context=self.outer.get_style_context()
        appearance="dialogue-angry" if mood=="rage" else "dialogue-shy" if mood in ("blushing","patted","gifted") else ""
        for name in ("dialogue-angry","dialogue-shy"):
            if name==appearance:
                context.add_class(name)
            else:
                context.remove_class(name)
        if not question and message and message==pet.bubble and pet.typewriter:
            count=max(0,int((time.monotonic()-pet.bubble_started)*52))
            message=message[:count]
        state=(question,message)
        if state==self.last_state:
            return
        self.last_state=state
        if question:
            self.message.set_text(question.prompt)
            for i,choice in enumerate(question.choices):
                self.buttons[i].set_label(choice.label)
            self.answers.show()
        else:
            self.answers.hide()
            self.message.set_text(message or "Standing by, commander.")


class ControlPanel(Gtk.ApplicationWindow):
    def __init__(self,application,pet):
        super().__init__(application=application)
        self.pet=pet
        self.app=application
        try:
            gi.require_foreign("cairo")
            self.live_preview=True
        except ImportError:
            self.live_preview=False
        self.preview=None if self.live_preview else PreviewFrames()
        self.last_frame=None
        self.preview_press=None
        self.preview_pat=pet.preview_pat
        self.syncing=False
        self.conversation_views=[]
        self.journal_revision=-1
        self.set_title("Yukari")
        self.set_icon_name("desktop-goblin")
        self.set_default_size(990,720)
        self.set_size_request(760,550)
        style(self,"yukari-window")
        provider=Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        header=style(Gtk.HeaderBar(),"yukari-header")
        header.set_show_close_button(True)
        header.set_title("Yukari")
        header.set_subtitle("Desktop companion")
        self.set_titlebar(header)

        root=style(vbox(12),"yukari-root")
        self.add(root)
        # Keep the application background edge-to-edge; margin belongs to content.
        contents=margin(vbox(13),17)
        root.pack_start(contents,True,True,0)

        nav=hbox(10)
        self.stack=Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(160)
        switcher=Gtk.StackSwitcher()
        switcher.set_stack(self.stack)
        nav.pack_start(switcher,False,False,0)
        self.overlay_state=label("", "muted")
        self.overlay_state.set_halign(Gtk.Align.END)
        nav.pack_end(self.overlay_state,False,False,0)
        contents.pack_start(nav,False,False,0)

        body=hbox(14)
        stage_scroll=self.scroll_page(self.build_stage())
        stage_scroll.set_size_request(320,-1)
        body.pack_start(stage_scroll,False,False,0)
        body.pack_start(self.stack,True,True,0)
        contents.pack_start(body,True,True,0)

        self.stack.add_titled(self.scroll_page(self.build_home()),"home","Companion")
        self.stack.add_titled(self.scroll_page(self.build_activities()),"activities","Activities")
        self.stack.add_titled(self.scroll_page(self.build_screen()),"screen","Screen")
        self.stack.add_titled(self.scroll_page(self.build_journal()),"journal","Journal")
        self.stack.add_titled(self.scroll_page(self.build_settings()),"settings","Settings")
        self.stack.set_visible_child_name("home")
        self.connect("delete-event",self.close_requested)
        self.refresh_id=GLib.timeout_add(100,self.scheduled_refresh)
        self.animate_id=GLib.timeout_add(33,self.scheduled_preview) if self.live_preview else None
        self.connect("destroy",self.destroyed)

    def scroll_page(self,page):
        scroll=Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.add(page)
        return scroll

    def button(self,text,action,css=None):
        return action_button(text,lambda:self.run_action(action),css)

    def build_stage(self):
        outer=style(vbox(),"stage-card")
        outer.set_size_request(295,-1)
        stage=margin(vbox(9),13)
        outer.pack_start(stage,True,True,0)
        stage.pack_start(label("Yukari Akiyama","name"),False,False,0)
        self.mood=style(Gtk.Label(label="Keeping you company"),"mood")
        self.mood.set_halign(Gtk.Align.START)
        stage.pack_start(self.mood,False,False,0)

        if self.live_preview:
            self.preview_image=Gtk.DrawingArea()
            self.preview_image.set_size_request(242,286)
            self.preview_image.connect("draw",self.draw_preview)
        else:
            self.preview_image=Gtk.Image()
            self.preview_image.set_from_pixbuf(self.preview.get("idle",1))
        hit=Gtk.EventBox()
        # An input-only window above the child receives the same events for
        # both the animated drawing area and the fallback image.
        hit.set_visible_window(True)
        hit.set_above_child(True)
        hit.set_tooltip_text("Click to greet Yukari. Keep moving the pointer over her head for 3 seconds without clicking.")
        hit.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|
                       Gdk.EventMask.POINTER_MOTION_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
        hit.add(self.preview_image)
        hit.connect("button-press-event",self.preview_clicked)
        hit.connect("button-release-event",self.preview_released)
        hit.connect("motion-notify-event",self.preview_moved)
        hit.connect("leave-notify-event",self.preview_left)
        stage.pack_start(hit,False,False,0)
        self.pat_hint=label("Rub her head for 3 seconds (no clicks)","muted",True)
        stage.pack_start(self.pat_hint,False,False,0)
        self.ask_btn=self.button("Ask question","ask","accent")
        stage.pack_start(self.ask_btn,False,False,0)
        conversation=ConversationView(self,None)
        self.conversation_views.append(conversation)
        stage.pack_start(conversation.outer,False,False,0)
        stats=hbox()
        stats.pack_start(label("System CPU","muted"),True,True,0)
        self.cpu=label("—","muted")
        stats.pack_end(self.cpu,False,False,0)
        stage.pack_end(stats,False,False,0)
        return outer

    def build_home(self):
        page=margin(vbox(12),3)
        page.pack_start(label("Companion","heading"),False,False,0)
        if self.pet.overlay_warning:
            page.pack_start(label(self.pet.overlay_warning,"warning",True),False,False,0)
        actions,inner=card("Interact")
        self.sit_btn=self.button("Sit down","sit")
        self.nap_btn=self.button("Take a nap","nap")
        inner.pack_start(grid_buttons([
            self.button("Wave hello","wave","accent"),self.button("Talk about tanks","tank"),
            self.button("Compliment Yukari","compliment","rose"),self.button("Feed a snack","snack"),
            self.button("Talk to Yukari","talk"),self.button("Jump","jump"),
            self.sit_btn,self.nap_btn,
        ]),False,False,0)
        inner.pack_start(self.button("Return to floor","floor"),False,False,0)
        page.pack_start(actions,False,False,0)
        reactions,inner=card("Little interactions")
        inner.pack_start(grid_buttons([
            self.button("High five","highfive"),self.button("Give a gift","gift","rose"),
            self.button("Think together","ponder"),self.button("Show model tank","showcase"),
            self.button("Fist bump","fistbump"),self.button("Encourage Yukari","comfort"),
            self.button("Surprise me","surprise","accent"),self.button("Take a breather","breather"),
        ]),False,False,0)
        page.pack_start(reactions,False,False,0)
        return page

    def build_activities(self):
        page=margin(vbox(12),3)
        page.pack_start(label("Activities","heading"),False,False,0)
        hobbies,inner=card("Hobbies")
        for title,description,action in (
            ("Read a book","Look through a favorite tank reference book.","read"),
            ("Drink tea","Take a little tea break.","tea"),
            ("Build a model tank","Work on a miniature model.","model"),
            ("Scout with binoculars","Look around on a tiny reconnaissance trip.","scout"),
            ("Write field notes","Record discoveries in her notebook.","notes"),
            ("Read together","Share a tank reference book.","bookclub"),
            ("Study field notes","Alternate reading and note-taking.","study"),
            ("Keep watch","A little binocular lookout routine.","lookout"),
            ("Inspect a model","Look over a tiny model tank.","inspect"),
            ("Show and tell","Enjoy her favorite model tank.","showcase"),
        ):
            inner.pack_start(self.setting_row(title,description,self.button("Start",action)),False,False,0)
        page.pack_start(hobbies,False,False,0)
        gestures,inner=card("Gestures")
        for title,description,action in (
            ("Salute","Report for duty.","salute"),
            ("Cheer","Celebrate with Yukari.","cheer"),
            ("Stretch","Take a moment to stretch and yawn.","stretch"),
            ("Victory dance","Celebrate with a cheerful little dance.","dance"),
            ("Pep talk","A spirited team cheer.","rally"),
            ("Share relief","Relax together after a tense moment.","relief"),
            ("Fist bump","A tiny celebratory gesture.","fistbump"),
        ):
            inner.pack_start(self.setting_row(title,description,self.button("Start",action)),False,False,0)
        page.pack_start(gestures,False,False,0)
        return page

    def build_screen(self):
        page=margin(vbox(12),3)
        page.pack_start(label("Screen reactions","heading"),False,False,0)
        run,inner=card("War Thunder companion")
        self.play_button=action_button("Play without capture",self.play_direct,"accent")
        inner.pack_start(self.play_button,False,False,0)
        inner.pack_start(label("Stops screen sharing and connects to the game on this PC. Choose this for the lowest overhead on KDE.","muted",True),False,False,0)
        self.nick=Gtk.Entry()
        self.nick.set_max_length(64)
        self.nick.set_text(self.pet.game_nickname)
        self.nick.set_placeholder_text("In-game nickname (optional)")
        self.nick.connect("changed",lambda field:self.pet.set_game_nickname(field.get_text()))
        inner.pack_start(self.nick,False,False,0)
        inner.pack_start(label("Enter your exact nickname for personal hits and losses. It stays in memory until you quit.","muted",True),False,False,0)
        self.local_button=action_button("Connect directly to War Thunder",self.toggle_local_connection)
        inner.pack_start(self.local_button,False,False,0)
        self.local_status_label=style(label(self.pet.local_status,None,True),"speech")
        inner.pack_start(self.local_status_label,False,False,0)
        self.screen_switch=Gtk.Switch()
        self.screen_switch.connect("notify::active",self.preference_changed,self.pet.set_screen_enabled)
        inner.pack_start(self.setting_row("Automatic screen reactions",
            "Use focused-window capture on X11, Hyprland or Sway.",self.screen_switch),False,False,0)
        self.portal_button=action_button("Share War Thunder window",self.toggle_portal_share)
        inner.pack_start(self.portal_button,False,False,0)
        inner.pack_start(label("Optional for visible map marks or extra HUD text. Sharing may lower game FPS. Select only War Thunder.","muted",True),False,False,0)
        self.screen_status_label=style(label(self.pet.screen_status,None,True),"speech")
        inner.pack_start(self.screen_status_label,False,False,0)
        self.capture_check=action_button("Check captured frame",self.request_capture_check)
        inner.pack_start(self.capture_check,False,False,0)
        self.capture_check_status=label("Check the shared game window. The preview stays in memory.","muted",True)
        inner.pack_start(self.capture_check_status,False,False,0)
        self.capture_check_image=Gtk.Image()
        inner.pack_start(self.capture_check_image,False,False,0)

        self.screen_last_label=label(self.pet.last_screen_event,"muted",True)
        inner.pack_start(self.screen_last_label,False,False,0)
        self.delivered_label=label("Reactions shown: 0","muted",True)
        inner.pack_start(self.delivered_label,False,False,0)
        page.pack_start(run,False,False,0)
        perf,inner=card("Gameplay performance")
        self.performance_combo=Gtk.ComboBoxText()
        for key,text in (("gaming","Gameplay priority"),("balanced","Balanced"),("smooth","Maximum smoothness")):
            self.performance_combo.append(key,text)
        self.performance_combo.connect("changed",self.screen_combo_changed,self.pet.set_performance_profile)
        inner.pack_start(self.setting_row("Companion frame rate","Gameplay priority: 20 FPS idle, up to 30 FPS moving during battles.",self.performance_combo),False,False,0)
        self.visual_combo=Gtk.ComboBoxText()
        for key,text in (("auto","Auto — reduce OCR"),("map","Ground map only"),("full","Full HUD OCR")):
            self.visual_combo.append(key,text)
        self.visual_combo.connect("changed",self.screen_combo_changed,self.pet.set_visual_processing)
        inner.pack_start(self.setting_row("Visual processing","Auto limits OCR to one pass per scan. Recent direct HUD matches pause OCR for 15 seconds. Ground map only enables Ground RB alerts and skips OCR.",self.visual_combo),False,False,0)
        page.pack_start(perf,False,False,0)
        options,inner=card("Recognition settings")
        self.screen_mode_combo=Gtk.ComboBoxText()
        for key,text in (("war_thunder","War Thunder only"),("desktop","Game + desktop")):
            self.screen_mode_combo.append(key,text)
        self.screen_mode_combo.connect("changed",self.screen_combo_changed,self.pet.set_screen_mode)
        inner.pack_start(self.setting_row("Watch mode","Capture only War Thunder. Optional app-type comments elsewhere.",self.screen_mode_combo),False,False,0)
        self.rb_combo=Gtk.ComboBoxText()
        for key,text in (("auto","Auto / general"),("air","Air Realistic Battles"),("ground","Ground Realistic Battles")):
            self.rb_combo.append(key,text)
        self.rb_combo.connect("changed",self.screen_combo_changed,self.pet.set_rb_mode)
        inner.pack_start(self.setting_row("Battle mode","Choose the match type for more specific commentary.",self.rb_combo),False,False,0)
        self.map_switch=Gtk.Switch()
        self.map_switch.connect("notify::active",self.preference_changed,self.pet.set_minimap_alerts)
        inner.pack_start(self.setting_row("Minimap alerts","Ground RB: react to newly visible red marks and scouting messages.",self.map_switch),False,False,0)
        self.map_side_combo=Gtk.ComboBoxText()
        for key,text in (("right","Bottom right"),("left","Bottom left")): self.map_side_combo.append(key,text)
        self.map_side_combo.connect("changed",self.screen_combo_changed,self.pet.set_map_side)
        inner.pack_start(self.setting_row("Minimap corner","Where she runs and points; does not obscure the minimap.",self.map_side_combo),False,False,0)
        self.map_size_combo=Gtk.ComboBoxText()
        for key,text in (("small","Small"),("medium","Medium"),("large","Large")): self.map_size_combo.append(key,text)
        self.map_size_combo.connect("changed",self.screen_combo_changed,self.pet.set_map_size)
        inner.pack_start(self.setting_row("Minimap size","Approximate size of the in-game minimap.",self.map_size_combo),False,False,0)
        self.screen_lang_combo=Gtk.ComboBoxText()
        for key,text in (("eng","English"),("pol","Polish"),("eng+pol","English + Polish")):
            self.screen_lang_combo.append(key,text)
        self.screen_lang_combo.connect("changed",self.screen_combo_changed,self.pet.set_screen_language)
        inner.pack_start(self.setting_row("Game HUD language","Polish requires tesseract-data-pol.",self.screen_lang_combo),False,False,0)
        self.screen_speed_combo=Gtk.ComboBoxText()
        for key,text in (("1.2","Fast"),("2.0","Balanced"),("4.0","Low CPU")):
            self.screen_speed_combo.append(key,text)
        self.screen_speed_combo.connect("changed",self.screen_speed_changed)
        inner.pack_start(self.setting_row("Scan interval","Faster scans may use more CPU; OCR can take longer.",self.screen_speed_combo),False,False,0)
        self.screen_profile_combo=Gtk.ComboBoxText()
        for key,text in (("quiet","Important only"),("normal","Balanced"),("lively","Lively")):
            self.screen_profile_combo.append(key,text)
        self.screen_profile_combo.connect("changed",self.screen_combo_changed,self.pet.set_screen_profile)
        inner.pack_start(self.setting_row("Commentary","Change how often she reacts and chats during quiet moments.",self.screen_profile_combo),False,False,0)
        page.pack_start(options,False,False,0)
        test,inner=card("Try a reaction")
        row=hbox(8)
        self.screen_test_combo=Gtk.ComboBoxText()
        for event in WT_PREVIEW:
            self.screen_test_combo.append(event,EVENTS[event][0])
        self.screen_test_combo.set_active_id("destroyed")
        row.pack_start(self.screen_test_combo,True,True,0)
        row.pack_end(action_button("Preview",self.preview_screen_event,"accent"),False,False,0)
        inner.pack_start(row,False,False,0)
        inner.pack_start(label("Preview is simulated; no game or screen access needed.","muted",True),False,False,0)
        page.pack_start(test,False,False,0)
        privacy,inner=card("Privacy and compatibility")
        inner.pack_start(label("Automatic mode captures the focused game. Window sharing analyzes only the application window you select, not other apps or the entire desktop; select War Thunder. The portal may keep sharing when the game loses focus. No screenshot or OCR text is saved or sent anywhere. Direct mode reads HUD reports, mission objectives and your instruments at 127.0.0.1. Chat and enemy positions are excluded.","muted",True),False,False,0)
        inner.pack_start(label("Window sharing requires PipeWire, GStreamer and a desktop portal with individual-window support. Stop sharing here or using your desktop’s screen-share indicator. OCR can miss or misread notifications.","muted",True),False,False,0)
        page.pack_start(privacy,False,False,0)
        return page

    def request_capture_check(self):
        watcher=self.pet.screen_watcher
        if watcher is not None:
            self.capture_check_status.set_text("Waiting for a fresh game frame…")
            watcher.request_preview()

    def update_capture_check(self):
        watcher=self.pet.screen_watcher
        self.capture_check.set_sensitive(watcher is not None)
        if watcher is None:
            self.capture_check_image.clear()
            return
        data=watcher.take_preview()
        if data:
            try:
                from gi.repository import GdkPixbuf
                loader=GdkPixbuf.PixbufLoader.new_with_type("png")
                loader.write(data);loader.close()
                self.capture_check_image.set_from_pixbuf(loader.get_pixbuf())
                self.capture_check_status.set_text("Latest captured frame (not saved). Check that War Thunder HUD is visible.")
            except (ValueError,RuntimeError,GLib.Error):
                self.capture_check_status.set_text("Could not display the captured frame.")

    def play_direct(self):
        self.pet.play_without_capture()
        self.capture_check_status.set_text("Screen capture off")
        self.refresh()

    def toggle_local_connection(self):
        self.pet.toggle_local_watch()
        self.refresh()

    def toggle_portal_share(self):
        self.pet.toggle_portal_watch()
        self.refresh()

    def screen_combo_changed(self,combo,callback):
        value=combo.get_active_id()
        if not self.syncing and value:
            callback(value)
            self.refresh()

    def screen_speed_changed(self,combo):
        value=combo.get_active_id()
        if not self.syncing and value:
            self.pet.set_screen_interval(float(value))
            self.refresh()

    def preview_screen_event(self):
        event=self.screen_test_combo.get_active_id()
        if event:
            self.pet.react_to_screen(event,preview=True)
            self.refresh()

    def build_journal(self):
        page=margin(vbox(12),3)
        heading=hbox(8)
        heading.pack_start(label("Journal","heading"),True,True,0)
        heading.pack_end(action_button("Clear",self.clear_journal),False,False,0)
        page.pack_start(heading,False,False,0)
        stats,inner=card("Field notebook")
        self.notebook_label=label("",None,True)
        inner.pack_start(self.notebook_label,False,False,0)
        inner.pack_start(label("Only aggregate interaction, answer and displayed game reaction counts are saved locally. No HUD text or conversation is saved.", "muted",True),False,False,0)
        inner.pack_start(action_button("Reset notebook",self.reset_notebook),False,False,0)
        page.pack_start(stats,False,False,0)
        self.notebook_revision=-1
        self.update_notebook()
        page.pack_start(label("Recent conversations from this session. Conversation text is not saved to disk.","muted",True),False,False,0)
        self.journal_entries=vbox(8)
        page.pack_start(self.journal_entries,False,False,0)
        self.update_journal()
        return page

    def update_notebook(self):
        notebook=self.pet.notebook
        if notebook.revision==self.notebook_revision: return
        self.notebook_revision=notebook.revision
        c=notebook.counts
        favorite=notebook.favorite().replace("_"," ").title() or "—"
        self.notebook_label.set_text(f"{c['interactions']} interactions  ·  {c['answers']} answers\n{c['game_reactions']} real game reactions\nMost used action: {favorite}")

    def reset_notebook(self):
        self.pet.notebook.clear(time.monotonic())
        self.update_notebook()

    def clear_journal(self):
        self.pet.journal.clear()
        self.update_journal()

    def update_journal(self):
        journal=self.pet.journal
        if journal.revision==self.journal_revision:
            return
        self.journal_revision=journal.revision
        for child in self.journal_entries.get_children():
            self.journal_entries.remove(child)
        entries=journal.newest()
        if not entries:
            self.journal_entries.pack_start(label("No conversations yet.","muted"),False,False,0)
        for entry in entries:
            outer,inner=card()
            row=hbox(8)
            row.pack_start(label(entry.speaker,"section-title"),True,True,0)
            row.pack_end(label(entry.time,"muted"),False,False,0)
            inner.pack_start(row,False,False,0)
            inner.pack_start(label(entry.message,None,True),False,False,0)
            self.journal_entries.pack_start(outer,False,False,0)
        self.journal_entries.show_all()

    def setting_row(self,title,description,control):
        row=hbox(12)
        words=vbox(3)
        words.pack_start(label(title,"section-title"),False,False,0)
        words.pack_start(label(description,"muted",True),False,False,0)
        row.pack_start(words,True,True,0)
        control.set_valign(Gtk.Align.CENTER)
        row.pack_end(control,False,False,0)
        return row

    def build_settings(self):
        page=margin(vbox(12),3)
        page.pack_start(label("Settings","heading"),False,False,0)
        visuals,inner=card("Appearance")
        self.overlay_switch=Gtk.Switch()
        self.overlay_switch.set_sensitive(self.pet.overlay_supported)
        self.overlay_switch.connect("notify::active",self.overlay_changed)
        inner.pack_start(self.setting_row("Floating desktop pet","Show Yukari above your other windows.",self.overlay_switch),False,False,0)
        if self.pet.overlay_warning:
            inner.pack_start(label(self.pet.overlay_warning,"warning",True),False,False,0)
        inner.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,0)
        self.size_combo=Gtk.ComboBoxText()
        self.size_values=[140,200,280,360,480,600]
        for n in self.size_values:
            self.size_combo.append(str(n),f"{n} px")
        self.size_combo.connect("changed",self.size_changed)
        inner.pack_start(self.setting_row("Pet size","Size of the floating character.",self.size_combo),False,False,0)
        inner.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,0)
        self.speech_switch=Gtk.Switch()
        self.speech_switch.connect("notify::active",self.preference_changed,self.pet.set_floating_speech)
        inner.pack_start(self.setting_row("Floating speech","Show speech bubbles above the pet. Questions still appear.",self.speech_switch),False,False,0)
        for attr,title,description,callback in (
            ("smooth_switch","Smooth animations","Blend poses and ease movement at up to 60 FPS.",self.pet.set_smooth_motion),
            ("typewriter_switch","Typewriter text","Reveal ordinary speech a little at a time.",self.pet.set_typewriter),
        ):
            inner.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,0)
            switch=Gtk.Switch()
            setattr(self,attr,switch)
            switch.connect("notify::active",self.preference_changed,callback)
            inner.pack_start(self.setting_row(title,description,switch),False,False,0)
        page.pack_start(visuals,False,False,0)

        behavior,inner=card("Behavior")
        self.wander_switch=Gtk.Switch()
        self.wander_switch.connect("notify::active",self.wander_changed)
        inner.pack_start(self.setting_row("Wander","Allow her to patrol around your desktop.",self.wander_switch),False,False,0)
        inner.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,0)
        self.chatter_combo=Gtk.ComboBoxText()
        for key,text in [("quiet","Quiet"),("normal","Normal"),("chatty","Chatty")]:
            self.chatter_combo.append(key,text)
        self.chatter_combo.connect("changed",self.chatter_changed)
        inner.pack_start(self.setting_row("Chatter","How often she initiates conversations.",self.chatter_combo),False,False,0)
        for attr,title,description,callback in (
            ("auto_switch","Automatic activities","Let Yukari read, drink tea, or work on a model on her own.",self.pet.set_auto_activities),
            ("rest_switch","Idle rest","Sit down, stretch and eventually nap when left alone.",self.pet.set_idle_rest),
            ("pat_switch","Mouse headpats","Move continuously over her head for 3 seconds without clicking.",self.pet.set_mouse_headpats),
        ):
            inner.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,0)
            switch=Gtk.Switch()
            setattr(self,attr,switch)
            switch.connect("notify::active",self.preference_changed,callback)
            inner.pack_start(self.setting_row(title,description,switch),False,False,0)
        page.pack_start(behavior,False,False,0)
        page.pack_start(label("Settings are saved locally. No account or internet connection is required.","muted",True),False,False,0)
        page.pack_start(self.button("Quit Yukari","quit","danger"),False,False,0)
        return page

    def preference_changed(self,switch,_param,callback):
        if not self.syncing:
            callback(switch.get_active())
            self.refresh()

    def overlay_changed(self,switch,*_):
        if not self.syncing:
            self.pet.set_overlay_visible(switch.get_active())
            self.refresh()

    def wander_changed(self,switch,*_):
        if not self.syncing:
            self.pet.set_wandering(switch.get_active())
            self.refresh()

    def size_changed(self,combo):
        value=combo.get_active_id()
        if not self.syncing and value:
            self.pet.scale(int(value))
            self.refresh()

    def chatter_changed(self,combo):
        value=combo.get_active_id()
        if not self.syncing and value:
            self.pet.set_chatter(value)
            self.refresh()

    def draw_preview(self,widget,cr):
        allocation=widget.get_allocation()
        # Leave space for jumping above the stage's baseline.
        scale=min(250/self.pet.height,(allocation.width-18)/max(1,self.pet.bank.max_width))
        self.pet.draw_character(cr,allocation.width/2,allocation.height-3,scale)
        return False

    def scheduled_refresh(self):
        self.refresh_id=None
        self.refresh()
        interval=350 if not self.get_visible() else (200 if self.pet.game_focused and self.pet.performance_profile=="gaming" else 100)
        self.refresh_id=GLib.timeout_add(interval,self.scheduled_refresh)
        return False

    def scheduled_preview(self):
        self.animate_id=None
        self.animate_preview()
        profile=self.pet.performance_profile
        interval=350 if not self.get_visible() else (66 if self.pet.game_focused and profile=="gaming" else 33)
        self.animate_id=GLib.timeout_add(interval,self.scheduled_preview)
        return False

    def animate_preview(self):
        if self.get_visible():
            self.preview_image.queue_draw()
        return True

    def preview_left(self,*_):
        self.preview_pat.reset()
        return False

    def preview_moved(self,widget,event):
        if self.preview_press is not None:
            self.preview_pat.reset()
            return False
        alloc=widget.get_allocation()
        pet=self.pet
        if self.live_preview:
            scale=min(250/pet.height,(alloc.width-18)/max(1,pet.bank.max_width))
            frame=pet.frame
            rect=sprite_rect(frame,alloc.width/2,alloc.height-3,pet.animator,scale)
        else:
            frame=self.preview.bank.frames.get(pet.frame_name,self.preview.bank["idle"])
            rect=sprite_rect(frame,alloc.width/2,(alloc.height+286)/2-3)
        if pet.rub_head(self.preview_pat,frame,rect,event,time.monotonic()):
            self.refresh()
        return False

    def preview_clicked(self,widget,event):
        self.pet.reset_pats()
        if event.button==1 and event.type==Gdk.EventType.BUTTON_PRESS:
            self.preview_pat.reset()
            self.preview_press=(time.monotonic(),event.x,event.y)
            return True
        return False

    def preview_released(self,widget,event):
        if event.button==1 and self.preview_press is not None:
            start,x,y=self.preview_press
            self.preview_press=None
            if (event.x-x)**2+(event.y-y)**2 < 20**2:
                self.run_action("poke")
            return True
        return False

    def run_action(self,action):
        self.pet.perform(action)
        self.refresh()

    def answer(self,index):
        self.pet.answer_question(index)
        self.refresh()

    def refresh(self):
        if not self.get_visible():
            return True
        pet=self.pet
        question=pet.active_question()
        message=pet.bubble_text()
        mood=pet.brain.pose.mood
        frame=(pet.frame_name,pet.facing())
        if not self.live_preview and self.last_frame!=frame:
            self.preview_image.set_from_pixbuf(self.preview.get(*frame))
            self.last_frame=frame
        self.mood.set_text(MOODS.get(mood,mood.title()))
        progress=self.preview_pat.progress(time.monotonic())
        hint=("Headpats disabled" if not pet.mouse_headpats else
              f"Keep rubbing… {progress*3:.1f} / 3 seconds" if self.preview_pat.tracking(time.monotonic()) else
              "Rub her head for 3 seconds (no clicks)")
        if self.pat_hint.get_text()!=hint: self.pat_hint.set_text(hint)
        self.cpu.set_text(f"{pet.brain.cpu:.0f}%")
        self.overlay_state.set_text("Floating pet visible" if pet.overlay_visible else "Companion in app only")
        for view in self.conversation_views:
            view.update(question,message)
        if self.stack.get_visible_child_name()=="journal":
            self.update_journal()
            self.update_notebook()
        self.sit_btn.set_label("Stand up" if pet.brain.manual_sit or mood=="sitting" else "Sit down")
        self.nap_btn.set_label("Wake up" if pet.brain.manual_nap or mood=="sleeping" else "Take a nap")
        self.syncing=True
        try:
            if self.overlay_switch.get_active()!=pet.overlay_visible:
                self.overlay_switch.set_active(pet.overlay_visible)
            if self.wander_switch.get_active()!=pet.brain.wandering:
                self.wander_switch.set_active(pet.brain.wandering)
            for switch,value in ((self.auto_switch,pet.auto_activities),(self.speech_switch,pet.floating_speech),
                                  (self.rest_switch,pet.brain.idle_rest),(self.smooth_switch,pet.smooth_motion),
                                  (self.typewriter_switch,pet.typewriter),(self.pat_switch,pet.mouse_headpats),
                                  (self.screen_switch,pet.screen_enabled),(self.map_switch,pet.minimap_alerts)):
                if switch.get_active()!=value:
                    switch.set_active(value)
            for combo,value in ((self.screen_mode_combo,pet.screen_mode),(self.screen_lang_combo,pet.screen_language),
                                (self.screen_speed_combo,str(pet.screen_interval)),(self.screen_profile_combo,pet.screen_profile),(self.rb_combo,pet.rb_mode),(self.map_side_combo,pet.map_side),(self.map_size_combo,pet.map_size),(self.performance_combo,pet.performance_profile),(self.visual_combo,pet.visual_processing)):
                if combo.get_active_id()!=value:
                    combo.set_active_id(value)
            self.local_button.set_label("Disconnect local game data" if pet.local_connected() else "Connect alongside capture")
            self.local_button.set_visible(pet.local_connected() or pet.screen_watcher is not None)
            self.play_button.set_sensitive(not pet.local_connected() or pet.screen_watcher is not None)
            if self.local_status_label.get_text()!=pet.local_status:
                self.local_status_label.set_text(pet.local_status)
            self.delivered_label.set_text(f"Reactions shown: {pet.screen_reactions_delivered}")
            sharing=pet.portal_sharing()
            self.portal_button.set_label("Stop sharing" if sharing else "Share War Thunder window")
            self.screen_mode_combo.set_sensitive(not sharing)
            self.update_capture_check()
            if self.screen_status_label.get_text()!=pet.screen_status:
                self.screen_status_label.set_text(pet.screen_status)
            if self.screen_last_label.get_text()!=pet.last_screen_event:
                self.screen_last_label.set_text(pet.last_screen_event)
            if pet.height not in self.size_values:
                self.size_values.append(pet.height)
                self.size_combo.append(str(pet.height),f"{pet.height} px")
            if self.size_combo.get_active_id()!=str(pet.height):
                self.size_combo.set_active_id(str(pet.height))
            if self.chatter_combo.get_active_id()!=pet.chatter:
                self.chatter_combo.set_active_id(pet.chatter)
        finally:
            self.syncing=False
        return True

    def present(self):
        self.show_all()
        self.refresh()
        super().present()

    def close_requested(self,*_):
        self.app.close_panel()
        return True

    def destroyed(self,*_):
        if self.refresh_id:
            GLib.source_remove(self.refresh_id)
            self.refresh_id=None
        if self.animate_id:
            GLib.source_remove(self.animate_id)
            self.animate_id=None
