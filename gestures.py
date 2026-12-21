"""Local, pose-aware three-second head rubbing; no global mouse monitoring."""
from dataclasses import dataclass
import math
import sys

PAT_SECONDS=3.0
MAX_GAP=.45
COOLDOWN=4.5
# Conservative ellipses within the cropped head, rather than a full-width
# strip that includes raised hands, weapons, or clothing.
HEAD_REGIONS={
    "walk_1":(.32,.015,.41,.202),"walk_2":(.12,.015,.75,.202),
    "walk_3":(.30,.015,.40,.202),"walk_4":(.09,.015,.75,.202),
    "wave_1":(.32,.018,.58,.205),"wave_2":(.28,.019,.61,.205),
    "wave_3":(.18,.018,.69,.205),"sit":(.24,.018,.60,.29),
    "sleep":(.12,.015,.58,.30),"rage_1":(.22,.015,.56,.201),
    "rage_3":(.22,.015,.56,.20),"rage_4":(.17,.015,.66,.20),
    "blush_4":(.07,.015,.64,.20),
    "salute_1":(.30,.016,.59,.19),"salute_2":(.30,.016,.59,.19),
    "cheer_2":(.24,.018,.52,.205),"yawn_2":(.21,.105,.60,.15),
    "highfive_1":(.38,.018,.56,.20),"highfive_2":(.38,.018,.56,.20),
    "scout_1":(.21,.018,.62,.155),"dance_1":(.12,.016,.60,.20),
    "dance_2":(.13,.01,.59,.20),"jump_crouch":(.09,.02,.78,.23),
    "jump_air":(.30,.025,.40,.22),"jump_land":(.10,.017,.73,.23),
    "point_1":(.08,.015,.51,.20),"point_2":(.06,.015,.52,.20),
    "field_binoc_up":(.20,.015,.58,.15),"field_fist":(.29,.033,.60,.19),
    "mood15_pout":(.12,.015,.76,.19),"mood15_soften":(.10,.015,.65,.19),
    "mood15_forgive":(.13,.015,.74,.19),"mood15_pat":(.13,.015,.74,.19),
    "mood15_think":(.12,.015,.68,.19),"mood15_tank":(.13,.015,.74,.19),
}

@dataclass
class HeadpatGesture:
    previous: tuple | None=None
    started: float | None=None
    distance: float=0.
    last_pat: float=-1e9

    def reset(self):
        self.previous=None
        self.started=None
        self.distance=0.

    def tracking(self,now):
        return self.previous is not None and 0 <= now-self.previous[2] <= MAX_GAP

    def progress(self,now):
        if self.previous is None or now-self.previous[2]>MAX_GAP or self.started is None:
            return 0.
        return min(1.,max(0.,(self.previous[2]-self.started)/PAT_SECONDS))

    def observe(self,x,y,root_x,root_y,now,bounds,enabled=True):
        left,top,w,h=bounds
        inside=(w>0 and h>0 and ((x-left-w/2)/(w/2))**2+((y-top-h/2)/(h/2))**2<=1.)
        if not enabled or not inside or now-self.last_pat<COOLDOWN:
            self.reset()
            return False
        # On Wayland a root coordinate may be constant or relative to a
        # different surface. The pet holds its pose during the gesture.
        root_x,root_y=x,y
        prior=self.previous
        if prior is None or now-prior[2]>MAX_GAP:
            self.reset()
            self.previous=(root_x,root_y,now)
            return False
        movement=math.hypot(root_x-prior[0],root_y-prior[1])
        if movement>max(32,w):
            self.reset()
            self.previous=(root_x,root_y,now)
            return False
        # Identical/static events cannot keep the gesture alive.
        if movement<.15:
            return False
        self.previous=(root_x,root_y,now)
        if self.started is None:
            self.started=prior[2]
        self.distance+=movement
        if now-self.started+1e-8>=PAT_SECONDS:
            self.last_pat=now
            self.reset()
            return True
        return False

def head_bounds(x,y,w,h,frame_name="idle",facing=1):
    a,b,c,d=HEAD_REGIONS.get(frame_name,(.13,.018,.74,.19))
    # Include the crown and outer hair. The actual alpha check below
    # excludes the empty pixels and keeps the lower edge above the neck.
    a,b,c,d=max(0,a-.055),max(0,b-.018),min(1,c+.11),d+.018
    if facing<0: a=1-a-c
    return (x+w*a,y+h*b,w*c,h*d)

def sprite_rect(frame,cx,ground,motion=None,scale=1.):
    """Match motion.paint_character, including its one-pixel foot anchor."""
    sway,lift,squash=(motion.sway,motion.lift,motion.squash) if motion else (0.,-1.,1.)
    w=frame.width*scale/squash
    h=frame.height*scale*squash
    return (cx+sway*scale-w/2,ground-(lift+1)*scale-h,w,h)


def observe_sprite(gesture,frame,name,face,rect,x,y,now,enabled=True):
    """Widget-local coordinates, pose-specific ellipse and actual Cairo alpha."""
    left,top,w,h=rect
    if not enabled or w<=0 or h<=0 or not (left<=x<left+w and top<=y<top+h):
        gesture.reset()
        return False
    sx=int((x-left)*frame.width/w)
    sy=int((y-top)*frame.height/h)
    if face<0: sx=frame.width-1-sx
    if not (0<=sx<frame.width and 0<=sy<frame.height):
        gesture.reset()
        return False
    surface=frame.surface
    alpha=surface.get_data()[sy*surface.get_stride()+sx*4+(3 if sys.byteorder=="little" else 0)]
    return gesture.observe(x,y,x,y,now,head_bounds(*rect,name,face),alpha>=38)
