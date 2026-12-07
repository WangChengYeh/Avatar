import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps'))
import whopaints


def test_the_ear_is_the_side_photos_and_the_face_and_the_other_ear_are_not():
    z, chin, brow = -0.036, 1.39, 1.50
    at = lambda *p: float(whopaints.ear_zone(np.array([p]), z, chin, brow, 1)[0])
    assert at(0.075, 1.46, z) > 0.99                         # her left ear
    assert at(-0.075, 1.46, z) == 0                          # her right ear: the other photo's
    assert at(0.05, 1.46, z + 0.06) == 0                     # the cheek
    assert at(0.07, 1.60, z) == 0 and at(0.05, 1.37, z) == 0    # the hair above, the neck below
    assert at(0.06, 1.46, z - 0.09) == 0                     # the bun


def test_behind_the_ear_takes_the_colour_seen_nearest():
    seen = np.array([[0, 0, 0], [0, 0, 1.0]]); colour = np.array([[200, 150, 120], [40, 30, 20]], np.float32)
    got = whopaints.from_near(np.array([[0.004, 0, 0], [0, 0, 0.99]]), seen, colour)
    assert got[0, 0] > 190 and got[1, 0] < 60
