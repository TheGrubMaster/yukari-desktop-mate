"""Shared Linux and Windows animation timing."""

SEQUENCES = {
    # Two distinct contact poses and two passing poses = a full walk cycle.
    "map_running": (("walk_1","walk_2","walk_3","walk_4"),.105),
    "pointing": (("point_1","point_1","point_2","point_1"),.65),
    "walking": (("walk_1", "walk_2", "walk_3", "walk_4"), 0.19),
    "waving": (("wave_1", "wave_2", "wave_1", "wave_3"), 0.19),
    "rage": (("rage_1", "rage_2", "rage_3", "rage_4"), 0.18),
    "blushing": (("blush_1","blush_2","blush_3","blush_2","blush_4","blush_2"), 0.62),
    "reading": (("read_1","read_1","read_2","read_1"), 1.1),
    "tea": (("tea_1","tea_2","tea_2","tea_1"), 0.9),
    "modeling": (("model_1","model_2","model_2","model_1"), 1.0),
    "saluting": (("salute_1","salute_1","salute_2"), 0.7),
    "cheering": (("cheer_1","cheer_2","cheer_1","cheer_2"), 0.34),
    "yawning": (("yawn_1","yawn_1","yawn_2","yawn_2"), 0.85),
    "patted": (("pat_1","pat_2","pat_2","pat_2"), .65),
    "highfiving": (("highfive_1","highfive_2","highfive_2","highfive_1"), .38),
    "gifted": (("gift_1","gift_1","gift_2","gift_2"), .9),
    "scouting": (("scout_1","scout_1","scout_2","scout_1"), 1.0),
    "notetaking": (("notes_1","notes_2","notes_2","notes_1"), .8),
    "dancing": (("dance_1","dance_2"), .23),
    "eating": (("eat_1","eat_2","eat_3","eat_3","eat_1"), .65),
    "talking": (("talk_1","talk_2","talk_1","talk_2","talk_2"), .23),
    "worried": (("worry_1","worry_1","worry_2","worry_2"), .73),
    "disappointed": (("sad_1","sad_1","sad_2"), .9),
    "fistbumping": (("highfive_1","field_fist","highfive_2"),.42),
    "comforting": (("field_bashful","worry_2","blush_2","pat_2"),.95),
    "lookout": (("field_binoc_down","field_binoc_up","field_binoc_up","field_binoc_down"),.9),
    "rallying": (("field_call","field_fist","cheer_2"),.42),
    "bookclub": (("field_book","read_2","field_book"),1.1),
    "breathing": (("yawn_1","idle","blink","idle"),1.4),
    "studying": (("field_book","read_2","notes_1","notes_2"),1.05),
    "relieved": (("field_bashful","field_fist","pat_2"),.75),
}


# Non-uniform timings make gestures feel intentional. Hold the final pose
# for one-shot gestures; use a varied cycle for sustained hobbies.
CHOREOGRAPHIES={
    "rage": (False,(("rage_1",.18),("rage_2",.18),("rage_3",.18),("rage_4",.18),("mood15_pout",2.),("rage_2",.7),("mood15_pout",4.6))),
    "patted": (False,(("pat_1",.55),("mood15_pat",1.3),("pat_2",.9),("mood15_pat",1.75))),
    "reconciled": (False,(("mood15_soften",.8),("mood15_forgive",2.3),("mood15_pat",1.6))),
    "pondering": (True,(("mood15_think",2.6),("blink",.18),("mood15_think",2.3),("mood15_forgive",.9))),
    "showcasing": (True,(("mood15_tank",3.1),("model_2",1.1),("mood15_tank",2.6))),
    "inspecting": (True,(("mood15_think",1.1),("model_1",2.4),("model_2",1.2),("mood15_tank",2.2))),

    "fistbumping": (False,(("highfive_1",.45),("field_fist",.8),("highfive_2",.7),("field_fist",1.3))),
    "comforting": (False,(("field_bashful",1.2),("worry_2",.7),("blush_2",1.3),("pat_2",2.3))),
    "lookout": (True,(("field_binoc_down",.9),("field_binoc_up",2.7),("field_binoc_down",1.2))),
    "rallying": (False,(("field_call",1.1),("field_fist",.7),("cheer_2",.45),("field_fist",1.6))),
    "bookclub": (True,(("field_book",3.1),("read_2",.8),("field_book",1.6))),
    "breathing": (True,(("yawn_1",.9),("idle",2.),("blink",.18),("idle",2.))),
    "studying": (True,(("field_book",2.7),("notes_1",1.3),("notes_2",1.1),("field_book",1.5))),
    "relieved": (False,(("field_bashful",.75),("idle",.45),("field_fist",1.1),("pat_2",1.7))),
}


def frame_for(mood, elapsed):
    elapsed = max(0.0, elapsed)
    if mood in CHOREOGRAPHIES:
        loop,sequence=CHOREOGRAPHIES[mood]
        if loop: elapsed%=sum(duration for _,duration in sequence)
        for frame,duration in sequence:
            if elapsed<duration: return frame
            elapsed-=duration
        return sequence[-1][0]
    if mood in SEQUENCES:
        sequence, interval = SEQUENCES[mood]
        return sequence[int(elapsed/interval) % len(sequence)]
    if mood == "sitting":
        return "sit"
    if mood == "sleeping":
        return "sleep"
    if mood == "happy":
        return "jump_crouch" if elapsed<.12 else "jump_air" if elapsed<.48 else "jump_land"
    if mood in ("idle", "busy") and 3.20 <= elapsed % 5.2 < 3.38:
        return "blink"
    return "idle"
