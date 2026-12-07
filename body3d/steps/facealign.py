"""One close-up out of place (2.66.122): the base a diagonal close-up was drawn on can stand to the side of the model
(guides.fit_head lays it on the full-body photo's head, bun and all): Gemini avatar_001 head_315deg 30 px (14 mm), the
eyes, the nose and the mouth all the same way. The features of the front close-up on the mesh say where they belong in
the diagonals; a close-up whose features are all off by the same amount is moved by it (the person, 2026-12-06: the
model does not move, each picture is moved). Wholly or not at all: features that are off each in its own way are drawn so.
    python facealign.py WORK_DIR"""
import json, os, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
LEAST, MOST = 10.0, 50.0       # px at 1024: a smaller move is the measure's own error, a larger one another fault
SAME = 8.0                     # px: how far a feature may be off the move of all


def move(points, targets, size=1024):
    """(dx, dy) to move the picture's camera by, or None"""
    if len(points) < 8:
        return None
    k = size / 1024; d = np.asarray(targets) - np.asarray(points); m = np.median(d, 0)
    if not LEAST * k <= np.linalg.norm(m) <= MOST * k or np.median(np.linalg.norm(d - m, axis=1)) > SAME * k:
        return None
    return m


def main(work):
    import check_turnaround as ct
    work = Path(work); cams = json.loads((work / 'cams33.json').read_text()); changed = False
    try:
        front = np.load(work / 'face_lm33.npy')[:, :2]
        with np.load(work / 'uvmesh.npz') as m:
            tri = m['pos'][m['tri']]
        tri = tri[(tri[:, :, 1] >= 1.36).any(1)]
        for a in ('045', '315'):
            n = f'head_{a}deg'; p = work / f'face_lm33_{a}.npy'
            if not p.is_file() or n not in cams or cams[n].get('D'):
                continue
            s = ct.landmark_correspondences(tri, cams[ct.FRONT], cams[n], front, np.load(p)[:, :2])
            g = [v for v in ct.group_landmark_samples(s).values() if len(v[0])]
            if not g:
                continue
            d = move(np.vstack([v[0] for v in g]), np.vstack([v[1] for v in g]))
            if d is not None:
                cams[n]['cu'] += float(d[0]); cams[n]['cv'] += float(d[1]); changed = True
                print('%s: the whole picture is off by (%+.1f, %+.1f) px, moved' % (n, *d), flush=True)
    except (OSError, KeyError, IndexError, ValueError) as e:
        print('facealign: left as it is:', e); return
    if changed:
        (work / 'cams33.json').write_text(json.dumps(cams, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
