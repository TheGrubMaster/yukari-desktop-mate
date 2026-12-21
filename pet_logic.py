"""Display-independent behavior and Linux CPU sampling."""
from dataclasses import dataclass
import random
from collections import deque


ACTIVITIES={
    "reconcile":("reconciled",4.7),
    "ponder":("pondering",7.5),
    "showcase":("showcasing",8.5),
    "inspect":("inspecting",9.0),
    "read":("reading",11.0),
    "tea":("tea",7.5),
    "model":("modeling",10.0),
    "salute":("saluting",3.0),
    "cheer":("cheering",3.7),
    "stretch":("yawning",4.4),
    "headpat":("patted",4.5),
    "highfive":("highfiving",2.7),
    "gift":("gifted",6.5),
    "point":("pointing",4.4),
    "scout":("scouting",7.5),
    "notes":("notetaking",8.0),
    "dance":("dancing",5.5),
    "snack":("eating",6.5),
    "talk":("talking",4.0),
    "worried":("worried",4.5),
    "disappointed":("disappointed",5.0),
    'fistbump':('fistbumping', 3.4),
    'comfort':('comforting', 5.5),
    'lookout':('lookout', 8.0),
    'rally':('rallying', 4.0),
    'bookclub':('bookclub', 10.0),
    'breather':('breathing', 6.0),
    'study':('studying', 12.0),
    'relief':('relieved', 4.0),

}


@dataclass
class Pose:
    x: float = 0.0
    lift: float = 0.0
    face: int = 1
    mood: str = "idle"


class PetBrain:
    """A small autonomous state machine; positions are logical pixels."""
    def __init__(self, x=0.0, now=0.0, rng=None):
        self.pose = Pose(x=x)
        self.rng = rng or random.Random()
        self.wandering = True
        self.game_pause=False
        self.speed = 100.0
        self.manual_nap = False
        self.manual_sit = False
        self.wave_until = now
        self.dragging = False
        self.conversing = False
        self.idle_rest = True
        self.activity_name = ""
        self.activity_until = now
        self.pokes = deque()
        self.rage_until = now
        self.blush_until = now
        self.after_blush=None
        self.cpu = 0.0
        self.last_touch = now
        self.next_move = now + 2.0
        self.move_started = now
        self.stop_move = now
        self.hop_until = now
        self._moving = False
        self.map_target=None
        self.map_return=None
        self.map_phase=""
        self.map_until=now
        self.map_side=1

    def interact(self, now):
        self.cancel_map_trip()
        self.last_touch = now
        self.manual_nap = False
        self.manual_sit = False
        self.wave_until = now
        self.rage_until = now
        self.blush_until = now
        self.after_blush=None
        self.activity_name=""
        self.activity_until=now
        self._moving = False
        self.next_move = now + 3.0
        self.hop_until = now + 0.65

    def cancel_map_trip(self):
        self.map_target=None
        self.map_return=None
        self.map_phase=""

    def start_map_trip(self,target,now,side=1):
        home=self.pose.x if self.map_return is None else self.map_return
        self.interact(now)
        self.map_target=float(target)
        self.map_return=home
        self.map_side=1 if side>=0 else -1
        self.map_phase="out"
        self.map_until=now+15
        self.hop_until=now

    def _map_step(self,now,dt,max_x):
        import math
        if self.map_phase=="point":
            self.pose.face=self.map_side
            self.pose.mood="pointing"
            self.pose.lift=.6+.6*math.sin(now*3)
            if now>=self.map_until:
                self.map_phase="return"
                self.map_target=self.map_return
                self.map_until=now+15
            return
        target=min(max(0,self.map_target),max_x)
        delta=target-self.pose.x
        # Fast but eased approach; independent of ordinary wandering/game pause.
        speed=max(220.,self.speed*3.2)
        step=min(abs(delta),max(75.,min(speed,abs(delta)*5))*dt)
        self.pose.face=1 if delta>=0 else -1
        self.pose.x+=math.copysign(step,delta)
        self.pose.mood="map_running"
        self.pose.lift=3.5+3.5*math.sin(now*16)
        if abs(target-self.pose.x)<1.5 or now>=self.map_until:
            if self.map_phase=="out":
                self.pose.x=target if abs(target-self.pose.x)<1.5 else self.pose.x
                self.map_phase="point"
                self.map_until=now+4.4
                self.pose.face=self.map_side
                self.pose.mood="pointing"
            else:
                self.cancel_map_trip()
                self.pose.mood="idle"
                self.pose.lift=0
                self.next_move=now+3

    def start_activity(self,action,now,automatic=False):
        if action not in ACTIVITIES:
            return False
        mood,duration=ACTIVITIES[action]
        if not automatic:
            self.interact(now)
        else:
            self._moving=False
            self.wave_until=now
        self.hop_until=now
        self.activity_name=mood
        self.activity_until=now+duration
        self.next_move=self.activity_until+1.5
        return True

    def wave(self, now):
        self.interact(now)
        self.hop_until = now
        self.wave_until = now + 2.0
        self.next_move = now + 4.0

    def blush(self, now):
        """A friendly compliment or bashful answer triggers a shy reaction."""
        self.interact(now)
        self.hop_until=now
        self.blush_until=now+4.8
        self.next_move=self.blush_until+1.5
        self.pokes.clear()

    def poke(self, now):
        """Count quick clicks, not drags or dialogue answer buttons."""
        was_sleeping = self.manual_nap or self.pose.mood == "sleeping" or (self.idle_rest and now-self.last_touch > 180)
        furious = now < self.rage_until
        blushing = now < self.blush_until
        while self.pokes and now-self.pokes[0] > 4.0:
            self.pokes.popleft()
        self.pokes.append(now)
        if furious or len(self.pokes)>=5:
            self.interact(now)
            self.hop_until = now
            self.rage_until = now+8.0
            self.next_move = self.rage_until+2.0
            return "rage"
        if blushing:
            self.last_touch=now
            self.blush_until=max(self.blush_until,now+2.2)
            self.next_move=self.blush_until+1.5
            return "blush"
        self.wave(now)
        return "wake" if was_sleeping else "click"

    def calm(self, now):
        self.rage_until = now
        self.pokes.clear()

    def sit(self, enable, now):
        self.cancel_map_trip()
        self.manual_sit = enable
        self.manual_nap = False
        self.calm(now)
        self.activity_name=""
        self.activity_until=now
        self.blush_until = now
        self.wave_until = now
        self.hop_until = now
        self.after_blush=None
        self._moving = False
        self.last_touch = now
        self.next_move = now + 3.0

    def nap(self, enable, now):
        self.cancel_map_trip()
        self.manual_nap = enable
        self.manual_sit = False
        self.calm(now)
        self.activity_name=""
        self.activity_until=now
        self.blush_until = now
        self.wave_until = now
        self.hop_until = now
        self.after_blush=None
        self._moving = False
        self.last_touch = now
        self.next_move = now + 3.0

    def set_wandering(self, enable, now):
        self.wandering = enable
        self._moving = False
        self.next_move = now + 1.5

    def step(self, now, dt, max_x):
        import math
        max_x = max(0.0, max_x)
        dt = max(0.0, min(dt, 0.12))
        if self.after_blush and now>=self.blush_until:
            action=self.after_blush
            self.after_blush=None
            if not (self.dragging or self.game_pause or self.manual_nap or self.conversing):
                self.start_activity(action,now,automatic=True)
        if self.dragging:
            self.cancel_map_trip()
            self.pose.mood = "dragging"
            self.pose.lift = 0.0
        elif now < self.rage_until:
            self.pose.mood = "rage"
            self.pose.lift = 1.5 + 1.5 * math.sin(now * 18)
            self._moving = False
        elif now < self.blush_until:
            self.pose.mood="blushing"
            self.pose.lift=0.5+0.5*math.sin(now*3.5)
            self._moving=False
        elif self.manual_nap:
            self.pose.mood = "sleeping"
            self.pose.lift = 0.0
            self._moving = False
        elif self.conversing:
            self.pose.mood = "sitting" if self.manual_sit or (self.idle_rest and now-self.last_touch>60) else "idle"
            self.pose.lift = 0.0
            self._moving = False
            self.next_move = now+2.0
        elif self.map_phase:
            self._map_step(now,dt,max_x)
        elif self.idle_rest and not self.game_pause and now-self.last_touch>180:
            self.pose.mood="sleeping"
            self.pose.lift=0.0
            self._moving=False
        elif self.activity_name and now<self.activity_until:
            self.pose.mood=self.activity_name
            self.pose.lift=3.0+3.0*math.sin(now*7) if self.activity_name in ("cheering","dancing","rallying","fistbumping") else 0.7+0.7*math.sin(now*2)
            self._moving=False
        elif now < self.wave_until:
            self.pose.mood = "waving"
            self.pose.lift = 0.0
        elif self.idle_rest and not self.game_pause and 175 <= now-self.last_touch <= 180:
            self.pose.mood="yawning"
            self.pose.lift=0.0
            self._moving=False
        elif self.manual_sit or (self.idle_rest and not self.game_pause and now - self.last_touch > 60):
            self.pose.mood = "sitting"
            self.pose.lift = 0.0
            self._moving = False
        elif now < self.hop_until:
            progress = 1.0 - (self.hop_until - now) / 0.65
            self.pose.lift = max(0.0, 27.0 * math.sin(progress * math.pi))
            self.pose.mood = "happy"
        else:
            if not self.wandering or self.game_pause:
                self._moving = False
            elif not self._moving and now >= self.next_move:
                self._moving = True
                self.move_started = now
                self.stop_move = now + self.rng.uniform(1.8, 4.2)
                if self.pose.x <= 1:
                    self.pose.face = 1
                elif self.pose.x >= max_x - 1:
                    self.pose.face = -1
                else:
                    self.pose.face = self.rng.choice((-1, 1))
            if self._moving and now >= self.stop_move:
                self._moving = False
                self.next_move = now + self.rng.uniform(5.5, 13.0)
            if self._moving:
                # Ramp movement at the beginning and end of patrols.
                p=min(1.,max(0.,(now-self.move_started)/.35),max(0.,(self.stop_move-now)/.35))
                eased=p*p*(3-2*p)
                self.pose.x += self.pose.face * self.speed * dt * eased
                if self.pose.x <= 0 or self.pose.x >= max_x:
                    self.pose.face *= -1
                    self._moving = False
                    self.next_move = now + 2.0
                self.pose.lift = 3.0 + 3.0 * math.sin(now * 10)
                self.pose.mood = "walking"
            else:
                self.pose.lift = 1.2 + 1.2 * math.sin(now * 2.9)
                self.pose.mood = "busy" if self.cpu >= 75 else "idle"
        self.pose.x = min(max(self.pose.x, 0.0), max_x)
        return self.pose


def read_cpu_snapshot(path="/proc/stat"):
    """Read aggregate CPU counters, ignoring guest fields (already counted)."""
    with open(path, encoding="ascii") as file:
        fields = file.readline().split()
    if not fields or fields[0] != "cpu" or len(fields) < 5:
        raise ValueError("Invalid /proc/stat")
    numbers = list(map(int, fields[1:9]))
    idle = numbers[3] + (numbers[4] if len(numbers) > 4 else 0)
    return sum(numbers), idle


def cpu_percent(previous, current):
    delta = current[0] - previous[0]
    idle_delta = current[1] - previous[1]
    if delta <= 0:
        return 0.0
    return max(0.0, min(100.0, 100.0 * (delta - idle_delta) / delta))
