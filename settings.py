"""Small, validated, atomic per-user configuration for the desktop app."""
from dataclasses import dataclass, asdict
import json
import os
from pathlib import Path
import tempfile


@dataclass
class AppSettings:
    size: int = 360
    chatter: str = "normal"
    wandering: bool = True
    overlay_visible: bool = True
    auto_activities: bool = True
    floating_speech: bool = True
    idle_rest: bool = True
    smooth_motion: bool = True
    typewriter: bool = True
    mouse_headpats: bool = True
    screen_enabled: bool = False
    screen_mode: str = "war_thunder"
    screen_language: str = "eng"
    screen_interval: float = 2.0
    screen_profile: str = "normal"
    rb_mode: str = "auto"
    minimap_alerts: bool = True
    map_side: str = "right"
    map_size: str = "medium"
    performance_profile: str = "gaming"
    visual_processing: str = "auto"

    @classmethod
    def from_mapping(cls,raw):
        default=cls()
        if not isinstance(raw,dict):
            return default
        size=raw.get("size",default.size)
        chatter=raw.get("chatter",default.chatter)
        wander=raw.get("wandering",default.wandering)
        visible=raw.get("overlay_visible",default.overlay_visible)
        return cls(
            size=max(140,min(600,size)) if type(size) is int else default.size,
            chatter=chatter if chatter in ("quiet","normal","chatty") else default.chatter,
            wandering=wander if type(wander) is bool else default.wandering,
            overlay_visible=visible if type(visible) is bool else default.overlay_visible,
            auto_activities=raw.get("auto_activities") if type(raw.get("auto_activities")) is bool else default.auto_activities,
            floating_speech=raw.get("floating_speech") if type(raw.get("floating_speech")) is bool else default.floating_speech,
            idle_rest=raw.get("idle_rest") if type(raw.get("idle_rest")) is bool else default.idle_rest,
            smooth_motion=raw.get("smooth_motion") if type(raw.get("smooth_motion")) is bool else default.smooth_motion,
            typewriter=raw.get("typewriter") if type(raw.get("typewriter")) is bool else default.typewriter,
            mouse_headpats=raw.get("mouse_headpats") if type(raw.get("mouse_headpats")) is bool else default.mouse_headpats,
            screen_enabled=raw.get("screen_enabled") if type(raw.get("screen_enabled")) is bool else default.screen_enabled,
            screen_mode=raw.get("screen_mode") if raw.get("screen_mode") in ("war_thunder","desktop") else default.screen_mode,
            screen_language=raw.get("screen_language") if raw.get("screen_language") in ("eng","pol","eng+pol") else default.screen_language,
            screen_interval=float(raw.get("screen_interval")) if type(raw.get("screen_interval")) in (int,float) and raw.get("screen_interval") in (1.2,2.0,4.0) else default.screen_interval,
            screen_profile=raw.get("screen_profile") if raw.get("screen_profile") in ("quiet","normal","lively") else default.screen_profile,
            rb_mode=raw.get("rb_mode") if raw.get("rb_mode") in ("auto","air","ground") else default.rb_mode,
            minimap_alerts=raw.get("minimap_alerts") if type(raw.get("minimap_alerts")) is bool else default.minimap_alerts,
            map_side=raw.get("map_side") if raw.get("map_side") in ("left","right") else default.map_side,
            performance_profile=raw.get("performance_profile") if raw.get("performance_profile") in ("gaming","balanced","smooth") else default.performance_profile,
            visual_processing=raw.get("visual_processing") if raw.get("visual_processing") in ("auto","full","map") else default.visual_processing,
            map_size=raw.get("map_size") if raw.get("map_size") in ("small","medium","large") else default.map_size,
        )


def config_path():
    root=Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")
    return root/"desktop-goblin"/"settings.json"


def load(path=None):
    target=Path(path) if path else config_path()
    try:
        return AppSettings.from_mapping(json.loads(target.read_text(encoding="utf-8")))
    except (OSError,ValueError):
        return AppSettings()


def save(settings,path=None):
    target=Path(path) if path else config_path()
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".settings-",suffix=".json",dir=target.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as file:
            json.dump(asdict(settings),file,indent=2)
            file.write("\n")
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
