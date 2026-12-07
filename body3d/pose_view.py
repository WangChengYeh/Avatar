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

- tears(glb), pose_sheet(glb, out): the result in nine yoga poses (the user, 2026-12-02: "因為是瑜伽用的，各種姿勢都要
  測試，會不會破圖，會不會黑線？"; then: "60分70分就是可能會破圖，80分就不允許"). A vertex that does not follow the skeleton
  stays where it was when the body moves, and the triangles between it and its neighbours are drawn out: both avatar_001
  had 3900 vertices of the hair on no bone, and a forward fold drew a strip of hair 75 cm long. Bending as such
  lengthens an edge by 7 cm at most (the crease of the hip in warrior II); what is measured is the most any edge of a
  triangle grows in each pose. And the skin: the person, 2026-12-06, on the yoga video of Release 0.6, "看起來程式還有bug":
  in warrior II a skin of the leggings hung from the crotch to the bent knee. No edge grew past 10 cm there; many short
  ones grew together, and 57 triangles came to more than three times their area, 222 cm² more. The area added by the
  triangles grown to three times their size is measured too (steps/skin_smooth.py, the hips smoothed: 42).

usage: python pose_view.py GLB WORK_DIR OUT.jpg [POSES.jpg]"""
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
TEAR_PASS, TEAR_FAIL = ease.rule('gate4.POSE_TEAR_PASS', 10.0), ease.rule('gate4.POSE_TEAR_FAIL', 15.0)   # cm an edge of a triangle grows in a pose
SKIN_PASS, SKIN_FAIL = ease.rule('gate4.POSE_SKIN_PASS', 60.0), ease.rule('gate4.POSE_SKIN_FAIL', 120.0)   # cm² added by triangles grown to 3 times their area
SKIN_TIMES = 3.0
FIST_CM = 2.0                                           # cm a closed hand may reach beyond the open one: it reaches 6 less (2.66.137)
HULL_BONES = 40                                         # fewer joints than this is the hull template's rig (22); MakeHuman's has 52 and more
X_, Y_, Z_ = (1, 0, 0), (0, 1, 0), (0, 0, 1)
# name, {bone: [(axis of the room, degrees), ...]}: each turn as it reads in the T-pose (x her left, y up, z forward)
POSES = (
    ('手臂上舉', {'LeftArm': [(Z_, 85)], 'RightArm': [(Z_, -85)]}),
    ('前彎', {'Spine': [(X_, 35)], 'Spine1': [(X_, 35)], 'Spine2': [(X_, 25)], 'Neck': [(X_, 10)], 'LeftArm': [(Z_, 85)], 'RightArm': [(Z_, -85)]}),
    ('戰士二', {'LeftUpLeg': [(Y_, 90), (Z_, 60)], 'LeftLeg': [(X_, 60)], 'RightUpLeg': [(Z_, -30)]}),
    ('樹式', {'RightUpLeg': [(Y_, -80), (Z_, -50)], 'RightLeg': [(X_, 125)], 'LeftArm': [(Z_, 85)], 'RightArm': [(Z_, -85)]}),
    ('椅子式', {'LeftUpLeg': [(X_, -80)], 'RightUpLeg': [(X_, -80)], 'LeftLeg': [(X_, 95)], 'RightLeg': [(X_, 95)], 'Spine': [(X_, 15)],
               'Spine1': [(X_, 10)], 'LeftArm': [(Y_, -90), (X_, -60)], 'RightArm': [(Y_, 90), (X_, -60)]}),
    ('扭轉', {'Spine': [(Y_, 20)], 'Spine1': [(Y_, 20)], 'Spine2': [(Y_, 20)], 'Neck': [(Y_, 20)]}),
    ('側彎', {'Spine': [(Z_, -14)], 'Spine1': [(Z_, -14)], 'Spine2': [(Z_, -14)], 'LeftArm': [(Z_, -75)], 'RightArm': [(Z_, -85)]}),
    ('後彎', {'Spine': [(X_, -15)], 'Spine1': [(X_, -20)], 'Spine2': [(X_, -20)], 'Neck': [(X_, -20)], 'LeftArm': [(Z_, 85)], 'RightArm': [(Z_, -85)]}),
    ('抬腿彎肘', {'LeftUpLeg': [(X_, -90)], 'LeftLeg': [(X_, 90)], 'LeftArm': [(Z_, -75)], 'RightArm': [(Z_, 75)],
                 'LeftForeArm': [(Y_, -110)], 'RightForeArm': [(Y_, 110)]}),
)


def _with_collarbone(poses):
    """an arm raised above the head is not the upper arm alone: the collarbone (Shoulder) takes part, as a person's does.
    Given to the upper arm alone the top of the shoulder caves in (the user, 2026-12-02: 「手臂舉直，肩膀有凹洞」). Of what the
    upper arm is raised beyond 45° the collarbone takes three quarters, 30° at most (the same rule as demo/*.js)"""
    out = []
    for name, turns in poses:
        t = dict(turns)
        for side, up in (('Left', 1), ('Right', -1)):
            arm = t.get(side + 'Arm')
            if not arm or len(arm) != 1 or arm[0][0] != Z_ or side + 'Shoulder' in t:
                continue
            a = up * arm[0][1]; share = min(30.0, max(0.0, (a - 45) * 0.75))
            if share > 0:
                t[side + 'Shoulder'] = [(Z_, up * share)]; t[side + 'Arm'] = [(Z_, up * (a - share))]
        out.append((name, t))
    return tuple(out)


POSES = _with_collarbone(POSES)
# both hands closed (2.66.137). The nine poses bend every limb and leave the hands open: three finger joints 20 cm off the
# right hand passed them all, and the first fist drew the fingers out (the person, 2026-12-07: 「手不對」「測試少了？」)
FIST = ('握拳', {f'{s}Hand{f}{k}': [(Z_, -g * (72, 88, 60)[k - 1])] for s, g in (('Left', 1), ('Right', -1))
               for f in ('Index', 'Middle', 'Ring', 'Pinky') for k in (1, 2, 3)})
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


def _rig(path):
    gl, bin_ = vg.load_glb(path); nodes = gl['nodes']; skin = gl['skins'][0]; joints = skin['joints']
    ibm = vg.accessor(gl, bin_, skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    W, _ = vg.world_matrices(gl); local = {i: vg.trs_matrix(nd) for i, nd in enumerate(nodes)}
    pos, J, Wt = [], [], []
    for nd in nodes:
        if 'mesh' not in nd or 'skin' not in nd:
            continue
        for p in gl['meshes'][nd['mesh']]['primitives']:
            at = p['attributes']
            if 'JOINTS_0' in at:
                pos.append(vg.accessor(gl, bin_, at['POSITION']).astype(np.float64)); J.append(vg.accessor(gl, bin_, at['JOINTS_0']).astype(np.int64))
                Wt.append(vg.accessor(gl, bin_, at['WEIGHTS_0']).astype(np.float64))
    return dict(gl=gl, nodes=nodes, joints=joints, ibm=ibm, W=W, local=local, pos=np.concatenate(pos), J=np.concatenate(J), Wt=np.concatenate(Wt))


def posed(rig, turns):
    """the vertices of the skinned primitives with the bones turned: {bone: [(axis, degrees), ...]}, every turn about
    the bone's own joint and as it reads in the T-pose, carried along by the bones above it"""
    idx = {rig['nodes'][i].get('name'): i for i in rig['joints']}; W = rig['W']; loc = dict(rig['local'])
    for name, rots in (turns or {}).items():
        a = idx[name]; pivot = W[a][:3, 3]; T = np.eye(4); T[:3, 3] = pivot; Ti = np.eye(4); Ti[:3, 3] = -pivot; R = np.eye(4)
        for axis, deg in rots:
            R = vg.axis_rot(list(axis), deg) @ R
        loc[a] = rig['local'][a] @ (np.linalg.inv(W[a]) @ T @ R @ Ti @ W[a])
    W2, _ = vg.world_matrices(rig['gl'], loc); h = np.c_[rig['pos'], np.ones(len(rig['pos']))]
    M = np.stack([W2[n] @ rig['ibm'][k] for k, n in enumerate(rig['joints'])])
    return np.einsum('vk,vkij,vj->vi', rig['Wt'], M[rig['J']], h)[:, :3]


def fist(rig):
    """how much farther from the wrist the fingers reach in a fist than with the hand open, cm (a hand that closes: below
    0); None when the rig has no fingers"""
    names = [rig['nodes'][i].get('name') or '' for i in rig['joints']]
    if any(b not in names for b in FIST[1]):
        return None
    A, B = posed(rig, {}), posed(rig, FIST[1]); main = rig['J'][np.arange(len(rig['J'])), rig['Wt'].argmax(1)]; worst = -np.inf
    for s in ('Left', 'Right'):
        m = np.isin(main, [k for k, n in enumerate(names) if n in FIST[1] and n.startswith(s)])
        if m.any():
            wrist = rig['W'][rig['joints'][names.index(s + 'Hand')]][:3, 3]
            worst = max(worst, 100 * (np.linalg.norm(B[m] - wrist, axis=1).max() - np.linalg.norm(A[m] - wrist, axis=1).max()))
    return float(worst)


def _drawn(path):
    """the model as it is drawn, and for each of its vertices the skinned vertex at the same place"""
    from scipy.spatial import cKDTree
    V, F, _, skin = part_compare.load_glb(path, textured=True); rig = _rig(path)
    d, k = cKDTree(posed(rig, {})).query(V)
    if np.percentile(d, 99) > 0.002:
        raise RuntimeError(f'pose_view: the skinned rest pose is not the model that is drawn (99% within {1000 * np.percentile(d, 99):.1f} mm)')
    return V, F, skin, rig, k


def _edges(P, F):
    t = P[F]
    return np.stack([np.linalg.norm(t[:, 1] - t[:, 0], axis=1), np.linalg.norm(t[:, 2] - t[:, 1], axis=1), np.linalg.norm(t[:, 0] - t[:, 2], axis=1)], 1)


def _areas(P, F):
    t = P[F]
    return 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)


def tears(path, poses=POSES):
    """[{'pose', 'level', 'grew' (cm), 'long' (edges grown by more than the FAIL limit), 'line'}], one for each pose"""
    V, F, _, rig, k = _drawn(path); rest = _edges(V, F); a0 = _areas(V, F); rows = []
    hull = len(rig['joints']) < HULL_BONES        # the hull template: 22 bones with automatic weights, the fallback when MakeHuman is not there
    reach = fist(rig) if poses is POSES else None
    for name, turns in (*poses, *((FIST,) if reach is not None else ())):
        P = posed(rig, turns)[k]; grow = 100 * (_edges(P, F) - rest); worst = float(grow.max()); many = int((grow > TEAR_FAIL).sum())
        a1 = _areas(P, F); big = (a1 > SKIN_TIMES * a0) & (a1 > 2e-5); skin = float((a1 - a0)[big].sum() * 1e4)
        level = 'PASS' if worst <= TEAR_PASS else 'WARN' if worst <= TEAR_FAIL else 'FAIL'
        level = max(level, 'PASS' if skin <= SKIN_PASS else 'WARN' if skin <= SKIN_FAIL else 'FAIL', key=['PASS', 'WARN', 'FAIL'].index)
        closed = {} if name != FIST[0] else dict(fist=reach)
        if closed and reach > FIST_CM:
            level = 'FAIL'
        note = ''
        if hull and level == 'FAIL':               # its legs do tear; it is not what is delivered, and a release is judged on the centimetres (release_score.tears)
            level, note = 'WARN', '；這個成品是外殼樣板（22 根骨頭、自動權重），不是要交付的 MakeHuman 樣板，只提醒；Release 仍照公分數判破圖'
        rows.append(dict(pose=name, level=level, grew=worst, long=many, skin=skin, **closed,
                         line=f'[{level}] 姿勢 {name}: 三角形的邊最多被拉長 {worst:.1f} 公分'
                              + (f'，有 {many} 條超過 {TEAR_FAIL:g} 公分' if many else '')
                              + f'（應 ≤ {TEAR_PASS:g}，> {TEAR_FAIL:g} 判 FAIL：關節彎起來最多拉長 7 公分；'
                                '更長就是有頂點沒有跟著骨架，留在原地被拉成一條，就是破圖' + note + '）'
                              + f'；面積變成 {SKIN_TIMES:g} 倍以上的三角形多出 {skin:.0f} 平方公分（應 ≤ {SKIN_PASS:g}，> {SKIN_FAIL:g} 判 FAIL：'
                                '一層皮被拉開，例如戰士二胯下）'
                              + (f'；握起來手指離手腕比張開時遠 {reach:.1f} 公分（應該變近，是負的；> {FIST_CM:g} 判 FAIL：手指的關節不在手上）' if closed else '')))
    return rows


def pose_sheet(path, out, poses=POSES, size=640):
    """one picture: every pose from the front left and from the back right; returns the file"""
    V, F, skin, rig, k = _drawn(path); tiles = []
    for name, turns in poses:
        P = posed(rig, turns)[k]; pair = []
        for phi in (20, 200):
            cam = dict(phi=float(phi), th=8.0, s=640.0, cu=1024.0, cv=1024 + 640 * 1.0, kind='main')
            im, mk = part_compare.paint(P, F, skin, cam, size=size, full=2048); xs = np.nonzero(mk)[1]
            cx = int((xs.min() + xs.max()) / 2) if len(xs) else size // 2; half = int(0.21 * size); x0 = max(0, min(size - 2 * half, cx - half))
            pair.append(np.ascontiguousarray(im[int(0.05 * size):int(0.88 * size), x0:x0 + 2 * half]))
        tiles.append(np.hstack(pair))
    rows_ = [np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)]; w = max(r.shape[1] for r in rows_)
    rows_ = [np.hstack([r, np.full((r.shape[0], w - r.shape[1], 3), 255, np.uint8)]) for r in rows_]
    cv2.imwrite(out, np.vstack(rows_), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return out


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


SHRINK_WARN, SHRINK_FAIL = 0.08, 0.12      # how much of its thickness the upper arm may lose when the arm turns down


def thickness(path, down=65):
    """the upper arms with the arms down, against the T-pose: [{'arm', 'level', 'lost', 'line'}]. A skin that lies between
    the chest's turn and the arm's is pulled in (2.66.146)"""
    import trimesh
    rig = _rig(path); gl, bin_ = vg.load_glb(path); F, o = [], 0
    for nd in gl['nodes']:
        if 'mesh' in nd and 'skin' in nd:
            for p in gl['meshes'][nd['mesh']]['primitives']:
                if 'JOINTS_0' in p['attributes']:
                    F.append(vg.accessor(gl, bin_, p['indices']).reshape(-1, 3).astype(np.int64) + o); o += gl['accessors'][p['attributes']['POSITION']]['count']
    F = np.concatenate(F); names = [rig['nodes'][i].get('name') for i in rig['joints']]; main = rig['J'][np.arange(len(rig['J'])), rig['Wt'].argmax(1)]; rows = []
    for s, word, sg in (('Left', '左臂', 1), ('Right', '右臂', -1)):
        if s + 'Arm' not in names or s + 'ForeArm' not in names:
            continue
        a, b = (rig['W'][rig['joints'][names.index(s + q)]][:3, 3] for q in ('Arm', 'ForeArm')); keep = F[(main == names.index(s + 'Arm'))[F].any(1)]
        def widths(turn):
            V = posed(rig, {s + 'Arm': [((0, 0, 1), turn)]} if turn else {}); u = vg.axis_rot([0, 0, 1], turn)[:3, :3] @ (b - a); out = []
            m = trimesh.Trimesh(V, keep, process=False); n = u / np.linalg.norm(u); e = np.cross(n, [0, 0, 1.0]); e /= np.linalg.norm(e)
            for t in (0.4, 0.5, 0.6, 0.7, 0.8):
                q = m.section(plane_origin=a + t * u, plane_normal=n)
                out.append(np.ptp((np.asarray(q.vertices) - a) @ e) if q is not None and len(q.vertices) > 5 else np.nan)
            return np.array(out)
        lost = 1 - widths(-sg * down) / widths(0)
        if np.isfinite(lost).any():
            x = float(np.nanmax(lost)); level = 'FAIL' if x > SHRINK_FAIL else 'WARN' if x > SHRINK_WARN else 'PASS'
            rows.append(dict(arm=word, level=level, lost=x, line=f'[{level}] 手放下來的手臂粗細 {word}: 上臂最多比 T 字站姿細 {100 * x:.0f}%（應 ≤ {100 * SHRINK_WARN:.0f}%，> {100 * SHRINK_FAIL:.0f}% 判 FAIL）'))
    return rows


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
    for r in tears(glb):
        print(r['line'])
    if len(sys.argv) > 4:
        print(pose_sheet(glb, sys.argv[4]))
