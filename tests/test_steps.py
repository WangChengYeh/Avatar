"""reconstruction steps on small made-up shapes (no photos, no Blender): round33 keeps a thin forefoot, legs33 carves
the torso's depth with the two level side views"""
import json
import os
import sys

import cv2
import numpy as np

from conftest import PKG, run_py

sys.path.insert(0, os.path.join(PKG, 'steps'))
import camera

VS = 0.004
GRID = dict(vs=VS, x0=-0.898, y0=0.002, z0=-0.378)
SHAPE = (450, 430, 190)


def axes():
    return (GRID['x0'] + np.arange(SHAPE[0]) * VS, GRID['y0'] + np.arange(SHAPE[1]) * VS,
            GRID['z0'] + np.arange(SHAPE[2]) * VS)


def box(occ, x, y, z):
    xs, ys, zs = axes()
    occ[np.ix_((xs >= x[0]) & (xs < x[1]), (ys >= y[0]) & (ys < y[1]), (zs >= z[0]) & (zs < z[1]))] = True


def person():
    occ = np.zeros(SHAPE, bool)
    for sx in (-1, 1):
        box(occ, sorted((sx * 0.04, sx * 0.16)), (0.0, 0.80), (-0.06, 0.06))       # legs
    box(occ, (-0.16, 0.16), (0.80, 1.40), (-0.10, 0.10))                            # hips and torso, 20 cm deep
    box(occ, (-0.07, 0.07), (1.40, 1.64), (-0.09, 0.09))                            # head
    return occ


def test_round_keeps_a_thin_forefoot(tmp_path):
    """Gemini avatar_001 v010: the photos left the forefoot about 2 cm thick; the 28 mm opening ball removed it and
    the model stood on ankle stubs (21.6 -> 12.8 cm). Under 10 cm the ball is 1 voxel"""
    occ = person()
    for sx in (-1, 1):
        box(occ, sorted((sx * 0.05, sx * 0.15)), (0.0, 0.020), (0.06, 0.17))        # forefoot: 2 cm thick, 11 cm long
    json.dump(GRID, open(tmp_path / 'grid33.json', 'w'))
    np.save(tmp_path / 'in.npy', occ)
    rc, out = run_py('steps/round33.py', 'in.npy', 'out.npy', 3, cwd=tmp_path)
    assert rc == 0, out
    res = np.load(tmp_path / 'out.npy')
    _, ys, zs = axes()
    z = zs[np.flatnonzero(res[:, ys < 0.08, :].any((0, 1)))]
    assert z.max() > 0.16, f'forefoot cut back to {z.max():.3f} m'
    assert res[:, ys > 0.5, :].sum() <= occ[:, ys > 0.5, :].sum()                   # the rest is still only opened


def test_legs_carves_the_torso_depth_with_the_level_side_views(tmp_path):
    """Gemini avatar_001 v010: level side photos 23.5 / 23.8 cm at the bust, hull 26.4 cm (the tilted side views are
    drawn thicker and outvote them). What both level side views see outside goes; what one of them shows stays"""
    true = person()
    cams = {}
    for i, a in enumerate(range(0, 360, 45)):
        n = f'{i + 1:02d}_{a:03d}deg'
        cams[n] = dict(phi=float(a), th=0.0, s=1049.7, cu=1024.0, cv=1890.0, kind='main')
    xs, ys, zs = axes()
    I, J, K = np.nonzero(true)
    P = np.c_[xs[I], ys[J], zs[K]]
    k = np.ones((2 * int(np.ceil(VS * 1049.7)) + 1,) * 2, np.uint8)
    for n, c in cams.items():
        m = np.zeros((2048, 2048), np.uint8)
        u, v = camera.project(P, c)
        m[np.round(v).astype(int), np.round(u).astype(int)] = 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
        if n.endswith('270deg'):                           # this side photo shows the back 1 cm fuller
            fat = true.copy(); box(fat, (-0.16, 0.16), (1.00, 1.30), (-0.11, -0.10))
            a_, b_, c_ = np.nonzero(fat); u, v = camera.project(np.c_[xs[a_], ys[b_], zs[c_]], c)
            m[:] = 0; m[np.round(v).astype(int), np.round(u).astype(int)] = 255
            m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
        cv2.imwrite(str(tmp_path / f'mask_{n}.png'), m)
    hull = true.copy()
    box(hull, (-0.16, 0.16), (1.00, 1.30), (0.10, 0.13))   # 3 cm too deep in front: no level side view shows it
    box(hull, (-0.16, 0.16), (1.00, 1.30), (-0.11, -0.10))  # 1 cm at the back: the 270° photo shows it
    json.dump(GRID, open(tmp_path / 'grid33.json', 'w')); json.dump(cams, open(tmp_path / 'cams33.json', 'w'))
    np.save(tmp_path / 'in.npy', hull)
    rc, out = run_py('steps/legs33.py', 'in.npy', 'out.npy', cwd=tmp_path)
    assert rc == 0 and 'torso' in out, out
    res = np.load(tmp_path / 'out.npy')
    band = (ys > 1.05) & (ys < 1.25)
    front = res[:, band, :][:, :, zs > 0.112].sum(); back = res[:, band, :][:, :, zs < -0.102].sum()
    assert front == 0, f'{front} voxels of the extra front left'
    assert back > 0, 'the back that one level side photo shows was carved'


def _face_landmarks():
    """468 made-up landmarks in a 2048 px close-up: the outline on an ellipse (143 x 165 mm at 4199 px/m), the
    features (brows, eyes, nose, lips) inside the part of the face they occupy on a person"""
    import facemask
    rng = np.random.default_rng(1)
    cx, cy, a, b = 1024.0, 1000.0, 300.0, 346.0
    ang = rng.uniform(0, 2 * np.pi, 468)
    lm = np.c_[cx + a * np.cos(ang), cy + b * np.sin(ang)]
    f = np.array(facemask.FEATURE_IDX)
    lm[f] = np.c_[cx + rng.uniform(-200, 200, len(f)), cy + rng.uniform(-150, 190, len(f))]
    lm[[70, 300, 291, 61, 17]] = [[cx - 245, cy - 150], [cx + 245, cy - 150], [cx + 105, cy + 150], [cx - 105, cy + 150],
                                  [cx, cy + 190]]                              # brow tails, mouth corners, lower lip
    return lm, (cx, cy, a, b)


def test_face_owner_mask_is_whole_on_the_features_and_fades_to_the_outline():
    """bake33: the frontal close-up alone paints the features; its share falls smoothly to nothing at the face
    outline. Before 2.28.0 the hand-over took 2-4 mm (12 px): a line down each cheek (Gemini avatar_001 v015)"""
    import facemask
    lm, (cx, cy, a, b) = _face_landmarks()
    m = facemask.owner_mask(lm, (2048, 2048), facemask.PAD * 4199)
    assert m.dtype == np.float32 and 0 <= m.min() and m.max() <= 1
    for i in facemask.FEATURE_IDX:                                             # every feature is the frontal view's
        assert m[int(lm[i, 1]), int(lm[i, 0])] > 0.999, i
    assert m[int(cy), int(cx + a + 5)] == 0 and m[int(cy - b - 5), int(cx)] == 0     # nothing outside the outline
    assert m[int(cy), int(cx + a - 3)] < 0.01                                  # and next to nothing just inside it
    row = m[int(cy + 150), int(cx + 105):int(cx + a)]                          # from a mouth corner out over the cheek
    assert row[0] > 0.999 and row[-1] < 0.05
    assert (np.diff(row.astype(float)) <= 1e-6).all(), 'the share only falls on the way out'
    step = np.abs(np.diff(row.astype(float))).max()
    assert step < 0.03, f'largest change between neighbouring pixels {step:.3f}: the hand-over is a line again'
    band = ((row > 0.1) & (row < 0.9)).sum() / 4.199                           # mm
    assert band > 10, f'hand-over band on the cheek {band:.1f} mm'


def test_face_owner_mask_without_the_468_point_mesh():
    """fewer landmarks (another detector): the middle of the outline stands in for the features"""
    import facemask
    ang = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    lm = np.c_[1024 + 300 * np.cos(ang), 1000 + 346 * np.sin(ang)]
    m = facemask.owner_mask(lm, (2048, 2048), 17)
    assert m[1000, 1024] > 0.999 and m[1000, 1024 + 305] == 0 and 0.05 < m[1000, 1024 + 200] < 0.95


def _head_with_an_earring(scale=4199.0):
    """a close-up's head mask (2048 px): an ellipse, an ear joined along its long side, and an earring on a thread"""
    m = np.zeros((2048, 2048), np.uint8)
    cv2.ellipse(m, (1024, 1000), (330, 420), 0, 0, 360, 1, -1)
    ear = np.zeros_like(m); cv2.ellipse(ear, (1024 + 335, 1000), (38, 110), 0, 0, 360, 1, -1)       # 9 mm out, 52 mm tall
    ring = np.zeros_like(m)
    cv2.line(ring, (1024 + 340, 1100), (1024 + 350, 1290), 1, int(round(0.002 * scale)))            # thread, 2 mm
    cv2.ellipse(ring, (1024 + 352, 1330), (int(0.004 * scale), int(0.011 * scale)), 0, 0, 360, 1, -1)   # drop, 8 mm wide
    return m, ear, ring


def test_head_outline_drops_what_hangs_by_a_thin_neck():
    """headsil33 carves the head to the close-ups' outlines. An earring in the outline is carved into the jaw: Gemini
    avatar_001 v015's frontal close-up was 157 mm wide at the jaw with its earrings, 131 mm without"""
    import facemask
    head, ear, ring = _head_with_an_earring()
    full = head | ear | ring
    out = facemask.trunk(full, 4199.0)
    assert out.dtype == np.uint8 and set(np.unique(out)) <= {0, 1}
    assert not (out & ~full.astype(bool)).any(), 'the outline only loses pixels'
    hang = (ring > 0) & (head == 0) & (ear == 0)
    below_ear = hang & (np.arange(2048)[:, None] > 1125)                         # clear of where the thread leaves the ear
    assert out[below_ear].mean() < 0.02, f'{out[below_ear].mean():.0%} of the earring is still part of the head'
    assert out[head > 0].mean() > 0.999, 'the head itself was cut'
    assert out[(ear > 0) & (head == 0) & (ring == 0)].mean() > 0.97, 'the ear was cut: it joins the head along its long side'
    row = 1330                                                                   # the drop's row: the jaw is the head's width again
    assert np.flatnonzero(out[row]).max() == np.flatnonzero(head[row]).max()


def test_head_outline_keeps_a_nose_tip():
    """a profile: the tip of the nose is rounder than a strand of hair and stays within 1 mm"""
    import facemask
    m = np.zeros((2048, 2048), np.uint8)
    cv2.ellipse(m, (1100, 1000), (380, 430), 0, 0, 360, 1, -1)
    tip = (1100 - 380 - 95, 1060)                                                # a nose 23 mm out, tip radius 6 mm
    cv2.fillConvexPoly(m, np.array([(1100 - 360, 930), (1100 - 360, 1130), (tip[0] + 20, tip[1] + 22), (tip[0] + 20, tip[1] - 22)]), 1)
    cv2.circle(m, (tip[0] + 25, tip[1]), 25, 1, -1)
    out = facemask.trunk(m, 4199.0)
    lost = (np.flatnonzero(out[tip[1]]).min() - np.flatnonzero(m[tip[1]]).min()) / 4.199
    assert lost < 1.0, f'the nose tip lost {lost:.1f} mm'


def _ball_head(bump=0.0):
    import trimesh
    ball = trimesh.creation.icosphere(subdivisions=5, radius=0.09)      # edges of 3 mm, as on the head
    V = np.asarray(ball.vertices, float); n = V / 0.09
    V = V + np.array([0, 0, 1.0]) * (bump * np.clip((n[:, 2] - 0.6) / 0.4, 0, 1) ** 2)[:, None]    # a bulge on the face
    return V + np.array([0, 1.55, 0.0]), np.asarray(ball.faces)


def _ball_cams(size=512, s=1000.0):
    cams, sdf = {}, {}
    for a in range(0, 360, 45):
        r, u, _ = camera.axes(float(a), 0.0); c0 = np.array([0, 1.55, 0.0])
        cams[f'head_{a:03d}deg'] = dict(phi=float(a), th=0.0, s=s, cu=size / 2 - s * (c0 @ r), cv=size / 2 + s * (c0 @ u), kind='head')
        m = np.zeros((size, size), np.uint8); cv2.circle(m, (size // 2, size // 2), int(0.09 * s), 1, -1)
        sdf[f'head_{a:03d}deg'] = (cv2.distanceTransform(1 - m, cv2.DIST_L2, 5) - cv2.distanceTransform(m, cv2.DIST_L2, 5)).astype(np.float32)
    return cams, sdf


def test_trim_brings_a_head_that_stands_out_of_the_side_outlines_back():
    """headsil33: where the hull is fuller than the close-ups' outlines it is moved inside them. A ball with a 15 mm
    bulge on its front, outlines of the ball alone"""
    import headsil33
    V, F = _ball_head(bump=0.015)
    cams, sdf = _ball_cams()
    front = lambda X: (X[:, 2].max() - 0.09) * 1000                             # mm in front of the ball, seen from the side
    assert 14 < front(V) < 16
    X = headsil33.trim(V, F, cams, sdf, tag='test')
    assert front(X) < 4.0, f'the bulge still stands {front(X):.1f} mm in front of the side outlines'
    back = V[:, 2] < 0
    assert np.linalg.norm(X - V, axis=1)[back].max() < 0.004, 'the back of the head moved with the face'
    assert (np.linalg.norm(X - np.array([0, 1.55, 0]), axis=1) > 0.080).all(), 'trimmed far inside the outlines'


def test_trim_leaves_a_head_inside_its_outlines_alone():
    import headsil33
    V, F = _ball_head()
    cams, sdf = _ball_cams()
    X = headsil33.trim(V, F, cams, sdf, tag='test')
    assert np.linalg.norm(X - V, axis=1).max() < 0.001


def test_close_up_gives_no_colour_where_an_earring_hangs():
    """bake33: a pale, colourless patch at the outline (an earring, the matte's white fringe) is not the head's
    colour. Baked, the frontal close-up's earrings landed on the jaw as white patches (Gemini avatar_001 v018).
    Teeth and the whites of the eyes are pale too, but not next to the background, and stay"""
    import facemask
    head, ear, ring = _head_with_an_earring()
    drop = np.zeros_like(head); cv2.ellipse(drop, (1024 + 345, 1250), (30, 90), 0, 0, 360, 1, -1)     # a tassel, 14 mm wide
    m = head | ear | drop
    im = np.full((2048, 2048, 3), 255, np.uint8)
    im[m > 0] = (140, 170, 215)                                                # skin (BGR)
    im[(drop > 0) & (head == 0)] = (236, 238, 240)                             # the tassel: nearly white
    teeth = np.zeros_like(head); cv2.ellipse(teeth, (1024, 1180), (60, 14), 0, 0, 360, 1, -1)
    im[teeth > 0] = (232, 236, 240)
    out = facemask.solid(m, im, 4199.0)
    tassel = (drop > 0) & (head == 0) & (ear == 0)
    assert out[tassel].mean() < 0.05, f'{out[tassel].mean():.0%} of the earring still gives colour'
    assert out[teeth > 0].all(), 'the teeth were taken for an earring'
    inner = cv2.erode(head, np.ones((61, 61), np.uint8)) > 0
    assert out[inner].all(), 'skin inside the head was dropped'


def test_head_grows_out_to_a_bun_the_hull_lost():
    """headsil33, 2.33.0: where the close-ups' outlines lie outside the mesh, the mesh grows out to them. Gemini
    avatar_001 v015: the full-body photos carved the bun into a cone and the head could only be trimmed further.
    A ball whose close-ups all show a bun behind it"""
    import headsil33
    V, F = _ball_head()
    cams, _ = _ball_cams()
    bun = np.array([0, 1.55, -0.095]); size, sdf = 512, {}
    for n, c in cams.items():
        m = np.zeros((size, size), np.uint8)
        cv2.circle(m, (size // 2, size // 2), int(0.09 * c['s']), 1, -1)
        col, row = camera.project(bun[None], c)
        cv2.circle(m, (int(round(col[0])), int(round(row[0]))), int(0.045 * c['s']), 1, -1)
        sdf[n] = (cv2.distanceTransform(1 - m, cv2.DIST_L2, 5) - cv2.distanceTransform(m, cv2.DIST_L2, 5)).astype(np.float32)
    back = lambda X: (-X[:, 2].min() - 0.09) * 1000                             # mm behind the ball
    assert back(V) < 0.5
    same = headsil33.trim(V, F, cams, sdf, tag='test')                          # trimming alone cannot bring it back
    assert back(same) < 0.5
    X = headsil33.trim(V, F, cams, sdf, tag='test', iters=headsil33.GROW_ITERS, grow=True)
    assert back(X) > 25, f'the bun reaches {back(X):.0f} mm behind the head; the close-ups show 50'
    front = V[:, 2] > 0.03
    assert np.linalg.norm(X - V, axis=1)[front].max() < 0.006, 'the face moved with the bun (more than a tenth of it)'
    for n, c in cams.items():                                                   # and nothing grew past an outline
        col, row = camera.project(X, c)
        sd = sdf[n][np.clip(np.round(row).astype(int), 0, size - 1), np.clip(np.round(col).astype(int), 0, size - 1)] / c['s']
        assert sd.max() < 0.006, f'{n}: {1000 * sd.max():.1f} mm outside the outline'


def _post(radius, n=96, levels=41):
    """an upright round post (vertices, outward normals, triangles), 0.4 m to 1.4 m"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); y = np.linspace(0.4, 1.4, levels)
    N = np.stack([np.sin(a), np.zeros(n), np.cos(a)], 1)
    V = np.concatenate([np.c_[radius * N[:, 0], np.full(n, h), radius * N[:, 2]] for h in y])
    T = []
    for j in range(levels - 1):
        for i in range(n):
            p, q = j * n + i, j * n + (i + 1) % n
            T += [(p, q, p + n), (q, q + n, p + n)]
    return V, np.tile(N, (levels, 1)), np.array(T)


def _post_photos(level_radius, tilted_radius, size=2048, s=1050.0):     # a real frame: 1.95 m across (silfit's lengths in px go with it)
    """cameras and outlines of a post seen by a level ring and a ring 30° up; the two rings may disagree on its width"""
    import silfit
    cams, sdf = {}, {}
    for kind, th, radius in (('main', 0.0, level_radius), ('el30', 30.0, tilted_radius)):
        V, _, T = _post(radius)
        for phi in range(0, 360, 45):
            n = f'{kind}_{phi:03d}deg'
            cams[n] = dict(phi=float(phi), th=th, s=s, cu=size / 2, cv=size / 2 + s * 0.9 * np.cos(np.radians(th)), kind=kind)
            col, row = camera.project(V, cams[n])
            m = np.zeros((size, size), np.uint8)
            cv2.fillPoly(m, list(np.round(np.stack([col, row], 1)[T]).astype(np.int32)), 1)
            sdf[n] = silfit.signed(m)
    return cams, sdf


def _outward(V, N, T, cams, sdf):
    """mean move of the vertices in the middle of the post, along their normals, mm"""
    import silfit
    move, has = silfit.moves(V, N, T, cams, sdf)
    mid = has & (V[:, 1] > 0.7) & (V[:, 1] < 1.1)
    assert mid.sum() > 500
    return 1000 * float((move[mid] * N[mid]).sum(1).mean())


def test_outline_fit_leaves_a_body_that_matches_its_photos_alone():
    """vertices near the rim lie a little inside the model's outline; taking them to be on it pushed a body that
    already matched out by 2-3 mm per side (luna-v1: 7 mm wider than the photos, now 3)"""
    cams, sdf = _post_photos(0.10, 0.10)
    V, N, T = _post(0.10)
    assert abs(_outward(V, N, T, cams, sdf)) < 0.6


def test_outline_fit_follows_the_level_photos_when_the_tilted_ones_are_wider():
    """Gemini avatar_001: the ring 30° up drew the torso 1 cm wider per side than the level ring, and an even average
    left the body wider than every level photo. The level ring has six times the say"""
    cams, sdf = _post_photos(0.10, 0.11)
    V, N, T = _post(0.105)                                     # halfway: an even average would not move it
    move = _outward(V, N, T, cams, sdf)
    assert -5.0 < move < -2.5, move                            # toward the level photos' 0.10 (6 : 1 -> -3.6 mm)
    assert abs(_outward(*_post(0.1014), cams, sdf)) < 0.8      # and it settles near (6 x 0.10 + 0.11) / 7
    # the same at 1024 px, the size of the flow: one pixel is 1.9 mm there, and it settles within that
    cams, sdf = _post_photos(0.10, 0.11, size=1024, s=525.0)
    assert -5.5 < _outward(*_post(0.105), cams, sdf) < -2.5 and abs(_outward(*_post(0.1014), cams, sdf)) < 2.0


def test_tilted_views_only_fill_in_what_no_level_photo_sees():
    """Gemini avatar_001: the ring 30° up painted the top of the chest half and half with the level photos and left
    a second neckline and a second strap. Their share is set by how well the best level photo faces the surface"""
    import whopaints
    share = whopaints.level_share(np.array([0.0, 0.45, 0.60, 0.75, 1.0]))
    assert share[0] == 0 and share[1] == 0          # no level photo sees it (or only at a glance): the tilted views
    assert 0.3 < share[2] < 0.7                     # the hand-over, a share of the colour and not a weight
    assert share[3] == 1 and share[4] == 1          # a level photo faces it: the tilted views have no say
    assert np.all(np.diff(whopaints.level_share(np.linspace(0, 1, 101))) >= 0)
    # on the head the close-ups paint, whatever the level full-body photos see (2.18.0: a full-body view under the lip)
    assert whopaints.level_share(np.array([0.0, 0.4]), on_head=np.array([1.0, 1.0])).tolist() == [1.0, 1.0]
    assert 0.4 < whopaints.level_share(np.array([0.0]), on_head=np.array([0.5]))[0] < 0.6


def test_a_side_view_does_not_paint_around_the_arm():
    """seen along the arm, a T-pose arm is a small disc; an AI draws the forearm and hand across the chest or the
    hip, and what lies beyond the model's own arm was painted on the torso (finger marks on the hips)"""
    import whopaints
    marks = np.zeros((200, 200), bool); marks[95:105, 95:105] = True        # the model's arm, end-on (4 px cells)
    radius = whopaints.ARM_SHADOW * 1050 / 4                                 # 10 cm at a full-body view's scale
    shadow = whopaints.arm_shadow(marks, radius)
    assert shadow[100, 100] and shadow[100, 100 + int(radius)] and shadow[100 - int(radius), 100]
    assert not shadow[100, 100 + int(radius) + 8] and not shadow[40, 40]    # the rest of the torso keeps the photo
    assert 20 < radius < 35
    assert not whopaints.arm_shadow(np.zeros((50, 50), bool), radius).any() # no arm in the picture: nothing excluded


def test_a_carved_head_with_a_tilted_neck_rim_is_still_solid():
    """Gemini avatar_001 v123, 2026-12-04: the rim of the carved head's open neck stood 7 mm above the cut at the back,
    the outside ran in through the gap between the rim and the floor, no voxel was left inside and marching cubes
    stopped the run (headfuse.py, `Surface level must be within volume data range`)"""
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    ball = trimesh.creation.icosphere(subdivisions=4, radius=0.09)
    ball.apply_translation([0, 0.10, 0])
    # cut by a plane that rises 12 mm from the front of the neck to its back; the floor of the box is its lowest point
    nrm = np.array([0.0, 1.0, 0.12]); nrm /= np.linalg.norm(nrm)
    above = ((ball.vertices - [0, 0.04, 0]) @ nrm) > 0
    head = trimesh.Trimesh(ball.vertices, ball.faces[above[ball.faces].all(1)], process=False)
    head.remove_unreferenced_vertices()
    floor = float(head.vertices[:, 1].min())
    lo = np.array([-0.135, floor, -0.20]); hi = np.array([0.135, head.vertices[:, 1].max() + 0.012, 0.15])
    n = np.ceil((hi - lo) / headfuse.VS).astype(int) + 1
    inside = headfuse.solid(head, lo, n)
    litres = inside.sum() * headfuse.VS ** 3 * 1000
    assert 2.5 < litres < 3.3, litres                  # the ball is 3.05 L, a cap of it is cut off


def test_smoothing_the_fused_head_throws_no_vertex_down_the_neck(monkeypatch):
    """Gemini avatar_001, Release 0.7's photos with the model's mouth smiling (2026-12-06): Taubin's steps grew on a
    few vertices marching cubes had left on one point and threw two 7 and 20 cm down the back of the neck, a strand of
    skin from the bun to the shoulders. Each vertex moves SMOOTH_MOVE at most and none goes below the cut"""
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    ball = trimesh.creation.icosphere(subdivisions=3, radius=0.09); ball.apply_translation([0, 1.50, 0])
    ycut = 1.43; ball.vertices[:, 1] = np.maximum(ball.vertices[:, 1], ycut)
    before = ball.vertices.copy()
    real = trimesh.smoothing.filter_taubin

    def blows_up(M, iterations=10):
        real(M, iterations=iterations)
        V = np.asarray(M.vertices).copy(); V[7] += [0, -0.20, 0]; V[8] += [0, -0.07, 0]; M.vertices = V
    monkeypatch.setattr(trimesh.smoothing, 'filter_taubin', blows_up)
    how = headfuse.smoothed(ball, ycut)
    moved = np.linalg.norm(ball.vertices - before, axis=1)
    assert moved.max() <= headfuse.SMOOTH_MOVE + 1e-9 and ball.vertices[:, 1].min() >= ycut
    assert how['smooth_capped'] >= 2
    # a head that smooths as it should is left as Taubin has it
    ball2 = trimesh.creation.icosphere(subdivisions=3, radius=0.09); ball2.apply_translation([0, 1.50, 0])
    want = ball2.copy(); real(want, iterations=20)
    monkeypatch.setattr(trimesh.smoothing, 'filter_taubin', real)
    assert headfuse.smoothed(ball2, 1.0)['smooth_capped'] == 0
    assert np.allclose(ball2.vertices, want.vertices)


def test_the_open_edge_of_a_hair_is_not_taken_for_the_necks_rim(tmp_path):
    """the model's hair is a shell that is open underneath. Its edge is not the neck's rim: taken down to the floor it
    would hang a curtain from the hairline to the shoulders (headfuse.solid, RIM_UP). And a figure without a locked
    model, or whose model wears no hair, keeps the carved hair"""
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    ball = trimesh.creation.icosphere(subdivisions=4, radius=0.09); ball.apply_translation([0, 0.10, 0])
    above = ball.vertices[:, 1] > 0.04
    head = trimesh.Trimesh(ball.vertices, ball.faces[above[ball.faces].all(1)], process=False); head.remove_unreferenced_vertices()
    cap = trimesh.creation.icosphere(subdivisions=4, radius=0.10); cap.apply_translation([0, 0.10, 0])
    high = cap.vertices[:, 1] > 0.12                                       # a cap over the top of the head, open at 8 cm above the floor
    hair = trimesh.Trimesh(cap.vertices, cap.faces[high[cap.faces].all(1)], process=False); hair.remove_unreferenced_vertices()
    floor = float(head.vertices[:, 1].min())
    lo = np.array([-0.135, floor, -0.20]); hi = np.array([0.135, 0.22, 0.15]); n = np.ceil((hi - lo) / headfuse.VS).astype(int) + 1
    litre = lambda o: o.sum() * headfuse.VS ** 3 * 1000
    bare, both = litre(headfuse.solid(head, lo, n)), litre(headfuse.solid(trimesh.util.concatenate([head, hair]), lo, n))
    assert bare < both < bare + 1.2, (bare, both)                          # the cap adds its own volume (about 0.9 L), not a curtain (3 L and more)
    assert headfuse.model_hair(str(tmp_path)) is None
    (tmp_path / 'mh_model.json').write_text('{"build": {"cup": "F"}}'); assert headfuse.model_hair(str(tmp_path)) is None
    (tmp_path / 'mh_model.json').write_text('{"build": {"hair": "rehmanpolanski_hair_bun_brown"}}')
    assert headfuse.model_hair(str(tmp_path)) == 'rehmanpolanski_hair_bun_brown'


def test_the_line_of_the_face_from_the_side_is_taken_from_the_carved_head():
    """Gemini avatar_001 v124, 2026-12-04 (the person: 「五官不夠立體」): the model's lips stood 7-8 mm before where the
    side close-ups have them and its forehead 5 mm behind, so the nose stood out 5 mm where the photos have 12-14. With
    `side`, the template's face is moved front to back along its middle line onto the carved head's"""
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    prep = np.load(os.path.join(PKG, 'data', 'mh_template.npz'), allow_pickle=True)
    fd = np.load(os.path.join(PKG, 'data', 'mh_face.npz'))
    V = np.c_[prep['posed'][:, 0], prep['posed'][:, 2], -prep['posed'][:, 1]]
    Tl = (V[fd['tri']] * fd['w'][..., None]).sum(1); px = Tl[:, :2].copy(); ycut = float(Tl[152, 1] - 0.05)
    plain, _ = headfuse.fit_template(V, prep['faces'], prep['body'], fd, px, trimesh.Trimesh(V, process=False), ycut)
    # a carved head that is the template's own head with the lips 6 mm further in
    P = np.asarray(plain.vertices).copy(); nose = float(P[prep['body'] & (P[:, 1] > ycut)][:, 2].max())
    lips = prep['body'] & (np.abs(P[:, 1] - px[13, 1]) < 0.012) & (np.abs(P[:, 0] - px[:, 0].mean()) < 0.03) & (P[:, 2] > nose - 0.04)
    assert lips.sum() > 50
    P[lips, 2] -= 0.006
    carved = trimesh.Trimesh(P[np.asarray(plain.vertices)[:, 1] > ycut - 0.06], process=False)
    same, how0 = headfuse.fit_template(V, prep['faces'], prep['body'], fd, px, carved, ycut)
    moved, how = headfuse.fit_template(V, prep['faces'], prep['body'], fd, px, carved, ycut, side=True)
    assert 'side_line_mm' not in how0 and -7.0 < how['side_line_mm']['upper_lip'] < -3.0 and abs(how['side_line_mm']['forehead']) < 1.5
    dz = np.asarray(moved.vertices)[:, 2] - np.asarray(same.vertices)[:, 2]
    far = np.abs(np.asarray(same.vertices)[:, 0] - px[:, 0].mean()) > headfuse.SIDE_WIDE + 0.002
    assert dz[lips].mean() < -0.0015 and np.abs(dz[far]).max() < 1e-9 and np.abs(dz).max() <= headfuse.SIDE_MAX + 1e-9


def test_a_face_fitted_to_the_close_ups_is_not_moved_onto_the_side_line_again(tmp_path):
    """Gemini avatar_001 Release 0.10 (2026-12-07): the locked face already followed the side close-ups; the line moved
    its lips 9 mm more and from the side her mouth stood open"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    w = str(tmp_path); put = lambda d: json.dump(d, open(os.path.join(w, 'mh_model.json'), 'w'))
    assert not headfuse.side_line(w)
    put(dict(build=dict(hair='bun'))); assert headfuse.side_line(w)
    put(dict(build=dict(hair='bun'), face='r1')); assert not headfuse.side_line(w)
    put(dict(build={}, face='r1')); assert not headfuse.side_line(w)


def test_each_side_close_up_is_put_on_the_head_front_to_back(tmp_path):
    """Gemini avatar_001 v135 (2026-12-04): the eight close-ups shared one camera; the 270 deg close-up had her face 14 mm
    before the head, the 90 deg one 4 mm. Each side close-up is moved front to back so that its face lies on the head's
    (headfuse.register_sides), at most SIDE_REG_MAX, and asked again it does not move further"""
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    ball = trimesh.creation.icosphere(subdivisions=5, radius=0.09); ball.apply_translation([0, 0.10, 0])
    cams = {n: dict(phi=float(a), th=0.0, s=2000.0, cu=512.0, cv=600.0, kind='head') for n, a in (('head_090deg', 90), ('head_270deg', 270))}

    def drawn(n, ahead_m):                     # the photo's head: the same ball, its face ahead_m further forward
        col, row = camera.project(ball.vertices + [0, 0, ahead_m], cams[n])
        m = np.zeros((1024, 1024), np.uint8)
        cv2.fillConvexPoly(m, cv2.convexHull(np.c_[col, row].round().astype(np.int32)), 255)
        cv2.imwrite(str(tmp_path / f'mask_{n}.png'), m)
    drawn('head_090deg', 0.004); drawn('head_270deg', 0.014)
    moved = headfuse.register_sides(np.asarray(ball.vertices), cams, str(tmp_path), 0.06, 0.12, say=lambda *a: None)
    assert abs(abs(moved['head_090deg']) - 4) < 1.2 and abs(abs(moved['head_270deg']) - 14) < 1.2, moved
    saved = json.load(open(tmp_path / 'cams33.json'))
    assert abs(saved['head_270deg']['cu'] - 512 - 0.014 * 2000 * np.sign(moved['head_270deg'])) < 3
    assert saved['head_270deg']['ring']['cu'] == 512 and saved['head_090deg']['ring']['cu'] == 512   # the ring's place is kept
    again = headfuse.register_sides(np.asarray(ball.vertices), saved, str(tmp_path), 0.06, 0.12, say=lambda *a: None)
    assert all(abs(v) < 1.2 for v in again.values()), again
    drawn('head_270deg', 0.060)                 # 6 cm off is not a drawing to follow
    cams = {n: dict(c, cu=512.0) for n, c in cams.items()}
    far = headfuse.register_sides(np.asarray(ball.vertices), cams, str(tmp_path), 0.06, 0.12, say=lambda *a: None)
    assert abs(abs(far['head_270deg']) - 1000 * headfuse.SIDE_REG_MAX) < 0.2, far


def test_each_face_close_up_is_put_on_the_head_up_or_down(tmp_path):
    """ChatGPT avatar_001 v119/v120 (2026-12-04): the close-ups shared one camera, and the AI drew the head 10 mm higher
    in the 45 deg close-up, 20 mm in the 315 deg one, 6-7 mm in the sides; the person saw it on the outline sheet
    (「這個要修offset」). Each face close-up is moved up or down (never scaled or turned) so that its face lies on the
    head's: the 3/4 ones by their eyes, brows and nose, the sides by the line of the face from the forehead to the upper
    lip (headfuse.register_heights), at most UPDOWN_MAX, and asked again it does not move further"""
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    ball = trimesh.creation.icosphere(subdivisions=5, radius=0.09); ball.apply_translation([0, 0.10, 0])
    nose = trimesh.creation.icosphere(subdivisions=3, radius=0.02); nose.apply_translation([0, 0.10, 0.082])
    head = trimesh.util.concatenate([ball, nose]); V = np.asarray(head.vertices)
    fd = np.load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'data', 'mh_face.npz'))
    inner = np.unique(np.concatenate([fd[k] for k in ('eye_l', 'eye_r', 'brow_l', 'brow_r', 'nose')]))
    rng = np.random.default_rng(3); px = np.zeros((468, 2))
    px[inner] = np.c_[rng.choice([-1, 1], len(inner)) * rng.uniform(0.026, 0.05, len(inner)), rng.uniform(0.08, 0.13, len(inner))]
    px[10], px[0] = (0.0, 0.16), (0.0, 0.07)
    lift = np.c_[px, np.sqrt(np.maximum(0.09 ** 2 - px[:, 0] ** 2 - (px[:, 1] - 0.10) ** 2, 0))]
    cams = {n: dict(phi=float(a), th=0.0, s=2000.0, cu=512.0, cv=600.0, kind='head')
            for n, a in (('head_045deg', 45), ('head_315deg', 315), ('head_090deg', 90), ('head_270deg', 270))}
    up = {'head_045deg': 0.010, 'head_315deg': 0.020, 'head_090deg': 0.007, 'head_270deg': 0.006}

    def drawn(n, higher):                       # the photo's head: the same head, drawn `higher` m higher
        if n in ('head_045deg', 'head_315deg'):
            col, row = camera.project(lift + [0, higher, 0], cams[n])
            np.save(tmp_path / f'face_lm33_{n[5:8]}.npy', np.c_[col, row, np.zeros(468)])
            return
        col, row = camera.project(V + [0, higher, 0], cams[n]); m = np.zeros((1024, 1024), np.uint8)
        cv2.fillPoly(m, list(np.c_[col, row].round().astype(np.int32)[np.asarray(head.faces)]), 255)
        cv2.imwrite(str(tmp_path / f'mask_{n}.png'), m)
    for n, h in up.items():
        drawn(n, h)
    moved = headfuse.register_heights(V, cams, str(tmp_path), px, say=lambda *a: None)
    for n, h in up.items():
        assert abs(moved[n] + 1000 * h) < 1.2, (n, moved)
    saved = json.load(open(tmp_path / 'cams33.json'))
    assert all(abs(saved[n]['cv'] - 600 + h * 2000) < 3 and saved[n]['cu'] == 512 and saved[n]['s'] == 2000 for n, h in up.items())
    again = headfuse.register_heights(V, saved, str(tmp_path), px, say=lambda *a: None)
    assert all(abs(v) < 1.2 for v in again.values()), again
    drawn('head_315deg', 0.060)                 # 6 cm off is not a drawing to follow
    cams = {n: dict(c, cv=600.0) for n, c in cams.items()}
    far = headfuse.register_heights(V, cams, str(tmp_path), px, say=lambda *a: None)
    assert abs(abs(far['head_315deg']) - 1000 * headfuse.UPDOWN_MAX) < 0.2, far


def test_the_line_of_the_face_is_read_from_the_side_close_ups_on_their_own_cameras(tmp_path):
    """ChatGPT avatar_001 v120 (2026-12-04): the line of the face from the side was read from the carved head, carved
    with the shared camera before the side close-ups were put on the head; once they were, her nose stood 10 mm out of
    the side photos. headfuse.seen_profile reads it from each side close-up's outline with its own camera (both: their
    mean), so a close-up drawn 7 mm higher, once moved, gives the same line"""
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    ball = trimesh.creation.icosphere(subdivisions=5, radius=0.09); ball.apply_translation([0, 0.10, 0])
    nose = trimesh.creation.icosphere(subdivisions=3, radius=0.02); nose.apply_translation([0, 0.10, 0.082])
    head = trimesh.util.concatenate([ball, nose]); V = np.asarray(head.vertices)
    cams = {n: dict(phi=float(a), th=0.0, s=2000.0, cu=512.0, cv=600.0, kind='head') for n, a in (('head_090deg', 90), ('head_270deg', 270))}
    for n, h in (('head_090deg', 0.007), ('head_270deg', 0.0)):
        col, row = camera.project(V + [0, h, 0], cams[n]); m = np.zeros((1024, 1024), np.uint8)
        cv2.fillPoly(m, list(np.c_[col, row].round().astype(np.int32)[np.asarray(head.faces)]), 255)
        cv2.imwrite(str(tmp_path / f'mask_{n}.png'), m)
    cams['head_090deg']['cv'] -= 0.007 * 2000                    # as register_heights would put it
    ys = np.array([0.05, 0.08, 0.10, 0.12])
    z = headfuse.seen_profile(cams, str(tmp_path), 0.0)(ys)
    want = [max(np.sqrt(max(0.09 ** 2 - (y - 0.10) ** 2, 0)), 0.082 + np.sqrt(max(0.02 ** 2 - (y - 0.10) ** 2, 0)) if abs(y - 0.10) < 0.02 else 0) for y in ys]
    assert np.allclose(z, want, atol=0.0015), (z, want)


def test_the_front_close_up_does_not_own_the_side_of_the_face():
    """Gemini avatar_001 v135: the frontal close-up owned the features wherever it saw them (facing above 0.2), and from
    the side its eye and smile lay stretched across the cheek. It owns them where it faces the surface, and not at all
    from 60 degrees round"""
    import whopaints
    assert whopaints.front_owns(1.0) == 1 and whopaints.front_owns(0.85) == 1
    assert whopaints.front_owns(0.5) == 0 and whopaints.front_owns(0.3) == 0
    f = whopaints.front_owns(np.linspace(0, 1, 50))
    assert (np.diff(f) >= 0).all() and 0 < whopaints.front_owns(0.65) < 1


def test_a_hair_that_came_off_the_head_is_told_from_one_that_lies_on_it():
    """Gemini avatar_001 v144, 2026-12-05: the model's hair, scaled 12 % and moved 12 mm sideways by its hair_fit, came
    off the head; only the largest piece of the voxels is kept, so the result's head was bald (4.81 -> 4.00 L) and no
    step said so. headfuse.hair_kept measures how much of the hair's surface is on the head kept"""
    import trimesh
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import headfuse
    lo = np.array([-0.15, 0.0, -0.15]); n = np.ceil(np.array([0.30, 0.30, 0.30]) / headfuse.VS).astype(int) + 1
    g = np.indices(n).reshape(3, -1).T * headfuse.VS + lo
    head = (np.linalg.norm(g - [0, 0.12, 0], axis=1) < 0.09).reshape(n)          # the head kept
    on = trimesh.creation.icosphere(subdivisions=3, radius=0.093); on.apply_translation([0, 0.12, 0])
    off = on.copy(); off.apply_translation([0, 0, -0.04])                         # 4 cm behind: off the head
    assert headfuse.hair_kept(head, on, lo, n) > headfuse.WIG_KEPT
    assert headfuse.hair_kept(head, off, lo, n) < headfuse.WIG_KEPT


def test_near_a_garments_edge_the_best_view_paints_and_no_tilted_view(monkeypatch):
    """the person, 2026-12-05, on Gemini Release 0.5 from above and behind: 「為什麼衣服線條還是壞的，它是模型的？」. The
    product's garments are colour blended from photos that put the edge a centimetre apart; the tilted rings smeared
    the straps onto the shoulders. near_edges marks the texels within 2 cm of her model's garment edges, on the body"""
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
    import garment_edges as ge
    X = np.c_[np.linspace(0, 0.2, 201), np.zeros(201), np.zeros(201)]               # a line across her body, 1 mm apart
    monkeypatch.setattr(ge, 'parts', lambda work, P: (P[:, 0] > 0.1).astype(np.uint8))   # the top from 10 cm on
    group = np.zeros(201, int); group[:5] = 1                                       # the first few on the head
    near = ge.near_edges('', X, group)
    assert near[np.abs(X[:, 0] - 0.1) < 0.015].all() and not near[np.abs(X[:, 0] - 0.1) > 0.021].any()   # the other side thinned: 2 cm give or take 4 mm
    assert not near[:5].any()
    src = open(os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps', 'bake33.py'), encoding='utf-8').read()
    assert "if kind in ('el30', 'low20', 'top'):" in src and 'w = np.where(NEAR[sl], 0.0, w); wc = np.where(NEAR[sl], 0.0, wc)' in src
    assert 'w = np.where(NEAR[sl], w ** garment_edges.EDGE_SHARP, w)' in src
