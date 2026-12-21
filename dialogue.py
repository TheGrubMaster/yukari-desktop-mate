"""Local speech and two-option conversations, with optional custom lines."""
from collections import defaultdict
from dataclasses import dataclass
import json
import os
from pathlib import Path
import random
import re

DEFAULT = Path(__file__).with_name("dialogue.json")
ALLOWED_ACTIONS = {
    "none","wander_on","wander_off","sit","stand","fistbump","comfort","lookout","rally","bookclub","breather","study","relief",
    "chatty","normal","quiet","snack","wave","jump","read","tea","model","salute","cheer","stretch","ponder","showcase","inspect","highfive","gift","scout","notes","dance","talk","worried","disappointed",
}


@dataclass(frozen=True)
class Choice:
    label: str
    reply: str
    action: str = "none"
    reaction: str = "none"
    followup: str = ""


@dataclass(frozen=True)
class Question:
    prompt: str
    choices: tuple
    topic: str = "general"
    key: str = ""
    followup_only: bool = False


def _text(value, limit=120):
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:limit].strip()


def key_text(value):
    return value if isinstance(value,str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",value) else ""


def read_dialogue(path):
    with open(path, encoding="utf-8") as file:
        raw = json.load(file)
    if not isinstance(raw,dict):
        raise ValueError("Dialogue file must contain a JSON object.")
    lines = defaultdict(list)
    line_data = raw.get("lines",{})
    if isinstance(line_data,dict):
        for category, values in line_data.items():
            if isinstance(values,list):
                lines[category].extend(text for value in values if (text := _text(value)))
    questions = []
    question_data = raw.get("questions",[])
    if isinstance(question_data,list):
        for item in question_data:
            if not isinstance(item,dict):
                continue
            prompt = _text(item.get("prompt"),95)
            options = item.get("choices")
            if not prompt or not isinstance(options,list) or len(options)!=2:
                continue
            choices = []
            for option in options:
                if isinstance(option,dict):
                    label = _text(option.get("label"),30)
                    reply = _text(option.get("reply"))
                    action = option.get("action","none")
                    if not isinstance(action,str) or action not in ALLOWED_ACTIONS:
                        action = "none"
                    reaction=option.get("reaction","none")
                    if reaction not in ("none","blush"):
                        reaction="none"
                    if label and reply:
                        choices.append(Choice(label,reply,action,reaction,key_text(option.get("followup"))))
            if len(choices)==2:
                topic = item.get("topic","general")
                topic=topic if topic in ("romantic","hobby") else "general"
                questions.append(Question(prompt,tuple(choices),topic,key_text(item.get("id")),item.get("followup_only") is True))
    return lines,questions


class DialogueBank:
    """All data stays on disk; shuffle-bags minimize repetition."""
    def __init__(self, path=None, rng=None):
        self.rng = rng or random.Random()
        self.lines,self.questions = read_dialogue(DEFAULT)
        config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")
        custom = Path(path).expanduser() if path else config/"desktop-goblin"/"dialogue.json"
        self.warning = None
        if path or custom.is_file():
            try:
                lines,questions = read_dialogue(custom)
                for category, values in lines.items():
                    self.lines[category].extend(values)
                self.questions.extend(questions)
            except (OSError,ValueError) as error:
                self.warning = f"Could not load custom dialogue: {error}"
        for category, values in self.lines.items():
            self.lines[category] = list(dict.fromkeys(values))
        self.questions = list(dict.fromkeys(self.questions))
        self.by_key={}
        for question in self.questions:
            if question.key:
                self.by_key.setdefault(question.key,question)
        self.bags = {}
        self.last = {}
        self.active = None
        self.expires = 0.0
        self.pending = None

    def _pick(self, key, values):
        if not values:
            return None
        if not self.bags.get(key):
            self.bags[key] = list(values)
            self.rng.shuffle(self.bags[key])
            if len(values)>1 and self.bags[key][-1] == self.last.get(key):
                self.bags[key][0],self.bags[key][-1] = self.bags[key][-1],self.bags[key][0]
        selected = self.bags[key].pop()
        self.last[key] = selected
        return selected

    def say(self, category):
        if not self.lines.get(category):
            category = "idle"
        return self._pick(category,self.lines.get(category,[])) or "Hello!"

    def _activate(self,question,now):
        self.active=question
        self.expires=now+25.0
        return question

    def ask(self,now):
        # One mixed pool: hobby, ordinary, bashful and sweet romantic questions.
        self.pending=None
        questions=[q for q in self.questions if not q.followup_only]
        return self._activate(self._pick("_questions",questions),now)

    def schedule_followup(self,key,when):
        target=self.by_key.get(key)
        if target and target.followup_only:
            self.pending=(target,when)
            return True
        return False

    def advance(self,now):
        if self.pending is not None and now>=self.pending[1] and self.current(now) is None:
            question,_=self.pending
            self.pending=None
            return self._activate(question,now)
        return None

    def current(self, now):
        if self.active is not None and now>=self.expires:
            self.active = None
        return self.active

    def cancel(self):
        self.active = None
        self.pending = None

    def answer(self, index, now):
        question = self.current(now)
        if question is None or index not in (0,1):
            return None
        self.cancel()
        return question.choices[index]
