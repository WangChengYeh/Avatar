#!/usr/bin/env python3
"""model_build.py — the model a figure is drawn on, chosen by its build (the user, 2026-11-29: every figure first
picks the build of its model: cup size, weight, height; then the model picture is made. Default: F cup, 45 kg, 165 cm)

    python body3d/model_build.py --cup F --kg 45 --cm 165 OUT_DIR     # search the template's settings, write the model
    python body3d/model_build.py --lock model_lock.json [--glb RESULT.glb]   # what a figure's model measures: its cup and girths
    python body3d/model_build.py --measure body3d/data/mh_template.npz

The model is the MakeHuman template of stage 3 (steps/mh_prep.py), in the T-pose with the arms straight out and the
legs straight down. MakeHuman has no kilograms or cup letters: it has sliders from 0 to 1 (weight, muscle, cupsize).
So the sliders are searched until the body that comes out measures what was asked:
  weight  = the volume of the body at the asked height x 1.01 kg per litre
  cup     = the volume of one breast: half of what the body gains over the same body with the cup slider at 0.
            A 130 ml, B 200, C 290, D 400, E 510, F 640, G 800 (the usual volumes for an underbust near 65 cm)
A tape (bust girth minus underbust girth) does not work on this body: with the cup slider at 0 the two girths already
differ by 16 cm (the rib cage widens upwards and the arms are raised), and a model that taped as an F had a smaller
bust than the standard one. The volume is what is seen.
The model of the default build is in the repository (data/mh_template.npz, data/mh_model.build); another build needs
Blender with MPFB, as stage 3 does.
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CUPS = {'A': 130.0, 'B': 200.0, 'C': 290.0, 'D': 400.0, 'E': 510.0, 'F': 640.0, 'G': 800.0}      # ml, one breast
DEFAULT = dict(cup='F', kg=45.0, cm=165.0)
DENSITY = 1.01                                   # kg per litre
FIXED = dict(gender=0.0, age=0.5, muscle=0.5, proportions=0.6, height=0.5, firmness=0.5)
MACRO_LINE = "macro.update(gender=0.0, age=0.5, muscle=0.5, weight=0.45, proportions=0.6, height=0.5, cupsize=0.5, firmness=0.5)"
BAKE_LINE = "TargetService.bake_targets(h)\n"
FAR = 1000.0                                     # m: a target this far away gives a limb its direction and nothing else


def in_blender():
    """inside Blender: steps/mh_prep.py as it is, with the sliders of this build instead of its own"""
    work = sys.argv[sys.argv.index('--') + 1]
    sliders = json.load(open(os.path.join(work, 'sliders.json')))
    path = os.path.join(HERE, 'steps', 'mh_prep.py'); src = open(path, encoding='utf-8').read()
    assert MACRO_LINE in src, 'steps/mh_prep.py no longer sets its sliders on the line model_build.py replaces'
    src = src.replace(MACRO_LINE, 'macro.update(**%r)' % (dict(FIXED, **sliders),))
    extra = os.path.join(work, 'targets.json')         # the targets a model fitted to a front photo carries (fit)
    if os.path.exists(extra):
        assert BAKE_LINE in src, 'steps/mh_prep.py no longer bakes its targets on the line model_build.py extends'
        load = ''.join('TargetService.load_target(h, TargetService.target_full_path(%r), weight=%r, name=%r)\n'
                       % (os.path.basename(n), float(w), os.path.basename(n)) for n, w in sorted(json.load(open(extra)).items()))
        src = src.replace(BAKE_LINE, load + BAKE_LINE, 1)
    sys.path.insert(0, os.path.join(HERE, 'steps'))
    exec(compile(src, path, 'exec'), {'__name__': '__main__', '__file__': path})


def blender():
    import shutil
    return os.environ.get('BLENDER') or shutil.which('blender') or '/opt/homebrew/bin/blender'


def make(sliders, work, cm=165.0, targets=None):
    """the template with these sliders, T-posed (arms straight out, legs straight down): the path of its .npz.
    targets: {'eyes/l-eye-trans-up': weight, ...}, the template library's own adjustments, laid over the sliders"""
    os.makedirs(work, exist_ok=True); h = cm / 100
    extra = os.path.join(work, 'targets.json')
    if targets:
        json.dump(targets, open(extra, 'w'))
    elif os.path.exists(extra):
        os.remove(extra)
    T = {'height': h}
    for side, sx in (('Left', 1), ('Right', -1)):
        T[side] = {'wrist': [sx * FAR, 0.82 * h, 0.0], 'knee': [sx * 0.09 * h, -FAR, 0.0], 'ankle': [sx * 0.09 * h, -FAR, 0.0]}
    json.dump(T, open(os.path.join(work, 'mh_targets.json'), 'w'))
    json.dump(sliders, open(os.path.join(work, 'sliders.json'), 'w'))
    r = subprocess.run([blender(), '-b', '--python', os.path.abspath(__file__), '--', work], capture_output=True, text=True)
    out = os.path.join(work, 'mh_prep.npz')
    if r.returncode or not os.path.exists(out):
        raise RuntimeError('Blender did not write the model:\n' + (r.stdout + r.stderr)[-1500:])
    return out


def body(npz, cm=165.0):
    """(vertices in metres: x her left, y up, z front; triangles) of the T-posed body at this height"""
    d = np.load(npz); f4, n = d['faces'], d['nfv']
    F = np.vstack([f4[n == 3][:, :3], f4[n == 4][:, [0, 1, 2]], f4[n == 4][:, [0, 2, 3]]])
    F = F[d['body'][F].all(1)]; p = d['posed'].astype(float); V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]
    used = np.unique(F); V = V - [0, V[used, 1].min(), 0]
    return V * (cm / 100) / np.ptp(V[used, 1]), F


def cut(V, F, y, reach=0.17):
    """the points where the plane at height y (m) cuts the trunk (x, z); an arm, further out than `reach`, is left out"""
    a, b = V[F[:, [0, 1, 2]]], V[F[:, [1, 2, 0]]]
    cross = (a[..., 1] - y) * (b[..., 1] - y) < 0
    t = ((y - a[..., 1]) / (b[..., 1] - a[..., 1] + 1e-12))[..., None]
    pts = (a + t * (b - a))[cross][:, [0, 2]]
    return pts[np.abs(pts[:, 0]) < reach]


def girth(V, F, y, reach=0.17):
    """a tape round the trunk at height y (m): the perimeter of the convex outline of the cut there, cm"""
    import cv2
    pts = cut(V, F, y, reach)
    return float(cv2.arcLength(cv2.convexHull((pts * 1000).astype(np.float32)), True) / 10) if len(pts) >= 8 else 0.0


def measure(npz, cm=165.0):
    """{'kg', 'litres', 'bust_cm', 'underbust_cm', 'waist_cm', 'hip_cm'} of a model (its cup: measure_build). The bust is taped where
    the chest stands furthest forward; the widest girth of the upper trunk is under the arms, not at the bust"""
    V, F = body(npz, cm); m = tape(V, F, cm)
    tri = V[F]; litres = abs(float(np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()) / 6) * 1000
    return dict(kg=round(litres * DENSITY, 2), litres=litres, **m)


def tape(V, F, cm=165.0):
    """the girths of a body standing on y = 0, arms out (cm)"""
    h = cm / 100
    ys = np.arange(0.66, 0.765, 0.004) * h
    front = [cut(V, F, y)[:, 1].max() if len(cut(V, F, y)) else -9 for y in ys]; yb = float(ys[int(np.argmax(front))])
    # the underbust tape lies in the fold under the breast: where the front of the trunk is furthest back, a little
    # under the bust (a fixed distance under it sat on the breast itself when that was large and low)
    lower = np.arange(yb - 0.10 * h, yb - 0.02 * h, 0.004 * h)
    yu = float(lower[int(np.argmin([cut(V, F, y)[:, 1].max() if len(cut(V, F, y)) else 9 for y in lower]))])
    bust, under = girth(V, F, yb), girth(V, F, yu)
    waist = min(girth(V, F, y) for y in np.arange(0.58, 0.66, 0.004) * h)
    hip = max(girth(V, F, y) for y in np.arange(0.47, 0.56, 0.004) * h)
    return dict(bust_cm=round(bust, 1), underbust_cm=round(under, 1), waist_cm=round(waist, 1), hip_cm=round(hip, 1))


def cup_of(ml, under):
    """'80C': the size of a breast of this volume over this underbust (cm). CUPS are a 65 band's; each band up, the same volume is
    one letter down"""
    band = int(round(under / 5) * 5); names = sorted(CUPS); i = min(range(len(names)), key=lambda k: abs(CUPS[names[k]] - ml)) - (band - 65) // 5
    return f"{band}{names[min(i, len(names) - 1)] if i >= 0 else 'AA'}"


def measured(lock, work, cm=165.0, glb=None, npz=None):
    """what a locked or fitted model measures, nothing of it written by hand (the person, 2026-12-09: 「身材是什麼罩杯要用程式量，就不用直接
    寫」): the breast's volume on the model (with and without the cup slider, its targets kept), the girths on the finished model when given"""
    lock = lock.get('model_lock', lock); sliders, targets = lock['sliders'], lock.get('targets') or {}
    m = measure(npz or make(sliders, os.path.join(work, 'try'), cm, targets), cm); flat = measure(make(dict(sliders, cupsize=0.0), os.path.join(work, 'flat'), cm, targets), cm)
    ml = 1000 * (m.pop('litres') - flat['litres']) / 2
    if glb:
        import part_compare
        V, F = part_compare.load_glb(glb)[:2]; V = np.asarray(V, float); m = dict(m, **tape(V - [0, V[:, 1].min(), 0], F, cm)); m.pop('kg')
    return dict(m, breast_ml=round(ml), cup=cup_of(ml, m['underbust_cm']))


def said(m):
    return f"{m['cup']}（程式量的：一邊約 {m['breast_ml']} 毫升），胸圍 {m['bust_cm']:.0f}、下胸圍 {m['underbust_cm']:.0f}、腰圍 {m['waist_cm']:.0f}、臀圍 {m['hip_cm']:.0f} 公分"


def measure_build(sliders, work, cm=165.0):
    """what the body with these sliders measures, its cup included: {'kg', 'breast_ml', 'cup', girths...}"""
    m = measure(make(sliders, os.path.join(work, 'try'), cm), cm)
    import shutil
    shutil.copy(os.path.join(work, 'try', 'mh_prep.npz'), os.path.join(work, 'last.npz'))
    flat = measure(make(dict(sliders, cupsize=0.0), os.path.join(work, 'flat'), cm), cm)
    ml = 1000 * (m['litres'] - flat['litres']) / 2
    m = dict(m, breast_ml=round(ml), cup=min(CUPS, key=lambda c: abs(CUPS[c] - ml))); m.pop('litres')
    return m


def bisect(f, want, lo=0.0, hi=1.0, n=9):
    """x in [lo, hi] where the rising f(x) is `want` (the nearer end when it is out of reach)"""
    for _ in range(n):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < want else (lo, mid)
    return (lo + hi) / 2


def search(cup='F', kg=45.0, cm=165.0, work='.', say=print):
    """the sliders whose body measures this build: (sliders, measured, the .npz). The cup slider is found for the
    breast's volume, then the weight slider for the kilograms (a larger bust weighs more: twice round); when the
    weight slider is at its end and the body is still too heavy or too light, the muscle slider is moved"""
    x = dict(weight=0.25, cupsize=0.6, muscle=0.5)
    for turn in range(3):
        x['cupsize'] = round(bisect(lambda c: measure_build(dict(x, cupsize=c), work, cm)['breast_ml'], CUPS[cup]), 4)
        x['weight'] = round(bisect(lambda w: measure(make(dict(x, weight=w), os.path.join(work, 'try'), cm), cm)['kg'], kg), 4)
        m = measure_build(x, work, cm); say(f'  {turn}: {x} -> {m["kg"]} kg, one breast {m["breast_ml"]} ml ({m["cup"]})')
        if abs(m['kg'] - kg) > 0.3 and x['weight'] in (0.0, 1.0) or abs(m['kg'] - kg) > 0.3 and (x['weight'] < 0.01 or x['weight'] > 0.99):
            x['muscle'] = round(bisect(lambda u: measure(make(dict(x, muscle=u), os.path.join(work, 'try'), cm), cm)['kg'], kg, 0.2, 0.8), 4)
            m = measure_build(x, work, cm); say(f'  {turn}: muscle -> {x} -> {m["kg"]} kg, one breast {m["breast_ml"]} ml ({m["cup"]})')
        if abs(m['kg'] - kg) <= 0.3 and abs(m['breast_ml'] - CUPS[cup]) <= 30:
            break
    return x, m, os.path.join(work, 'last.npz')


SHIPPED = os.path.join(HERE, 'data', 'mh_model.build')      # JSON; not named .json: run_all.code_hash reads every .json under body3d as code that makes results


def shipped():
    """the build of the model in the repository: {'build': {cup, kg, cm}, 'sliders', 'measured'}"""
    return json.load(open(SHIPPED, encoding='utf-8'))


def ensure(build=None, cache=None, say=print):
    """the model of a build: (the template .npz, its record). The default build is the one in the repository; another
    is made once with Blender and kept in `cache` (a folder of the avatar)"""
    have = shipped(); build = dict(DEFAULT, **(build or {})); build = dict(cup=str(build['cup']).upper(), kg=float(build['kg']), cm=float(build['cm']))
    if build == dict(cup=have['build']['cup'], kg=float(have['build']['kg']), cm=float(have['build']['cm'])):
        return os.path.join(HERE, 'data', 'mh_template.npz'), have
    if not cache:
        raise RuntimeError('this build is not the one in the repository and there is no folder to make it in')
    d = os.path.join(cache, f"{build['cup']}_{build['kg']:g}kg_{build['cm']:g}cm"); npz, rec = os.path.join(d, 'mh_template.npz'), os.path.join(d, 'model.json')
    if not (os.path.exists(npz) and os.path.exists(rec)):
        os.makedirs(d, exist_ok=True); say(f'making the model of {build} (Blender, a few minutes)')
        sliders, m, made = search(build['cup'], build['kg'], build['cm'], d, say=lambda *_: None)
        a = np.load(made); ref = np.load(os.path.join(HERE, 'data', 'mh_template.npz'))
        np.savez_compressed(npz, **{k: a[k].astype(ref[k].dtype) for k in ref.files})
        json.dump(dict(build=build, sliders=dict(FIXED, **sliders), measured=m), open(rec, 'w'), ensure_ascii=False, indent=1)
    return npz, json.load(open(rec, encoding='utf-8'))


# ---------------------------------------------------------------------------------------------------------------
# the model follows the front photo (the user, 2026-11-30: "有一張漂亮的正面圖, 要調模型配合, 配合之後就正面跟模型都不能改")

# one signed slider each: +1 is the first target at full weight, -1 the second; True: the left and the right one together
FACE_SLIDERS = {
    'eye-y': ('eyes/{s}-eye-trans-up', 'eyes/{s}-eye-trans-down', True), 'eye-x': ('eyes/{s}-eye-trans-out', 'eyes/{s}-eye-trans-in', True),
    'eye-scale': ('eyes/{s}-eye-scale-incr', 'eyes/{s}-eye-scale-decr', True),
    'brow-y': ('eyebrows/eyebrows-trans-up', 'eyebrows/eyebrows-trans-down', False),
    'nose-y': ('nose/nose-trans-up', 'nose/nose-trans-down', False), 'nose-v': ('nose/nose-scale-vert-incr', 'nose/nose-scale-vert-decr', False),
    'mouth-y': ('mouth/mouth-trans-up', 'mouth/mouth-trans-down', False), 'mouth-h': ('mouth/mouth-scale-horiz-incr', 'mouth/mouth-scale-horiz-decr', False),
    'chin-h': ('chin/chin-height-incr', 'chin/chin-height-decr', False),
    'head-v': ('head/head-scale-vert-incr', 'head/head-scale-vert-decr', False), 'head-h': ('head/head-scale-horiz-incr', 'head/head-scale-horiz-decr', False),
    'head-y': ('head/head-trans-up', 'head/head-trans-down', False)}
BODY_SLIDERS = {
    'bust': ('torso/measure-bust-circ-incr', 'torso/measure-bust-circ-decr', False), 'underbust': ('torso/measure-underbust-circ-incr', 'torso/measure-underbust-circ-decr', False),
    'waist': ('torso/measure-waist-circ-incr', 'torso/measure-waist-circ-decr', False), 'hips': ('torso/measure-hips-circ-incr', 'torso/measure-hips-circ-decr', False),
    'hip-w': ('hip/hip-scale-horiz-incr', 'hip/hip-scale-horiz-decr', False), 'waist-hip': ('torso/measure-waisttohip-dist-incr', 'torso/measure-waisttohip-dist-decr', False),
    'thigh-w': ('legs/{s}-upperleg-scale-horiz-incr', 'legs/{s}-upperleg-scale-horiz-decr', True), 'thigh-fat': ('legs/{s}-upperleg-fat-incr', 'legs/{s}-upperleg-fat-decr', True),
    'calf-w': ('legs/{s}-lowerleg-scale-horiz-incr', 'legs/{s}-lowerleg-scale-horiz-decr', True), 'calf-fat': ('legs/{s}-lowerleg-fat-incr', 'legs/{s}-lowerleg-fat-decr', True),
    'arm-fat': ('arms/{s}-upperarm-fat-incr', 'arms/{s}-upperarm-fat-decr', True), 'forearm-fat': ('arms/{s}-lowerarm-fat-incr', 'arms/{s}-lowerarm-fat-decr', True)}
RIDGE = dict(face=0.6, body=0.6)       # px of pull towards 0 for a slider at 1: a model at its sliders' ends is no face any more


def targets_dir():
    """where the template library keeps its targets on this machine (MPFB, a Blender extension)"""
    import glob
    for pat in (os.environ.get('MPFB_TARGETS') or '', '~/Library/Application Support/Blender/*/extensions/*/mpfb/data/targets',
                '~/.config/blender/*/extensions/*/mpfb/data/targets', '~/AppData/Roaming/Blender Foundation/Blender/*/extensions/*/mpfb/data/targets',
                '~/Library/Application Support/Blender/*/scripts/addons/mpfb/data/targets', '~/.config/blender/*/scripts/addons/mpfb/data/targets'):
        got = sorted(glob.glob(os.path.expanduser(pat))) if pat else []
        if got:
            return got[-1]
    raise RuntimeError('the template library\'s targets were not found: set MPFB_TARGETS to .../mpfb/data/targets')


def target_delta(name, n, root=None):
    """a target as it moves the rest mesh: (n, 3) in the rest mesh's axes (z up), in decimetres as the file has them"""
    import gzip
    out = np.zeros((n, 3))
    with gzip.open(os.path.join(root or targets_dir(), name + '.target.gz'), 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) == 4 and not line.startswith('#'):
                out[int(q[0])] = (float(q[1]), -float(q[3]), float(q[2]))
    return out


def as_targets(weights, sliders):
    """{slider: -1..1} -> {target: 0..1} as make() takes them"""
    out = {}
    for k, w in weights.items():
        up, down, both = sliders[k]
        if abs(w) > 0.02:
            for sd in (('l', 'r') if both else ('',)):
                out[(up if w > 0 else down).format(s=sd)] = round(min(1.0, abs(float(w))), 3)
    return out


class _Frame:
    """the model in the frame of a front photo, and what moving a slider does to it there. Sliders are laid over the
    posed mesh as the target files move the rest mesh (turned by each vertex's own pose): exact for the head and the
    legs, close for the rest; the model is built with them afterwards and measured as built"""

    def __init__(self, npz, size):
        import shape_guide
        d = np.load(npz); self.d = d; self.size = size
        self.F = shape_guide.template_faces(d); self.body = np.unique(self.F)
        self.posed = d['posed'].astype(float); self.R = d['Mv'].astype(float)[:, :3, :3]
        self.unit = 0.1 * np.ptp(self.posed[self.body, 2]) / max(1e-9, np.ptp(d['rest'].astype(float)[self.body, 2]))
        self.root = targets_dir(); self._delta = {}
        self.tri = [self.F[:, :3], self.F[:, [0, 2, 3]]] if self.F.shape[1] == 4 else [self.F]

    def delta(self, slider, sliders):
        if slider not in self._delta:
            up, down, both = sliders[slider]; n = len(self.posed)
            one = lambda name: sum(target_delta(name.format(s=sd), n, self.root) for sd in (('l', 'r') if both else ('',)))
            turn = lambda v: self.unit * np.einsum('nij,nj->ni', self.R, v)
            self._delta[slider] = (turn(one(up)), turn(one(down)))
        return self._delta[slider]

    def mesh(self, weights, sliders):
        P = self.posed.copy()
        for k, w in weights.items():
            up, down = self.delta(k, sliders)
            P += w * up if w > 0 else -w * down
        return np.c_[P[:, 0], P[:, 2], -P[:, 1]]            # x her left, y up, z front

    def project(self, V, place):
        """columns and rows of the vertices for a model standing where `place` has it (fractions of the frame)"""
        V0 = self.mesh({}, {}); s = (place['floor'] - place['top']) * self.size / np.ptp(V0[self.body, 1])
        x0 = (V0[self.body, 0].min() + V0[self.body, 0].max()) / 2; y0 = V0[self.body, 1].min()
        return np.c_[place['cx'] * self.size + s * (V[:, 0] - x0), place['floor'] * self.size - s * (V[:, 1] - y0)], s

    def mask(self, V, place):
        """the model's outline in the frame; with what it wears on (model_wear), when it wears something: the photo it
        is fitted to shows her dressed, and a bare model fitted to a dressed photo grows by the thickness of the cloth"""
        import cv2
        import shape_guide
        xy, _ = self.project(V, place); m = np.zeros((self.size, self.size), np.uint8)
        for F in self.tri:
            for t in np.round(xy[F]).astype(np.int32):
                cv2.fillConvexPoly(m, t, 1)
        for _, wv, wf in shape_guide.worn_meshes(V):
            wxy, _ = self.project(wv, place)
            cv2.fillPoly(m, list(np.round(wxy[wf]).astype(np.int32)), 1)
        return m > 0


PAIRS = (('-incr', '-decr'), ('-up', '-down'), ('-out', '-in'), ('-forward', '-backward'), ('-convex', '-concave'))


def add_targets(old, new):
    """two sets of targets laid one over the other: the two halves of a slider cancel (`…-incr` 0.3 over `…-decr` 0.5
    is `…-decr` 0.2), nothing goes past 1, and what comes to less than 0.02 is left out"""
    net = {}
    for src in (old or {}, new or {}):
        for k, v in src.items():
            for a, b in PAIRS:
                if k.endswith(b):
                    k, v = k[:-len(b)] + a, -v; break
            net[k] = net.get(k, 0.0) + float(v)
    out = {}
    for k, v in net.items():
        if abs(v) < 0.02:
            continue
        if v < 0:
            for a, b in PAIRS:
                if k.endswith(a):
                    k = k[:-len(a)] + b; break
        out[k] = round(min(1.0, abs(v)), 3)
    return out


def face_key(face):
    """the name a tuned face is kept under: its id and what it is. By the id alone a face sent again under the same
    name with other targets got the model built for the first one"""
    import hashlib
    body = json.dumps(sorted((k, round(float(v), 4)) for k, v in (face.get('targets') or {}).items()))
    return f"{face['id']}_{hashlib.sha1(body.encode()).hexdigest()[:8]}"


def with_face(npz, record, face, cache, say=print):
    """the model `record` (in `npz`) with a tuned face laid over it: {'id': a name, 'targets': {...}} from model_face.py
    (the person, 2026-12-04: 「AI 生圖，模型調完，要再AI 重生，模型再調」: the model is tuned on the close-ups, the close-ups
    are drawn again on the tuned model, and so on until Claude's review passes). Made once per id, beside the model it
    starts from; its record keeps where that model stands in the picture and says which face it carries"""
    d = os.path.join(cache, f"{'fitted_' + str(record['fitted_to']) if record.get('fitted_to') else 'build'}_face_{face_key(face)}")
    out, rec = os.path.join(d, 'mh_template.npz'), os.path.join(d, 'model.json')
    if os.path.exists(out) and os.path.exists(rec):
        return out, json.load(open(rec, encoding='utf-8'))
    targets = add_targets(record.get('targets'), face.get('targets'))
    sliders = {k: v for k, v in record['sliders'].items() if k not in FIXED}
    os.makedirs(d, exist_ok=True); say(f"making the model with the face {face['id']} (Blender, a minute)")
    made = np.load(make(sliders, os.path.join(d, 'try'), record['build']['cm'], targets)); ref = np.load(os.path.join(HERE, 'data', 'mh_template.npz'))
    np.savez_compressed(out, **{k: made[k].astype(ref[k].dtype) for k in ref.files})
    import shutil
    shutil.copyfile(os.path.join(os.path.dirname(npz), 'mh_face.npz'), os.path.join(d, 'mh_face.npz'))
    new = dict(record, targets=targets, face=face['id'])
    json.dump(new, open(rec, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return out, new


ARM_FIT = 3.0                    # the weight of an arm's thickness against an edge of the body: six of them beside 240
FIT = 2                          # the way a model is fitted to its front photo; a model kept from an older way is fitted again
HEAD_OUTLINE = 3.0               # the weight of a point of her head's outline (hair on) against a facial feature, when her model wears a hair


def _edges(m, rows, cx, half):
    """the body's outline where a front photo and the model can be compared: at each row the outer left and right
    edge within `half` of the axis (the arms are outside), and under the crotch the two inner edges; NaN where a row
    has none (the outline runs out of the window: the shoulders)"""
    out = np.full((len(rows), 4), np.nan); c0, c1 = int(cx - half), int(cx + half)
    for i, r in enumerate(rows):
        xs = np.flatnonzero(m[int(r), c0:c1])
        if len(xs) < 4 or xs[0] == 0 or xs[-1] == c1 - c0 - 1:
            continue
        out[i, 0], out[i, 1] = c0 + xs[0], c0 + xs[-1]
        gap = np.flatnonzero(np.diff(xs) > 3)
        if len(gap):
            j = gap[np.argmax(np.diff(xs)[gap])]; out[i, 2], out[i, 3] = c0 + xs[j], c0 + xs[j + 1]
    return out


ARM_PIECES = (('上臂', 0.36, 0.50), ('手肘', 0.50, 0.60), ('前臂', 0.60, 0.74))      # shares of the way from the axis to the fingertips
ARM_THIN = 5.0                   # %: how much thinner (or thicker) an arm of the model may be than the front photo's


def arm_widths(m):
    """how thick the arms of a T-pose outline are, as shares of the floor-to-arms height (no hair in it): the pieces of
    ARM_PIECES, the arm on the picture's left and then the right one; NaN where there is none"""
    import guides
    out = np.full(2 * len(ARM_PIECES), np.nan); L = guides.front_lines(m)
    if L is None:
        return out
    cx = (L['tip_l'] + L['tip_r']) / 2; half = (L['tip_r'] - L['tip_l']) / 2; unit = L['floor'] - (L['arm_top'] + L['arm_bot']) / 2; k = 0
    for side in (-1, 1):
        for _, a, b in ARM_PIECES:
            runs = [guides.first_run(m[:, int(x)]) for x in np.linspace(cx + side * a * half, cx + side * b * half, 25)]
            runs = [r[1] - r[0] + 1 for r in runs if r]
            if runs:
                out[k] = np.mean(runs) / unit
            k += 1
    return out


def arm_check(photo, model, limit=ARM_THIN):
    """the arms of a model's outline against the front photo's: [{'item', 'value' (% thicker), 'limit', 'level'}]. The
    person, 2026-12-08, on arms too thin: 「檢查要檢查到！」: 45 kg puts the weight slider at its end and the whole body is
    thin; waist, hips and legs were fitted back to the photo, the arms were neither fitted nor measured"""
    want, got = (arm_widths(x).reshape(2, -1) for x in (photo, model)); out = []
    for k, (name, *_x) in enumerate(ARM_PIECES):
        d = 100 * (got[:, k].mean() / want[:, k].mean() - 1)
        if np.isfinite(d):
            out.append(dict(item=f'模型的{name}粗細', value=round(float(d), 1), limit=limit, unit='%', level='FAIL' if abs(d) > limit else 'PASS'))
    return out


def _solve(A, b, ridge):
    from scipy.optimize import lsq_linear
    ok = np.isfinite(b) & np.isfinite(A).all(1)
    A2 = np.vstack([A[ok], ridge * np.eye(A.shape[1])]); b2 = np.concatenate([b[ok], np.zeros(A.shape[1])])
    return lsq_linear(A2, b2, bounds=(-1, 1)).x


def fit(photo, build=None, cache=None, say=print):
    """the model that follows a front photo: (the template .npz, its record). The build (cup, weight, height) gives
    the model to start from; where it stands in the frame, the widths of its body and the places of its face's
    features are then moved onto the photo, and the model is built once with what was found. Kept in `cache` under
    the photo's digest: the same photo gives the same model, and the model of a released photo is not made again"""
    import hashlib
    import cv2
    import guides
    import shape_guide
    import check_turnaround as ct
    digest = hashlib.sha1(open(photo, 'rb').read()).hexdigest()[:12]
    base, have = ensure(build, cache, say=say)
    d = os.path.join(cache, 'fitted_' + digest); npz, rec = os.path.join(d, 'mh_template.npz'), os.path.join(d, 'model.json')
    if os.path.exists(npz) and os.path.exists(rec) and int(json.load(open(rec, encoding='utf-8')).get('fit') or 1) >= FIT:
        return npz, json.load(open(rec, encoding='utf-8'))      # (a model of an older way of fitting is fitted again: FIT)
    im = cv2.imread(photo); size = im.shape[0]; m = ct.segment(im)[0] > 0
    L = guides.front_lines(m)
    if L is None:
        raise RuntimeError('the front photo is no T-pose figure on white: nothing to fit the model to')
    fr = _Frame(base, size); share = guides.FRONT_HEIGHT[0]
    place = dict(top=(1 - share) / 2, floor=(1 + share) / 2, cx=0.5)
    # 1. where it stands: the floor, the crotch and the arms of the model onto the photo's (not the head top: hair)
    M = guides.front_lines(fr.mask(fr.mesh({}, {}), place))
    if M is None:
        raise RuntimeError('the model has no T-pose outline')
    rows = [(M['floor'], L['floor']), ((M['arm_top'] + M['arm_bot']) / 2, (L['arm_top'] + L['arm_bot']) / 2)]
    if M.get('crotch') and L.get('crotch'):
        rows.append((M['crotch'], L['crotch']))
    a, b = np.polyfit([r[0] for r in rows], [r[1] for r in rows], 1)
    torso = np.flatnonzero(m[int(L['arm_bot'] + 0.05 * L['s']):int(L['arm_bot'] + 0.25 * L['s'])].any(0))
    place = dict(top=(a * place['top'] * size + b) / size, floor=(a * place['floor'] * size + b) / size,
                 cx=((torso[0] + torso[-1]) / 2 if len(torso) else size / 2) / size)
    # 2. the body: its outline from under the arms to the ankles (the model with what it wears on: _Frame.mask)
    top_r, floor_r = place['top'] * size, place['floor'] * size; h = floor_r - top_r
    rws = np.linspace(floor_r - 0.86 * h * 0.94, floor_r - 0.05 * h, 60); half = 0.16 * h; cx = place['cx'] * size
    want = _edges(m, rws, cx, half); w_body = {k: 0.0 for k in BODY_SLIDERS}; names = list(BODY_SLIDERS)
    unit = L['floor'] - (L['arm_top'] + L['arm_bot']) / 2              # (the arms' thickness in px, beside the edges')
    def feat(w):
        mask = fr.mask(fr.mesh(w, BODY_SLIDERS), place)
        return np.concatenate([_edges(mask, rws, cx, half).ravel(), ARM_FIT * unit * arm_widths(mask)])
    want = np.concatenate([want.ravel(), ARM_FIT * unit * arm_widths(m)])
    for _ in range(2):
        f0 = feat(w_body)
        A = np.stack([(feat(dict(w_body, **{k: min(1.0, w_body[k] + 0.5)})) - feat(dict(w_body, **{k: max(-1.0, w_body[k] - 0.5)})))
                      / (min(1.0, w_body[k] + 0.5) - max(-1.0, w_body[k] - 0.5)) for k in names], 1)
        x = _solve(A, want - f0 + np.nan_to_num(A) @ np.array([w_body[k] for k in names]), RIDGE['body'])
        w_body = dict(zip(names, np.clip(x, -1, 1)))
    # 3. the face: its features where the photo has them
    found = guides.face_in_photo(im, L['top'], L['floor'], cx)
    w_face = {k: 0.0 for k in FACE_SLIDERS}
    if found is not None and os.path.exists(shape_guide.FACE if os.path.dirname(base) == os.path.dirname(shape_guide.TEMPLATE)
                                             else os.path.join(os.path.dirname(base), 'mh_face.npz')):
        fd = np.load(os.path.join(os.path.dirname(base), 'mh_face.npz'))
        ids = [np.unique(fd[k]) for k in ('eye_l', 'eye_r', 'brow_l', 'brow_r', 'nose', 'lips')]; more = [152, 234, 454]
        def marks(w):
            V = fr.mesh(dict(w_body, **w), dict(BODY_SLIDERS, **FACE_SLIDERS))
            pts = (V[fd['tri']] * fd['w'][..., None]).sum(1); xy, _ = fr.project(pts, place)
            return np.concatenate([xy[i].mean(0) for i in ids] + [0.5 * xy[i] for i in more])
        tgt = np.concatenate([found[i].mean(0) for i in ids] + [0.5 * found[i] for i in more]); f0 = marks({})
        fnames = list(FACE_SLIDERS)
        A = np.stack([(marks({k: 1.0}) - marks({k: -1.0})) / 2 for k in fnames], 1); b = tgt - f0
        if shape_guide.WEAR.get('hair'):
            # a model that wears a hair: the size of its head is held to the outline of her head with its hair on, not
            # to her features alone. Fitted to the features, the head was scaled up until the face's outline was
            # reached, the hair on it grew with it, and the model's head top stood 18.5 mm above the photo's (Gemini
            # avatar_001 v118, 2026-12-03: every diagonal drawn on that model failed "head top"; found by Gemini)
            top_r = L['top']; hh = 0.14 * (L['floor'] - L['top']); span = int(0.13 * (L['floor'] - L['top']))
            rows_h = [int(top_r + f * hh) for f in (0.22, 0.45, 0.68, 0.90)]
            def outline(mask):
                near = mask[:, int(cx - span):int(cx + span)]; rr = np.flatnonzero(near.any(1))
                out = [float(rr[0]) if len(rr) else np.nan]
                for r in rows_h:
                    xs = np.flatnonzero(near[r]); out += [float(xs[0]), float(xs[-1])] if len(xs) > 3 and xs[0] > 0 and xs[-1] < near.shape[1] - 1 else [np.nan, np.nan]
                return np.array(out)
            sil = lambda w: outline(fr.mask(fr.mesh(dict(w_body, **w), dict(BODY_SLIDERS, **FACE_SLIDERS)), place))
            want_h = outline(m); s0 = sil({}); heads = [k for k in fnames if k.startswith('head-')]
            S = np.zeros((len(s0), len(fnames)))
            for k in heads:
                S[:, fnames.index(k)] = (sil({k: 1.0}) - sil({k: -1.0})) / 2
            ok_ = np.isfinite(want_h) & np.isfinite(s0) & np.isfinite(S).all(1)
            A = np.vstack([A, HEAD_OUTLINE * S[ok_]]); b = np.concatenate([b, HEAD_OUTLINE * (want_h - s0)[ok_]])
        w_face = dict(zip(fnames, _solve(A, b, RIDGE['face'])))
    targets = dict(as_targets(w_body, BODY_SLIDERS), **as_targets(w_face, FACE_SLIDERS))
    sliders = {k: v for k, v in have['sliders'].items() if k not in FIXED}
    os.makedirs(d, exist_ok=True); say(f'making the model that follows front photo {digest} (Blender, a minute)')
    made = np.load(make(sliders, os.path.join(d, 'try'), have['build']['cm'], targets)); ref = np.load(os.path.join(HERE, 'data', 'mh_template.npz'))
    np.savez_compressed(npz, **{k: made[k].astype(ref[k].dtype) for k in ref.files})
    # the head grew or shrank: the scale stays (the floor and the px per m of the model it started from), the top moves
    tall = np.ptp(made['posed'].astype(float)[fr.body, 2]) / np.ptp(fr.posed[fr.body, 2])
    place['top'] = place['floor'] - (place['floor'] - place['top']) * tall
    import shutil
    shutil.copyfile(os.path.join(os.path.dirname(base), 'mh_face.npz'), os.path.join(d, 'mh_face.npz'))   # the same mesh: the same landmarks
    built = _Frame(npz, size); arms = arm_check(m, built.mask(built.mesh({}, {}), place))
    # what the fitted model measures itself: it is no longer the build it started from (ChatGPT avatar_001: started at
    # 45 kg, waist 60.7 cm; fitted to the front photo it is 50.5 kg, waist 65.9 cm). The record said 45 kg all the same
    try:
        now = measured(dict(sliders=dict(have['sliders'], **FIXED), targets=targets), os.path.join(d, 'measure'), have['build']['cm'], npz=npz)
    except Exception:
        now = None
    # the sliders the fitted model was built with: those of its build that are not FIXED, and FIXED (in_blender)
    record = dict(build=have['build'], sliders=dict(have['sliders'], **FIXED), measured=now, started_from=have.get('measured'), fitted_to=digest, targets=targets,
                  place={k: round(float(v), 5) for k, v in place.items()}, fitted='all', fit=FIT, arms=arms,
                  weights=dict(body={k: round(float(v), 3) for k, v in w_body.items()}, face={k: round(float(v), 3) for k, v in w_face.items()}))
    json.dump(record, open(rec, 'w'), ensure_ascii=False, indent=1)
    return npz, record


def words(record):
    """the build of a model in a sentence, for whoever draws on it"""
    b, m = record['build'], record['measured']
    if record.get('fitted_to'):
        # a model fitted to its front photo is not the build it started from any more: say what it measures now
        if not m or 'started_from' not in record:     # a record of the first day wrote the starting build's numbers as the fitted model's
            return f"照正面照（編號 {record['fitted_to']}）調過的模型，{b['cm']:g} 公分；身材照模型圖，不要照數字"
        return (f"照正面照（編號 {record['fitted_to']}）調過的模型，{b['cm']:g} 公分、約 {m['kg']:.0f} 公斤；"
                + (said(m) if m.get('cup') else f"模型量到：胸圍 {m['bust_cm']:.0f}、下胸圍 {m['underbust_cm']:.0f}、腰圍 {m['waist_cm']:.0f}、臀圍 {m['hip_cm']:.0f} 公分"))
    return (f"{b['cup']} 罩杯（每邊胸部約 {m['breast_ml']} 毫升）、{b['kg']:g} 公斤、{b['cm']:g} 公分；"
            f"模型量到：胸圍 {m['bust_cm']:.0f}、下胸圍 {m['underbust_cm']:.0f}、腰圍 {m['waist_cm']:.0f}、臀圍 {m['hip_cm']:.0f} 公分")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='the model of a figure, by its build')
    ap.add_argument('out', nargs='?'); ap.add_argument('--cup', default=DEFAULT['cup'], choices=sorted(CUPS))
    ap.add_argument('--kg', type=float, default=DEFAULT['kg']); ap.add_argument('--cm', type=float, default=DEFAULT['cm'])
    ap.add_argument('--measure'); ap.add_argument('--lock', help='model_lock.json：量這個模型的罩杯和三圍'); ap.add_argument('--glb', help='三圍改在這個成品上量')
    a = ap.parse_args(argv)
    if a.measure:
        m = measure(a.measure, a.cm); m.pop('litres'); print(json.dumps(m, ensure_ascii=False)); return 0
    if a.lock:
        import tempfile
        sys.path.insert(0, os.path.join(HERE, 'steps'))
        with tempfile.TemporaryDirectory() as w: print(said(measured(json.load(open(a.lock, encoding='utf-8')), w, a.cm, a.glb)))
        return 0
    sliders, m, npz = search(a.cup, a.kg, a.cm, a.out)
    json.dump(dict(build=dict(cup=a.cup, kg=a.kg, cm=a.cm), sliders=dict(FIXED, **sliders), measured=m),
              open(os.path.join(a.out, 'model.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(dict(sliders=sliders, measured=m), ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        import bpy                                    # noqa: F401
        in_blender()
    except ImportError:
        sys.exit(main())
