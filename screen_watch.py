"""Opt-in, local, foreground-only screen reactions. No game memory, input, or network."""
from dataclasses import dataclass
from io import BytesIO
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from collections import deque

from PIL import Image, ImageGrab, ImageOps, ImageDraw
from map_watch import MapMarks

# Ordered from important match outcomes and awards to routine HUD notices.
# All triggers describe visible, completed or ongoing UI notices, not game state
# read from memory, opponent tracking, or instructions for gameplay.
EVENTS={
    "victory":("Victory", "dance"),
    "defeat":("Defeat", "disappointed"),
    "draw":("Draw", "talk"),
    "lost":("Vehicle lost", "worried"),
    "self_fire":("Your vehicle on fire", "worried"),
    'scouted':('Target scouted / enemy spotted','point'),
    'map_mark':('New visible red minimap mark','point'),
    'map_ping':('Attention to the map','point'),
    'artillery':('Artillery warning','worried'),
    'air_stall':('Stall warning','worried'),
    'air_speed':('Speed / overload warning','worried'),
    'air_engine':('Aircraft engine warning','worried'),
    'air_fuel':('Aircraft fuel warning','worried'),
    'air_pilot':('Pilot knocked out','disappointed'),
    'air_landed':('Landing / landed','salute'),
    'air_takeoff':('Takeoff','cheer'),
    'air_rearm':('Aircraft rearming','cheer'),
    'air_flaps':('Flaps / landing gear damage','worried'),
    'fire_arrows':('Fire Arrows','cheer'),
    'surprise':('Surprise!','cheer'),
    'bomber_nightmare':("Bombers' Nightmare",'dance'),
    'fighter_nightmare':("Fighters' Nightmare",'dance'),
    'air_missile':('Missile warning','worried'),
    'air_radar':('Radar lock warning','worried'),
    'air_countermeasures':('Countermeasures depleted','worried'),
    'air_wing':('Wing damage','worried'),
    "god_mode":("God Mode!", "dance"),
    "skill":("Skill Matters", "cheer"),
    "rank":("Rank Does Not Matter", "salute"),
    "first_strike":("First Strike", "cheer"),
    "final_blow":("Final Blow", "highfive"),
    "multi_strike":("Multi Strike", "dance"),
    "professional":("Professional", "salute"),
    "shadow":("Shadow Strike Streak", "cheer"),
    "without_miss":("Without a Miss", "cheer"),
    "survivor":("Survivor / Bulletproof", "salute"),
    "best_squad":("The Best Squad", "dance"),
    "adamant":("Adamant", "cheer"),
    "avenger":("Avenger", "salute"),
    "eye_for_eye":("Eye for Eye", "highfive"),
    "base_defender":("Base Defender", "salute"),
    "base_streak":("Base Capturer Streak", "cheer"),
    "teamwork":("Teamwork", "highfive"),
    "supporting_fire":("Supporting Fire", "highfive"),
    "assist_streak":("Assist Streak", "cheer"),
    "intelligence":("Intelligence / According to Intelligence", "scout"),
    "rescue":("Firefighter / Help with Repairing", "salute"),
    "soft_landing":("Soft Landing", "cheer"),
    "hero":("Hero / top-performer award", "dance"),
    "destroyed":("Target destroyed", "cheer"),
    "air_destroyed":("Aircraft destroyed", "cheer"),
    "naval_destroyed":("Ship destroyed", "salute"),
    "base_destroyed":("Base destroyed", "cheer"),
    'ground_track':('Track damage','worried'),
    'ground_barrel':('Gun / barrel damage','worried'),
    'ground_engine':('Tank engine / transmission damage','worried'),
    'ground_crew':('Crew injury','worried'),
    'ground_replenish':('Ammunition replenishment','notes'),
    'ground_extinguish':('Fire extinguished','cheer'),
    'ground_contested':('Zone contested','worried'),
    'ground_zone_lost':('Zone lost','disappointed'),
    'ground_undamaged':('Target undamaged','disappointed'),
    'ground_repair_ally':('Repairing ally','salute'),
    'air_oil_leak':('Aircraft oil leak', 'worried'),
    'air_coolant_leak':('Aircraft coolant leak', 'worried'),
    'air_control_damage':('Aircraft control damage', 'comfort'),
    'air_fuel_damage':('Fuel tank damaged', 'worried'),
    'ground_breech':('Gun breech damaged', 'worried'),
    'ground_turret':('Turret drive damaged', 'worried'),
    'ground_crew_replenish':('Crew replenishment', 'relief'),
    'ground_optics':('Optics damaged', 'worried'),
    'ground_ammo_rack':('Ammunition rack damaged', 'worried'),
    'ground_team_capture':('Ally captured a zone', 'rally'),
    'air_tail_damage':('Aircraft tail damage','worried'),
    'air_prop_damage':('Propeller damage','worried'),
    'air_radiator_damage':('Aircraft radiator damage','worried'),
    'air_engine_cooled':('Aircraft engine cooled','relief'),
    'air_repair_complete':('Aircraft repair completed','relief'),
    'ground_vertical_drive':('Gun elevation drive damage','worried'),
    'ground_crew_replaced':('Crew member replaced','relief'),
    'ground_capture_progress':('Capturing a zone','notes'),
    'ground_ally_repaired':('Ally repair completed','salute'),
    'ground_driver_replaced':('Driver replaced','relief'),
    'ground_tow':('Towing ally','comfort'),
    'air_bomb_hit':('Bomb hit','cheer'),
    "capture":("Capture", "salute"),
    "assist":("Assist", "highfive"),
    "critical":("Critical hit", "cheer"),
    "severe":("Severe damage", "cheer"),
    "target_fire":("Target set on fire", "talk"),
    "bounce":("Ricochet / non-penetration", "worried"),
    "hit":("Hit", "talk"),
    "repair_complete":("Repair completed", "cheer"),
    "repair":("Repairing", "worried"),
    "ammo_empty":("Out of ammunition", "worried"),
    "reload":("Reloading", "talk"),
    "respawn":("Respawn / spectator", "salute"),
    "start":("Battle starting", "salute"),
    "results":("Battle results", "notes"),
    "research":("Research / vehicle unlock", "cheer"),
    "queue":("Waiting for battle", "talk"),
    "test_drive":("Test drive / test flight", "scout"),
    'air_mode':('Air Realistic Battles','salute'),
    'ground_mode':('Ground Realistic Battles','salute'),
    'feed_shot_down':('Aircraft shot down in battle','lookout'),
    'feed_crash':('Aircraft crash','worried'),
    'feed_critical':('Critical damage in battle','worried'),
    'feed_severe':('Severe damage in battle','worried'),
    'feed_burst':('Several vehicles lost','lookout'),
    'feed_ally_zone':('Our team took a zone','cheer'),
    'feed_enemy_zone':('Opposing team took a zone','worried'),
    'feed_zone_neutral':('A zone changed hands','notes'),
    'objective_complete':('Mission objective completed','salute'),
    'objective_failed':('Mission objective failed','comfort'),
    'objective_new':('New mission objective','notes'),
    'own_fire_hit':('Your vehicle set on fire','worried'),
    'own_critical_taken':('Your vehicle critically damaged','comfort'),
    'own_shot_down':('You shot down an aircraft','cheer'),
    "feed_destroyed":("Battlefield destruction report","talk"),
    "feed_damage":("Battlefield damage report","worried"),
    "feed_fire":("Battlefield fire report","worried"),
    "vehicle_ready":("Vehicle instruments active","salute"),
    "ground_moving":("Ground vehicle moving","cheer"),
    "ground_speed":("Vehicle speed warning","worried"),
    "air_gear_up":("Landing gear retracted","salute"),
    "air_gear_down":("Landing gear extended","talk"),
    'air_climb':('Aircraft climbing', 'lookout'),
    'air_descent':('Aircraft descending', 'scout'),
    'air_level':('Aircraft levelled off', 'relief'),
    'air_flaps_down':('Flaps deployed', 'notes'),
    'air_flaps_up':('Flaps retracted', 'salute'),
    'air_power_up':('Aircraft power increased', 'rally'),
    'ground_reverse':('Ground vehicle reversing', 'lookout'),
    'ground_stopped':('Ground vehicle stopped', 'study'),
    'ground_crew_recovered':('Crew count recovered', 'relief'),
    'ground_warning_clear':('Vehicle speed warning cleared', 'relief'),
    "game_open":("War Thunder in focus", "salute"),
    "ambient":("Between notifications", "talk"),
    "desktop_code":("Editor / terminal", "notes"),
    "desktop_music":("Music", "read"),
    "desktop_web":("Browser", "talk"),
}
BATTLE_EVENTS=('feed_shot_down', 'feed_crash', 'feed_critical', 'feed_severe', 'feed_burst', 'feed_ally_zone', 'feed_enemy_zone', 'feed_zone_neutral', 'objective_complete', 'objective_failed', 'objective_new', 'own_fire_hit', 'own_critical_taken', 'own_shot_down')
LOCAL_EVENTS=BATTLE_EVENTS+("feed_destroyed","feed_damage","feed_fire","vehicle_ready","ground_moving","ground_speed","air_gear_up","air_gear_down",'air_climb','air_descent','air_level','air_flaps_down','air_flaps_up','air_power_up','ground_reverse','ground_stopped','ground_crew_recovered','ground_warning_clear')
WT_PRIORITY=tuple(k for k in EVENTS if k not in ("game_open","ambient","desktop_code","desktop_music","desktop_web",*LOCAL_EVENTS))
WT_PREVIEW=WT_PRIORITY+LOCAL_EVENTS+("game_open","ambient")

# Multiword HUD messages can be found across OCR line breaks. Explicit own-vehicle
# wording avoids confusing a target on fire with the player's own vehicle.
PATTERNS={
    'air_tail_damage':r"\b(?:tail damaged|tail destroyed|tail control damaged|ogon uszkodzony)\b",
    'air_prop_damage':r"\b(?:propeller damaged|propeller destroyed|smiglo uszkodzone)\b",
    'air_radiator_damage':r"\b(?:radiator damaged|radiator destroyed|chlodnica uszkodzona)\b",
    'air_engine_cooled':r"\b(?:engine cooled down|engine temperature normal|temperatura silnika w normie)\b",
    'air_repair_complete':r"\b(?:aircraft repaired|aircraft repair complete(?:d)?|naprawiono samolot)\b",
    'ground_vertical_drive':r"\b(?:vertical drive damaged|vertical drive destroyed|elevation drive damaged|naped pionowy uszkodzony)\b",
    'ground_crew_replaced':r"\b(?:crew member replaced|crew replacement complete|wymieniono czlonka zalogi)\b",
    'ground_capture_progress':r"\b(?:capturing zone|capturing the zone|capturing zone [abc]|przejmowanie strefy)\b",
    'ground_ally_repaired':r"\b(?:ally repaired|ally repair complete(?:d)?|naprawiono sojusznika)\b",
    'ground_driver_replaced':r"\b(?:driver replaced|driver replacement complete|wymieniono kierowce)\b",
    'ground_tow':r"\b(?:towing ally|towing an allied vehicle|holowanie sojusznika)\b",
    'air_bomb_hit':r"\b(?:bomb hit|bombs hit the target|trafienie bomba)\b",
    'air_oil_leak':r"\b(?:oil leak|oil leaking|oil system damaged|wyciek oleju)\b",
    'air_coolant_leak':r"\b(?:coolant leak|water leak|radiator leaking|wyciek plynu chlodzacego|wyciek wody)\b",
    'air_control_damage':r"\b(?:aileron damaged|elevator damaged|rudder damaged|control surfaces damaged|lotka uszkodzona|ster wysokosci uszkodzony|ster kierunku uszkodzony)\b",
    'air_fuel_damage':r"\b(?:fuel tank damaged|fuel tank destroyed|zbiornik paliwa uszkodzony)\b",
    'ground_breech':r"\b(?:gun breech damaged|gun breech destroyed|cannon breech damaged|zamek dziala uszkodzony)\b",
    'ground_turret':r"\b(?:turret drive damaged|turret drive destroyed|horizontal turret drive damaged|naped wiezy uszkodzony)\b",
    'ground_crew_replenish':r"\b(?:crew replenishment|replenishing crew|crew replenished|uzupelnianie zalogi|uzupelniono zaloge)\b",
    'ground_optics':r"\b(?:optics damaged|optics destroyed|celownik uszkodzony|optyka uszkodzona)\b",
    'ground_ammo_rack':r"\b(?:ammunition rack damaged|ammo rack damaged|magazyn amunicji uszkodzony)\b",
    'ground_team_capture':r"\b(?:an ally captured (?:a |the )?zone|ally captured (?:a |the )?zone|sojusznik przejal strefe)\b",
    'air_missile':'\\b(?:missile warning|incoming missile|missile incoming|missile alert|missile launch warning|wykryto pocisk|ostrzezenie o pocisku)\\b',
    'air_radar':'\\b(?:radar lock warning|radar locked|radar lock detected|radar lock alert|zablokowanie radaru)\\b',
    'air_countermeasures':'\\b(?:out of countermeasures|countermeasures depleted|no countermeasures|flares depleted|brak flar|brak srodkow przeciwdzialania)\\b',
    'air_wing':'\\b(?:wing damaged|wing destroyed|wing ripped off|wing damage|skrzydlo uszkodzone|skrzydlo zniszczone)\\b',
    'scouted':'\\b(?:target scouted|enemy scouted|enemy spotted|enemy tank spotted|enemy vehicle spotted|scouting successful|cel rozpoznany|wykryto wroga|wrog wykryty)\\b',
    'map_ping':'\\b(?:attention to the (?:designated )?(?:grid square|map)|attention to the designated sector|uwaga na mape|uwaga na wskazany sektor)\\b',
    'artillery':'\\b(?:artillery fire incoming|artillery strike incoming|incoming artillery|artillery warning|ostrzal artyleryjski|nalot artyleryjski)\\b',
    'air_stall':'\\b(?:stall warning|aircraft stalling|stalling|przeciagniecie|przeciagniecie samolotu)\\b',
    'air_speed':'\\b(?:reduce speed|extreme overload|critical speed|aircraft overspeed|structural overload|zmniejsz predkosc|przeciazenie)\\b',
    'air_engine':'\\b(?:engine overheated|engine overheating|oil overheated|water overheated|aircraft engine damaged|engine died|engine failure|przegrzanie silnika|silnik przegrzany)\\b',
    'air_fuel':'\\b(?:fuel leak|fuel tank leaking|low fuel|fuel starvation|out of fuel|wyciek paliwa|brak paliwa)\\b',
    'air_pilot':'\\b(?:pilot knocked out|pilot unconscious|pilot wyeliminowany)\\b',
    'air_landed':'\\b(?:landing successful|successful landing|aircraft landed|landing complete|udan[ey] ladowanie|ladowanie zakonczone)\\b',
    'air_takeoff':'\\b(?:takeoff successful|successful takeoff|take off successful|udany start)\\b',
    'air_rearm':'\\b(?:aircraft rearming|aircraft rearmed|rearm complete|rearming complete|refueling complete|refuel complete|uzupelniono paliwo)\\b',
    'air_flaps':'\\b(?:flaps damaged|flaps ripped off|landing gear damaged|landing gear ripped off|klapy uszkodzone|podwozie uszkodzone)\\b',
    'ground_track':'\\b(?:track destroyed|track damaged|tracks damaged|track broken|gasienica uszkodzona|gasienica zniszczona)\\b',
    'ground_barrel':'\\b(?:gun barrel damaged|gun barrel destroyed|cannon barrel damaged|cannon barrel destroyed|lufa uszkodzona|lufa zniszczona)\\b',
    'ground_engine':'\\b(?:transmission damaged|transmission destroyed|tank engine damaged|engine compartment damaged|przekladnia uszkodzona|silnik czolgu uszkodzony)\\b',
    'ground_crew':'\\b(?:crew member injured|gunner unconscious|driver unconscious|loader unconscious|zaloga ranna|ranny czlonek zalogi)\\b',
    'ground_replenish':'\\b(?:replenishing ammunition|ammunition replenished|ammunition replenishment|uzupelnianie amunicji|uzupelniono amunicje)\\b',
    'ground_extinguish':'\\b(?:fire extinguished|fire put out|pozar ugaszony|ugaszono pozar)\\b',
    'ground_contested':'\\b(?:zone contested|capture point contested|strefa sporna|strefa kontestowana)\\b',
    'ground_zone_lost':'\\b(?:zone lost|our team has lost (?:a |the )?zone|strefa utracona|utracono strefe)\\b',
    'ground_undamaged':'\\b(?:target undamaged|no damage|cel nieuszkodzony|brak uszkodzen)\\b',
    'ground_repair_ally':'\\b(?:repairing ally|helping with repair|assisting with repair|naprawianie sojusznika|pomoc w naprawie sojusznika)\\b',
    'air_mode':'\\b(?:air realistic battles|realistic air battles|lotnicze bitwy realistyczne|realistyczne bitwy lotnicze)\\b',
    'ground_mode':'\\b(?:ground realistic battles|realistic ground battles|naziemne bitwy realistyczne|realistyczne bitwy naziemne)\\b',
    "victory":r"\b(?:mission accomplished|mission complete|zwyciestwo|misja zakonczona sukcesem)\b",
    "defeat":r"\b(?:mission failed|porazka|misja nieudana|misja zakonczona niepowodzeniem)\b",
    "draw":r"\b(?:mission ended in a draw|battle ended in a draw|bitwa zakonczona remisem)\b",
    "lost":r"\b(?:your (?:vehicle|aircraft|tank|ship) (?:has been |was )?destroyed|you have been destroyed|crew knocked out|crew lost|twoj pojazd zostal zniszczony|zaloga wyeliminowana|utrata zalogi)\b",
    "self_fire":r"\b(?:your (?:vehicle|aircraft|tank|ship) is on fire|your (?:vehicle|aircraft|tank|ship) caught fire|twoj pojazd plonie|pozar w twoim pojezdzie)\b",
    "destroyed":r"\b(?:target destroyed|enemy vehicle destroyed|cel zniszczony|zniszczono cel|zniszczono pojazd)\b",
    "air_destroyed":r"\b(?:aircraft destroyed|enemy aircraft destroyed|zniszczono samolot|samolot zniszczony)\b",
    "naval_destroyed":r"\b(?:ship destroyed|enemy ship destroyed|okret zniszczony|zniszczono okret)\b",
    "base_destroyed":r"\b(?:base destroyed|enemy base destroyed|baza zniszczona|zniszczono baze)\b",
    "capture":r"\b(?:zone captured|(?:you|our team) (?:have |has )?captured|strefa przejeta|przejecie strefy|przejeta strefa)\b",
    "assist":r"\b(?:assist in destruction|kill assist|destruction assist|enemy kill assist|asysta w zniszczeniu)\b",
    "critical":r"\b(?:critical hit|trafienie krytyczne|krytyczne trafienie)\b",
    "severe":r"\b(?:severe damage|severely damaged|powazne uszkodzenia)\b",
    "target_fire":r"\b(?:target set on fire|enemy set on fire|cel podpalony|podpalono cel)\b",
    "bounce":r"\b(?:ricochet|non penetration|no penetration|rykoszet|brak przebicia|nie przebito)\b",
    "repair_complete":r"\b(?:repair finished|repair complete(?:d)?|repairing finished|naprawa zakonczona|zakonczono naprawe)\b",
    "repair":r"\b(?:repairing|repair time|repair in progress|naprawianie|czas naprawy|naprawa trwa)\b",
    "ammo_empty":r"\b(?:out of ammunition|no ammunition left|ammo depleted|brak amunicji|skonczyla sie amunicja)\b",
    "reload":r"\b(?:reloading|przeladowywanie|przeladowanie)\b",
    "respawn":r"\b(?:spectating|select a vehicle|choose a vehicle|obserwowanie|wybierz pojazd)\b",
    "start":r"\b(?:battle starts in|battle begins in|mission starts in|bitwa rozpocznie sie|bitwa zacznie sie)\b",
    "results":r"\b(?:battle results|mission results|wyniki bitwy|wyniki misji)\b",
    "research":r"\b(?:research complete(?:d)?|vehicle researched|new vehicle unlocked|modification researched|badania zakonczone|odblokowano pojazd|zbadano pojazd)\b",
    "queue":r"\b(?:waiting for battle|waiting for a battle|waiting for players|searching for battle|oczekiwanie na bitwe|oczekiwanie na graczy|szukanie bitwy)\b",
    "test_drive":r"\b(?:test drive|test flight|jazda probna|lot probny)\b",
}

# Awards/short messages require a complete normalized line (plus small score/
# streak suffixes); this reduces accidental matches such as a vehicle's name
# containing "Professional" or a long explanation of how to get an award.
# The English titles follow War Thunder's public match-award terminology.
# Polish alternatives are best-effort aliases, not an exhaustive localization.
AWARD_LINES={
    "air_missile":r"missile warning|missile alert",
    "air_radar":r"radar lock warning",
    "artillery":r"artillery fire|artillery strike|artillery warning",
    'fire_arrows':'fire arrows|ogniste strzaly',
    'surprise':'surprise|niespodzianka',
    'bomber_nightmare':'bombers nightmare|koszmar bombowcow',
    'fighter_nightmare':'fighters nightmare|koszmar mysliwcow',
    'air_landed':'landing|landed|ladowanie',
    'air_takeoff':'takeoff|take off|start samolotu',
    'air_rearm':'rearming|rearmed|ponowne uzbrojenie',
    "victory":r"victory",
    "defeat":r"defeat",
    "draw":r"draw|remis",
    "hit":r"hit|trafienie",
    "assist":r"assist|asysta",
    "god_mode":r"god mode|tryb boga",
    "skill":r"skill matters|umiejetnosci maja znaczenie",
    "rank":r"rank does not matter|ranga nie ma znaczenia",
    "first_strike":r"first strike|pierwsze uderzenie",
    "final_blow":r"final blow|ostatni cios",
    "multi_strike":r"(?:double|triple|multi|multiple|quadruple) strike|wielokrotne uderzenie|podwojne uderzenie|potrojne uderzenie",
    "professional":r"professional|profesjonalista",
    "shadow":r"shadow strike streak|shadow strike|seria uderzen z cienia",
    "without_miss":r"without a miss|bez pudla",
    "survivor":r"survivor|bulletproof|ocalejec|kuloodporny",
    "best_squad":r"(?:the )?best squad|najlepszy oddzial|najlepsza druzyna",
    "adamant":r"adamant|nieugiety",
    "avenger":r"avenger|msciciel",
    "eye_for_eye":r"eye for (?:an )?eye|oko za oko",
    "base_defender":r"base defender|obronca bazy",
    "base_streak":r"base capturer streak|seria przejmowania baz",
    "teamwork":r"teamwork|praca zespolowa|wspolpraca",
    "supporting_fire":r"supporting fire|ogien wspierajacy",
    "assist_streak":r"assist streak|seria asyst",
    "intelligence":r"(?:according to )?intelligence|intelligence streak|rozpoznanie|wedlug rozpoznania",
    "rescue":r"firefighter|help with repairing|pomoc w naprawie|strazak",
    "soft_landing":r"soft landing|miekkie ladowanie|lagodne ladowanie",
    "hero":r"hero of the sky|heavy metal hero|heavy metal fury|terror of the sky|terror of the (?:sea|ocean)|wingman|wing breaker|mission maker|tanks hunter|fighter hunter|bomber hunter",
}
# Priority awards/outcomes can interrupt routine chatter; quiet mode keeps these.
MAJOR_EVENTS=set(WT_PRIORITY[:WT_PRIORITY.index("capture")])|{"capture","assist","critical","severe","research"}
ROUTINE_EVENTS={"air_landed","air_takeoff","air_rearm","ground_replenish","air_mode","ground_mode","repair","reload","hit","respawn","start","queue","results","test_drive","ammo_empty","target_fire","ground_crew_replenish","ground_team_capture"}
ROUTINE_EVENTS.update({"air_engine_cooled","air_repair_complete","ground_crew_replaced","ground_capture_progress","ground_ally_repaired","ground_driver_replaced","ground_tow"})
MAJOR_EVENTS.difference_update(ROUTINE_EVENTS)
MAJOR_EVENTS.update({"objective_complete","objective_failed","own_fire_hit","own_critical_taken","own_shot_down"})
# One ordering shared by the direct worker, overlay and companion panel.
# Outcomes and personal notices come first, then battle reports, then motion.
FIELD_REPORTS=BATTLE_EVENTS+("feed_destroyed","feed_fire","feed_damage")
PRIORITY=WT_PRIORITY[:5]+("own_fire_hit","own_critical_taken","own_shot_down")+WT_PRIORITY[5:]+tuple(
    e for e in FIELD_REPORTS if not e.startswith("own_"))+tuple(
    e for e in LOCAL_EVENTS if e not in FIELD_REPORTS)+("game_open","ambient")
REACTION_RANK={code:i for i,code in enumerate(PRIORITY)}
PROFILE_SETTINGS={
    "quiet":(3.4,8.0,0),
    "normal":(1.6,3.8,38),
    "lively":(1.0,2.4,21),
}


_HUD_PATTERNS={k:re.compile(v) for k,v in PATTERNS.items()}
_AWARD_SUFFIX=r"(?:\s+(?:x\s*)?\d+){0,4}(?:\s+(?:sl|rp))?"
_AWARD_PATTERNS={k:re.compile("(?:"+v+")"+_AWARD_SUFFIX) for k,v in AWARD_LINES.items()}

def normalize(text):
    stripped="".join(ch for ch in unicodedata.normalize("NFKD",text.lower()) if not unicodedata.combining(ch)).replace("ł","l")
    return re.sub(r"[^a-z0-9]+"," ",stripped).strip()


def detect_events(text):
    """Return only whitelisted event codes; never return recognized screen text."""
    if not isinstance(text,str):
        return ()
    limited=text[:30000]
    normalized=normalize(limited)
    # A couple of common OCR confusions, corrected only in full known phrases.
    normalized=normalized.replace("target destroved","target destroyed").replace("critical hlt","critical hit")
    if not normalized: return ()
    found={event for event,pattern in _HUD_PATTERNS.items() if pattern.search(normalized)}
    lines=[normalize(line) for line in limited.splitlines()] if "\n" in limited or "\r" in limited else [normalized]
    # Add adjacent pairs to handle wrapped two/three-word award titles.
    candidates=set(lines)|{a+" "+b for a,b in zip(lines,lines[1:]) if a and b and len(a)+len(b)<62}
    candidates.discard("")
    for event,pattern in _AWARD_PATTERNS.items():
        if any(pattern.fullmatch(line) for line in candidates):
            found.add(event)
    # Suppress the overlapping, less-specific notice on the same scan.
    if "ground_team_capture" in found: found.discard("capture")
    if found & {"air_repair_complete","ground_ally_repaired"}:
        found.difference_update(("repair","repair_complete"))
    if "ground_driver_replaced" in found: found.discard("ground_crew_replaced")
    if "air_bomb_hit" in found: found.discard("hit")
    if "ground_repair_ally" in found:
        found.discard("repair")
    if "ground_undamaged" in found:
        found.discard("hit")
    if "repair_complete" in found:
        found.discard("repair")
    if "lost" in found:
        found.difference_update(("destroyed","air_destroyed","naval_destroyed"))
    if "assist_streak" in found or "supporting_fire" in found:
        found.discard("assist")
    return tuple(e for e in WT_PRIORITY if e in found)


@dataclass(frozen=True)
class Window:
    identity: str
    app_class: str
    title: str
    rect: tuple | None = None

    def is_game(self):
        cls=self.app_class.lower()
        # Browser pages and Steam's library must not be mistaken for the game.
        if any(s in cls for s in ("firefox","chromium","chrome","brave","vivaldi","opera","steamwebhelper","discord")) or bool(re.search(r"\bsteam\b",cls)):
            return False
        return bool(
            re.search(r"\b(?:aces(?:\.exe)?|warthunder|war thunder|steam_app_236390)\b",cls)
            or re.fullmatch(r"War Thunder(?:\s*[-–—:].*)?",self.title.strip(),re.I)
        )

    def context(self):
        if self.is_game():
            return "game_open"
        cls=self.app_class.lower()
        if any(x in cls for x in ("alacritty","kitty","foot","konsole","terminal","wezterm","xterm","code","codium","kate","gedit","neovide","jetbrains","sublime")):
            return "desktop_code"
        if any(x in cls for x in ("spotify","audacious","rhythmbox","vlc","mpv","strawberry")):
            return "desktop_music"
        if any(x in cls for x in ("firefox","chrome","chromium","brave","vivaldi","opera")):
            return "desktop_web"
        return ""


def command(args,timeout=1.2,data=None,env=None):
    if not shutil.which(args[0]):
        raise RuntimeError(f"Missing {args[0]}")
    completed=subprocess.run(args,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                             timeout=timeout,check=True,env=env)
    return completed.stdout


def _rect(values):
    try:
        x,y,w,h=(int(v) for v in values)
        if w<320 or h<200 or w>16000 or h>16000:
            return None
        return x,y,w,h
    except (TypeError,ValueError):
        return None


def parse_hyprland(result):
    if not isinstance(result,dict) or not result.get("address"):
        return None
    return Window(str(result["address"]),str(result.get("class",""))+" "+str(result.get("initialClass","")),
                  str(result.get("title","")),_rect(tuple(result.get("at",()))+tuple(result.get("size",()))))


def parse_sway(tree):
    if not isinstance(tree,dict):
        return None
    if tree.get("focused") and (tree.get("app_id") or tree.get("window_properties")):
        props=tree.get("window_properties") or {}
        r=tree.get("rect") or {}
        return Window(str(tree.get("id")),str(tree.get("app_id") or "")+" "+str(props.get("class","")),
                      str(tree.get("name") or ""),_rect((r.get("x"),r.get("y"),r.get("width"),r.get("height"))))
    for child in list(tree.get("nodes",[]))+list(tree.get("floating_nodes",[])):
        found=parse_sway(child)
        if found:
            return found
    return None


def active_window():
    if os.environ.get("WAYLAND_DISPLAY"):
        if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            return parse_hyprland(json.loads(command(["hyprctl","-j","activewindow"])))
        if os.environ.get("SWAYSOCK"):
            return parse_sway(json.loads(command(["swaymsg","-t","get_tree","-r"])))
        raise RuntimeError("Foreground detection is not supported on this Wayland compositor.")
    if not os.environ.get("DISPLAY"):
        raise RuntimeError("No compatible graphical desktop.")
    raw=command(["xprop","-root","_NET_ACTIVE_WINDOW"]).decode("utf-8","replace")
    found=re.search(r"0x[0-9a-fA-F]+",raw)
    if not found or int(found[0],16)==0:
        return None
    wid=found[0]
    info=command(["xprop","-notype","-id",wid,"_NET_WM_NAME","WM_NAME","WM_CLASS"]).decode("utf-8","replace")
    title=""
    cls=""
    for line in info.splitlines():
        if line.startswith("_NET_WM_NAME ="):
            title=line.split("=",1)[1].strip().strip('"')
        elif line.startswith("WM_NAME =") and not title:
            title=line.split("=",1)[1].strip().strip('"')
        elif line.startswith("WM_CLASS ="):
            cls=" ".join(re.findall(r'"([^"]*)"',line))
    win=Window(wid,cls,title)
    if win.is_game():
        geometry=command(["xwininfo","-id",wid]).decode("utf-8","replace")
        vals=[]
        for field in ("Absolute upper-left X","Absolute upper-left Y","Width","Height"):
            match=re.search(r"^\s*"+re.escape(field)+r":\s*(-?\d+)",geometry,re.M)
            vals.append(int(match[1]) if match else None)
        win=Window(wid,cls,title,_rect(vals))
    return win


def screenshot(win):
    if not win.is_game() or not win.rect:
        raise RuntimeError("No verified War Thunder window rectangle.")
    x,y,w,h=win.rect
    if os.environ.get("WAYLAND_DISPLAY"):
        raw=command(["grim","-g",f"{x},{y} {w}x{h}","-t","png","-"],timeout=3.0)
        with Image.open(BytesIO(raw)) as im:
            return im.copy()
    # Explicit X display avoids Pillow falling back to an unrelated screen tool.
    return ImageGrab.grab(bbox=(x,y,x+w,y+h),xdisplay=os.environ["DISPLAY"])


def mask_overlay(image,window_rect,overlay_rect):
    """Exclude Yukari's own overlay from OCR to avoid self-triggered reactions."""
    if not overlay_rect or not window_rect:
        return image
    x,y,w,h=window_rect
    ox,oy,ow,oh=overlay_rect
    left,top=max(x,ox),max(y,oy)
    right,bottom=min(x+w,ox+ow),min(y+h,oy+oh)
    if left<right and top<bottom:
        sx,sy=image.width/w,image.height/h
        box=(int((left-x)*sx),int((top-y)*sy),int((right-x)*sx),int((bottom-y)*sy))
        ImageDraw.Draw(image).rectangle(box,fill=(32,32,32))
    return image


def hud_crop(image):
    """Center HUD only; omit side kill feed, chat, corners and most desktop overlays."""
    w,h=image.size
    crop=image.crop((round(w*.20),round(h*.07),round(w*.80),round(h*.77)))
    crop=ImageOps.autocontrast(ImageOps.grayscale(crop))
    # Limit OCR cost on ultrawide/high-DPI displays, upscale small HUD lettering.
    target=max(1100,min(1450,crop.width))
    if target!=crop.width:
        crop=crop.resize((target,max(1,round(crop.height*target/crop.width))),Image.Resampling.LANCZOS)
    return crop


def _recognize(crop,language):
    if language not in ("eng","pol","eng+pol"): language="eng"
    # Raw PGM avoids a PNG compression pass on every OCR sample.
    data=f"P5\n{crop.width} {crop.height}\n255\n".encode()+crop.tobytes()
    args=["tesseract","stdin","stdout","-l",language,"--psm","11","quiet"]
    if os.name=="posix" and shutil.which("nice"):
        args=["nice","-n","12"]+args
    result=command(args,timeout=3.,data=data,env={**os.environ,"OMP_THREAD_LIMIT":"1","OMP_NUM_THREADS":"1"})
    return detect_events(result.decode("utf-8","replace"))


def read_hud(image,language="eng"):
    return _recognize(hud_crop(image),language)


def read_hud_contrast(image,language="eng"):
    w,h=image.size
    crop=ImageOps.autocontrast(ImageOps.grayscale(image.crop((round(w*.27),round(h*.10),round(w*.73),round(h*.82)))))
    target=max(1000,min(1420,crop.width))
    if target!=crop.width:
        crop=crop.resize((target,max(1,round(crop.height*target/crop.width))),Image.Resampling.LANCZOS)
    return _recognize(crop.point(lambda p: 0 if p>=185 else 255),language)


def scan_delay(interval,elapsed,preference):
    """Keep automatic OCR below a roughly 20% worker duty cycle on slow PCs."""
    budget=max(interval,min(12.,elapsed*5.)) if preference=="auto" else interval
    return max(.2,budget-elapsed)


class HudScanner:
    """One local scanner per capture. Skip identical frames, never persist pixels."""
    def __init__(self):
        self.map_marks=MapMarks()
        self.mode="auto"
        self.key=None
        self.last_ocr=-1e9
        self.cached=()
        self.language=None
        self.frames=0
        self.ocr_runs=0
        self.matches=0
        self.last_codes=()
        self.resolution=(0,0)
        self.blank=False
        self.last_fallback=-1e9
        self.ocr_error=""
        self.visual_strategy="full"
        self.map_crop_size=None
        self.cache_hits=0
        self.scan_ms=0

    def pause_visual(self):
        self.map_marks.reset()
        self.visual_strategy="idle"
        self.key=None;self.cached=();self.ocr_error="";self.blank=False

    def status(self,base):
        w,h=self.resolution
        if self.visual_strategy=="map":
            return f"Minimap-only sharing. Frames: {self.frames}; OCR paused." + (f" Region: {self.map_crop_size[0]}×{self.map_crop_size[1]} of {w}×{h}." if self.map_crop_size else "")
        if self.visual_strategy=="idle":
            return "Screen sharing idle — direct HUD feed active."
        if self.blank:
            return f"Shared frame looks blank ({w}×{h}). Try borderless/windowed mode."
        latest=", ".join(EVENTS[e][0] for e in self.last_codes[:2])
        return (f"{base} Frames: {self.frames} ({w}×{h}), OCR: {self.ocr_runs}, cached scans: {self.cache_hits}, matched frames: {self.matches}. Last scan: {self.scan_ms} ms."
                + (" "+self.ocr_error if self.ocr_error else
                   f" Latest: {latest}." if latest else " Waiting for recognizable HUD text."))

    def scan(self,image,language,now,config,ocr=read_hud,map_image=None,secondary=None,strategy="full",mode_hint="auto",map_frame_size=None):
        mode,alerts,side,size=config
        scan_start=time.monotonic()
        self.frames+=1
        self.resolution=map_frame_size or image.size
        self.map_crop_size=image.size if map_frame_size else None
        self.visual_strategy=strategy
        if strategy!="full":
            # Never fingerprint, mask or invoke a full-frame OCR subprocess
            # while the direct HUD feed is doing the work.
            self.key=None;self.cached=();self.ocr_error="";self.blank=False
            if mode_hint in ("air","ground"): self.mode=mode_hint
            resolved=mode if mode in ("air","ground") else self.mode
            if strategy=="map" and alerts and resolved=="ground":
                marked=(self.map_marks.observe_crop(image,map_frame_size,now,side,size) if map_frame_size else self.map_marks.observe(map_image if map_image is not None else image,now,side,size))
                if marked:
                    self.matches+=1;self.last_codes=("map_mark",)
                    return ("map_mark",)
            else:
                self.map_marks.reset()
            return ()
        # Sample only the HUD region. Scene motion in the corners cannot
        # invalidate the OCR cache. Always run the map detector separately.
        w,h=image.size
        tiny=image.resize((128,80),Image.Resampling.BILINEAR,
            box=(w*.2,h*.07,w*.8,h*.82),reducing_gap=2.).convert("L")
        lo,hi=tiny.getextrema()
        self.blank=hi-lo<12
        sig=tiny.tobytes()
        key=(image.size,sig)
        if key!=self.key or language!=self.language or now-self.last_ocr>=6:
            self.ocr_runs+=1
            self.ocr_error=""
            try:
                self.cached=ocr(image,language)
                self.key=key
            except subprocess.TimeoutExpired:
                self.cached=();self.key=None
                self.ocr_error="OCR timed out; retrying."
            except (RuntimeError,OSError,subprocess.SubprocessError):
                self.cached=();self.key=None
                self.ocr_error="OCR failed. Check Tesseract and the selected HUD language data."
            if secondary is not None and not self.ocr_error and not self.cached and not self.blank and now-self.last_fallback>=3.0:
                self.last_fallback=now
                self.ocr_runs+=1
                try:
                    self.cached=secondary(image,language)
                except (RuntimeError,OSError,subprocess.SubprocessError):
                    pass
            self.language=language
            self.last_ocr=now
        else:
            self.cache_hits+=1
        events=self.cached
        if "air_mode" in events: self.mode="air"
        elif "ground_mode" in events: self.mode="ground"
        resolved=mode if mode in ("air","ground") else self.mode
        if alerts and resolved=="ground" and not set(events)&{"results","queue","research","victory","defeat","draw"} and self.map_marks.observe(map_image if map_image is not None else image,now,side,size):
            events=tuple(e for e in WT_PRIORITY if e in set(events)|{"map_mark"})
        elif not alerts or resolved!="ground" or set(events)&{"results","queue","research","victory","defeat","draw"}:
            self.map_marks.reset()
        if events:
            self.matches+=1
            self.last_codes=events
        self.scan_ms=round((time.monotonic()-scan_start)*1000)
        return events


class EventGate:
    """Edge-trigger persistent notifications, cooldown, and a global speech budget."""
    def __init__(self,profile="normal"):
        self.profile=profile if profile in PROFILE_SETTINGS else "normal"
        self.active=set()
        self.misses={}
        self.last_emit={}
        self.global_at=-1e9
        self.pending_map=None
        self.pending_major=None

    def choose(self,events,now):
        events=tuple(e for e in events if e in WT_PRIORITY)
        eligible=[]
        for event in tuple(self.active):
            if event not in events:
                self.misses[event]=self.misses.get(event,0)+1
                if self.misses[event]>=2:
                    self.active.discard(event)
        for event in events:
            self.misses[event]=0
            cooldown=14.0 if event in ROUTINE_EVENTS else 6.5
            if self.profile=="lively":
                cooldown*=.8
            elif self.profile=="quiet":
                cooldown*=1.35
            if (event not in self.active and now-self.last_emit.get(event,-1e9)>=cooldown
                    and (self.profile!="quiet" or event in MAJOR_EVENTS)):
                eligible.append(event)
            self.active.add(event)
        if self.pending_major:
            e,until=self.pending_major
            if now<=until: eligible.append(e)
            else: self.pending_major=None
        if self.pending_map:
            event,until=self.pending_map
            if now<=until:
                eligible.append(event)
            else:
                self.pending_map=None
        if not eligible:
            return None
        chosen=min(eligible,key=WT_PRIORITY.index)
        major_gap,routine_gap,_=PROFILE_SETTINGS[self.profile]
        gap=major_gap if chosen in MAJOR_EVENTS else routine_gap
        if now-self.global_at<gap:
            if chosen in ("scouted","map_mark","map_ping") and not self.pending_map:
                self.pending_map=(chosen,now+4.)
            elif chosen in MAJOR_EVENTS and not self.pending_major:
                self.pending_major=(chosen,now+4.)
            return None
        if chosen in ("scouted","map_mark","map_ping"):
            self.pending_map=None
        if self.pending_major and chosen==self.pending_major[0]: self.pending_major=None
        self.global_at=now
        self.last_emit[chosen]=now
        return chosen


class BattleMemory:
    """Short-lived memory of our own *recognized* notifications, not a game log."""
    destructions={"destroyed","air_destroyed","naval_destroyed","base_destroyed","own_shot_down"}
    def __init__(self):
        self.recent=deque(maxlen=32)
        self.last_result=None

    def choose(self,event,now,preview=False):
        label,action=EVENTS[event]
        category="wt_"+event
        if preview or event.startswith("desktop_"):
            return category,action
        while self.recent and now-self.recent[0][1]>120:
            self.recent.popleft()
        if event in ("start","queue","game_open"):
            self.recent.clear()
        if event in self.destructions and any(e in ("critical","severe","target_fire") and now-t<15 for e,t in self.recent):
            category,action="wt_followthrough","cheer"
        elif event in self.destructions:
            prior=sum(e in self.destructions and now-t<45 for e,t in self.recent)
            if prior:
                category,action="wt_chain","dance" if prior>=2 else "cheer"
        elif event in ("assist","teamwork","supporting_fire","assist_streak") and any(e in ("assist","teamwork","supporting_fire","assist_streak") and now-t<45 for e,t in self.recent):
            category,action="wt_team_chain","fistbump"
        elif event in ("ground_warning_clear","ground_crew_recovered","ground_extinguish") and any(e in ("ground_speed","ground_crew","self_fire") and now-t<60 for e,t in self.recent):
            category,action="wt_ground_relief","relief"
        elif event=="air_gear_down" and any(e in ("air_gear_up","air_climb") and now-t<120 for e,t in self.recent):
            category,action="wt_air_return","salute"
        elif event=="bounce" and any(e=="bounce" and now-t<50 for e,t in self.recent):
            category,action="wt_bounce_again","disappointed"
        elif event=="lost" and any(e=="lost" for e,_ in self.recent):
            category="wt_lost_again"
        elif event=="repair_complete" and any(e=="repair" and now-t<45 for e,t in self.recent):
            category="wt_recovered"
        elif event in ("victory","defeat"):
            if self.last_result and now-self.last_result[1]<1800 and self.last_result[0]=="defeat":
                category="wt_comeback" if event=="victory" else "wt_defeat_again"
            self.last_result=(event,now)
            self.recent.clear()
        elif event=="draw":
            self.last_result=(event,now)
            self.recent.clear()
        elif event=="ambient":
            last=next((e for e,_ in reversed(self.recent) if e!="ambient"),"")
            if last in ("queue","test_drive","results","research"):
                category,action="wt_ambient_hangar","notes"
        self.recent.append((event,now))
        return category,action


@dataclass(frozen=True)
class WatchUpdate:
    status: str
    event: str = ""
    created: float = 0.0
    game_focused: bool = False


class ScreenWatcher:
    """Worker owns capture and OCR; GTK receives only statuses and whitelisted codes."""
    def __init__(self,mode="war_thunder",language="eng",interval=2.0,profile="normal",battle_config=("auto",True,"right","medium")):
        self.mode=mode
        self.language=language
        self.interval=max(1.0,min(5.0,float(interval)))
        self.profile=profile if profile in PROFILE_SETTINGS else "normal"
        self.updates=queue.Queue(maxsize=12)
        self.stop_event=threading.Event()
        self.thread=None
        self.overlay_rect=None
        self.battle_config=battle_config
        self.scanner=HudScanner()
        self.preview_requested=threading.Event()
        self.preview_lock=threading.Lock()
        self.preview_data=None
        self.visual_policy=(False,"auto","auto")

    def set_visual_policy(self,direct_hud,mode_hint,preference):
        # A single immutable tuple is exchanged between GTK and worker.
        self.visual_policy=(bool(direct_hud),mode_hint,preference)

    def visual_strategy(self):
        direct, hint, preference=self.visual_policy
        mode,alerts,_,_=self.battle_config
        if preference=="map": return "map","ground"
        if not direct or preference=="full":
            return "full",hint
        resolved=mode if mode in ("air","ground") else hint
        if not alerts or resolved=="air":
            return "idle",resolved
        if resolved=="ground":
            return "map",resolved
        # Unknown vehicle type: preserve full recognition until classified.
        return "full",hint

    def request_preview(self):
        self.preview_requested.set()

    def take_preview(self):
        with self.preview_lock:
            data=self.preview_data;self.preview_data=None
        return data

    def sample_preview(self,image):
        # User-requested, one-shot small in-memory image; never logged or saved.
        if not self.preview_requested.is_set() or self.stop_event.is_set(): return
        self.preview_requested.clear()
        thumb=image.copy()
        thumb.thumbnail((550,310),Image.Resampling.LANCZOS)
        buf=BytesIO();thumb.save(buf,format="PNG",compress_level=1)
        with self.preview_lock: self.preview_data=buf.getvalue()

    def start(self):
        if self.thread is None:
            self.thread=threading.Thread(target=self._run,name="Yukari screen awareness",daemon=True)
            self.thread.start()

    def stop(self):
        self.stop_event.set()

    def set_overlay_rect(self,rect):
        self.overlay_rect=rect

    def poll(self):
        updates=[]
        while True:
            try: updates.append(self.updates.get_nowait())
            except queue.Empty: return updates

    def _publish(self,status,event="",game=False):
        if self.stop_event.is_set():
            return
        update=WatchUpdate(status,event,time.monotonic(),game)
        try:
            self.updates.put_nowait(update)
        except queue.Full:
            try: self.updates.get_nowait()
            except queue.Empty: pass
            try: self.updates.put_nowait(update)
            except queue.Full: pass

    def _run(self):
        gate=EventGate(self.profile)
        last_activity=time.monotonic()
        context=""
        context_since=0.
        context_reported=False
        desktop_last=-1e9
        game_open_last=-1e9
        last_game_id=""
        while not self.stop_event.is_set():
            started=time.monotonic()
            try:
                win=active_window()
                ctx=win.context() if win else ""
                if ctx!=context:
                    if ctx=="game_open" and win.identity!=last_game_id:
                        gate=EventGate(self.profile)
                        last_game_id=win.identity
                        self.scanner=HudScanner()
                    if ctx!="game_open": self.scanner=HudScanner()
                    context=ctx
                    context_since=started
                    last_activity=started
                    context_reported=False
                if win and win.is_game():
                    if not context_reported:
                        if started-game_open_last>35:
                            self._publish("War Thunder focused; checking visible HUD.","game_open",True)
                            game_open_last=started
                        context_reported=True
                    strategy,hint=self.visual_strategy()
                    if strategy=="idle" and not self.preview_requested.is_set():
                        self.scanner.pause_visual()
                        self._publish("Screen capture idle — direct HUD feed active.",game=True)
                    elif not win.rect:
                        self._publish("War Thunder focused; window geometry unavailable.",game=True)
                    elif strategy=="full" and not shutil.which("tesseract"):
                        self._publish("Install Tesseract OCR and the selected language data.",game=True)
                    elif os.environ.get("WAYLAND_DISPLAY") and not shutil.which("grim"):
                        self._publish("Install grim to capture the War Thunder window.",game=True)
                    else:
                        image=screenshot(win)
                        # Discard after a focus change; do not OCR another app.
                        after=active_window()
                        if self.stop_event.is_set():
                            break
                        if after is None or after.identity!=win.identity or not after.is_game() or after.rect!=win.rect:
                            self._publish("Focus changed; discarded the capture.")
                        else:
                            self.sample_preview(image)
                            scan_image=mask_overlay(image,win.rect,self.overlay_rect) if strategy!="idle" else image
                            events=self.scanner.scan(scan_image,self.language,time.monotonic(),self.battle_config,ocr=read_hud,map_image=image,secondary=read_hud_contrast if self.visual_policy[2]=="full" else None,strategy=strategy,mode_hint=hint)
                            # Recheck once more before reacting to potentially stale results.
                            current=active_window()
                            if current and current.identity==win.identity and current.is_game():
                                now=time.monotonic()
                                event=gate.choose(events,now)
                                if events:
                                    last_activity=now
                                elif strategy=="full" and PROFILE_SETTINGS[self.profile][2] and now-last_activity>=PROFILE_SETTINGS[self.profile][2]:
                                    event="ambient"
                                    last_activity=now
                                self._publish(self.scanner.status("Watching War Thunder HUD (local OCR)."),event or "",True)
                            else:
                                self._publish("Waiting for War Thunder to be focused.")
                else:
                    event=""
                    if self.mode=="desktop" and ctx and not context_reported and started-context_since>=4 and started-desktop_last>=45:
                        event=ctx
                        desktop_last=started
                        context_reported=True
                    self._publish("Waiting for War Thunder; no game capture in the background.",event)
            except (OSError,ValueError,TypeError,RuntimeError,subprocess.SubprocessError) as error:
                # Do not publish exception contents, command output, or recognized text.
                if isinstance(error,RuntimeError) and str(error).startswith("Foreground detection"):
                    self._publish("Automatic capture is unavailable here. Click Share War Thunder window in the Screen tab.")
                else:
                    self._publish("Screen check unavailable; check capture tools, OCR language, and desktop support.",
                                  game=(context=="game_open"))
            self.stop_event.wait(scan_delay(self.interval,time.monotonic()-started,self.visual_policy[2]))
