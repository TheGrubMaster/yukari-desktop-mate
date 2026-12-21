"""Small, local heuristic for newly visible red minimap marks in Ground RB.
Never identifies vehicles, produces coordinates, reads memory, or controls a game.
A cropped, downscaled buffer and a short-lived appearance history stay in RAM.
"""
import math
from PIL import Image, ImageChops, ImageStat

MAP_SIZES={"small":.22,"medium":.29,"large":.36}
MAP_SIDE=("right","left")

def map_box(width,height,side="right",size="medium"):
    span=max(1,min(round(height*MAP_SIZES.get(size,.29)),round(width*.37)))
    margin_x=round(width*.012); margin_y=round(height*.022)
    x=margin_x if side=="left" else width-margin_x-span
    y=height-margin_y-span
    return (max(0,x),max(0,y),min(width,x+span),min(height,y+span))

def red_marks(image):
    """Conservative connected small, saturated-red blobs, not a tank classifier."""
    im=image.convert("RGB").resize((160,160),Image.Resampling.BILINEAR)
    # Threshold only strong reds (not yellow, pink, or muted background hues).
    # Pillow's channel operations run in native code; only actual red
    # candidates enter the Python component-labeling loop.
    r,g,b=im.split()
    other=ImageChops.lighter(g,b)
    bright=r.point([255 if v>=145 else 0 for v in range(256)])
    contrast=ImageChops.subtract(r,other).point([255 if v>=60 else 0 for v in range(256)])
    ratio=ImageChops.subtract(other,r.point([int(v*.63) for v in range(256)])).point([255]+[0]*255)
    mask=ImageChops.multiply(ImageChops.multiply(bright,contrast),ratio)
    candidates={(i%150+5,i//150+5) for i,v in enumerate(mask.crop((5,5,155,155)).tobytes()) if v}
    centers=[]
    while candidates:
        start=candidates.pop(); component=[start]; stack=[start]
        while stack:
            x,y=stack.pop()
            for pt in ((x-1,y),(x+1,y),(x,y-1),(x,y+1),(x-1,y-1),(x+1,y+1),(x-1,y+1),(x+1,y-1)):
                if pt in candidates:
                    candidates.remove(pt);component.append(pt);stack.append(pt)
        xs=[a for a,b in component];ys=[b for a,b in component]
        if 3<=len(component)<=100 and 2<=max(xs)-min(xs)+1<=14 and 2<=max(ys)-min(ys)+1<=14:
            centers.append((sum(xs)/len(xs),sum(ys)/len(ys)))
    return centers

def close(a,b,d=9):
    return math.hypot(a[0]-b[0],a[1]-b[1])<=d

class MapMarks:
    """Baseline, then require a new mark on two samples. Re-arm after disappearance."""
    def __init__(self):
        self.reset()
    def reset(self):
        self.baseline=None
        self.pending=[]
        self.last_emit=-1e9
        self.shape=None
        self.scene=None
    def observe(self,image,now,side="right",size="medium"):
        return self.observe_crop(image.crop(map_box(*image.size,side,size)),image.size,now,side,size)

    def observe_crop(self,crop,frame_size,now,side="right",size="medium"):
        shape=(frame_size,side,size)
        if shape!=self.shape:
            self.reset();self.shape=shape
        scene=crop.resize((24,24),Image.Resampling.BILINEAR).convert("L")
        centers=red_marks(crop)
        changed=self.scene is not None and ImageStat.Stat(ImageChops.difference(self.scene,scene)).mean[0]>25
        self.scene=scene
        if changed:
            # Broad map-layout changes are not reliably new marks.
            self.baseline=centers;self.pending=[];return False
        if self.baseline is None:
            self.baseline=centers; return False
        # Too many red blobs indicates a menu, noisy layout, or wrong crop.
        if len(centers)>18:
            self.baseline=centers;self.pending=[];return False
        # Match old marks even when moving/zooming slightly.
        stable=[c for c in centers if any(close(c,a,12) for a in self.baseline)]
        novel=[c for c in centers if not any(close(c,a,12) for a in self.baseline)]
        confirmed=[c for c in novel if any(close(c,a,8) for a in self.pending)]
        self.pending=[c for c in novel if c not in confirmed]
        self.baseline=stable+confirmed
        if confirmed and now-self.last_emit>=14:
            self.last_emit=now
            return True
        return False

def parking_x(work_width,work_height,pet_width,side="right",size="medium",sprite_width=None):
    """Park adjacent to rather than over the expected minimap, in work-area pixels."""
    x0,_,x1,_=map_box(work_width,work_height,side,size)
    # Only the illustrated silhouette must stay clear; the transparent
    # remainder of the floating window is click-through.
    sprite_width=pet_width if sprite_width is None else min(pet_width,sprite_width)
    candidate=(x1+14-(pet_width-sprite_width)/2 if side=="left"
               else x0-14-(pet_width+sprite_width)/2)
    return max(0,min(max(0,work_width-pet_width),candidate))
