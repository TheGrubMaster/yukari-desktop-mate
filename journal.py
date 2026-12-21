"""Private in-process conversation history; never writes text to disk."""
from collections import deque
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Entry:
    time: str
    speaker: str
    message: str


class Journal:
    def __init__(self,capacity=120):
        self.entries=deque(maxlen=capacity)
        self.revision=0

    def append(self,speaker,message):
        if not message:
            return
        self.entries.append(Entry(datetime.now().strftime("%H:%M"),speaker,str(message)))
        self.revision+=1

    def clear(self):
        self.entries.clear()
        self.revision+=1

    def newest(self):
        return list(reversed(self.entries))


class FieldNotebook:
    """Resettable aggregate counters only; never records HUD or dialogue text."""
    def __init__(self,path=None):
        import json
        from settings import config_path
        from pathlib import Path
        self.path=Path(path) if path is not None else config_path().with_name("field-notebook.json")
        self.counts={"interactions":0,"answers":0,"game_reactions":0}
        self.actions={}
        self.revision=0
        self.dirty=False
        self.next_save=0.
        try:
            raw=json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw,dict): return
            for key in self.counts:
                v=raw.get(key)
                if type(v) is int and 0<=v<=10**9: self.counts[key]=v
            actions=raw.get("actions",{})
            if isinstance(actions,dict):
                for key,v in actions.items():
                    if key in self.action_names() and type(v) is int and 0<v<=10**9: self.actions[key]=v
        except (OSError,ValueError):
            pass

    @staticmethod
    def action_names():
        from pet_logic import ACTIVITIES
        return set(ACTIVITIES)|{"poke","tank","compliment","wave","jump","sit","nap","sorry","floor"}

    def record(self,kind,now,action=""):
        if kind not in self.counts: return
        self.counts[kind]=min(10**9,self.counts[kind]+1)
        if kind=="interactions" and action in self.action_names():
            self.actions[action]=min(10**9,self.actions.get(action,0)+1)
        self.revision+=1
        if not self.dirty: self.next_save=now+15.
        self.dirty=True

    def favorite(self):
        return max(self.actions,key=self.actions.get) if self.actions else ""

    def clear(self,now):
        self.counts=dict.fromkeys(self.counts,0)
        self.actions={}
        self.revision+=1
        self.dirty=True
        self.flush(now,force=True)

    def flush(self,now,force=False):
        if not self.dirty or (not force and now<self.next_save): return False
        import os,json,tempfile
        tmp=None
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(prefix=".field-notebook-",suffix=".json",dir=self.path.parent)
            with os.fdopen(fd,"w",encoding="utf-8") as file:
                json.dump({**self.counts,"actions":self.actions},file,indent=2)
            os.replace(tmp,self.path)
            self.dirty=False
            return True
        except OSError:
            self.next_save=now+60
            return False
        finally:
            if tmp and os.path.exists(tmp):
                try: os.unlink(tmp)
                except OSError: pass
