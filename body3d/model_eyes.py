"""the model's eyes tuned to the head close-ups: where they are, how large, how open, the corners, the fold of the lid. Front: the
two rings of each eye (the lid's edge, the fold round it) where MediaPipe sees them in her photo; 45 and 315 deg: how far back
they lie. Everything else on the face is left as it is. Run after model_face.py and model_profile.py, on a rebuild made with
the model to be tuned (how to tune: docs/Model-Tuning.md).
usage: python body3d/model_eyes.py WORK OUT.json [--lock MODEL_LOCK.json] [--id NAME] [--depth 1] [--hold eye-fold,…] [--cap 0.6] [--trust 2] [--rounds 6]
Writes OUT.json (the whole model, for run_all.py --model), OUT_face.json (what moved) and OUT.jpg (green: the photo, red: the model, before and after)"""
import argparse, json, os, sys
_HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(_HERE, 'steps'), _HERE]
import numpy as np
from face_marks import EYES, mirrors
from face_sliders import S

NAMES = ['eye-x', 'eye-y', 'eye-scale', 'eye-push1', 'eye-push2', 'eye-corner-out', 'eye-corner-in', 'eye-open-in', 'eye-open-mid',
         'eye-open-out', 'eye-fold', 'eye-fold-angle', 'eye-fold-full', 'eye-epicanthus']
HOLD = ()
ROUND_R = [130, 247, 30, 29, 27, 28, 56, 190, 243, 112, 26, 22, 23, 24, 110, 25]      # MediaPipe's ring outside the lid's edge
RINGS = [EYES[0], EYES[1], ROUND_R, [int(i) for i in mirrors()[ROUND_R]]]
STILL = [1, 4, 5, 6, 8, 9, 168, 195, 197]                                            # the nose and between the brows
NEAR = {'head_045deg': [334, 296, 336, 300, 280, 425, 266, 278, 327], 'head_315deg': [105, 66, 107, 70, 50, 205, 36, 48, 98]}     # the brow and the cheek on the near side
VIEWS = {'head_045deg': 'face_lm33_045.npy', 'head_315deg': 'face_lm33_315.npy'}


class Eyes:
    """a rebuild's face landmarks on the model, beside the photos'"""

    def __init__(self, work, depth=1.0):
        import camera
        import model_profile as mp
        self.p = p = mp.Profile(work); self.depth = depth; cams = json.load(open(os.path.join(work, 'cams33.json')))
        c0 = cams['head_000deg']; self.c0 = c0; lm = np.load(os.path.join(work, 'face_lm33.npy')); self.lm = lm[:468, :2].astype(float)
        self.px = np.c_[(self.lm[:, 0] - c0['cu']) / c0['s'], (c0['cv'] - self.lm[:, 1]) / c0['s']]; L = self.marks(np.zeros(len(NAMES))); self.views = {}
        for n, f in VIEWS.items():
            f = os.path.join(work, f)
            if not os.path.exists(f):
                continue
            q = np.load(f)[:, :2].astype(float); idx = STILL + NEAR[n]; best = None; P = np.c_[self.px, L[:, 2]]
            for d in np.arange(-8, 8.01, .5):                         # a drawn "45 deg" is not exactly 45: the turn and the place that put the nose, brow and cheek on
                c = dict(cams[n], phi=cams[n]['phi'] + d); c.pop('D', None); u, r = camera.project(P, c); e = np.c_[q[:, 0] - u, q[:, 1] - r]; t = np.median(e[idx], 0); m = np.abs(e[idx] - t).mean()
                if best is None or m < best[0]: best = (m, d, dict(c, cu=c['cu'] + t[0], cv=c['cv'] + t[1]))
            self.views[n] = dict(cam=best[2], turn=float(best[1]), left=best[0] / c['s'] * 1000, want=q)

    def marks(self, x):
        return self.p.landmarks(self.p.place(self.p.fr.mesh(dict(zip(NAMES, x)), S)))

    def off(self, x):
        """(the residuals, {view: mm off at the lids})"""
        import camera
        L = self.marks(x); out, said = [], {}
        for k, ring in enumerate(RINGS):
            e = 1000 * (L[ring, :2] - self.px[ring]); out.append((1.0 if k < 2 else 0.4) * e.ravel())
            if k < 2: said.setdefault('000', []).append(np.hypot(*e.T))
        P = np.c_[self.px, L[:, 2]]                                    # the rebuild puts them where the front photo has them (headfuse): what is left is the depth
        for n, v in self.views.items():
            u, r = camera.project(P, v['cam']); e = np.c_[u - v['want'][:, 0], r - v['want'][:, 1]] / v['cam']['s'] * 1000
            for k in (0, 1):
                near = (k == 1) == (n == 'head_045deg'); out.append((self.depth if near else .5 * self.depth) * np.clip(e[RINGS[k], 0], -6, 6)); said.setdefault(n[5:8], []).append(np.abs(e[RINGS[k], 0]))
        return np.concatenate(out), {k: float(np.concatenate(v).mean()) for k, v in said.items()}

    def picture(self, xs, photo, path):
        """the two eyes of the front close-up: the photo's rings green, the model's red, one picture for each of xs = {name: x}"""
        import cv2
        im = cv2.imread(photo) if photo else None; im = np.full((1024, 1024, 3), 255, np.uint8) if im is None else cv2.resize(im, (1024, 1024)); K = 4; rows = []
        a = self.lm[np.ravel(EYES)]; x0, x1, y0, y1 = int(a[:, 0].min() - 25), int(a[:, 0].max() + 25), int(a[:, 1].min() - 35), int(a[:, 1].max() + 35)
        for name, x in xs.items():
            t = cv2.resize(im[y0:y1, x0:x1], None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC); L = self.marks(x); P = np.c_[L[:, 0] * self.c0['s'] + self.c0['cu'], self.c0['cv'] - L[:, 1] * self.c0['s']]
            for ring in EYES:
                for q, colour in ((self.lm, (0, 160, 0)), (P, (0, 0, 225))): cv2.polylines(t, [((q[ring] - [x0, y0]) * K).round().astype(np.int32)], True, colour, 2, cv2.LINE_AA)
            cv2.putText(t, name, (10, 34), 0, 1, (0, 0, 0), 2); rows.append(t)
        cv2.imwrite(path, np.vstack(rows))


def fit(work, targets, hold=HOLD, depth=1.0, cap=0.6, trust=2.0, rounds=6, say=print):
    """({slider: how far to move it}, the Eyes it was found on)"""
    from scipy.optimize import lsq_linear
    import model_profile as mp
    e = Eyes(work, depth); lo, hi = mp.limits(targets, NAMES, hold, cap, stop={}); n = len(NAMES); x = np.zeros(n)
    for k, v in e.views.items(): say(f'{k}: turned {v["turn"]:+.1f} deg from its name; nose, brow and cheek {v["left"]:.1f} mm off')
    tell = lambda t, s: say(t, ' '.join(f'{k}: {v:.2f} mm' for k, v in s.items()))
    for i in range(rounds):
        r, s = e.off(x); tell(f'round {i}', s); J = np.zeros((len(r), n))
        for j in range(n):
            a, b = x.copy(), x.copy(); a[j] += .1; b[j] -= .1; J[:, j] = (e.off(a)[0] - e.off(b)[0]) / .2
        q = lsq_linear(np.vstack([J, trust * np.eye(n)]), np.r_[J @ x - r, np.zeros(n)], bounds=(lo, hi)).x; x = x + np.clip(q - x, -.25, .25)
    tell('end', e.off(x)[1])
    return dict(zip(NAMES, x)), e


def main(argv=None):
    import model_profile as mp
    ap = argparse.ArgumentParser(description='照頭部放大圖調模型的眼睛（docs/Model-Tuning.md）')
    ap.add_argument('work', help='一次重建的 work 資料夾'); ap.add_argument('out', help='寫出的模型（.json）'); ap.add_argument('--lock', help='起點的模型；預設是那次重建用的')
    ap.add_argument('--id', default='eyes', help='這張臉的名字'); ap.add_argument('--depth', type=float, default=1.0, help='45° 的深淺多重要（預設 1，0 是只看正面）')
    ap.add_argument('--hold', default='', help='不准動的拉桿，逗號分開'); ap.add_argument('--cap', type=float, default=0.6, help='每根拉桿最多動多少（預設 0.6）')
    ap.add_argument('--trust', type=float, default=2.0, help='越大越保守（預設 2）'); ap.add_argument('--rounds', type=int, default=6); ap.add_argument('--photo', help='正面頭部放大圖，畫對照圖用')
    a = ap.parse_args(argv); lock = mp.start(ap, a)
    w, e = fit(a.work, lock['targets'], [h for h in a.hold.split(',') if h], a.depth, a.cap, a.trust, a.rounds, say=lambda *x: print(*x, flush=True))
    w = mp.finish(a, lock, w); e.picture({'before': np.zeros(len(NAMES)), 'after': np.array([w.get(k, 0.0) for k in NAMES])}, a.photo, a.out[:-len('.json')] + '.jpg')
    return 0


if __name__ == '__main__':
    sys.exit(main())
