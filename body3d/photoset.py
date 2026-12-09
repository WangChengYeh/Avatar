"""The photos an avatar is made of: 17 (the person, 2026-12-09: 「減，全部都減」). The eight level photos, the eight head
close-ups and the one from straight above. The two tilted rings (el30_, low20_: 30 deg from above, 20 deg from below)
are no longer drawn: built from 17 and from 33, ChatGPT avatar_001 v184 came out the same from every side, the tilted
views included, and those 16 were the hardest to draw. A folder that still holds them is read without them."""
import os
import shutil

DROPPED = ('el30_', 'low20_')            # the rings no longer used
COUNT = 17


def used(name):
    """is this photo file one the flow reads"""
    return not os.path.basename(name).startswith(DROPPED)


def without_dropped(folder, into):
    """`folder` itself when it holds none of the dropped photos; else a copy of it without them in `into` (made anew)"""
    names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
    if all(used(n) for n in names):
        return folder
    if os.path.isdir(into):
        shutil.rmtree(into)
    os.makedirs(into)
    for n in names:
        if used(n) and os.path.isfile(os.path.join(folder, n)):
            shutil.copy2(os.path.join(folder, n), os.path.join(into, n))
    return into
