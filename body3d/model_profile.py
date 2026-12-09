"""the model's profile tuned to the two side head close-ups: the nose, mouth, chin and neck sliders move, the front of the face
is held. Run after model_face.py, on a rebuild made with the model to be tuned (how to tune: docs/Model-Tuning.md).
usage: python body3d/model_profile.py WORK OUT.json [--lock MODEL_LOCK.json] [--id NAME] [--front 1] [--hold lip-up-vol,philtrum]
                                      [--cap 0.7] [--trust 3] [--rounds 8]
WORK: the rebuild's work folder (mh_prep.npz, cams33.json, face_lm33.npy, mask_head_090deg.png, mask_head_270deg.png).
Writes OUT.json (the whole model, for run_all.py --model), OUT_face.json (what moved, {'id', 'targets'}, to add to an order's
`face`) and OUT.jpg (grey: the model before and after, green: the photos' line)"""
import argparse, json, os, sys
_HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(_HERE, 'steps'), _HERE]
import numpy as np
from face_sliders import S

NAMES = ['nose-depth', 'nose-z', 'nose-point', 'nose-base', 'nose-hump', 'nose-curve', 'nose-greek', 'nose-v', 'nose-vol',
         'mouth-depth', 'mouth-z', 'lip-up-vol', 'lip-lo-vol', 'philtrum', 'chin-prom', 'chin-prog', 'chin-jaw', 'chin-h',
         'neck-z', 'neck-depth', 'neck-y', 'neck-double', 'fore-z', 'brow-z', 'head-z']
HOLD = ('lip-up-vol', 'lip-lo-vol', 'philtrum', 'fore-z')      # left as model_face.py set them: the first run without this flattened them
VIEWS = ('head_090deg', 'head_270deg')
K = 2                                                          # the close-ups are compared at this many times their size
EPS = 1e-6
STOP = {'neck-double': (-1, 0), 'head-z': (0, EPS)}             # no double chin; the hair sits on the skull


def pairs(k):
    """the slider's targets: [(of +, of -)], one for each side of the face where it has two"""
    up, down, both = S[k]
    return [(up.replace('{s}', s), down.replace('{s}', s)) for s in (('l', 'r') if both else ('',))]


def current(targets, k):
    """where a model's slider stands, -1..1"""
    up, down = pairs(k)[0]
    return targets.get(up, 0) - targets.get(down, 0)


def limits(targets, names=NAMES, hold=HOLD, cap=0.7, stop=STOP):
    """(lo, hi): how far each slider may move from where it stands"""
    unknown = [h for h in hold if h not in names]
    if unknown:
        raise SystemExit('沒有這個拉桿：' + '、'.join(unknown) + '。可以固定的：' + '、'.join(names))
    now = np.array([current(targets, k) for k in names]); lo = np.maximum(-1 - now, -cap); hi = np.minimum(1 - now, cap)
    stop = dict({h: (0, EPS) for h in hold}, **stop)
    for k, (a, b) in stop.items():
        j = names.index(k); lo[j] = max(lo[j], a); hi[j] = max(min(hi[j], b), lo[j] + EPS)
    return lo, hi


def moved(targets, weights):
    """the model's targets with its sliders moved by {slider: how far}; under 0.01 is left alone"""
    t = dict(targets)
    for k, v in weights.items():
        if abs(v) < 0.01:
            continue
        for up, down in pairs(k):
            z = round(t.pop(up, 0) - t.pop(down, 0) + float(v), 3)
            if z > 0: t[up] = z
            elif z < 0: t[down] = -z
    return t


class Profile:
    """a rebuild's head as its side cameras see it, beside the side photos' outlines"""

    def __init__(self, work):
        import cv2, camera, model_build
        at = lambda n: os.path.join(work, n)
        need = ['mh_prep.npz', 'cams33.json', 'face_lm33.npy'] + [f'mask_{n}.png' for n in VIEWS]
        lack = [n for n in need if not os.path.exists(at(n))]
        if lack:
            raise SystemExit(f'{work} 缺：' + '、'.join(lack) + '（要給一次重建的 work 資料夾）')
        self.fr = model_build._Frame(at('mh_prep.npz'), 1024); fd = np.load(os.path.join(_HERE, 'data', 'mh_face.npz')); self.fd = fd
        cams = json.load(open(at('cams33.json'))); c0 = cams['head_000deg']; lm = np.load(at('face_lm33.npy'))
        px = np.c_[(lm[:, 0] - c0['cu']) / c0['s'], (c0['cv'] - lm[:, 1]) / c0['s']]           # her face's points, metres
        V = self.fr.mesh({}, {}); L = self.landmarks(V); self.mx, self.my = L[:, :2].mean(0), px.mean(0)
        self.scale = float(np.sqrt(((px - self.my) ** 2).sum() / ((L[:, :2] - self.mx) ** 2).sum()))
        prep = np.load(at('mh_prep.npz')); face = prep['body'] & (V[:, 1] > L[152, 1] - 0.07)
        self.faces = prep['faces'][face[prep['faces']].all(1)]
        self.start = self.landmarks(self.place(V)); self.held = np.unique(np.r_[fd['lips'], fd['nose'], fd['oval']]); self.views = {}
        for n in VIEWS:
            c = cams[n]; ph = cv2.resize(cv2.imread(at(f'mask_{n}.png'), 0), (1024 * K, 1024 * K), interpolation=cv2.INTER_CUBIC) > 127
            col, row = camera.project(self.start[[1, 10, 152]], c)                            # the nose's tip, the forehead, the chin
            back, _ = camera.project(np.array([[self.my[0], self.start[1, 1], -0.10]]), c); d = 1 if col[0] > back[0] else -1
            cs, _ = cv2.findContours(ph.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); P = max(cs, key=len)[:, 0].astype(float) / K; s = c['s']
            keep = (P[:, 1] > row[1] + .02 * s) & (P[:, 1] < row[2] + .012 * s) & (d * (P[:, 0] - col[0]) > -.075 * s)
            self.views[n] = dict(c=c, P=P[keep][::2], shift=np.zeros(2))

    def landmarks(self, V):
        return (V[self.fd['tri']] * self.fd['w'][..., None]).sum(1)

    def place(self, V):
        return self.scale * (V - [self.mx[0], self.mx[1], 0]) + [self.my[0], self.my[1], 0]

    def mesh(self, x):
        return self.place(self.fr.mesh(dict(zip(NAMES, x)), S))

    def field(self, W, c):
        """(how many mm inside the model's side view each pixel is, the view)"""
        import cv2, camera
        u, v = camera.project(W, c); m = np.zeros((1024 * K, 1024 * K), np.uint8); P = np.c_[u, v] * K * 16
        for t in P[self.faces].round().astype(np.int32):
            cv2.fillConvexPoly(m, t, 255, shift=4)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        return (cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(255 - m, cv2.DIST_L2, 5)) / K / c['s'] * 1000, m

    @staticmethod
    def at(f, P):
        import cv2
        return cv2.remap(f.astype(np.float32), np.float32(P[:, 0] * K)[:, None], np.float32(P[:, 1] * K)[:, None], cv2.INTER_LINEAR)[:, 0]

    def align(self, f, v):
        """slide the photo's line onto the model's: what is fitted is its shape, not where the head was drawn"""
        for _ in range(15):
            P = v['P'] + v['shift']; r = np.clip(self.at(f, P), -8, 8); w = 1 / (1 + np.abs(r) / 1.5)
            A = np.c_[(self.at(f, P + [1, 0]) - self.at(f, P - [1, 0])) / 2, (self.at(f, P + [0, 1]) - self.at(f, P - [0, 1])) / 2]
            v['shift'] = v['shift'] - np.linalg.lstsq(A * w[:, None], r * w, rcond=None)[0]

    def off(self, x, front, align=False):
        """(the residuals, mm off along each side's line, mm each front landmark moved)"""
        W = self.mesh(x); rs = []
        for v in self.views.values():
            f, _ = self.field(W, v['c'])
            if align: self.align(f, v)
            rs.append(np.clip(self.at(f, v['P'] + v['shift']), -9, 9))
        l = 1000 * (self.landmarks(W) - self.start)[self.held, :2]
        return np.concatenate([r / np.sqrt(len(r)) * np.sqrt(300) for r in rs] + [front * np.clip(l, -9, 9).ravel()]), rs, l

    def picture(self, x, path):
        import cv2
        rows = []
        for label, w in (('before', x * 0), ('after', x)):
            W = self.mesh(w); row = []
            for v in self.views.values():
                f, m = self.field(W, v['c']); self.align(f, v); im = np.full(m.shape + (3,), 255, np.uint8); im[m > 0] = (235, 215, 215)
                q = ((v['P'] + v['shift']) * K).astype(int)
                for p in q: cv2.circle(im, tuple(int(z) for z in p), 2, (0, 140, 0), -1)
                x0, x1 = max(0, q[:, 0].min() - 60), q[:, 0].max() + 60; t = im[max(0, q[:, 1].min() - 20):q[:, 1].max() + 20, x0:x1]
                row.append(cv2.resize(t, (420, round(420 * t.shape[0] / t.shape[1]))))
            h = min(t.shape[0] for t in row); row = [t[:h] for t in row]
            row = np.hstack(row); cv2.putText(row, label, (10, 30), 0, 1, (0, 0, 200), 2); rows.append(row)
        cv2.imwrite(path, np.vstack(rows))


def fit(work, targets, front=1.0, hold=HOLD, cap=0.7, trust=3.0, rounds=8, say=print):
    """{slider: how far to move it}, and the Profile it was found on. `targets`: those of the model the rebuild was made with"""
    from scipy.optimize import lsq_linear
    p = Profile(work); lo, hi = limits(targets, hold=hold, cap=cap); n = len(NAMES); x = np.zeros(n)
    def report(tag, rs, l):
        d = np.hypot(*l.T)
        say(tag, ' '.join(f'{k[5:8]}: {np.abs(r).mean():.2f} mm (worst tenth {np.percentile(np.abs(r), 90):.2f})' for k, r in zip(p.views, rs)),
            f'| the front moved {d.mean():.2f} mm (most {d.max():.2f})')
    for i in range(rounds):
        r, rs, l = p.off(x, front, align=True); report(f'round {i}', rs, l); J = np.zeros((len(r), n))
        for j in range(n):
            a, b = x.copy(), x.copy(); a[j] += .15; b[j] -= .15; J[:, j] = (p.off(a, front)[0] - p.off(b, front)[0]) / .3
        q = lsq_linear(np.vstack([J, trust * np.eye(n)]), np.r_[J @ x - r, np.zeros(n)], bounds=(lo, hi)).x
        x = x + np.clip(q - x, -.2, .2)
    _, rs, l = p.off(x, front, align=True); report('end', rs, l)
    return dict(zip(NAMES, x)), p


def main(argv=None):
    ap = argparse.ArgumentParser(description='照兩張側面頭部放大圖調模型的側臉（docs/Model-Tuning.md）')
    ap.add_argument('work', help='一次重建的 work 資料夾'); ap.add_argument('out', help='寫出的模型（.json）')
    ap.add_argument('--lock', help='起點的模型；預設是那次重建用的（work/mh_model.json）')
    ap.add_argument('--id', default='profile', help='這張臉的名字')
    ap.add_argument('--front', type=float, default=1.0, help='正面多不能動：越大越不動（預設 1）')
    ap.add_argument('--hold', default=','.join(HOLD), help='不准動的拉桿，逗號分開；空字串是全部都可以動')
    ap.add_argument('--cap', type=float, default=0.7, help='每根拉桿最多動多少（預設 0.7）')
    ap.add_argument('--trust', type=float, default=3.0, help='越大越保守（預設 3）')
    ap.add_argument('--rounds', type=int, default=8)
    a = ap.parse_args(argv); lock = start(ap, a)
    w, p = fit(a.work, lock['targets'], a.front, [h for h in a.hold.split(',') if h], a.cap, a.trust, a.rounds, say=lambda *x: print(*x, flush=True))
    w = finish(a, lock, w); p.picture(np.array([w.get(k, 0.0) for k in NAMES]), a.out[:-len('.json')] + '.jpg')
    return 0


def start(ap, a):
    """the model to tune, checked to be the one the rebuild was made with"""
    if not a.out.endswith('.json'):
        ap.error('OUT 要是 .json')
    used = os.path.join(a.work, 'mh_model.json'); lock = json.load(open(a.lock or used, encoding='utf-8')); lock = lock.get('model_lock', lock)
    if a.lock and os.path.exists(used) and json.load(open(used, encoding='utf-8')).get('targets') != lock['targets']:
        ap.error(f'{a.lock} 不是那次重建用的模型（{used}）：先用 run_all.py --model {a.lock} 重建，再調')
    return lock


def finish(a, lock, w):
    """OUT.json and OUT_face.json written; what moved"""
    w = {k: v for k, v in w.items() if abs(v) >= 0.01}
    print('moved: ' + ', '.join(f'{k} {v:+.2f} -> {current(lock["targets"], k) + v:+.2f}' for k, v in sorted(w.items(), key=lambda kv: -abs(kv[1]))))
    stem = a.out[:-len('.json')]
    json.dump(dict(lock, targets=moved(lock['targets'], w), face=a.id), open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(dict(id=a.id, targets=moved({}, w)), open(stem + '_face.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return w


if __name__ == '__main__':
    sys.exit(main())
