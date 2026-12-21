# Yukari Desktop Companion 0.16.0

A desktop companion for Arch Linux and Windows with an animated floating
pet, two-choice conversations and optional War Thunder commentary.
This is an unofficial personal fan project. Read ASSET-NOTICE.txt before
sharing any artwork.

## Windows

Extract the Windows ZIP and double-click **Start Yukari.cmd**. The first
run needs Python 3.10+ with Tk and internet access to install Pillow. See
[WINDOWS.md](WINDOWS.md) for the controls and optional standalone build.
The Windows version focuses on the direct connection with capture off.
The GTK panel and screen capture instructions below apply to Linux.

## Install on Arch Linux — no build needed

Download **desktop-goblin-0.16.0-1-any.pkg.tar.zst**. In the directory containing
the downloaded package, run:

```sh
sudo pacman -U ./desktop-goblin-0.16.0-1-any.pkg.tar.zst
```

This is an unsigned local ALPM package containing the Python application,
its launcher and artwork. Pacman can install required dependencies from
your normal Arch repositories. It upgrades a previous desktop-goblin package.
Close any running older version before launching Yukari.

Open your desktop's application launcher and search for **Yukari**.
Alternatively, run:

```sh
desktop-goblin
```

The executable opens a normal graphical application. The same application
also manages her transparent floating desktop pet where supported. The icon
and application entry are installed by the package. A file manager or
graphical package frontend that supports local ALPM packages may also be
able to install the downloaded package.

## What changed in 0.16.0

- **Screen → Play without capture** closes the portal stream, turns off
  automatic capture, enables Gameplay priority and starts or keeps the direct
  game connection. No active screen share is required.
- Battlefield reports take priority over driving and flight movements.
  New categories cover aircraft losses, critical and severe hits, group
  losses, captures and changes to objectives. English and Polish support
  depends on the exact message. An optional exact nickname helps Yukari
  recognize personal events. The nickname is never saved.
- The direct connection retries unavailable data sources. Its status
  separates new HUD rows from recognized messages and vehicle readings.
  Old rows from before connection are ignored.
- The Linux sharing pipeline scales to at most 1440 × 900 at one sampled
  frame per second. Auto uses one low-priority OCR pass per scan, a central
  HUD cache and adaptive pauses. Ground map only disables OCR.
- The headpat detector now uses local widget coordinates and sprite opacity.
  She holds her pose during a rub. Move across her head without clicking for
  three seconds. Leaving her head or pausing for more than 0.45 seconds
  resets the gesture. A pink ring shows progress on the floating pet.

## What's new in 0.15.0 — Head rubs & capture efficiency

- Your supplied launcher icon is installed in 48, 256, and 512 px sizes.
- Headpats require three uninterrupted seconds of actual pointer movement
  inside the head region of the current pose. Leaving the head, holding still,
  clicking, or dragging resets the gesture. The panel shows progress.
- Five rapid pokes trigger an eight-second tantrum. Choose **I'm sorry** or
  **I'll give you space** directly in her response. There is no permanent apology button.
- Six new illustrated poses and three new selectable activities. Pouting, headpat
  and making-up animations use varied timings.
- 2,155 original lines and 166 questions (152 starter questions, 14 follow-ups).
- KDE window sharing in minimap-only mode extracts only the rows containing the
  configured minimap instead of copying and decoding the full frame. An explicit
  capture preview still uses a full frame. Live capture stats include crop size
  and OCR cache hits. Twelve new HUD recognition categories, including aircraft
  component damage, engine cooling, repairs, and ground crew/zone notices.
- Recognition is best-effort; exact HUD wording, layout and localization vary.
  No live War Thunder benchmark was run for this release.

## What's new in 0.14.0 — Field Companion

- Eight new activities: fist bump, encouragement, binocular lookout, rally
  cheer, read together, breathing break, study field notes, and share relief.
  Try **Surprise me** to pick an activity. They are also available from the
  floating companion's menu.
- Six new drawn sprite poses with eight choreographed activity sequences.
  Timed holds, eased breathing, transitions and particles are shared by the
  app preview and floating companion.
- 454 new original dialogue lines and 36 new two-option questions including
  two follow-up questions. Certain shy answers now blush first, then resume
  the associated activity if not interrupted.
- **Journal → Field notebook** counts user interactions, answered questions,
  and real game reactions. It stores only aggregate counts and known action
  IDs in ~/.config/desktop-goblin/field-notebook.json (or XDG_CONFIG_HOME);
  dialogue, screen text, player names and raw instrument data are not stored.
  Writes are batched and the stats can be reset. Preview events are excluded.
- Air RB: additional optional own-instrument transitions for sustained climbs,
  descents and level flight, flap deployment/retraction, and increased throttle.
  Ground RB: reversing, stopping, crew count recovery and speed warning
  clearance. The same read-only requests are used as before; no new endpoint,
  enemy positions, game memory or automatic input. Optional fields must be
  present; transitions are debounced and rate limited.
- Ten additional explicit HUD notification types for aircraft oil/coolant/control/
  fuel damage, ground breech/turret/optics/ammunition damage, crew replenishment
  and ally zone capture. These accept best-effort English and Polish wording.
- Short-lived bounded reaction queue preserves distinct recent alerts from
  both sources without replaying duplicate notices or flooding the player.
  Teamwork streaks, ground recovery and later gear extension get contextual
  reactions. Automatic idle naps pause during active gameplay.
- Atlas loading now decodes only one sheet at a time; HUD regex patterns
  are precompiled. The direct-feed polling intervals and v0.13 low-overhead
  auto visual mode are unchanged.

## Using the application

- **Companion**: live animated character, talk, tank talk, wave, snacks,
  compliments, jumping, sit/stand, nap/wake, and return to the floor. New
  interactions: high five, give a gift, think together, and show a model tank.
- **Ask question**: the single button in the character panel, shared across
  every tab. General, hobby, bashful and sweet romantic questions are all in
  the same shuffled pool. Answer with either of two choices; some answers
  trigger an animation, change a setting, or lead to a follow-up question.
- **Activities**: reading, tea, model building, saluting, cheering,
  stretching/yawning, scouting with binoculars, writing field notes and a
  little victory dance. Yukari can initiate hobbies by herself.
- **Screen**: optional local OCR-based War Thunder reactions, language and scan
  speed settings, three commentary profiles, a separate desktop-context mode,
  status, and a simulated reaction preview. Screen awareness is off by default.
- **Journal**: the latest 120 lines of this session's conversations and
  your answer choices, newest first. Clear them at any time. The journal
  is held in memory only, and is not saved when the app exits.
- **Settings**: control the overlay, size, wandering, chatter, automatic
  hobbies, idle rest, floating speech bubbles, smooth animation, mouse headpats
  and typewriter text. Questions stay visible
  on the floating pet even when normal speech bubbles are hidden.

The panel and floating pet share one running state. Click the preview character
or floating character to greet her. Move the pointer continuously across her
head for three seconds to trigger a headpat, without clicking; there is a
4.5-second cooldown. Holding still or leaving her head resets the gesture.
Drag the floating pet by clicking and moving the pointer. Disable mouse headpats
in Settings if desired. Clicking Feed a snack animates eating and chewing.
Five rapid clicks in four seconds trigger an eight-second comic tantrum;
an apology and give-space option appear only during that reaction. Answer
buttons do not count as pokes. The floating pet has the same single question
action in its right-click menu.

The local dialogue library includes 2,202 original lines, 152 starter questions
(including 48 romantic prompts), and 14 distinct linked follow-up questions.
The dialogue shuffle-bags minimize repetition, and every question has two
choices. Unanswered questions expire after 25 seconds. Sweet romantic and
bashful questions can also appear during ordinary automatic conversation.
Compliments trigger four blushing frames, pink speech and a shy reaction
lasting roughly five seconds.

The app includes 69 illustrated sprite frames, including 12 frames for
eating, the jump/crouch/landing sequence, talking, worried and disappointed
reactions. Smooth motion
uses a roughly 60 FPS update target, eased patrol acceleration/deceleration,
foot-anchored breathing and bounce, short blends between the drawn poses,
and small heart/sparkle reactions. This is eased sprite animation, not
hand-drawn full animation at 60 unique frames per second. The panel shares
the live renderer when PyGObject Cairo integration is available. The classic
frame-based preview is the fallback without Cairo integration.

The new speech box is styled like her green-and-ivory sailor uniform, with
a ribbon and mood-sensitive blush, anger, worry, and disappointment colors. Ordinary speech uses a
typewriter effect, while questions and their two response buttons appear
immediately. Both smooth motion and typewriter text can be disabled.
Automatic idle rest can also be disabled. Switch chatter to Quiet to suppress
unsolicited conversation; automatic hobbies have their own separate toggle.


Settings are saved locally in `~/.config/desktop-goblin/settings.json` (or
the equivalent `$XDG_CONFIG_HOME` location). No account, root privileges at
runtime or external network connection. Closing the control panel leaves
the floating pet running if it is visible; right-click the pet and select
**Open control panel**, or launch Yukari again. If the pet is hidden, closing
the panel exits the application. Use **Quit Yukari** in Settings to close both.

## War Thunder screen awareness

### Recommended: direct connection (particularly on KDE Wayland)

1. In **Screen**, enter your exact in-game nickname for personal
   reports if desired. The app keeps it in memory only. Leave it empty for
   general battlefield reports and your own vehicle instruments.
2. Select **Play without capture**. This stops active sharing. Start a test
   drive or match. Choose **Lively** under Commentary for more frequent lines.
3. Check **HUD** for new rows, matches and the last recognized report. A
   responding server can send empty arrays. If no rows arrive, check whether
   http://127.0.0.1:8111/ opens on the game PC during an active match.
4. To add visual minimap detection, choose **Ground map only** under Visual
   processing, then **Share War Thunder window**. This enables Ground RB and
   minimap alerts. If already sharing, use **Connect alongside capture**.
   Stop the share entirely if the compositor still affects frame rate.

The direct listener uses only /hudmsg, /mission.json, /indicators and
aircraft /state at 127.0.0.1:8111. It does not read chat, request map
objects, inject input or access game memory. The app stores no player
names, raw feed rows or game screenshots on disk. It retries after connection
loss. Starting it is optional each time you open the app. It can keep
receiving events when the game is in the background.

The client interface is community-documented. Available data varies by
vehicle, session and game version. A neutral destruction report does not
identify the player. A private profile, modified display name, different
language or masked nickname can prevent personal matches. For privacy,
the status displays categories and counts only.

### Air and Ground Realistic Battles

Choose **Air Realistic Battles** or **Ground Realistic Battles** under Screen →
Battle mode for tailored commentary. Auto mode uses explicit mode text when
recognized and otherwise uses general dialogue. The new Air RB reactions cover
flight speed/overload/stall, engine/fuel warnings, missile/radar/countermeasure
notices, aircraft damage, landings,
takeoff, rearming, and air-specific awards. New Ground RB reactions cover
scouting, map pings, artillery notices, track/barrel/transmission damage, crew,
resupply, fire extinguished, contested/lost objectives and helping repairs.
The names and alternative HUD phrases are best-effort; exact wording, locations
and languages vary between game versions and UI settings.

### Minimap reactions

In Ground RB, enable **Minimap alerts**. Set Minimap corner (default bottom
right) and size to match the visible game map. When visible scouting text or
a map attention notice is recognized, or a new small red mark persists on
two samples, Yukari runs toward the expected map corner, points beside it with
two new illustrated poses, and returns to where she was. She doesn't move the
mouse or click the game; the animation is only on supported floating-overlay
desktops. If the overlay is hidden or unavailable, she points within the app
instead. Use the Screen tab's preview for "New visible red minimap mark" to test
the animation without connecting to a game.

The map detector only examines visible red pixel clusters in an estimated map
crop. It cannot confirm what each icon represents, whether a teammate scouted a
tank, or discover unseen targets. New icons, map scrolling/zoom, changed HUD
layouts and custom colours can cause false alerts or missed notices. No
individual enemy position is tracked or displayed. Move Yukari away from the
map if her original position obscures it. On a shared window, map parking is
relative to Yukari's monitor and assumes a game on that monitor near fullscreen.
If the estimate is poor, choose a different map size/corner or disable alerts.
This is cosmetic commentary based on visible screen content.

### Gameplay performance

The default **Screen → Gameplay performance** preset is **Gameplay priority**.
During detected battles, the companion's timed renderer targets up to 30 FPS
while moving and 20 FPS at rest, instead of waking at 60 Hz. Dragging and
question answering remain responsive. When neither the pet nor the panel is
visible, the state loop slows to 8 Hz; direct game event polling retains its
previous cadence. Desktop animation retains its normal frame rate. Hidden
panel refreshes/preview redraws are throttled, and sprite input-shape geometry
is cached. **Balanced** targets 30 FPS in battle; **Maximum smoothness**
targets 60 FPS and may consume more resources.

The lowest-overhead configuration is **Play without capture**.
**Auto** can use one OCR pass per scan during sharing. A recently recognized
direct HUD event pauses OCR for up to 15 seconds after the last match.
In Ground RB with minimap alerts it continues checking the map. With Air RB
or minimap alerts off, the GStreamer pipeline pauses until visual input is
needed. Empty replies alone do not pause OCR. Full HUD OCR allows a second
contrast pass and costs more CPU. A one-shot preview is available under
**Check captured frame**.

The stream cap applies to frames processed by Yukari. KDE and the graphics
driver may still perform additional work while a window is shared. The
compositor and live game FPS have not been benchmarked on this machine.

### KDE Plasma, GNOME and other Wayland desktops

Linux supports explicit application-window sharing via the XDG ScreenCast
portal and PipeWire. It does not rely on Hyprland or Sway foreground APIs.

1. Launch War Thunder (borderless/windowed is recommended if the picker does
   not list a fullscreen game).
2. Open Yukari's **Screen** tab. Select the HUD language and commentary profile.
3. Click **Share War Thunder window**. In the system sharing dialog, select
   the War Thunder application window, not any other app, and allow sharing.
4. The status changes to **Watching the selected game window (local OCR)** when
   frames can be read. To end sharing, click **Stop sharing**, use your desktop's
   screen-sharing indicator or quit Yukari.

The Arch package installs the PipeWire and GStreamer components needed by the
new mode. A compatible desktop portal backend must be installed and active:
KDE Plasma normally uses `xdg-desktop-portal-kde`; GNOME normally uses
`xdg-desktop-portal-gnome`. Install only the backend for your desktop if it
is missing. Individual-window capture must be supported. Monitor capture is
deliberately not allowed. The portal may continue capturing the selected window
even when it is not focused; this mode cannot independently verify window titles
or foreground state, so select the game only. If the share is closed, no capture
continues, and the next share requires new permission. No permissions are
persisted or restored.

If the desktop offers no individual window sources, the app cannot safely
capture the game through that portal. Use a compatible desktop portal or an
X11 session instead. Screen reactions remain text-based local OCR, not
recognition of arbitrary game imagery.

### Automatic mode for X11, Hyprland and Sway

1. Open Yukari and select the **Screen** tab.
2. Select the HUD language, scan speed and commentary profile, then enable **Automatic screen reactions**.
   English OCR is installed with the package. For Polish, install the optional
   language data with `sudo pacman -S --needed tesseract-data-pol` and select
   Polish or English + Polish in the app.
3. Launch War Thunder and focus its game window. Yukari pauses automatic
   wandering, random chatter and questions during focused gameplay to keep
   commentary relevant. Move her to an unobtrusive edge if desired.
4. The status shows whether she is waiting, watching, or unable to capture.
   Use **Preview** to test a specific animated event without starting the game.

The two editions share 136 game reaction types. Linux recognizes 103 HUD text categories and visible minimap marks. Another 32 categories cover direct reports and instruments. The local feed can also supply many HUD messages.
The 1,380 screen/desktop reaction lines cover battle results, damage/ricochets, a vehicle
on fire, assists, repairs, reloads, destruction across land/air/naval vehicles,
captures, respawning, queues, test drives, research completion and many
official match-award titles (God Mode!, First Strike, Professional, Teamwork,
Adamant, Soft Landing and more). The reaction preview includes all 136 event
types plus game-focus and between-notification chatter.

Three commentary profiles are available:
- **Important only**: prioritizes significant combat events, awards and match
  outcomes; no ambient commentary.
- **Balanced**: also reacts to routine HUD notices and occasionally talks
  between recognized notifications.
- **Lively**: shorter reaction cooldowns and more frequent between-notification
  chatter.

Short-lived, in-memory context changes her responses to successive target
destructions, repeated bounces or vehicle losses, completion of repairs, and
a win after a recent defeat. She can also comment differently after recently
seeing queue, test-drive, research or results messages. This is memory of
recognized notifications, not a confirmed match history or player statistics.
It is not persisted; the manual preview does not change it.

The mode uses a bounded background worker and Tesseract OCR, with duplicate
suppression and cooldowns. The character's own overlay is masked out before
OCR to avoid reacting to her own speech. Events drive original scripted
dialogue and relevant existing animations. Messages may be missed if very brief,
outside the central crop, in a different language, obscured, or hard to read.
Recognition is not semantic image understanding, and results can be wrong.
English award names follow War Thunder's public awards terminology; Polish
aliases are best-effort, not an exhaustive localization.


On X11 the foreground game window is located with xprop/xwininfo and captured
using Pillow. On Hyprland and Sway the foreground window comes from compositor
IPC and is captured with grim. Other Wayland compositors can use the separate explicit window-sharing mode described above. If exclusive fullscreen capture
does not work, try a borderless or windowed game mode.

The optional Game + desktop mode also reacts occasionally to editor, music,
or browser application types using foreground app-class metadata. It does not
capture other applications. No game memory, process injection, game API,
external network connection, hidden target detection, aiming or input automation is
used. No screenshot or OCR text is written to disk, sent externally, or
included in the journal. Only Yukari's scripted reaction is logged.
Automatic screen awareness is an explicit opt-in saved in settings; the separate window share is temporary and never restored. Turn either off from the Screen tab or the floating pet's right-click menu.

### Optional command-line modes

```sh
desktop-goblin --pet-only
desktop-goblin --panel-only
desktop-goblin --size 280
desktop-goblin --chatter chatty
desktop-goblin --stationary
```

The app uses single-instance GTK application activation, so opening the same
launcher again brings up the existing control panel rather than starting
another instance, provided the desktop session supports D-Bus.

## Desktop compatibility

The normal control panel is designed for GTK3 on X11 and Wayland. The floating
overlay requires X11 with a compositing window manager or a layer-shell
Wayland compositor such as Hyprland or Sway. On an unsupported Wayland
compositor (such as GNOME Wayland), the control panel remains usable and
the floating-overlay switch is disabled.

The floating pet intentionally does not log global mouse or keyboard input,
manipulate the cursor, or climb other apps' windows. It uses local CPU metrics.
Her idle timer measures interaction with the pet rather than system-wide
input. Sitting and sleeping are illustrated poses with procedural breathing.

## Optional source build

The source ZIP has a PKGBUILD. If you prefer your own package build, extract
it, open the directory, then run as your usual non-root user:

```sh
makepkg -si
```

(The Arch base-devel package group may be needed for first-time builders.)
For a source-only launch after installing the dependencies:

```sh
sudo pacman -S --needed gtk3 gtk-layer-shell python python-gobject python-cairo python-pillow tesseract tesseract-data-eng grim xorg-xprop xorg-xwininfo
python pet.py
```

The included `build_arch_package.py` reproduces the ready-to-install archive
using Python and zstd, without requiring makepkg; it does not install anything.

## Custom dialogue

Add your own text to `~/.config/desktop-goblin/dialogue.json` (or use
`$XDG_CONFIG_HOME`). The built-in library is at
`/usr/lib/desktop-goblin/dialogue.json` in the package. Your custom content is
merged with it. For example:

```json
{
  "lines": {
    "idle": ["Hello, commander!"],
    "blush": ["E-eh?! Thank you!"]
  },
  "questions": [
    {
      "prompt": "Would you like to have tea with me?",
      "topic": "romantic",
      "choices": [
        {"label": "I'd love to!", "reply": "Ehehe! How lovely!", "reaction": "blush"},
        {"label": "As friends", "reply": "Of course! Good company is wonderful."}
      ]
    }
  ]
}
```

Supported optional actions: wander_on, wander_off, sit, stand, chatty,
normal, quiet, snack, wave, jump, read, tea, model, salute, cheer, stretch,
ponder, showcase, inspect, highfive, gift, scout, notes, dance, talk, worried, disappointed, none. Optional reaction: blush or none. The topic field is descriptive
metadata (all topics go into the same mixed pool). To create a follow-up,
give its question object a unique "id" and "followup_only": true, and add
"followup": "<the id>" to the corresponding starter's choice. Follow-up-only
questions do not appear in the starter pool.
The dialogue is scripted text, not an AI model or voice synthesis.

## Publishing from the source ZIP

From the extracted folder, run `bash publish-github.sh` on Linux with
Git, GitHub CLI, Python 3.10+ and zstd installed. The script signs in using
GitHub CLI if needed. It targets TheGrubMaster/yukari-czy-co- and pushes
to a new yukari-v0.16.0 branch in an existing repository, or main in an
empty one. It uploads a draft release containing both editions and the
source ZIP. It never force-pushes. Review the repository visibility and
artwork permissions before running it. The included Windows workflow
requires workflow write access and is started manually on the default branch.

## Verification and limitations

Run the headless tests from source:

```sh
python -m unittest -v test_pet.py
# With Tk installed, also run the portable suite
python -m unittest -v test_portable.py
```

The app was developed on a non-Arch machine. The package archive and metadata,
desktop entry, settings, rendering frames, dialogue actions and CSS were
checked; the local OCR engine was verified using synthetic HUD text and focus
changes were tested with mocked desktop state. Window-stream selection,
permission cancellation, padded RGB frame decoding, shared-frame event flow,
and adjustable commentary were tested with mocks. Synthetic map tests check
new-marker persistence, suppression of existing red marks, the map-corner
run, pointing and return, and identical-HUD OCR caching. The direct HUD feed and vehicle instruments were also tested against a simulated HTTP server over a real loopback socket. The development machine
does not have a live PipeWire/Wayland portal or game session; therefore the
actual share negotiation, live capture, and pacman installation are not
end-to-end verified.

Mission and HUD formats: https://furro404.github.io/WT_KNOWLEDGE_DOCS/04-localhost-8111-api/

Local game feed reference: https://forum.warthunder.com/t/why-dont-we-have-an-api-for-war-thunder/90815?page=3

Portal documentation: https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html

War Thunder scouting reference: https://wiki.warthunder.com/mechanics/238-scouting

War Thunder Realistic Battles: https://wiki.warthunder.com/gamemode/realistic_battles

War Thunder award reference: https://wiki.warthunder.com/awards

Character profile reference: https://girls-und-panzer.jp/chara/yukari/
See ASSET-NOTICE.txt before redistribution. The new atlas generation prompts
are recorded in ASSET-PROMPTS.md.

## Uninstall

```sh
sudo pacman -R desktop-goblin
```
