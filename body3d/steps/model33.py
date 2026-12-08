"""The figure's model in the photos' T-pose, before any camera is fitted (cams33.py calls it). Nothing is carved out of the
photos any more (the person, 2026-12-08: 「把雕刻都移除、都用調整模型去補」): the model is what every photo was drawn on,
and the outlines only adjust it.

    build(work, blender, masks): mh_targets.json (where the wrists, knees and ankles are in the level photos' outlines),
    mh_prep (Blender: the locked model's sliders, posed), then model33.ply (its body with its hair, in metres: feet at 0, the
    calves on the rotation axis, as tall as the figure) and model33.json (how the template was scaled and placed)."""
import json, os, subprocess, sys
import cv2, numpy as np, trimesh
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import camera

bl2gl = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]]
CALF = 0.25                    # share of the height: cams33 puts the rotation axis between the calves here
FINE = 0.008                   # m: the longest edge of model33.ply


def runs(line):
    """[(first, last)] of the runs of True"""
    d = np.flatnonzero(np.diff(np.r_[0, line.astype(int), 0])); return [(a, b - 1) for a, b in zip(d[::2], d[1::2])]


def pose_targets(cams, masks, H=camera.SPEC_HEIGHT):
    """{'height', 'Left': {'wrist', 'knee', 'ankle'}, 'Right': ...} in metres: across and up from the front and the back photo,
    front to back from the two side photos (a wrist: 0)"""
    level = {round(c['phi']) % 360: (c, masks[n]) for n, c in cams.items() if c['kind'] == 'main' and n in masks}
    k = H / 1.65
    half = lambda phi, y: (lambda c, m: (c, m[int(np.clip(round(c['cv'] - y * c['s']), 0, m.shape[0] - 1))]))(*level[phi])

    def across(sx, y):                                 # the middle of the leg at height y
        got = []
        for phi in (0, 180):
            if phi in level:
                c, line = half(phi, y); sg = sx if phi == 0 else -sx
                legs = [abs((a + b) / 2 - c['cu']) / c['s'] for a, b in runs(line) if sg * ((a + b) / 2 - c['cu']) > 0 and (b - a) > 0.02 * c['s']]
                got += [min(legs)] if legs else []
        return sx * float(np.mean(got)) if got and np.mean(got) < 0.25 else sx * 0.09 * H

    def depth(y):
        got = []
        for phi, sg in ((90, -1), (270, 1)):
            if phi in level:
                c, line = half(phi, y); r = runs(line)
                got += [sg * ((r[0][0] + r[-1][1]) / 2 - c['cu']) / c['s']] if r else []
        return float(np.mean(got)) if got else 0.0

    def wrist(sx):
        x, got = 0.59 * k, []
        for phi in (0, 180):
            if phi in level:
                c, m = level[phi]; sg = sx if phi == 0 else -sx
                col = int(round(c['cu'] + sg * x * c['s'])); r = runs(m[:, col]) if 0 <= col < m.shape[1] else []
                got += [(c['cv'] - (r[0][0] + r[0][1]) / 2) / c['s']] if r else []
        return [sx * x, float(np.mean(got)) if got else 0.82 * H, 0.0]
    T = {'height': H}
    for side, sx in (('Left', 1), ('Right', -1)):
        T[side] = dict(wrist=wrist(sx), **{n: [across(sx, y * H), y * H, depth(y * H)] for n, y in (('knee', 0.29), ('ankle', 0.06))})
    return T


def hair(work, V):
    """(vertices, faces) of the hair the locked model wears on the template's vertices V (pipeline frame), or None"""
    try:
        build_ = json.load(open(os.path.join(work, 'mh_model.json'), encoding='utf-8')).get('build') or {}
    except (OSError, ValueError):
        return None
    if not build_.get('hair'):
        return None
    sys.path.insert(0, os.path.join(HERE, '..'))
    import model_wear
    return model_wear.on('hair', build_['hair'], V, fit=model_wear.fitted(build_))


def triangles(faces, nfv):
    f = np.asarray(faces); return np.vstack([f[:, :3], f[nfv == 4][:, [0, 2, 3]]])


def placed(V, body, wig, H):
    """(scale, shift) that stand the template in the cameras' frame: figure and hair H tall, the sole at 0, calves on the axis"""
    B = V[body]; low = B[:, 1].min(); top = max(B[:, 1].max(), wig[:, 1].max() if wig is not None else -9)
    k = H / (top - low); c = B[np.abs((B[:, 1] - low) * k - CALF * H) < 0.02]
    mid = (c.min(0) + c.max(0)) / 2
    return float(k), [float(-mid[0] * k), float(-low * k), float(-mid[2] * k)]


def build(work, blender, cams, masks, H=camera.SPEC_HEIGHT):
    json.dump(pose_targets(cams, masks, H), open(os.path.join(work, 'mh_targets.json'), 'w'), indent=1)
    subprocess.run([blender, '-b', '--python-exit-code', '1', '--python', os.path.join(HERE, 'mh_prep.py'), '--', work], check=True, stdout=subprocess.DEVNULL)
    d = np.load(os.path.join(work, 'mh_prep.npz'), allow_pickle=True); V = bl2gl(d['posed']); wig = hair(work, V)
    k, t = placed(V, d['body'], wig[0] if wig else None, H)
    json.dump(dict(scale=k, shift=t), open(os.path.join(work, 'model33.json'), 'w'))
    parts = [trimesh.Trimesh(V * k + t, triangles(d['faces'], d['nfv']), process=False)]
    if wig:
        parts.append(trimesh.Trimesh(np.asarray(wig[0]) * k + t, wig[1], process=False))
    out = []
    for m in parts:
        m.remove_unreferenced_vertices(); out.append(trimesh.Trimesh(*trimesh.remesh.subdivide_to_size(m.vertices, m.faces, FINE, max_iter=12), process=False))
    mesh = trimesh.util.concatenate(out); mesh.export(os.path.join(work, 'model33.ply'))
    print('model33: the model in the T-pose of the photos: scale %.4f, %d vertices%s' % (k, len(mesh.vertices), ', with its hair' if wig else ''), flush=True)
    return mesh
