"""Who may paint where on the body, beyond "the most frontal photo wins" (bake33.py).

Both rules came from Gemini avatar_001 rendered beside its photos (2026-11-28): a second, paler strap inside the
racer back, a doubled neckline, finger marks on the hips, a patch of skin around the shoulder in the side view.

1. The tilted rings (30° up, 20° down) and the top view fill in what the level ring cannot see. They used to compete
   with the level photos wherever the surface leans toward them (the top of the chest, under the shoulder blades):
   an AI draws those rings a little differently (the torso 1 cm wider per side, a strap 2 cm off), and the two
   were mixed half and half exactly there. The hand-over is a share of the final colour, set by how well the best
   level photo faces the surface, not a weight (a weight moves the hand-over into the tail: the cheek line, 2.28.0).
   Handing over later (0.3 / 0.5) left streaks on the shoulders: a level photo that slanted stretches every pixel.

2. A photo that looks along the arms (the side views) may not paint the torso around the arm. Seen end-on, a T-pose
   arm is a small disc in front of the shoulder; an AI draws the forearm and hand foreshortened across the chest or
   the hip instead, and everything it covers beyond the model's own arm was painted onto the torso behind.
"""
import cv2
import numpy as np

LEVEL_SEES = (0.50, 0.70)     # the best level photo's facing (cos): below, the tilted views paint; above, the level ring
ARM_X = 0.20                  # m from the body's axis at 1.65 m height: beyond this the surface is the arm
ARM_SHADOW = 0.10             # m: how far around the model's arm an end-on photo's own arm may reach
FRONT_OWNS = (0.50, 0.80)     # the frontal close-up's facing (cos) over which its hold on the features fades in


def smoothstep(lo, hi, v):
    f = np.clip((np.asarray(v, float) - lo) / (hi - lo), 0, 1)
    return f * f * (3 - 2 * f)


def front_owns(facing):
    """how much of the features (brows, eyes, nose, lips) the frontal close-up owns, by how well it faces the surface.

    It owns them so that no side close-up pastes a second eye or mouth. Owning them wherever it saw them at all (facing
    above 0.2) also meant on the side of the face, seen nearly edge-on: its eye and its smile were stretched across the
    cheek and seen from the side (Gemini avatar_001 v135, 90 and 270 deg; the person: 「側臉把正面的臉包上去」). Facing
    below 0.5 (60 deg round) the side close-ups paint, as everywhere else."""
    return smoothstep(FRONT_OWNS[0], FRONT_OWNS[1], facing)


def level_share(level_best, on_head=0.0):
    """the share (0-1) of the final colour that the level ring and the close-ups have against the tilted views.
    level_best: the best facing (cos, 0 if hidden) of any level photo; on_head: 1 where the close-ups paint"""
    s = smoothstep(LEVEL_SEES[0], LEVEL_SEES[1], level_best)
    return 1 - (1 - s) * (1 - np.asarray(on_head, float))


def arm_shadow(marks, radius_cells):
    """where a photo's own arm may lie: the cells the model's arm covers in this view (a boolean grid), grown by
    radius_cells"""
    r = max(1, int(round(radius_cells)))
    return cv2.dilate(np.asarray(marks, np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0


def ear_zone(points, ear_z, chin, brow, sx):
    """1 on and round the ear on side sx (+1 her left), fading out over the hair and the cheek: ear_z where the ears are front to
    back, chin and brow heights (m)"""
    return (smoothstep(ear_z - 0.080, ear_z - 0.035, points[:, 2]) * (1 - smoothstep(ear_z + 0.015, ear_z + 0.040, points[:, 2]))
            * smoothstep(chin, chin + 0.035, points[:, 1]) * (1 - smoothstep(brow, brow + 0.045, points[:, 1]))
            * smoothstep(0.035, 0.045, sx * points[:, 0])) ** 3


def from_near(points, seen, colour, k=48, most=60000):
    """the colour at each of points, from the k nearest of the seen points, the nearer the more: smooth, where the 6 mm
    grid of the fill leaves squares"""
    from scipy.spatial import cKDTree
    step = max(1, len(seen) // most); seen, colour = seen[::step], colour[::step]
    k = min(k, len(seen))
    d, i = cKDTree(seen).query(points, k=k)
    d, i = d.reshape(len(points), k), i.reshape(len(points), k)
    w = 1 / (d + 0.003) ** 2
    return ((colour[i] * w[..., None]).sum(1) / w.sum(1)[:, None]).astype(np.float32)
