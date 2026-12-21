"""Opt-in War Thunder loopback HUD feed and own vehicle instruments.

Read-only fixed paths on 127.0.0.1:8111; no browser, proxies, chat, game memory,
injection, input automation, map-object positions or external network requests.
Raw HUD lines / player names are never persisted or returned to the GTK UI.
"""
from collections import deque
import hashlib
import unicodedata
from http.client import HTTPConnection, HTTPException
import json
import math
import re
import time

from screen_watch import ScreenWatcher, EVENTS, detect_events, normalize, WT_PRIORITY, LOCAL_EVENTS, MAJOR_EVENTS, PROFILE_SETTINGS, REACTION_RANK, FIELD_REPORTS


MAX_RESPONSE=1024*1024

class LocalGameError(RuntimeError): pass


def fetch_json(path):
    if path not in ("/indicators","/state","/mission.json") and not re.fullmatch(r"/hudmsg\?lastEvt=\d+&lastDmg=\d+",path):
        raise LocalGameError("Unsupported local game data request.")
    conn=HTTPConnection("127.0.0.1",8111,timeout=.60)
    try:
        conn.request("GET",path,headers={"Accept":"application/json","Connection":"close"})
        reply=conn.getresponse()
        if reply.status!=200: raise LocalGameError("Local game endpoint returned an error.")
        raw=reply.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE: raise LocalGameError("Local game response exceeded the size limit.")
        try: return json.loads(raw)
        except (ValueError,UnicodeError): raise LocalGameError("Local game endpoint did not return valid JSON.") from None
    finally:
        conn.close()


# Match action verbs only between participants. Never infer player identity
# from the unreliable team colour flag, or display untrusted feed text.
_ACTION=re.compile(r"\s+(?P<verb>shot down|destroyed|knocked out|set afire|set on fire|critically damaged|severely damaged|damaged|zestrzeli[łl][ao]?|zniszczy[łl][ao]?|podpali[łl][ao]?|(?:krytycznie |powa[żz]nie )?uszkodzi[łl][ao]?)\s+",re.I)
def _is_player(part,nick):
    if not nick: return False
    # Compare full participant names. Require an exact match, except for
    # a preceding clan tag and the trailing vehicle in parentheses.
    name=re.sub(r"\s+\(.*$","",part.strip())
    name=re.sub(r"^(?:\[[^\]]{1,15}\]|=[^=]{1,15}=|-[-\w]{1,12}-)\s*","",name)
    return bool(name) and name.casefold()==nick.strip().casefold()

def feed_events(text,channel,nick=""):
    if channel not in ("damage","events") or not isinstance(text,str) or len(text)>2000: return ()
    line=" ".join(unicodedata.normalize("NFKC",text).split())
    clean=normalize(line)
    if re.search(r"\b(?:our team (?:has )?captured|our team (?:has )?taken|nasza druzyna przejela|nasz zespol przejal)\b",clean):
        return ("feed_ally_zone",)
    if re.search(r"\b(?:enemy (?:team )?(?:has )?captured|the enemy (?:has )?taken|wroga druzyna przejela|przeciwnik przejal)\b",clean):
        return ("feed_enemy_zone",)
    if re.search(r"\b(?:has captured (?:a |the )?(?:zone|point)|przejal strefe)\b",clean) and not clean.startswith(("you ","an ally ","ally ")):
        return ("feed_zone_neutral",)
    if re.search(r"\b(?:crashed|rozbil sie|rozbila sie)\b",clean):
        return ("feed_crash",)
    if re.fullmatch(r"(?:target|aircraft|ship|base) destroyed(?: [0-9]+(?: sl| rp)?)*",clean):
        return detect_events(line)
    action=_ACTION.search(line)
    if action and not clean.startswith(("your ","you ","twoj ","twoja ","twoje ","target set ","cel podpalony","crew knocked out")):
        actor=line[:action.start()]
        victim=line[action.end():]
        verb=normalize(action.group("verb"))
        own=_is_player(actor,nick)
        suffered=_is_player(victim,nick)
        if verb=="shot down" or verb.startswith("zestrzel"):
            return ("lost" if suffered else "own_shot_down" if own else "feed_shot_down",)
        if verb in ("destroyed","knocked out") or verb.startswith("zniszcz"):
            return ("lost" if suffered else "destroyed" if own else "feed_destroyed",)
        if verb in ("set afire","set on fire") or verb.startswith("podpal"):
            return ("own_fire_hit" if suffered else "target_fire" if own else "feed_fire",)
        if verb.startswith(("critically","krytycznie")):
            return ("own_critical_taken" if suffered else "critical" if own else "feed_critical",)
        if verb.startswith(("severely","powaznie")):
            return ("severe" if own else "feed_severe",)
        return ("hit" if own else "feed_damage",)
    # Both arrays can carry unprefixed HUD notices.
    recognized=detect_events(line)
    if recognized: return recognized
    if re.search(r"\b(?:shot down|zestrzelony|zestrzelil)\b",clean): return ("feed_shot_down",)
    if re.search(r"\b(?:destroyed|wrecked|knocked out|zniszczyl|zostal zniszczony)\b",clean): return ("feed_destroyed",)
    if re.search(r"\b(?:set afire|set on fire|caught fire|podpalil|podpalono)\b",clean): return ("feed_fire",)
    if re.search(r"\b(?:critically damaged|critical damage|krytycznie uszkodzil)\b",clean): return ("feed_critical",)
    if re.search(r"\b(?:damaged|uszkodzil|trafienie|hit)\b",clean): return ("feed_damage",)
    if re.search(r"\b(?:target spotted|enemy spotted|wykryto wroga)\b",clean): return ("scouted",)
    return ()


class MissionTracker:
    """Compare objective states without storing source text."""
    def __init__(self):
        self.previous=None
        self.running=False
    def update(self,payload):
        if not isinstance(payload,dict) or not isinstance(payload.get("status"),str):
            raise LocalGameError("Missing mission status.")
        status=payload["status"].lower()
        if status!="running":
            self.running=False
            self.previous=None
            return ()
        self.running=True
        rows=payload.get("objectives")
        if not isinstance(rows,list) or not rows:
            self.previous=None
            return ()
        codes=[]
        current={}
        for item in rows[:80]:
            if not isinstance(item,dict): continue
            label=item.get("text")
            state=item.get("status")
            if not isinstance(label,str) or not label or state not in ("in_progress","completed","failed"): continue
            key=hashlib.blake2s(label.encode("utf-8","replace"),digest_size=12).digest()
            current[key]=state
            if self.previous is None: continue
            prior=self.previous.get(key)
            if prior=="in_progress" and state in ("completed","failed"):
                codes.append("objective_complete" if state=="completed" else "objective_failed")
            elif prior is None and state=="in_progress":
                codes.append("objective_new")
        if current: self.previous=current
        return tuple(dict.fromkeys(codes))


class FeedCursor:
    """Incremental IDs + small in-memory digest ring. Never replay on connection."""
    def __init__(self):
        self.ids={"events":0,"damage":0}
        self.seen=deque(maxlen=1024)
        self.seen_set=set()
        self.ready=False
        self.epochs={"events":0,"damage":0}

    def path(self,full=False):
        return "/hudmsg?lastEvt=%d&lastDmg=%d"%(0 if full else self.ids["events"],0 if full else self.ids["damage"])

    def update(self,payload,full=False,nick=""):
        if not isinstance(payload,dict) or not any(isinstance(payload.get(k),list) for k in ("events","damage")):
            raise LocalGameError("Local HUD feed response is not a message object.")
        result=[];new_count=0;total_count=0
        for channel in ("events","damage"):
            rows=payload.get(channel,[])
            if not isinstance(rows,list): continue
            rows=rows[-512:]
            last=0
            valid_ids=[r.get("id") for r in rows if isinstance(r,dict) and type(r.get("id")) is int and 0<=r["id"]<2**31]
            if full and channel in payload and max(valid_ids,default=0)<self.ids[channel]:
                self.epochs[channel]+=1
            for row in rows:
                if not isinstance(row,dict): continue
                rid=row.get("id")
                if not isinstance(rid,int) or isinstance(rid,bool) or not 0<=rid<2**31: continue
                last=max(last,rid);total_count+=1
                msg=row.get("msg","")
                if not isinstance(msg,str) or len(msg)>2000: continue
                # Ignore sender/chat-like rows, keeping the system HUD.
                if row.get("sender") or row.get("mode"): continue
                key=hashlib.blake2s(repr((channel,self.epochs[channel],rid,row.get("time"),msg)).encode("utf-8","replace"),digest_size=12).digest()
                if key in self.seen_set: continue
                if len(self.seen)==self.seen.maxlen:
                    self.seen_set.discard(self.seen[0])
                self.seen.append(key);self.seen_set.add(key)
                if self.ready:
                    codes=feed_events(msg,channel,nick)
                    if codes: result.extend(codes)
                    new_count+=1
            if full and channel in payload: self.ids[channel]=last
            else: self.ids[channel]=max(self.ids[channel],last)
        self.ready=True
        if result.count("feed_destroyed")>=2:
            result=["feed_burst"]+[e for e in result if e!="feed_destroyed"]
        return tuple(dict.fromkeys(result)),new_count,total_count


def number(data,key):
    val=data.get(key)
    return float(val) if isinstance(val,(int,float)) and not isinstance(val,bool) and math.isfinite(val) else None

class OwnVehicle:
    """Cosmetic transition notices using only own displayed instruments."""
    def __init__(self):
        self.active=False
        self.mode="auto"
        self.last_type=None
        self.crew=None
        self.moving=False
        self.gear=None
        self.speed_warn=False
        self.armed=False
        self.invalid_count=0
        self.last_motion_at=-1e9
        self.transitions={}

    def transition(self,key,value):
        """Require two successive new classifications after initial baseline."""
        if value is None:
            if key in self.transitions:
                stable,_,_=self.transitions[key]
                self.transitions[key]=(stable,None,0)
            return None
        if key not in self.transitions:
            self.transitions[key]=(value,None,0)
            return None
        stable,pending,count=self.transitions[key]
        if value==stable:
            self.transitions[key]=(stable,None,0)
            return None
        count=count+1 if pending==value else 1
        if count>=2:
            self.transitions[key]=(value,None,0)
            return stable,value
        self.transitions[key]=(stable,value,count)
        return None

    def update(self,indicators,state,now):
        if not isinstance(indicators,dict): return ()
        if indicators.get("valid") is not True:
            self.invalid_count+=1
            if self.invalid_count>=2:
                self.active=False;self.armed=False;self.last_type=None
                self.crew=None;self.gear=None;self.moving=False;self.speed_warn=False;self.transitions.clear()
            return ()
        self.invalid_count=0
        kind=str(indicators.get("army","")).lower()
        mode="ground" if kind in ("tank","ground") else "air" if kind in ("air","aircraft","helicopter") else "auto"
        self.mode=mode
        vehicle=indicators.get("type")
        fresh=not self.active or vehicle!=self.last_type or mode!=getattr(self,"last_mode",None)
        self.last_mode=mode
        self.active=True;self.last_type=vehicle
        codes=[]
        if fresh:
            self.crew=None;self.gear=None;self.moving=False;self.speed_warn=False;self.transitions.clear()
            codes.append("vehicle_ready")
        if mode=="ground":
            crew=number(indicators,"crew_current")
            if crew is not None and crew>=0:
                if self.crew is not None and crew<self.crew and not fresh: codes.append("ground_crew")
                elif self.crew is not None and crew>self.crew and not fresh: codes.append("ground_crew_recovered")
                self.crew=crew
            speed=number(indicators,"speed")
            if speed is not None:
                if not self.moving and abs(speed)>6 and now-self.last_motion_at>28:
                    if not fresh: codes.append("ground_moving")
                    self.last_motion_at=now
                    self.moving=True
                elif self.moving and abs(speed)<1: self.moving=False
            motion=None if speed is None else "reverse" if speed<-6 else "forward" if speed>6 else "stopped" if abs(speed)<1 else None
            change=self.transition("motion",motion)
            if change and change[1]=="reverse": codes.append("ground_reverse")
            elif change and change[1]=="stopped": codes.append("ground_stopped")
            flag=number(indicators,"has_speed_warning")
            if flag is not None and flag>=0:
                warning=flag>0
                if warning and not self.speed_warn: codes.append("ground_speed")
                if not warning and self.speed_warn and not fresh: codes.append("ground_warning_clear")
                self.speed_warn=warning
        elif mode=="air" and isinstance(state,dict) and state.get("valid") is True:
            gear=number(state,"gear, %")
            if gear is not None and 0<=gear<=100:
                if self.gear is not None and not fresh:
                    if self.gear>=80 and gear<=20: codes.append("air_gear_up")
                    if self.gear<=20 and gear>=80: codes.append("air_gear_down")
                if gear<=20 or gear>=80: self.gear=gear
            vy=number(state,"Vy, m/s")
            vertical=None if vy is None else "climb" if vy>=8 else "descent" if vy<=-8 else "level" if abs(vy)<=3 else None
            change=self.transition("vertical",vertical)
            if change: codes.append({"climb":"air_climb","descent":"air_descent","level":"air_level"}[change[1]])
            flaps=number(state,"flaps, %")
            flap_state=None if flaps is None or not 0<=flaps<=100 else "up" if flaps<=3 else "down" if flaps>=12 else None
            change=self.transition("flaps",flap_state)
            if change: codes.append("air_flaps_down" if change[1]=="down" else "air_flaps_up")
            throttle=number(state,"throttle 1, %")
            power=None if throttle is None or not 0<=throttle<=150 else "high" if throttle>=92 else "low" if throttle<=55 else None
            change=self.transition("power",power)
            if change and change[1]=="high": codes.append("air_power_up")
        elif mode=="air":
            for key in ("vertical","flaps","power"): self.transition(key,None)
        return tuple(codes)


FEED_RANK=REACTION_RANK


class FeedGate:
    """Rate-limited recent records; hold important notifications briefly."""
    def __init__(self):
        self.last={}
        self.pending={}
        self.last_emit=-1e9

    def offer(self,codes,now,profile):
        for code in codes:
            if code not in EVENTS: continue
            quiet=profile=="quiet" and code not in MAJOR_EVENTS and code not in ("vehicle_ready","feed_destroyed","feed_shot_down","feed_burst")
            if quiet: continue
            cooldown=30 if code in ("air_climb","air_descent","air_level","air_power_up","ground_reverse","ground_stopped") else (6 if profile=="lively" else 10) if code.startswith("feed_") else 8
            if now-self.last.get(code,-1e9)>=cooldown and code not in self.pending:
                self.pending[code]=now
        if any(c in FIELD_REPORTS or c in WT_PRIORITY for c in self.pending):
            self.pending={k:t for k,t in self.pending.items() if k not in ("vehicle_ready","game_open","ground_moving","ground_stopped","ground_reverse","air_climb","air_descent","air_level","air_power_up")}
        self.pending={k:t for k,t in self.pending.items() if now-t<=(8 if k in FIELD_REPORTS or k in MAJOR_EVENTS else 5)}
        if not self.pending: return None
        rank=FEED_RANK
        code=min(self.pending,key=lambda k:rank.get(k,999))
        gap=PROFILE_SETTINGS[profile][0 if code in MAJOR_EVENTS else 1]
        if now-self.last_emit<gap: return None
        self.last[code]=now;self.last_emit=now
        del self.pending[code]
        return code


class LocalWatcher(ScreenWatcher):
    """Independent direct-game worker; same UI event interface as screen sharing."""
    def __init__(self,profile="normal",battle_config=("auto",True,"right","medium"),interval=1.2):
        super().__init__("war_thunder","eng",interval,profile,battle_config)
        self.finished=False
        self.config=(float(interval),profile)
        self.nickname=""
        self.feed_matches=0
        self.last_hud_match=-1e9
        self.feed_rows=0
        self.feed_reactions=0
        self.feed_polls=0
        self.instrument_valid=False
        self.hud_available=False

    def hud_recent(self,now):
        # A valid HTTP response can consist entirely of empty arrays.
        return self.hud_available and 0<=now-self.last_hud_match<15.

    def configure(self,language,interval,profile,battle_config=None):
        self.config=(float(interval),profile)
        if battle_config is not None: self.battle_config=battle_config

    def _run(self):
        cursor=FeedCursor();vehicle=OwnVehicle();gate=FeedGate()
        next_full=0.;last_activity=time.monotonic();last_vehicle_poll=-1e9
        mission=MissionTracker()
        next_mission=0.
        mission_ok=False
        last_report=""
        last_row=-1e9
        last_connected=False;last_error=False;last_game_activity=-1e9
        instrument_endpoint_ok=False
        errors=0
        try:
            while not self.stop_event.is_set():
                started=time.monotonic()
                interval,profile=self.config
                profile=profile if profile in PROFILE_SETTINGS else "normal"
                # Feed polling has a separate budget from screen OCR.
                delay={"quiet":1.2,"normal":.85,"lively":.65}[profile]
                codes=();count=0;hud_ok=False
                # Independently try HUD and instrument endpoints. Some game
                # versions/vehicle types have limited or unavailable HUD feeds.
                try:
                    full=started>=next_full
                    payload=fetch_json(cursor.path(full))
                    codes,count,total=cursor.update(payload,full,self.nickname)
                    if count: last_row=started
                    if codes:
                        self.feed_matches+=len(codes)
                        self.last_hud_match=started
                        last_report=EVENTS[min(codes,key=lambda e:FEED_RANK.get(e,999))][0]
                    self.feed_polls+=1
                    self.feed_rows+=count
                    if full: next_full=started+5
                    hud_ok=True
                except (LocalGameError,OSError,HTTPException,ValueError,TypeError):
                    pass
                if self.stop_event.is_set(): break
                if started-last_vehicle_poll>=1.15:
                    last_vehicle_poll=started
                    try:
                        ind=fetch_json("/indicators")
                        instrument_endpoint_ok=isinstance(ind,dict) and type(ind.get("valid")) is bool
                        state={}
                        if instrument_endpoint_ok and ind.get("valid") and str(ind.get("army","")).lower() in ("air","aircraft","helicopter",""):
                            try: state=fetch_json("/state")
                            except (LocalGameError,OSError,HTTPException,ValueError,TypeError): pass
                        if instrument_endpoint_ok:
                            if not ind.get("army") and isinstance(state,dict) and state.get("valid") is True:
                                ind={**ind,"army":"air"}
                            if not ind.get("army") and ind.get("crew_current") is not None:
                                ind={**ind,"army":"tank"}
                            codes=tuple(codes)+vehicle.update(ind,state,started)
                            self.scanner.mode=vehicle.mode
                            self.instrument_valid=vehicle.active
                        else: self.instrument_valid=False
                    except (LocalGameError,OSError,HTTPException,ValueError,TypeError):
                        instrument_endpoint_ok=False
                        self.instrument_valid=False
                if self.stop_event.is_set(): break
                if last_connected and (hud_ok or instrument_endpoint_ok) and started>=next_mission:
                    next_mission=started+3.0
                    try:
                        changes=mission.update(fetch_json("/mission.json"))
                        mission_ok=True
                        codes+=changes
                        if changes: last_report=EVENTS[changes[0]][0]
                    except (LocalGameError,OSError,HTTPException,ValueError,TypeError):
                        mission_ok=False
                        next_mission=started+12.
                self.hud_available=hud_ok
                if hud_ok or instrument_endpoint_ok:
                    if not last_connected:
                        # Initial connection is informational; old feed rows were baselined.
                        if "vehicle_ready" not in codes: codes=tuple(codes)+("game_open",)
                        gate=FeedGate()
                        last_activity=started
                    last_connected=True;last_error=False;errors=0
                    if codes: last_activity=started
                    if count or (codes and any(c!="game_open" for c in codes)) or self.instrument_valid:
                        last_game_activity=started
                    event=gate.offer(codes,started,profile)
                    if event is None and self.instrument_valid and PROFILE_SETTINGS[profile][2] and started-last_activity>=PROFILE_SETTINGS[profile][2]:
                        event="ambient";last_activity=started
                    if event: self.feed_reactions+=1
                    age=f"{int(started-last_row)}s ago" if last_row>0 else "waiting for first new row"
                    feed_status=(f"HUD {self.feed_rows} new rows ({age}), {self.feed_matches} matches."
                                 if hud_ok else "HUD feed unavailable. Retrying.")
                    instrument_status=(f"Vehicle active ({self.scanner.mode})." if self.instrument_valid
                                       else "Waiting for vehicle." if instrument_endpoint_ok else "Instruments unavailable.")
                    mission_status="Objectives monitored." if mission_ok and mission.previous else ""
                    status=" ".join(x for x in ("Connected to War Thunder.",feed_status,instrument_status,
                        mission_status,("Last report: "+last_report+".") if last_report else "") if x)
                    self._publish(status,event or "",game=bool(self.instrument_valid or event or started-last_game_activity<15))
                else:
                    if last_connected or not last_error:
                        self._publish("Waiting for War Thunder's local data (127.0.0.1:8111). Start the game, enter a battle or test drive.")
                    last_connected=False;last_error=True;errors+=1
                    # Rebaseline only after a sustained disconnect.
                    if errors>=2:
                        cursor=FeedCursor();vehicle=OwnVehicle();gate=FeedGate();next_full=0.
                        self.instrument_valid=False;last_vehicle_poll=-1e9;last_game_activity=-1e9
                        self.last_hud_match=last_row=-1e9
                        last_report=""
                        mission=MissionTracker()
                        next_mission=0.
                        mission_ok=False
                    delay=3.
                self.stop_event.wait(max(.15,delay-(time.monotonic()-started)))
        finally:
            self.hud_available=False
            self.finished=True
