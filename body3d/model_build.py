#!/usr/bin/env python3
"""model_build.py — the model a figure is drawn on, chosen by its build (the user, 2026-11-29: every figure first
picks the build of its model: cup size, weight, height; then the model picture is made. Default: F cup, 45 kg, 165 cm)

    python body3d/model_build.py --cup F --kg 45 --cm 165 OUT_DIR     # search the template's settings, write the model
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
FAR = 1000.0                                     # m: a target this far away gives a limb its direction and nothing else


def in_blender():
    """inside Blender: steps/mh_prep.py as it is, with the sliders of this build instead of its own"""
    work = sys.argv[sys.argv.index('--') + 1]
    sliders = json.load(open(os.path.join(work, 'sliders.json')))
    path = os.path.join(HERE, 'steps', 'mh_prep.py'); src = open(path, encoding='utf-8').read()
    assert MACRO_LINE in src, 'steps/mh_prep.py no longer sets its sliders on the line model_build.py replaces'
    src = src.replace(MACRO_LINE, 'macro.update(**%r)' % (dict(FIXED, **sliders),))
    sys.path.insert(0, os.path.join(HERE, 'steps'))
    exec(compile(src, path, 'exec'), {'__name__': '__main__', '__file__': path})


def blender():
    import shutil
    return os.environ.get('BLENDER') or shutil.which('blender') or '/opt/homebrew/bin/blender'


def make(sliders, work, cm=165.0):
    """the template with these sliders, T-posed (arms straight out, legs straight down): the path of its .npz"""
    os.makedirs(work, exist_ok=True); h = cm / 100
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
    V, F = body(npz, cm); h = cm / 100
    tri = V[F]; litres = abs(float(np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()) / 6) * 1000
    ys = np.arange(0.66, 0.765, 0.004) * h
    front = [cut(V, F, y)[:, 1].max() if len(cut(V, F, y)) else -9 for y in ys]; yb = float(ys[int(np.argmax(front))])
    # the underbust tape lies in the fold under the breast: where the front of the trunk is furthest back, a little
    # under the bust (a fixed distance under it sat on the breast itself when that was large and low)
    lower = np.arange(yb - 0.10 * h, yb - 0.02 * h, 0.004 * h)
    yu = float(lower[int(np.argmin([cut(V, F, y)[:, 1].max() if len(cut(V, F, y)) else 9 for y in lower]))])
    bust, under = girth(V, F, yb), girth(V, F, yu)
    waist = min(girth(V, F, y) for y in np.arange(0.58, 0.66, 0.004) * h)
    hip = max(girth(V, F, y) for y in np.arange(0.47, 0.56, 0.004) * h)
    return dict(kg=round(litres * DENSITY, 2), litres=litres, bust_cm=round(bust, 1), underbust_cm=round(under, 1),
                waist_cm=round(waist, 1), hip_cm=round(hip, 1))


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


def words(record):
    """the build of a model in a sentence, for whoever draws on it"""
    b, m = record['build'], record['measured']
    return (f"{b['cup']} 罩杯（每邊胸部約 {m['breast_ml']} 毫升）、{b['kg']:g} 公斤、{b['cm']:g} 公分；"
            f"模型量到：胸圍 {m['bust_cm']:.0f}、下胸圍 {m['underbust_cm']:.0f}、腰圍 {m['waist_cm']:.0f}、臀圍 {m['hip_cm']:.0f} 公分")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='the model of a figure, by its build')
    ap.add_argument('out', nargs='?'); ap.add_argument('--cup', default=DEFAULT['cup'], choices=sorted(CUPS))
    ap.add_argument('--kg', type=float, default=DEFAULT['kg']); ap.add_argument('--cm', type=float, default=DEFAULT['cm'])
    ap.add_argument('--measure')
    a = ap.parse_args(argv)
    if a.measure:
        m = measure(a.measure, a.cm); m.pop('litres'); print(json.dumps(m, ensure_ascii=False)); return 0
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
