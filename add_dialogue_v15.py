"""Original 0.15 dialogue additions. Idempotent source updater."""
from pathlib import Path
import json
p=Path(__file__).with_name("dialogue.json")
d=json.loads(p.read_text())
lines={
"rage":[
"Hmph! I'm not a tank's reload button! Please give me a moment.",
"Commander! Personal space is part of the crew's operating manual!",
"Eep! Enough poking! My hair is practically vibrating!",
"Oi! Even a suspension system has its limits!",
"That's quite enough! Can we reset our friendship to idle mode?",
"Stop, please! I need a little maintenance break.",
"I like spending time with you, but not being poked nonstop.",
"Emergency announcement: Yukari requires a moment of peace!"],
"sorry":[
"Ah... thank you. No hard feelings, commander.",
"Okay! Truce accepted. Back to our peaceful observation post!",
"That's sweet of you. Let's have a fresh start.",
"I appreciate the apology. My fluffy hair can relax again!",
"Right! Crew morale restored. Shall we enjoy a quiet moment?",
"Thank you for listening. We're all good."],
"patted":[
"Ehehe... three whole seconds! My hair feels wonderfully fluffy.",
"Ahh, that's nice. Almost as cozy as a warm tank crew jacket!",
"Commander, your headpat technique is getting really good!",
"Mmm... morale restored. Please excuse my silly smile.",
"Hehe! I think you've discovered my very important weak spot.",
"My hair's going to be extra fluffy now!",
"That was gentle! Thank you for the little break.",
"N-no, I'm not blushing! It's just... very nice."],
"pondering":[
"Hmm... a very important question: which tank would look best on my desk?",
"I wonder what stories all those old machines could tell us.",
"Give me a second. My field notebook is full of possibilities!",
"Thinking carefully is half the fun of a good tank discussion.",
"Maybe I'll write that idea down before it escapes.",
"Let's just think quietly together for a little while."],
"showcasing":[
"Ta-da! My tiny tank is finally ready for inspection!",
"Look at the tracks! I spent ages getting those little details right.",
"Ehehe, I could talk about this model for hours.",
"Would you put it on a shelf with the rest of my collection?",
"Behold! The most adorable addition to our miniature armored division!",
"Even a tiny model deserves a very enthusiastic introduction."],
"inspecting":[
"Hmm, the little wheels look straight. Excellent!",
"I'll just check the details one more time. Model-making is precious work.",
"Ooh, that tiny piece actually fits! Success!",
"I think a little patience makes these models extra special.",
"Inspection report: one adorable miniature, no missing parts.",
"Now where did I put that little reference photo?"],
"reconciled":[
"All right. Peace restored!",
"Let's start again, one smile at a time.",
"Friends again! A little quiet time did me good."],
"wt_air_tail_damage":["Oh no, the HUD says the tail is damaged!","Tail damage notice. I'm keeping my comments short.","That tail damage message made me jump!","Oh dear, that's a worrying aircraft report.","I saw the tail damage warning, commander.","I'll keep you company through that rough patch."],
"wt_air_prop_damage":["Propeller damage! That's an alarming little notice.","Oh, the propeller damage message!","I saw the propeller warning. How worrying!","Oh dear, that plane's having quite a day.","Propeller damage report received.","Let's take a breath; I'm still here."],
"wt_air_radiator_damage":["Radiator damage on the HUD!","Oh no, a radiator damage report.","That's a worrying mechanical notice.","I spotted the radiator damage message.","Poor aircraft. What a rough day!","I'll keep watch on these notices."],
"wt_air_engine_cooled":["Whew, the engine temperature is back to normal!","Engine cooled down! That's a relief.","I saw the temperature recovery message. Yay!","Good, a little mechanical breathing room.","Now that's a pleasant notification.","Engine temperature normal. Reporting with a smile!"],
"wt_air_repair_complete":["Aircraft repaired! Wonderful news.","Looks like the repair is complete!","Hooray for the virtual maintenance crew.","The aircraft repair notice made me smile.","That's a welcome recovery message.","Repair complete! Take a little victory breath."],
"wt_ground_vertical_drive":["The HUD reports elevation drive damage!","Oh no, the vertical drive is damaged.","I saw the gun elevation warning, commander.","That's a rough mechanical report.","Poor little tank!","Elevation drive damage notice received."],
"wt_ground_crew_replaced":["Crew replacement complete! Phew.","I saw that crew member replacement notice.","A little good news for the crew.","Crew replacement reported. Excellent!","That recovery message is a welcome sight.","Our little virtual crew is getting back together."],
"wt_ground_capture_progress":["I see the capture progress notice!","Capturing zone reported. I'll keep you company.","A capture is underway!","The HUD says you're capturing a zone.","Ooh, a progress message!","Capture in progress. Taking note!"],
"wt_ground_ally_repaired":["An ally's repair is complete! Lovely teamwork.","I saw that ally repair completion notice.","That's the spirit of a good crew.","An allied vehicle repaired. Hooray!","A nice little recovery report for an ally.","Helping out is worth celebrating!"],
"wt_ground_driver_replaced":["The driver replacement notice appeared!","Driver replaced! That's a relief.","A crew recovery message. Excellent.","I saw the new driver notice, commander.","Good news from the crew compartment.","Driver replacement complete. Whew!"],
"wt_ground_tow":["An ally is being towed! Teamwork in action.","I spotted the towing notice.","A little help for a fellow crew!","Towing report received, commander.","That's a kind bit of teamwork.","I like seeing teammates lend a hand."],
"wt_air_bomb_hit":["Bomb hit notice! I saw that one.","A hit notification appeared. Well done!","There it is, the bomb hit message!","Recording that visible hit in my imaginary notebook.","A successful hit report!","Nice! The HUD registered a bomb hit."],
"wt_map_mark":["New red mark on the visible minimap! I'll point toward it.","I spotted a change on the map display!","A new map symbol appeared; over here!","Look, a fresh red mark. I'll stay beside the map.","My tiny binoculars think something changed on the map!"],
"wt_scouted":["Scouting notice received! I'll go to the edge of the minimap.","A visible scout report! Over here, commander.","I love seeing that little scouting message pop up.","Scout report! I'll point at the map, then trot back."],
"idle":["I'm thinking about reorganizing my tiny tank shelf.","A peaceful moment? My favorite kind of desktop patrol.","I brought my imaginary field notebook, naturally.","No rush. I'll keep you company.","Today feels like a good day for an extra cup of tea."],
"tank":["A miniature suspension is surprisingly satisfying to put together.","I could spend an entire evening comparing tank silhouettes.","A well-loved reference book is a wonderful thing.","There's something delightful about a tiny, carefully painted model."],
"eating":["Crunch! Ah, a very good little snack break.","Thank you for the snack. I'll finish it before my next patrol.","Delicious! My imaginary field rations are excellent."],
"blush":["W-wait, that was unexpectedly sweet!","Ehehe... you caught me off guard there.","You really know how to make me smile, don't you?","Ah! I suddenly forgot what I was going to say!"],
}
for category,items in lines.items():
    bucket=d['lines'].setdefault(category,[])
    for item in items:
        if item not in bucket: bucket.append(item)
# No question, random surprise, or script can bypass the mouse gesture.
for q in d['questions']:
    for c in q['choices']:
        if c.get('action')=='headpat':
            c['action']='none'
            c['reply']="Ehehe... move your mouse gently over my head for three seconds, then I'll know!"
questions=[
("hobby","Can I show you the latest little model on my shelf?","Absolutely!","Ta-da! I hope you like all the miniature details.","showcase","Maybe later","No problem. I'll keep it safe on my shelf.","none"),
("hobby","Should we inspect my model or read a reference book?","Inspect the model","Roger! Time for a tiny inspection.","inspect","Read together","I have just the book for us!","bookclub"),
("general","Would you like a little quiet moment together?","Yes, please","Let's enjoy a little breather.","breather","Let's chat","Yay! I have so many thoughts to share.","talk"),
("hobby","Which is more fun: painting a model or sorting tank books?","Painting models","Miniature paintbrush ready!","model","Sorting books","I'll find a comfy reading spot.","read"),
("general","Can I ask you a very serious question about snacks?","Of course","Excellent! This calls for a snack inspection.","snack","Tea first","A fine decision. Tea it is!","tea"),
("hobby","Would a tiny tank fit nicely beside your keyboard?","It would!","Ehehe! I'll bring my favorite one.","showcase","On a shelf instead","That is a very respectable display position.","none"),
("general","Do you prefer a peaceful patrol or a little dance?","Peaceful patrol","I'll keep a cheerful lookout.","lookout","Dance!","My imaginary dance shoes are ready!","dance"),
("hobby","Should I draw an imaginary tank blueprint or check tracks?","Blueprint","Let me find a blank page!","notes","Check the tracks","Inspection time!","inspect"),
("general","Would my little pep talk help after a bad match?","Definitely","You've got this! One match doesn't define you.","rally","Quiet company","Understood. I'll stay nearby.","breather"),
("general","Should I celebrate even a small victory?","Every little victory!","Then a tiny cheer is in order!","cheer","A simple smile is enough","Ehehe, one smile coming right up.","none"),
("romantic","If I made you a tiny paper heart, would you keep it?","Of course I'd keep it","W-wait! That's really sweet... I'll make it carefully.","gift","I'd keep it on my desk","Beside your keyboard? Ehehe, what an honor!","none"),
("romantic","Would you hold my hand on an imaginary museum trip?","Yes, I'd love to","A-ah! I'll try not to get too distracted by the displays!","none","Let's walk side by side","That sounds lovely too. I'll show you my favorites!","none"),
("romantic","Is my happy little smile really that noticeable?","It's adorable","M-my face feels warm all of a sudden!","none","It always brightens my day","Hehe... you really mean that? Thank you!","none"),
("romantic","Would you share a warm cup of tea with me?","Anytime","J-just the two of us? Ehehe!","tea","Let's have snacks too","A cozy little tea party! That's wonderful.","snack"),
("romantic","If I got flustered, would you wait for me to find my words?","Always","That's so kind... thank you for being patient.","none","I'd smile and listen","Ah! That would make me smile even more!","none"),
("romantic","Could I be your favorite little desk companion?","You already are","W-whoa! My cheeks are definitely warm now.","none","You're wonderful company","Ehehe, that's more than enough for me!","none"),
("general","What should I put in today's imaginary field report?","A good moment","One good memory, carefully recorded!","notes","Something funny","Excellent! Laughter is worth recording.","notes"),
("hobby","Can we do a little show-and-tell about models?","Show me yours","Here it is! Tiny tracks, tiny details, huge enthusiasm!","showcase","Let's inspect it","I'll show you the parts I'm proudest of.","inspect"),
("general","Should I think up a new nickname for my model tank?","Something silly","Hmm... Operation Teacup?","ponder","Something dignified","I'll consider the most elegant options.","ponder"),
("hobby","How about a private little museum tour at my desk?","Lead the way","Exhibit one: my beloved model!","showcase","Read the guide first","Ah, a fellow reference-book enthusiast!","read"),
("general","Can I have a gentle head rub sometime?","Gladly","Ehehe! Move your pointer on my head for three seconds, please.","none","Later, maybe","Of course! No hurry at all.","none"),
("general","Do we need a tiny break from looking at the screen?","Let's take one","A deep breath and a nice pause!","breather","I'm doing fine","Understood. I'll keep you company.","none"),
("romantic","Would you save me a seat for a cozy movie night?","Right beside me","A-ah, don't mind me turning a little pink!","none","I'll bring the tea","Hehe, that's a lovely plan!","tea"),
("romantic","If I gave you my favorite tiny model to borrow, would you treasure it?","I'd protect it","W-wow! I knew I could trust you with it.","showcase","I'd display it proudly","On display? I'm suddenly very bashful!","none"),
]
ids={q.get('id') for q in d['questions']}
for i,(topic,prompt,l1,r1,a1,l2,r2,a2) in enumerate(questions):
    key=f'v15_{i:02d}'
    if key in ids: continue
    choices=[]
    for label,reply,action in [(l1,r1,a1),(l2,r2,a2)]:
        choices.append(dict(label=label,reply=reply,action=action,reaction='blush' if topic=='romantic' else 'none'))
    d['questions'].append(dict(id=key,topic=topic,prompt=prompt,choices=choices))
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
