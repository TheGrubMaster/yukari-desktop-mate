"""Yukari for Windows. Native Tk desktop overlay using the shared game worker."""
from __future__ import annotations
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import random
import sys
import time
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
from dialogue import Choice, DialogueBank, Question
from frame_timing import frame_for
from gestures import HeadpatGesture, head_bounds
from journal import Journal, FieldNotebook
from local_game import LocalWatcher
from map_watch import parking_x
from pet_logic import PetBrain, ACTIVITIES
from screen_watch import BattleMemory, EVENTS, REACTION_RANK, WT_PREVIEW

ROOT=Path(__file__).resolve().parent
PAPER="#f8f6e8"
INK="#20382b"
BG="#172a22"
GREEN="#284738"
MINT="#c7e4ba"
BLUSH="#ffdfdf"
KEY="#f900f9"
W=312
H=458
GROUND=H-6
ACTIONS=[("Ask question","ask"),("Talk","talk"),("Give a snack","snack"),("Compliment","compliment"),
         ("Wave","wave"),("Jump","jump"),("High five","highfive"),("Give a gift","gift"),
         ("Talk tanks","tank"),("Sit / stand","sit"),("Nap / wake","nap"),("Surprise me","surprise")]
HOBBIES={"Build a model tank":"model","Look at my model":"showcase","Inspect model":"inspect",
         "Think together":"ponder","Read together":"bookclub","Field notes":"notes","Tea break":"tea",
         "Scout":"scout","Salute":"salute","Victory dance":"dance","Fist bump":"fistbump",
         "Encourage":"comfort","Cheer":"cheer","Study":"study","Take a breather":"breather",
         "Read":"read","Lookout":"lookout","Stretch":"stretch","Pep talk":"rally","Relief":"relief"}


class Artwork:
    def __init__(self,height=264):
        self.height=height
        self.manifest=json.loads((ROOT/"animation-frames.json").read_text(encoding="utf-8"))

    @lru_cache(maxsize=3)
    def sheet(self,name):
        with Image.open(ROOT/name) as source:
            return source.convert("RGBA")

    @lru_cache(maxsize=82)
    def frame(self,name,face=1):
        if name=="idle":
            info={}
            im=self.sheet("character.webp")
        else:
            info=self.manifest[name]
            im=self.sheet(info.get("atlas","animation-atlas.png")).crop(tuple(info["rect"]))
        bounds=im.getchannel("A").point(lambda p:255 if p>=30 else 0).getbbox()
        if not bounds: raise ValueError(f"Empty frame {name}")
        im=im.crop(bounds)
        h=round(self.height*info.get("height_scale",1))
        im=im.resize((max(1,round(im.width*h/im.height)),h),Image.Resampling.LANCZOS)
        if face<0: im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        # Win32 colour-key surfaces require a binary outside edge.
        im.putalpha(im.getchannel("A").point(lambda a:255 if a>=80 else 0))
        return im

    @lru_cache(maxsize=82)
    def photo(self,name,face):
        return ImageTk.PhotoImage(self.frame(name,face))


def rub(gesture,art,pose,px,py,now,enabled=True):
    name,face,left,top=pose
    frame=art.frame(name,face)
    x,y=px-left,py-top
    opaque=0<=x<frame.width and 0<=y<frame.height and frame.getpixel((int(x),int(y)))[3]>0
    return gesture.observe(px,py,px,py,now,head_bounds(left,top,*frame.size,name,face),enabled and opaque)


def button(parent,caption,fn,accent=False):
    return tk.Button(parent,text=caption,command=fn,bg=MINT if accent else GREEN,
                     fg=INK if accent else PAPER,relief="flat",bd=0,padx=12,pady=8,
                     cursor="hand2",font=("Segoe UI",10,"bold"),activebackground="#a8cb9b")


class Companion:
    def __init__(self,root):
        self.root=root
        self.art=Artwork()
        self.icon=tk.PhotoImage(file=str(ROOT/"app-icon-256.png"))
        root.iconphoto(True,self.icon)
        root.title("Yukari  •  Desktop Companion")
        root.configure(bg=BG)
        root.resizable(False,False)
        root.protocol("WM_DELETE_WINDOW",self.hide)
        self.sw=root.winfo_screenwidth()
        self.sh=root.winfo_screenheight()
        now=time.monotonic()
        self.brain=PetBrain(max(0,self.sw-W-30),now)
        self.y=max(0,self.sh-H-55)
        self.bank=DialogueBank()
        self.stats=FieldNotebook()
        self.journal=Journal()
        self.memory=BattleMemory()
        self.pat=HeadpatGesture()
        self.mood="idle"
        self.since=self.last=now
        self.pose=("idle",1,0,0)
        self.drag=None
        self.context=None
        self.watcher=None
        self.recent={}
        self.pending={}
        self.next_event=0.
        self.next_chat=now+28
        self.next_poll=0.
        self.speech=""
        self.expires=0.
        self.last_text=None
        self.chatter="normal"
        self.last_xy=None
        self.nick=tk.StringVar()
        self.profile=tk.StringVar(value="Balanced")
        self.mode=tk.StringVar(value="Auto")
        self.status=tk.StringVar(value="Disconnected. Start a test drive or battle, then connect.")
        self.wander=tk.BooleanVar(value=True)
        self.pats=tk.BooleanVar(value=True)
        self.show_pet=tk.BooleanVar(value=True)
        self.text=tk.StringVar()
        self.make_panel()
        self.pet=tk.Toplevel(root)
        self.pet.overrideredirect(True)
        self.pet.attributes("-topmost",True)
        self.pet.configure(bg=KEY)
        if sys.platform=="win32": self.pet.attributes("-transparentcolor",KEY)
        self.canvas=tk.Canvas(self.pet,width=W,height=H,bg=KEY,highlightthickness=0,bd=0)
        self.canvas.pack()
        self.sprite=self.canvas.create_image(W//2,GROUND,anchor="s")
        self.progress=self.canvas.create_arc(0,0,0,0,start=90,extent=0,style="arc",outline="#f595ac",width=4)
        self.canvas.bind("<Motion>",self.motion)
        self.canvas.bind("<B1-Motion>",self.motion)
        self.canvas.bind("<Leave>",lambda e:self.pat.reset())
        self.canvas.bind("<ButtonPress-1>",self.press)
        self.canvas.bind("<ButtonRelease-1>",self.release)
        self.canvas.bind("<Button-3>",self.menu)
        self.say(self.bank.say("startup"))
        self.tick()

    def make_panel(self):
        root=self.root
        body=tk.Frame(root,bg=BG,padx=18,pady=15)
        body.pack(fill="both",expand=True)
        top=tk.Frame(body,bg=BG)
        top.pack(fill="x")
        self.badge=self.icon.subsample(4,4)
        tk.Label(top,image=self.badge,bg=BG).pack(side="left")
        tk.Label(top,text="Yukari Akiyama",font=("Segoe UI",18,"bold"),fg=PAPER,bg=BG).pack(side="left",padx=12)
        button(top,"Hide panel",self.hide).pack(side="right")
        tk.Label(body,textvariable=self.text,bg=PAPER,fg=INK,font=("Segoe UI",11),
                 anchor="w",justify="left",wraplength=492,padx=12,pady=9,height=3).pack(fill="x",pady=10)
        self.answers=tk.Frame(body,bg=BG)
        self.answers.pack(fill="x")
        self.answer_buttons=[button(self.answers,"",lambda i=i:self.answer(i),True) for i in range(2)]
        for btn in self.answer_buttons:
            btn.config(wraplength=225)
        tabs=ttk.Notebook(body)
        tabs.pack(fill="both",expand=True,pady=6)
        home,battle,log=[tk.Frame(tabs,bg=BG,padx=8,pady=8) for _ in range(3)]
        for pane,title in ((home,"Companion"),(battle,"War Thunder"),(log,"Journal")):
            tabs.add(pane,text="  "+title+"  ")
        actions=tk.Frame(home,bg=BG)
        actions.pack(fill="x")
        for i,(caption,code) in enumerate(ACTIONS):
            button(actions,caption,lambda c=code:self.act(c),i==0).grid(row=i//3,column=i%3,sticky="ew",padx=3,pady=3)
        for col in range(3): actions.grid_columnconfigure(col,weight=1,uniform="cols")
        row=tk.Frame(home,bg=BG)
        row.pack(fill="x",pady=8)
        self.hobby=ttk.Combobox(row,state="readonly",values=list(HOBBIES))
        self.hobby.current(0)
        self.hobby.pack(side="left",fill="x",expand=True,padx=4)
        button(row,"Start activity",lambda:self.act(HOBBIES[self.hobby.get()])).pack(side="right")
        self.note(home,"Move the mouse over her head for 3 seconds. Drag to move her. Right-click her to bring back this panel.")
        self.note(battle,"Uses the game's local HUD, mission objectives and your instruments. Screen capture stays off.")
        tk.Label(battle,text="In-game nickname (optional, kept until exit)",bg=BG,fg=PAPER).pack(anchor="w",pady=3)
        ttk.Entry(battle,textvariable=self.nick,width=42).pack(fill="x")
        self.nick.trace_add("write",self.configure_game)
        row=tk.Frame(battle,bg=BG)
        row.pack(fill="x",pady=7)
        for var,values in ((self.mode,["Auto","Ground RB","Air RB"]),(self.profile,["Important only","Balanced","Lively"])):
            combo=ttk.Combobox(row,state="readonly",textvariable=var,values=values,width=20)
            combo.bind("<<ComboboxSelected>>",self.configure_game)
            combo.pack(side="left",fill="x",expand=True,padx=2)
        self.connect_button=button(battle,"Connect without capture",self.toggle_game,True)
        self.connect_button.pack(fill="x")
        tk.Label(battle,textvariable=self.status,bg=GREEN,fg=PAPER,anchor="w",justify="left",
                 wraplength=460,height=4,padx=10).pack(fill="x",pady=5)
        row=tk.Frame(battle,bg=BG)
        row.pack(fill="x")
        self.test=ttk.Combobox(row,state="readonly",values=[EVENTS[k][0] for k in WT_PREVIEW])
        self.test.current(WT_PREVIEW.index("destroyed"))
        self.test.pack(side="left",expand=True,fill="x",padx=2)
        button(row,"Preview",lambda:self.react(WT_PREVIEW[self.test.current()],True)).pack(side="right")
        self.log=tk.Text(log,width=58,height=13,wrap="word",bg=GREEN,fg=PAPER,bd=0,
                         font=("Segoe UI",10),padx=8,pady=8,state="disabled")
        self.log.pack(fill="both",expand=True)
        footer=tk.Frame(body,bg=BG)
        footer.pack(fill="x",pady=4)
        for title,var,fn in (("Show pet",self.show_pet,self.show),("Wander",self.wander,self.set_walk),("Headpats",self.pats,self.pat.reset)):
            tk.Checkbutton(footer,text=title,variable=var,command=fn,bg=BG,fg=PAPER,
                           selectcolor=GREEN,activebackground=BG,activeforeground=PAPER).pack(side="left")
        button(footer,"Quit Yukari",self.quit).pack(side="right")

    def note(self,parent,text):
        tk.Label(parent,text=text,justify="left",wraplength=464,bg=BG,fg=MINT,font=("Segoe UI",10)).pack(anchor="w",pady=5)

    def set_walk(self):
        self.brain.set_wandering(self.wander.get(),time.monotonic())

    def hide(self):
        if self.show_pet.get(): self.root.withdraw()
        else: self.quit()

    def show(self):
        if self.show_pet.get(): self.pet.deiconify()
        else:
            self.pat.reset()
            self.pet.withdraw()

    def quit(self):
        if self.watcher: self.watcher.stop()
        self.stats.flush(time.monotonic(),True)
        self.root.destroy()

    def menu(self,event):
        self.pat.reset()
        m=tk.Menu(self.root,tearoff=False)
        m.add_command(label="Open panel",command=lambda:(self.root.deiconify(),self.root.lift()))
        for label,action in ACTIONS[:7]:
            m.add_command(label=label,command=lambda a=action:self.act(a))
        m.add_separator()
        m.add_command(label="Quit Yukari",command=self.quit)
        try: m.tk_popup(event.x_root,event.y_root)
        finally: m.grab_release()

    def record(self,who,value):
        self.journal.append(who,value)
        self.log.config(state="normal")
        self.log.delete("1.0","end")
        self.log.insert("end","\n\n".join(f"{e.time}   {e.speaker}   {e.message}" for e in self.journal.newest()))
        self.log.config(state="disabled")

    def say(self,value):
        self.speech=value
        self.expires=time.monotonic()+max(4,min(8,2+len(value)/14))
        self.record("Yukari",value)

    def act(self,action):
        now=time.monotonic()
        self.pat.reset()
        if action=="ask" and now<self.brain.rage_until: return
        self.context=None
        self.bank.cancel()
        self.brain.conversing=False
        self.next_chat=now+35
        if action=="ask":
            self.record("Yukari",self.bank.ask(now).prompt)
            return
        if action=="surprise": action=random.choice(list(HOBBIES.values()))
        if action in self.stats.action_names(): self.stats.record("interactions",now,action)
        if action=="poke":
            kind=self.brain.poke(now)
            self.say(self.bank.say(kind))
            if kind=="rage":
                self.context=Question(self.speech,(Choice("I'm sorry",""),Choice("I'll give you space","")),key="rage")
        elif action=="compliment":
            self.brain.blush(now)
            self.say(self.bank.say("blush"))
        elif action in ("tank","wave"):
            self.brain.wave(now)
            self.say(self.bank.say("tank" if action=="tank" else "click"))
        elif action=="jump":
            self.brain.interact(now)
            self.say(self.bank.say("jump"))
        elif action=="sit":
            self.brain.sit(not self.brain.manual_sit,now)
            self.say(self.bank.say("sitting" if self.brain.manual_sit else "idle"))
        elif action=="nap":
            self.brain.nap(not self.brain.manual_nap,now)
            self.say(self.bank.say("sleep" if self.brain.manual_nap else "wake"))
        elif action in ACTIVITIES:
            self.brain.start_activity(action,now)
            if action=="headpat": self.brain.calm(now)
            self.say(self.bank.say(ACTIVITIES[action][0]))

    def question(self,now):
        if self.context and now>=self.brain.rage_until: self.context=None
        return self.context or self.bank.current(now)

    def answer(self,i):
        now=time.monotonic()
        q=self.question(now)
        if not q: return
        self.stats.record("answers",now)
        self.record("You",q.choices[i].label)
        if self.context:
            self.context=None
            if i==0:
                self.brain.calm(now)
                self.brain.start_activity("reconcile",now)
                self.say(self.bank.say("sorry"))
            else: self.say("Okay. Just a little quiet time, please.")
            return
        choice=self.bank.answer(i,now)
        if not choice: return
        action=choice.action
        if action in ACTIVITIES: self.brain.start_activity(action,now)
        elif action in ("wander_on","wander_off"):
            self.wander.set(action=="wander_on")
            self.set_walk()
        elif action in ("sit","stand"): self.brain.sit(action=="sit",now)
        elif action=="wave": self.brain.wave(now)
        elif action=="jump": self.brain.interact(now)
        elif action in ("quiet","normal","chatty"): self.chatter=action
        if choice.reaction=="blush":
            self.brain.blush(now)
            if action in ACTIVITIES: self.brain.after_blush=action
        self.say(choice.reply)
        if choice.followup: self.bank.schedule_followup(choice.followup,self.expires+.5)

    def press(self,e):
        self.pat.reset()
        if "option" in self.canvas.gettags("current"):
            return
        self.drag=(e.x_root,e.y_root,self.brain.pose.x,self.y,False)

    def release(self,e):
        if self.drag is None: return
        moved=self.drag[-1]
        self.drag=None
        self.brain.dragging=False
        if moved: self.brain.interact(time.monotonic())
        else: self.act("poke")

    def motion(self,e):
        if self.drag:
            rx,ry,x,y,moved=self.drag
            dx=e.x_root-rx
            dy=e.y_root-ry
            if abs(dx)+abs(dy)>4 or moved:
                self.drag=(rx,ry,x,y,True)
                self.brain.dragging=True
                self.brain.pose.x=max(0,min(self.sw-W,x+dx))
                self.y=max(0,min(self.sh-H,y+dy))
            return
        now=time.monotonic()
        if rub(self.pat,self.art,self.pose,e.x,e.y,now,self.pats.get() and now>=self.brain.rage_until and not e.state&0x700):
            self.act("headpat")

    def configure_game(self,*_):
        if self.watcher:
            profile={"Lively":"lively","Balanced":"normal","Important only":"quiet"}[self.profile.get()]
            self.watcher.nickname=self.nick.get().strip()[:64]
            self.watcher.configure("eng",1.2,profile)

    def toggle_game(self):
        self.pending.clear()
        if self.watcher:
            self.watcher.stop()
            self.watcher=None
            self.brain.game_pause=False
            self.status.set("Disconnected. Screen capture is off.")
            self.connect_button.config(text="Connect without capture")
        else:
            self.watcher=LocalWatcher()
            self.configure_game()
            self.status.set("Connecting to War Thunder on this PC…")
            self.watcher.start()
            self.connect_button.config(text="Disconnect")

    def react(self,code,preview=False):
        now=time.monotonic()
        category,action=self.memory.choose(code,now,preview)
        mode={"Air RB":"air","Ground RB":"ground"}.get(self.mode.get())
        if not mode and self.watcher: mode=self.watcher.scanner.mode
        alt="wt_"+str(mode)+"rb_"+category.removeprefix("wt_")
        if alt in self.bank.lines: category=alt
        self.bank.cancel()
        if code in ("map_mark","map_ping","scouted") and self.show_pet.get():
            self.brain.start_map_trip(parking_x(self.sw,self.sh,W,sprite_width=125),now)
        else: self.brain.start_activity(action,now)
        self.say(self.bank.say(category))
        if not preview: self.stats.record("game_reactions",now)
        self.next_chat=now+28

    def poll(self,now):
        if not self.watcher: return
        for update in self.watcher.poll():
            self.status.set(update.status)
            self.brain.game_pause=update.game_focused
            if update.event: self.pending[update.event]=update.created
        self.pending={e:t for e,t in self.pending.items() if now-t<7 and now-self.recent.get(e,-99)>5}
        if self.watcher.finished:
            self.toggle_game()
            self.status.set("Connection stopped. Click Connect to retry.")
            return
        if self.pending and now>=self.next_event and not (self.brain.dragging or self.brain.manual_nap or self.pat.tracking(now) or now<self.brain.rage_until or (self.brain.activity_name=="patted" and now<self.brain.activity_until-1)):
            event=min(self.pending,key=lambda e:REACTION_RANK.get(e,999))
            self.pending.pop(event)
            self.recent[event]=now
            self.react(event)
            self.next_event=now+2.2

    def draw_text(self,now):
        question=self.question(now)
        message=question.prompt if question else self.speech if now<self.expires else ""
        state=(question,message)
        if state==self.last_text: return
        self.last_text=state
        self.canvas.delete("bubble")
        self.text.set(message or "Standing by, commander.")
        for b in self.answer_buttons: b.pack_forget()
        if not message: return
        paper=BLUSH if self.brain.pose.mood in ("blushing","patted","rage") else PAPER
        top=5 if question else 66
        self.canvas.create_rectangle(6,top,W-6,165 if question else 151,fill=paper,outline="#729f78",width=2,tags="bubble")
        self.canvas.create_text(17,top+8,text=message,width=W-34,anchor="nw",fill=INK,font=("Segoe UI",-13),tags="bubble")
        if question:
            for i,c in enumerate(question.choices):
                b=self.answer_buttons[i]
                b.config(text=c.label)
                b.pack(side="left",fill="x",expand=True,padx=2)
                tag="answer"+str(i)
                y=94+i*32
                tags=("bubble","option",tag)
                self.canvas.create_rectangle(14,y,W-14,y+29,outline="",fill=MINT,tags=tags)
                self.canvas.create_text(W//2,y+14,text=c.label,font=("Segoe UI",-13,"bold"),fill=INK,tags=tags)
                self.canvas.tag_bind(tag,"<ButtonRelease-1>",lambda e,j=i:self.answer(j))

    def tick(self):
        now=time.monotonic()
        dt=now-self.last
        self.last=now
        if now>=self.next_poll:
            self.poll(now)
            self.stats.flush(now)
            self.next_poll=now+.2
        tracking=self.pat.tracking(now)
        if not tracking:
            follow=self.bank.advance(now)
            if follow: self.record("Yukari",follow.prompt)
            self.brain.conversing=bool(self.question(now))
            pose=self.brain.step(now,dt,self.sw-W)
            if self.mood!=pose.mood:
                self.mood=pose.mood
                self.since=now
            elapsed=now-self.since
            name=frame_for(self.mood,elapsed)
            face=pose.face if name.startswith(("point_","walk_")) else 1
            im=self.art.frame(name,face)
            left=(W-im.width)//2
            top=GROUND-im.height-round(pose.lift)
            if self.pose[:2]!=(name,face) or not hasattr(self,"shown"):
                self.shown=self.art.photo(name,face)
                self.canvas.itemconfig(self.sprite,image=self.shown)
            self.pose=(name,face,left,top)
            self.canvas.coords(self.sprite,left+im.width//2,top+im.height)
            pos=(round(pose.x),round(self.y))
            if self.last_xy!=pos:
                self.pet.geometry(f"{W}x{H}+{pos[0]}+{pos[1]}")
                self.last_xy=pos
            if now>=self.next_chat and not self.brain.game_pause and not self.brain.conversing and not self.bank.pending and self.mood in ("idle","sitting") and self.chatter!="quiet":
                if random.random()<.25: self.act("ask")
                else: self.say(self.bank.say(random.choice(["idle","tank"])))
                self.next_chat=now+(16 if self.chatter=="chatty" else 36)
        if tracking:
            _,_,x,y=self.pose
            self.canvas.coords(self.progress,x-16,y+12,x,y+28)
        self.canvas.itemconfigure(self.progress,state="normal" if tracking else "hidden",extent=-359*self.pat.progress(now) if tracking else 0)
        self.draw_text(now)
        self.root.after(50 if self.brain.game_pause and self.mood=="idle" else 33,self.tick)



def main():
    if "--self-test" in sys.argv:
        art=Artwork()
        assert len(art.manifest)==68
        for name in ["idle",*art.manifest]: assert art.frame(name).width>0
        assert DialogueBank().questions
        return
    if sys.platform=="win32":
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
        os.environ["XDG_CONFIG_HOME"]=os.environ.get("APPDATA",str(Path.home()))
    root=tk.Tk()
    app=Companion(root)
    if "--smoke-test" in sys.argv:
        app.act("ask")
        root.after(350,lambda:app.answer(0))
        root.after(700,app.quit)
    root.mainloop()


if __name__=="__main__":
    main()
