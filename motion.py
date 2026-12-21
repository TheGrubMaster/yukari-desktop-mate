"""Frame-independent animation easing and shared Cairo character rendering."""
from dataclasses import dataclass
import math
import cairo


def ease(value):
    """Cubic ease-in/out, clamped to [0,1]."""
    value=max(0.0,min(1.0,value))
    return value*value*(3-2*value)


def approach(current,target,dt,rate=18.0):
    return current+(target-current)*(1-math.exp(-max(0.0,dt)*rate))


@dataclass
class Motion:
    current: tuple = ("idle",1)
    previous: tuple = ("idle",1)
    changed_at: float = 0.0
    lift: float = 0.0
    sway: float = 0.0
    squash: float = 1.0
    enabled: bool = True
    mood: str = "idle"
    elapsed: float = 0.0

    def change(self,key,now):
        if key!=self.current:
            self.previous=self.current
            self.current=key
            self.changed_at=now

    def blend(self,now):
        return ease((now-self.changed_at)/.085) if self.enabled and self.previous!=self.current else 1.0

    def update(self,pose,now,dt,elapsed,enabled=True):
        self.enabled=enabled
        self.mood=pose.mood
        self.elapsed=elapsed
        self.lift=approach(self.lift,pose.lift,dt) if enabled else pose.lift
        if not enabled:
            self.sway=0.0
            self.squash=1.0
            return
        sway=0.0
        squash=1.0
        if pose.mood=="rage":
            sway=2.7*math.sin(elapsed*55)
        elif pose.mood in ("dancing","cheering","walking","map_running","fistbumping","rallying"):
            sway=2.0*math.sin(elapsed*9.5)
            squash=1+.012*math.sin(elapsed*9.5)
        elif pose.mood=="breathing":
            squash=1+.016*math.sin(elapsed*1.7)
        elif pose.mood=="happy":
            squash=1+.024*math.sin(elapsed*math.pi*3)
        else:
            squash=1+.006*math.sin(elapsed*2.7)
            sway=.7*math.sin(elapsed*2.3)
        self.sway=approach(self.sway,sway,dt,35)
        self.squash=approach(self.squash,squash,dt,22)


def paint_character(cr,bank,motion,now,cx,ground,scale=1.0):
    """Crossfade premultiplied images in a group, with identical foot anchors."""
    frame=bank[motion.current[0]]
    cr.save()
    cr.translate(cx,ground)
    cr.scale(scale,scale)
    cr.save()
    cr.scale(max(9,frame.width*.24)*(1-.003*min(motion.lift,35)),2.5)
    cr.set_source_rgba(0,0,0,.24)
    cr.arc(0,0,1,0,math.tau)
    cr.fill()
    cr.restore()

    def layer(key,opacity):
        if opacity<=0:
            return
        name,face=key
        sprite=bank[name]
        cr.save()
        cr.translate(motion.sway,-motion.lift-1)
        cr.scale(face/motion.squash,motion.squash)
        cr.set_source_surface(sprite.surface,-sprite.width/2,-sprite.height)
        cr.paint_with_alpha(opacity)
        cr.restore()

    alpha=motion.blend(now)
    if alpha<1:
        cr.push_group()
        cr.set_operator(cairo.OPERATOR_ADD)
        layer(motion.previous,1-alpha)
        layer(motion.current,alpha)
        cr.pop_group_to_source()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.paint()
    else:
        layer(motion.current,1)
    if motion.enabled and motion.mood in ("blushing","patted","gifted","highfiving","cheering","dancing","comforting","relieved","fistbumping","rallying"):
        heart=motion.mood in ("blushing","patted","gifted","comforting","relieved")
        for i in range(3):
            phase=(motion.elapsed*.8+i/3)%1.
            x=(-1 if i%2 else 1)*(frame.width*.49+4+5*phase)
            y=-frame.height*.82-motion.lift-23*phase+8*(i%2)
            opacity=.72*math.sin(math.pi*phase)
            cr.save()
            cr.translate(x,y)
            cr.scale(.65+.4*phase,.65+.4*phase)
            if heart:
                cr.set_source_rgba(.86,.43,.58,opacity)
                cr.move_to(0,5)
                cr.curve_to(-13,-3,-5,-11,0,-5)
                cr.curve_to(5,-11,13,-3,0,5)
            else:
                cr.set_source_rgba(.96,.81,.39,opacity)
                cr.move_to(0,-7);cr.line_to(2,-2);cr.line_to(7,0);cr.line_to(2,2)
                cr.line_to(0,7);cr.line_to(-2,2);cr.line_to(-7,0);cr.line_to(-2,-2)
            cr.close_path()
            cr.fill()
            cr.restore()
    cr.restore()


def revealed_lines(lines,elapsed,enabled=True,rate=52):
    """Reveal in place so the speech bubble never reflows as letters appear."""
    remaining=max(0,int(elapsed*rate)) if enabled else sum(len(line)+1 for line in lines)
    result=[]
    for line in lines:
        result.append(line[:remaining])
        remaining=max(0,remaining-len(line)-1)
    return result
