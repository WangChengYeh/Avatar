"""Refinement of the cameras: each full-body view but the front one is registered again against the figure's model
(model33.ply, model33.py)."""
import numpy as np, cv2, json, sys
from scipy import ndimage as ndi
import glob as _glob
H, W = cv2.imread(sorted(_glob.glob('mask_*.png'))[0], 0).shape      # the frame of this set (1024 or 2048), from its masks
KS = W / 2048.0                  # lengths in pixels below were set on 2048 px photos: they go with the frame
cams = json.load(open('cams33.json'))
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import camera
project = camera.project
body = [n for n in cams if cams[n]['kind'] in camera.BODY_VIEWS]
MS = {n: cv2.imread(f'mask_{n}.png', 0) > 0 for n in body}


def iou(Psurf, c, ms, ds=None):
    ds = DS if ds is None else ds
    cc, rr = project(Psurf, c)
    img = np.zeros(ms.shape, np.uint8)
    ci, ri = (cc / ds).astype(int), (rr / ds).astype(int)
    ok = (ci >= 0) & (ci < img.shape[1]) & (ri >= 0) & (ri < img.shape[0])
    img[ri[ok], ci[ok]] = 1
    img = ndi.binary_fill_holes(cv2.morphologyEx(img, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)))
    return (img & ms).sum() / max(1, (img | ms).sum())


import trimesh
P6 = np.asarray(trimesh.sample.sample_surface(trimesh.load('model33.ply', process=False), 120000, seed=0)[0])
DS = max(1, int(round(4 * KS)))         # a 512 px mask at either size
MSS = {n: cv2.resize(MS[n].astype(np.uint8), (W // DS, H // DS), interpolation=cv2.INTER_AREA) > 0 for n in body}

# Compare free fits to the locked body-centre camera or to their diagnostic ring fits.
RINGS = ('main', 'el30', 'low20', 'top')
LOCK = camera.ring_lock_enabled()
rings, consistency = {}, {}
body_rig = camera.body_center_rig(cams, W, H)
for kind in RINGS:
    views = camera.ring_views(cams, kind)
    if views and LOCK:
        rings[kind] = body_rig
    elif len(views) >= 3:
        rings[kind] = camera.ring_fit(cams, kind)
    if kind in rings:
        consistency[kind] = camera.ring_report(cams, kind, rings[kind], 'free fit vs ring model')
json.dump(dict(locked=LOCK, rings=rings, free_fit_deviation=consistency), open('ring_consistency.json', 'w'), indent=1)
print('ring lock', 'ON: one body centre and scale for all full-body views' if LOCK else 'off: free per-view fit', flush=True)
if LOCK:
    for n in body:
        if cams[n]['kind'] == 'top':
            phi, th = camera.nominal(n, 'top')
            cams[n] = dict(cams[n], phi=phi, th=th)
        cams[n] = camera.ring_apply(cams[n], body_rig)


def model_moved():
    """(x, z) in metres from the model to the figure of the level photos: the middles of its legs and trunk, height by height"""
    got = {'x': [], 'z': []}
    for n in body:
        c = cams[n]; a = round(c['phi']) % 360
        if c['kind'] != 'main' or a % 90:
            continue
        col, row = project(P6, c)
        for y in np.arange(0.10, 0.75, 0.02) * camera.SPEC_HEIGHT:
            r = int(round(c['cv'] - y * c['s'])); xs = np.flatnonzero(MS[n][r]) if 0 <= r < H else []; k = np.abs(row - r) < 0.006 * c['s']
            if len(xs) and k.sum() > 20:
                d = ((xs[0] + xs[-1]) / 2 - (col[k].min() + col[k].max()) / 2) / c['s']
                got['x' if a in (0, 180) else 'z'].append(d * {0: 1, 180: -1, 90: -1, 270: 1}[a])
    return [float(np.median(v)) if v else 0.0 for v in got.values()]


dx, dz = model_moved(); P6 = P6 + [dx, 0, dz]; m_ = trimesh.load('model33.ply', process=False); m_.vertices = m_.vertices + [dx, 0, dz]; m_.export('model33.ply')
at = json.load(open('model33.json')); at['shift'] = [at['shift'][0] + dx, at['shift'][1], at['shift'][2] + dz]; json.dump(at, open('model33.json', 'w'))
print('the model moved (%+.1f, %+.1f) mm across, forward, onto the figure' % (1000 * dx, 1000 * dz), flush=True)


def anchored(n):
    return cams[n]['kind'] == 'main' and n.startswith('01')     # the front view anchors the frame


for it in range(3):
    if LOCK:
        for n in body:
            if anchored(n) or cams[n]['kind'] == 'top':
                continue
            points = P6
            c = cams[n]
            score = iou(points, c, MSS[n])
            step = 2 if it == 0 else 1
            while True:
                best = c
                for offset in (-step, step):
                    candidate = camera.ring_apply(dict(c, phi=c['phi'] + offset), body_rig)
                    if camera.within_limits(n, candidate):
                        candidate_score = iou(points, candidate, MSS[n])
                        if candidate_score > score + 1e-4:
                            best, score = candidate, candidate_score
                if best is c:
                    break
                c = best
            cams[n] = c
            print('iter %d %-14s IoU %.3f  phi %6.1f th %5.1f s %7.1f' %
                  (it, n, score, c['phi'], c['th'], c['s']), flush=True)
        continue
    for n in body:
        if anchored(n):
            continue
        Ps = P6
        c = dict(cams[n]); sc = iou(Ps, c, MSS[n])
        steps = [('phi', 2), ('th', 2), ('cu', 6 * KS), ('cv', 6 * KS), ('s', c['s'] * 0.015)] if it == 0 else \
                [('phi', 1), ('th', 1), ('cu', 3 * KS), ('cv', 3 * KS), ('s', c['s'] * 0.007)]
        if cams[n]['kind'] == 'main':                  # level ring: keep it level and the scale from the height
            steps = [st for st in steps if st[0] in ('phi', 'cu')]
        if c.get('D'):                                 # perspective view: also refine the camera distance
            steps = steps + [('D', 0.5 if it == 0 else 0.25)]
        improved = True
        while improved:
            improved = False
            for key, dv in steps:
                for sg in (1, -1):
                    c2 = dict(c); c2[key] += sg * dv
                    if key == 'th': c2['th'] = min(90.0, c2['th'])
                    if key == 'D' and c2['D'] < 2.0: continue
                    if not camera.within_limits(n, c2): continue
                    s2 = iou(Ps, c2, MSS[n])
                    if s2 > sc + 1e-4:
                        sc, c, improved = s2, c2, True
        cams[n] = c
        print('iter %d %-14s IoU %.3f  phi %6.1f th %5.1f s %7.1f D %s' % (it, n, sc, c['phi'], c['th'], c['s'], c.get('D')), flush=True)
json.dump(cams, open('cams33.json', 'w'), indent=1)
