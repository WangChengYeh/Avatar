"""Where the ring of head close-ups stands, by the face (headreg33): a close-up and the full-body photo of the same angle
are both orthographic and level, so the same point of the face is (cu + s x, cv - s y) in both, whatever its depth."""
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
PAIRS = {'head_000deg': '01_000deg_front', 'head_045deg': '02_045deg_front_left', 'head_315deg': '08_315deg_front_right'}
FACE = [33, 133, 362, 263, 1, 4, 61, 291, 13, 14, 152, 10]      # eye corners, nose, mouth, chin, forehead
AGREE = 12.0         # px at 1024: views further apart than this in height do not say where the ring is
MOST = 0.05          # of the frame: a larger move is not a misfit of the ring but something else


def shift(close, full, ch, cb):
    """(dx, dy) px of the close-up that puts its landmarks on the full-body photo's (n x 2 each)"""
    z = ch['s'] / cb['s']
    return np.median(close - ([ch['cu'], ch['cv']] + z * (full - [cb['cu'], cb['cv']])), 0)


def pooled(d, size):
    """one (dx, dy) for the ring out of the views', or None when they do not agree"""
    if len(d) < 2:
        return None
    d = np.array(d); k = size / 1024; m = np.median(d, 0)
    if np.ptp(d[:, 1]) > AGREE * k or np.abs(m).max() > MOST * size:
        return None
    return m


def offset(photos, cams):
    """(dx, dy) px to move the ring of close-ups by, or None"""
    import check_turnaround as ct
    out, size = [], 1024
    for head, body in PAIRS.items():
        a, b = (cv2.imread(os.path.join(photos, n + '.jpg')) for n in (head, body))
        if a is None or b is None or head not in cams or body not in cams or cams[body].get('D'):
            continue
        size = a.shape[0]; cb = cams[body]; r = 0.24 * cb['s']
        y0, y1 = (int(max(0, cb['cv'] - cb['s'] * h)) for h in (1.80, 1.32)); x0, x1 = int(max(0, cb['cu'] - r)), int(cb['cu'] + r)
        La, Lb = ct.detect_face_landmarks(a), ct.detect_face_landmarks(cv2.resize(b[y0:y1, x0:x1], None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC))
        if any(L is None or isinstance(L, str) for L in (La, Lb)):
            continue
        out.append(shift(La[FACE], Lb[FACE] / 4 + [x0, y0], cams[head], cb))
    m = pooled(out, size)
    print('head ring by the face: ' + ', '.join('(%+.1f, %+.1f)' % tuple(v) for v in out) + (' px' if m is not None else ' px: they do not agree, left'), flush=True)
    return m
