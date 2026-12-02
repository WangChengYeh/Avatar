"""The result with its arms lowered, and how evenly its arms are coloured all the way round.

The user, 2026-12-02: the result in an app, arms lowered: "手臂黑"; then, of the fix: "需要加測：手放下來的樣子我沒有看過".
Every check looked at the T-pose from the cameras of the photos. The top of an arm faces the sky there and is seen by
the view from above alone; lowered, it is the outside of the arm, the first thing anyone sees.

Two things:
- pictures(glb, cams): the result posed with both arms down (linear blend skinning of the file's own skeleton and
  weights, as a viewer does it), painted with its texture from a few sides. For a person to look at; kept with a run.
- arms(glb): on each arm, shoulder, upper arm and forearm apart, the skin that faces straight up in the T-pose (the
  outside of the arm once it is lowered) against the front and the back of the same piece. A photo that was brought
  to another brightness than its neighbours shows here whatever the pose. Gemini avatar_001, body3d 2.49.0: the top
  of her right upper arm at 150 of 255 between a front and a back at 180-190, a dark band 5 cm wide down the outside
  of the lowered arm; the middle value over everything that faces more up than sideways (the first form of this check)
  read 157 and passed. The underside is given too, as a note: it faces the body with the arms down.

usage: python pose_view.py GLB WORK_DIR OUT.jpg"""
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'steps'))
import ease
import part_compare
import verify_glb as vg

ARM_DOWN = 75.0                                                  # degrees the upper arms are turned down from the T-pose
SIDE_PASS, SIDE_FAIL = ease.rule('gate4.ARM_SIDE_PASS', 15.0), ease.rule('gate4.ARM_SIDE_FAIL', 25.0)     # the outside of a lowered arm against its front and back, of 255
UNDER_WARN = ease.rule('gate4.ARM_UNDER_WARN', 35.0)             # its underside against them: a note
TOP_BAND = 0.9                                                   # the cosine to straight up from which a face is the outside of the lowered arm (26 degrees)
VIEWS = ((0, 0, '正面'), (90, 0, '左側'), (135, 20, '左後上方'), (180, 0, '背面'), (225, 20, '右後上方'), (270, 0, '右側'))
SIDES = (('上面', (0, 1, 0)), ('下面', (0, -1, 0)), ('前面', (0, 0, 1)), ('後面', (0, 0, -1)))


def lowered(path, down=ARM_DOWN):
    """(vertices of the result with both arms down, vertices at rest), in the order of the file's skinned primitives"""
    gl, bin_ = vg.load_glb(path); nodes = gl['nodes']; skin = gl['skins'][0]; joints = skin['joints']
    idx = {nodes[i].get('name'): i for i in joints}
    ibm = vg.accessor(gl, bin_, skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    W, parent = vg.world_matrices(gl); local = {i: vg.trs_matrix(nd) for i, nd in enumerate(nodes)}
    for name, turn in (('LeftArm', -down), ('RightArm', down)):
        a = idx[name]; pivot = W[a][:3, 3]
        T = np.eye(4); T[:3, 3] = pivot; Ti = np.eye(4); Ti[:3, 3] = -pivot
        local[a] = np.linalg.inv(W[parent[a]]) @ (T @ vg.axis_rot([0, 0, 1], turn) @ Ti) @ W[a]
    W2, _ = vg.world_matrices(gl, local)
    rest, posed = [], []
    for i, nd in enumerate(nodes):
        if 'mesh' not in nd or 'skin' not in nd:
            continue
        for p in gl['meshes'][nd['mesh']]['primitives']:
            at = p['attributes']
            if 'JOINTS_0' not in at:
                continue
            pos = vg.accessor(gl, bin_, at['POSITION']).astype(np.float64); j = vg.accessor(gl, bin_, at['JOINTS_0']).astype(np.int64)
            w = vg.accessor(gl, bin_, at['WEIGHTS_0']).astype(np.float64); h = np.c_[pos, np.ones(len(pos))]
            for Wm, out in ((W, rest), (W2, posed)):
                M = np.stack([Wm[n] @ ibm[k] for k, n in enumerate(joints)])            # (joints, 4, 4)
                v = np.einsum('vk,vkij,vj->vi', w, M[j], h)[:, :3]
                out.append(v)
    return np.concatenate(posed), np.concatenate(rest)


def model(path):
    """the textured result as part_compare reads it, with the lowered position of every vertex"""
    from scipy.spatial import cKDTree
    V, F, _, skin = part_compare.load_glb(path, textured=True)
    posed, rest = lowered(path)
    d, k = cKDTree(rest).query(V)                       # the two readers may order the vertices differently: by place
    if np.percentile(d, 99) > 0.002:
        raise RuntimeError(f'pose_view: the skinned rest pose is not the model that is drawn (99% within {1000 * np.percentile(d, 99):.1f} mm)')
    return V, posed[k], F, skin


def pictures(path, cams, out, size=640):
    """one picture: the result with its arms down from VIEWS; returns the file"""
    V, P, F, skin = model(path)
    base = next(c for c in cams.values() if c.get('kind') == 'main'); tiles = []
    for phi, th, label in VIEWS:
        c = dict(base, phi=float(phi), th=float(th))
        im, mk = part_compare.paint(P, F, skin, c, size=size, full=1024)
        ys, xs = np.nonzero(mk)
        if len(ys):
            cx = int((xs.min() + xs.max()) / 2); half = int(0.24 * size)
            im = im[:, max(0, cx - half):cx + half]
        im = np.ascontiguousarray(im); cv2.putText(im, f'{phi} deg', (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 220), 2, cv2.LINE_AA)
        tiles.append(im)
    h = min(t.shape[0] for t in tiles); w = min(t.shape[1] for t in tiles)
    cv2.imwrite(out, np.hstack([t[:h, :w] for t in tiles]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out


def arms(path):
    """[{'arm', 'piece', 'level', 'sides': {side: brightness}, 'middle', 'worst', 'off', 'line'}] for the four pieces"""
    import trimesh
    V, F, _, skin = part_compare.load_glb(path, textured=True); UV, which, texs = skin
    tri = V[F]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); area = np.linalg.norm(n, axis=1); n /= np.maximum(area[:, None], 1e-12)
    cen = tri.mean(1)
    if (np.einsum('ij,ij->i', n, cen - V.mean(0)) > 0).mean() < 0.5:
        n = -n
    lum = np.zeros(len(F))
    for t, tex in enumerate(texs):
        sel = which == t
        if sel.any():
            h, w = tex.shape[:2]; uv = UV[sel].mean(1)
            px = tex[np.clip(((1 - uv[:, 1]) * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)].astype(float)
            lum[sel] = px @ [0.114, 0.587, 0.299]
    height = float(np.ptp(V[:, 1])); k = height / 1.65; rows = []
    shoulder_y = V[np.abs(V[:, 0]) > 0.30 * k][:, 1]; y0, y1 = np.percentile(shoulder_y, 2), np.percentile(shoulder_y, 98)
    for arm, sg in (('左臂', 1), ('右臂', -1)):
        for piece, lo, hi in (('肩膀', 0.12, 0.22), ('上臂', 0.22, 0.38), ('前臂', 0.42, 0.60)):
            m = (cen[:, 0] * sg > lo * k) & (cen[:, 0] * sg < hi * k) & (cen[:, 1] > y0 - 0.02) & (cen[:, 1] < y1 + 0.08) & (lum > 0)
            sides = {}
            for name, d in SIDES:
                s = m & (n @ np.array(d, float) > (TOP_BAND if name == '上面' else 0.75))
                if area[s].sum() > 1e-4:
                    order = np.argsort(lum[s]); cum = np.cumsum(area[s][order]); sides[name] = float(lum[s][order][np.searchsorted(cum, cum[-1] / 2)])
            if '上面' not in sides or not ('前面' in sides or '後面' in sides):
                continue
            beside = float(np.mean([sides[q] for q in ('前面', '後面') if q in sides])); off = sides['上面'] - beside
            level = 'PASS' if abs(off) <= SIDE_PASS else 'WARN' if abs(off) <= SIDE_FAIL else 'FAIL'
            under = sides['下面'] - beside if '下面' in sides else 0.0
            note = ''
            if abs(under) > UNDER_WARN:
                note = f'；下面比前後{"亮" if under > 0 else "暗"} {abs(under):.0f}／255（提醒，應 ≤ {UNDER_WARN:g}：手舉起來才看得到）'
                level = 'WARN' if level == 'PASS' else level
            rows.append(dict(arm=arm, piece=piece, level=level, sides=sides, beside=beside, off=off, under=under,
                             line=f'[{level}] 手放下來的手臂外側 {arm}{piece}: ' + '、'.join(f'{q} {v:.0f}' for q, v in sides.items())
                                  + f'（上面比前面後面的平均{"亮" if off > 0 else "暗"} {abs(off):.0f}／255；應 ≤ {SIDE_PASS:g}，> {SIDE_FAIL:g} 判 FAIL：'
                                    f'T 字站姿朝上的那一面，手放下來就是手臂的外側{note}）'))
    return rows


if __name__ == '__main__':
    glb, work, out = sys.argv[1:4]
    for r in arms(glb):
        print(r['line'])
    print(pictures(glb, json.load(open(os.path.join(work, 'cams33.json'))), out))
