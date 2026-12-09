"""verify_glb.py：好的 GLB 要通過；骨頭名稱錯、權重錯、材質錯要被抓出來"""
import json, struct
import numpy as np
import pytest
import verify_glb as vg
from conftest import run_py, lines


def rewrite_glb(src, dst, edit_json=None, edit_bin=None):
    gl, bin_ = vg.load_glb(src)
    if edit_json:
        edit_json(gl)
    bin_ = bytearray(bin_)
    if edit_bin:
        edit_bin(gl, bin_)
    js = json.dumps(gl, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    bin_ += b'\0' * (-len(bin_) % 4)
    body = struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(bin_), b'BIN\0') + bytes(bin_)
    open(dst, 'wb').write(struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body)


def verify(path, *extra):
    return run_py('verify_glb.py', path, '--no-validator', *extra)


def test_good_model_passes(rigged_glb):
    rc, out = verify(rigged_glb, '--expect-unlit')
    assert rc == 0, '\n'.join(lines(out, 'FAIL'))
    assert len(lines(out, 'PASS')) >= 18


def test_in_process_api(rigged_glb):
    rep = vg.verify(rigged_glb, expect_unlit=True, validator=False)
    assert rep.count('FAIL') == 0
    names = {i[1] for i in rep.items}
    for item in ('骨頭名稱', '骨頭階層', '權重加總', '擺姿勢', '面向 +Z', '材質 / 貼圖'):
        assert item in names


def test_renamed_bone_fails(rigged_glb, tmp_path):
    def ed(gl):
        for n in gl['nodes']:
            if n.get('name') == 'LeftForeArm':
                n['name'] = 'mixamorig:LeftForeArm'
    bad = tmp_path / 'renamed.glb'
    rewrite_glb(rigged_glb, bad, ed)
    rc, out = verify(bad)
    assert rc == 1
    assert any('LeftForeArm' in l for l in lines(out, 'FAIL'))


def test_vertices_on_a_joint_that_never_moves_fail(rigged_glb, tmp_path):
    """the user, 2026-12-02: "各種姿勢都要測試，會不會破圖". 3900 vertices of the hair of both avatar_001 hung on the
    exporter's own "neutral_bone", outside the skeleton: valid, weights adding up to 1, and left behind when the
    spine bent. Here: a joint added beside Hips, and the first 50 vertices of a primitive moved onto it"""
    def ed(gl):
        gl['nodes'].append({'name': 'neutral_bone'}); k = len(gl['nodes']) - 1
        gl['scenes'][0]['nodes'].append(k); gl['skins'][0]['joints'].append(k)

    def edb(gl, bin_):
        sk = gl['skins'][0]; nj = len(sk['joints']); acc = gl['accessors'][sk['inverseBindMatrices']]; bv = gl['bufferViews'][acc['bufferView']]
        old = bytes(bin_[bv.get('byteOffset', 0) + acc.get('byteOffset', 0):][:(nj - 1) * 64])
        bv2 = dict(buffer=0, byteOffset=len(bin_), byteLength=nj * 64); bin_ += old + np.eye(4, dtype='<f4').tobytes()
        gl['bufferViews'].append(bv2); gl['accessors'].append(dict(bufferView=len(gl['bufferViews']) - 1, componentType=5126, count=nj, type='MAT4'))
        sk['inverseBindMatrices'] = len(gl['accessors']) - 1
        at = next(p['attributes'] for m in gl['meshes'] for p in m['primitives'] if 'JOINTS_0' in p['attributes'])
        for name, value in (('JOINTS_0', (nj - 1, 0, 0, 0)), ('WEIGHTS_0', (1, 0, 0, 0))):
            a = gl['accessors'][at[name]]; v = gl['bufferViews'][a['bufferView']]; off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
            fmt = {5121: 'B', 5123: 'H', 5126: 'f'}[a['componentType']]; step = v.get('byteStride') or struct.calcsize('<4' + fmt)
            for i in range(50):
                val = value if fmt == 'f' or name == 'JOINTS_0' else tuple(int(x * (255 if fmt == 'B' else 65535)) for x in value)
                struct.pack_into('<4' + fmt, bin_, off + i * step, *val)
        gl['buffers'][0]['byteLength'] = len(bin_)
    bad = tmp_path / 'loose.glb'
    rewrite_glb(rigged_glb, bad, ed, edb)
    rc, out = verify(bad)
    assert rc == 1
    assert any('頂點都跟著骨架' in l and '50 個頂點掛在 neutral_bone' in l for l in lines(out, 'FAIL')), out
    rc, out = verify(rigged_glb, '--expect-unlit')
    assert any('頂點都跟著骨架' in l for l in lines(out, 'PASS'))
    # ... and gate 4 sees it tear as soon as the body is posed: the 50 vertices stay where they were
    import pose_view
    whole = {r['pose']: r['grew'] for r in pose_view.tears(str(rigged_glb))}; torn = {r['pose']: r['grew'] for r in pose_view.tears(str(bad))}
    assert len(whole) == 9 and max(torn[k] - whole[k] for k in whole) > 10, (whole, torn)       # cm: drawn out, in one pose at least
    import pytest
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(pose_view, 'TEAR_PASS', 0.01); mp.setattr(pose_view, 'TEAR_FAIL', 0.02)
        assert any(r['level'] == 'FAIL' for r in pose_view.tears(str(bad)))
    finally:
        mp.undo()


def test_the_weights_around_the_shoulders_are_smoothed(rigged_glb, tmp_path):
    """2.56.0, the user on the yoga coach with the arms raised: 「手臂舉直，肩膀有凹洞」. steps/skin_smooth.py averages the skin
    weights around the two shoulder joints and the two hip joints with their neighbours': no vertex moves, the weights still add up to one, vertices
    at the same place keep the same weights (or the mesh opens), the GLB still passes, and the step from one vertex to the
    next gets smaller. A rig without those joints is left as it is"""
    import os, sys
    import pose_view
    sys.path.insert(0, os.path.join(os.path.dirname(pose_view.__file__), 'steps'))
    import skin_smooth
    out = tmp_path / 'smooth.glb'
    assert skin_smooth.main(['', str(rigged_glb), str(out)]) == 0
    a, b = pose_view._rig(str(rigged_glb)), pose_view._rig(str(out))
    assert np.array_equal(a['pos'], b['pos']) and abs(b['Wt'].sum(1) - 1).max() < 1e-3

    def full(r):
        w = np.zeros((len(r['pos']), len(r['joints']))); np.add.at(w, (np.arange(len(w))[:, None].repeat(4, 1), r['J']), r['Wt']); return w
    wa, wb = full(a), full(b)
    names = [a['nodes'][i].get('name') for i in a['joints']]; world = a['W']
    joint = np.array([world[i][:3, 3] for i in a['joints'] if a['nodes'][i].get('name') in skin_smooth.JOINTS])
    d = np.min([np.linalg.norm(a['pos'] - c, axis=1) for c in joint], axis=0)
    arm = wa[:, [names.index(s + b) for s in ('Left', 'Right') for b in ('Arm', 'ForeArm') if s + b in names]].sum(1) > 0
    near, far = d < skin_smooth.FULL, (d > skin_smooth.NONE + 0.01) & ~arm        # the arms: the elbows' own test
    assert near.sum() > 20 and abs(wa[near] - wb[near]).max() > 0.02          # changed at the shoulder ...
    assert abs(wa[far] - wb[far]).max() < 1e-3                                # ... and nowhere else
    _, inv = np.unique(np.round(a['pos'], 4), axis=0, return_inverse=True); inv = inv.ravel()
    spread = np.zeros(inv.max() + 1)
    for k in range(wb.shape[1]):
        hi = np.full(inv.max() + 1, -1.0); lo = np.full(inv.max() + 1, 2.0); np.maximum.at(hi, inv, wb[:, k]); np.minimum.at(lo, inv, wb[:, k]); spread = np.maximum(spread, hi - lo)
    assert spread[np.unique(inv[d < skin_smooth.NONE])].max() < 0.02          # one place, one set of weights
    # 2026-12-06, the person on Release 0.6's yoga video: a skin hung from the crotch in warrior II. The hips are smoothed too,
    # and what the poses measure of a skin pulled open (the area added by triangles grown to three times theirs) gets smaller
    assert {'LeftUpLeg', 'RightUpLeg', 'LeftArm', 'RightArm'} <= set(names) and {'LeftUpLeg', 'RightUpLeg'} <= set(skin_smooth.JOINTS)
    before, after = ({r['pose']: r['skin'] for r in pose_view.tears(str(g), [p for p in pose_view.POSES if p[0] == '戰士二'])} for g in (rigged_glb, out))
    assert after['戰士二'] < before['戰士二'], (before, after)
    rc, text = verify(out, '--expect-unlit')
    assert rc == 0, text
    def other(gl):
        for n in gl['nodes']:
            if n.get('name') in skin_smooth.JOINTS: n['name'] = 'upper_arm.' + n['name'][0]
    hull = tmp_path / 'hull.glb'; rewrite_glb(rigged_glb, hull, other, lambda gl, b: None)
    gl, bin_ = skin_smooth.vg.load_glb(str(hull))
    assert skin_smooth.smooth(gl, bytearray(bin_)) == 0


def test_wrong_parent_fails(rigged_glb, tmp_path):
    """把 LeftHand 從 LeftForeArm 移到 Spine2 底下"""
    def ed(gl):
        nm = {n.get('name'): i for i, n in enumerate(gl['nodes'])}
        fa, hand, sp = nm['LeftForeArm'], nm['LeftHand'], nm['Spine2']
        gl['nodes'][fa]['children'].remove(hand)
        gl['nodes'][sp].setdefault('children', []).append(hand)
    bad = tmp_path / 'parent.glb'
    rewrite_glb(rigged_glb, bad, ed)
    rc, out = verify(bad)
    assert rc == 1
    assert any('階層' in l and 'LeftHand' in l for l in lines(out, 'FAIL'))


def test_unnormalised_weights_fail(rigged_glb, tmp_path):
    def eb(gl, bin_):
        mesh = gl['meshes'][0]['primitives'][0]
        a = gl['accessors'][mesh['attributes']['WEIGHTS_0']]
        bv = gl['bufferViews'][a['bufferView']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        w = np.frombuffer(bin_, np.float32, a['count'] * 4, off).copy()
        w[: 4 * 100] *= 0.5                                # first 100 vertices sum to 0.5
        bin_[off:off + w.nbytes] = w.tobytes()
    bad = tmp_path / 'weights.glb'
    rewrite_glb(rigged_glb, bad, edit_bin=eb)
    rc, out = verify(bad)
    assert rc == 1
    assert any('權重加總' in l and '100' in l for l in lines(out, 'FAIL'))


def test_normalized_opposite_hand_weight_stretches_mesh(rigged_glb, tmp_path):
    def edit_weights(gl, bin_):
        names = [gl['nodes'][i]['name'] for i in gl['skins'][0]['joints']]
        attributes = gl['meshes'][0]['primitives'][0]['attributes']
        positions = vg.accessor(gl, bin_, attributes['POSITION'])
        vertex = int(np.argmin(positions[:, 0]))

        for semantic, values in (('JOINTS_0', [names.index('LeftHand'), 0, 0, 0]),
                                 ('WEIGHTS_0', [1.0, 0.0, 0.0, 0.0])):
            data = gl['accessors'][attributes[semantic]]
            view = gl['bufferViews'][data['bufferView']]
            dtype = np.dtype(vg.COMP[data['componentType']])
            stride = view.get('byteStride', 4 * dtype.itemsize)
            start = view.get('byteOffset', 0) + data.get('byteOffset', 0) + vertex * stride
            if data.get('normalized'):
                values = np.asarray(values) * np.iinfo(dtype).max
            bin_[start:start + 4 * dtype.itemsize] = np.asarray(values, dtype=dtype).tobytes()

    bad = tmp_path / 'cross-hand-weight.glb'
    rewrite_glb(rigged_glb, bad, edit_bin=edit_weights)
    rc, out = verify(bad)
    assert rc == 1
    assert any('權重加總' in line for line in lines(out, 'PASS'))
    assert any('擺姿勢網格連續性' in line for line in lines(out, 'FAIL'))


def test_missing_texture_fails(rigged_glb, tmp_path):
    def ed(gl):
        del gl['materials'][0]['pbrMetallicRoughness']['baseColorTexture']
    bad = tmp_path / 'notex.glb'
    rewrite_glb(rigged_glb, bad, ed)
    rc, out = verify(bad)
    assert rc == 1
    assert any('貼圖' in l for l in lines(out, 'FAIL'))


def test_expect_unlit_fails_on_lit(rigged_glb, tmp_path):
    def ed(gl):
        for m in gl['materials']:
            m.pop('extensions', None)
        gl.pop('extensionsUsed', None)
    lit = tmp_path / 'lit.glb'
    rewrite_glb(rigged_glb, lit, ed)
    assert verify(lit)[0] == 0
    rc, out = verify(lit, '--expect-unlit')
    assert rc == 1 and any('KHR_materials_unlit' in l for l in lines(out, 'FAIL'))
    # glb_unlit.py 修好它
    fixed = tmp_path / 'fixed.glb'
    rc, _ = run_py('steps/glb_unlit.py', lit, fixed)
    assert rc == 0 and verify(fixed, '--expect-unlit')[0] == 0


def test_not_a_glb_fails(tmp_path):
    p = tmp_path / 'x.glb'; p.write_bytes(b'not a glb file at all')
    rc, out = verify(p)
    assert rc == 1 and lines(out, 'FAIL')


def test_trs_matches_axis_rotation():
    """四元數 → 矩陣 與 軸角旋轉一致（擺姿勢測試的數學基礎）"""
    a = np.radians(37); ax = np.array([0.3, -0.5, 0.8]); ax /= np.linalg.norm(ax)
    q = list(ax * np.sin(a / 2)) + [np.cos(a / 2)]
    M = vg.trs_matrix({'rotation': q, 'translation': [1, 2, 3]})
    R = vg.axis_rot(ax, 37)
    assert np.allclose(M[:3, :3], R[:3, :3], atol=1e-9) and np.allclose(M[:3, 3], [1, 2, 3])



def add_head_stripes(src, dst, width=24, step=175):
    """複製 GLB，在 Head 貼圖畫黑色直線（審查第 3 項的做法：24 px 寬、間距 175 px）"""
    import cv2
    gl, bin_ = vg.load_glb(src)
    views = gl['bufferViews']
    blobs = [bin_[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']] for v in views]
    mi = [i for i, m in enumerate(gl['materials']) if m.get('name') == 'Head'][0]
    img = gl['images'][gl['textures'][gl['materials'][mi]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]
    tex = cv2.imdecode(np.frombuffer(blobs[img['bufferView']], np.uint8), cv2.IMREAD_COLOR)
    for x in range(0, tex.shape[1], step):
        tex[:, x:x + width] = 0
    blobs[img['bufferView']] = cv2.imencode('.jpg', tex, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tobytes()
    out = bytearray()
    for v, b in zip(views, blobs):
        out += b'\0' * (-len(out) % 4); v['byteOffset'] = len(out); v['byteLength'] = len(b); out += b
    out += b'\0' * (-len(out) % 4); gl['buffers'][0]['byteLength'] = len(out)
    js = json.dumps(gl, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    body = struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(out), b'BIN\0') + bytes(out)
    open(dst, 'wb').write(struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body)


def test_head_stripes_fail_and_normal_texture_passes(rigged_glb, tmp_path):
    """審查第 3 項：頭部貼圖加黑條要 FAIL；正常貼圖（含睫毛、鼻孔等暗細節）要 PASS"""
    rc, out = verify(rigged_glb, '--renders', tmp_path / 'ok')
    assert any('頭部貼圖條紋' in l for l in lines(out, 'PASS')), out[-1500:]
    bad = tmp_path / 'striped.glb'
    add_head_stripes(rigged_glb, bad)
    rc, out = verify(bad, '--renders', tmp_path / 'bad')
    assert rc == 1 and any('頭部貼圖條紋' in l for l in lines(out, 'FAIL'))
    assert (tmp_path / 'bad' / 'head_front.png').exists()


def test_a_finger_joint_off_the_hand_fails():
    """the user, 2026-12-07, of the fighting demo: 「手不對」. Two right finger joints lay 20 cm off the hand: seen only in a fist"""
    W = {'RightHand': np.array([-0.556, 1.273, -0.024]), 'RightHandIndex1': np.array([-0.645, 1.28, 0.008]), 'RightHandIndex2': np.array([-0.668, 1.282, 0.009])}
    assert vg.finger_faults(W) == (2, [])
    W['RightHandIndex1'] = np.array([-0.522, 1.102, 0.131])
    assert vg.finger_faults(W)[1]
    assert vg.finger_faults({'RightHand': W['RightHand']}) == (0, [])


def test_the_arm_bends_at_its_elbow():
    """the person, 2026-12-08: 「前臂跟上臂彎曲的關節點不好」: 4 cm above the elbow a quarter of the skin followed the forearm"""
    import os, sys
    import pose_view
    sys.path.insert(0, os.path.join(os.path.dirname(pose_view.__file__), 'steps'))
    import skin_smooth
    names = ['LeftArm', 'LeftForeArm', 'LeftHand']; at = {'LeftArm': np.array([0.15, 1.3, 0]), 'LeftForeArm': np.array([0.36, 1.3, 0]), 'LeftHand': np.array([0.55, 1.3, 0])}
    G = np.array([[0.36 + x, 1.33, 0.05] for x in (-0.10, -0.04, 0.0, 0.04, 0.10, 0.19)])
    D = np.array([[0.94, 0.06, 0], [0.77, 0.23, 0], [0.3, 0.7, 0], [0, 1, 0], [0, 1, 0], [0, 0.5, 0.5]], float)
    skin_smooth.elbows(D, G, names, at)                                   # the crease of the elbow
    assert np.allclose(D, [[1, 0, 0], [1, 0, 0], [0.5, 0.5, 0], [0, 1, 0], [0, 1, 0], [0, 0.5, 0.5]], atol=1e-9)


def test_a_forearm_out_of_proportion_is_seen():
    """the person, 2026-12-08: 「Release 0.12 手臂」: the upper arm 24.5 cm, the forearm 15"""
    arm = lambda e, h: {'LeftArm': [0.15, 1.35, 0], 'LeftForeArm': [0.15 + e, 1.35, 0], 'LeftHand': [0.15 + e + h, 1.35, 0]}
    assert vg.arm_faults(arm(0.245, 0.151))[1] == ['Left']
    assert vg.arm_faults(arm(0.208, 0.186))[1] == []
    assert vg.arm_faults({}) == ({}, [])


def test_a_fist_that_draws_the_fingers_out_is_seen():
    """the person, 2026-12-07: 「手不對」「測試少了？」. The nine poses leave the hands open; a finger joint 20 cm off the hand
    (the fault of 2.66.135) shows only when the hand closes"""
    import numpy as np
    import pose_view as pv

    def rig(off):
        nodes, joints, P, J, W = [], [], [], [], {}
        for s, g in (('Left', 1), ('Right', -1)):
            hand = len(nodes); nodes.append(dict(name=s + 'Hand', translation=[g * 0.6, 1.3, 0], children=[]))
            for f in ('Index', 'Middle', 'Ring', 'Pinky'):
                up, bone = nodes[hand], np.array([g * 0.6, 1.3, 0])
                for k in (1, 2, 3):
                    at = np.array([g * (0.6 + 0.08 + 0.03 * (k - 1)), 1.3, 0]) + (np.array([-g * 0.2, -0.2, 0.1]) if (off, s, f, k) == (True, 'Right', 'Index', 1) else 0)
                    up['children'].append(len(nodes)); nodes.append(dict(name=f'{s}Hand{f}{k}', translation=list(at - bone), children=[]))
                    for x in (0.0, 0.03):
                        P.append([g * (0.68 + 0.03 * (k - 1) + x), 1.3, 0]); J.append(len(nodes) - 1)
                    up, bone = nodes[-1], at
        gl = dict(nodes=nodes); Wm, _ = pv.vg.world_matrices(gl); n = len(nodes)
        return dict(gl=gl, nodes=nodes, joints=list(range(n)), ibm=np.stack([np.linalg.inv(Wm[i]) for i in range(n)]), W=Wm,
                    local={i: pv.vg.trs_matrix(nd) for i, nd in enumerate(nodes)}, pos=np.array(P), J=np.array(J)[:, None], Wt=np.ones((len(P), 1)))
    assert pv.fist(rig(False)) < 0 and pv.fist(rig(True)) > pv.FIST_CM
    bare = rig(False); bare['nodes'][1]['name'] = 'x'
    assert pv.fist(bare) is None                      # no fingers: not measured


def test_thin_arms_are_found():
    """the person, 2026-12-08, on arms too thin: 「檢查要檢查到！」: the model's arms against the front photo's"""
    import model_build as mb
    def figure(arm):
        m = np.zeros((1024, 1024), bool); m[90:960, 460:565] = True; m[90:230, 470:555] = True
        m[620:960, 508:516] = False; m[300 - arm // 2:300 + (arm + 1) // 2, 90:935] = True
        return m
    same, thin = mb.arm_check(figure(44), figure(44)), mb.arm_check(figure(44), figure(38))
    assert [x['level'] for x in same] == ['PASS'] * 3 and [x['level'] for x in thin] == ['FAIL'] * 3 and thin[0]['value'] < -10
    assert {'arm-fat', 'forearm-fat'} <= set(mb.BODY_SLIDERS)


def test_the_upper_arm_belongs_to_the_arm_below_the_shoulder():
    import skin_smooth as k
    names = ['Spine2', 'LeftArm', 'LeftForeArm']; at = {'Spine2': np.zeros(3), 'LeftArm': np.array([0.15, 1.3, 0]), 'LeftForeArm': np.array([0.36, 1.3, 0])}
    G = np.array([[0.16, 1.34, 0], [0.25, 1.34, 0], [0.25, 1.1, 0]]); D = np.array([[0.5, 0.5, 0], [0.3, 0.7, 0], [0.3, 0.7, 0]])
    assert k.upper_arms(D, G, names, at).tolist() == [False, True, False]
    assert np.allclose(D, [[0.5, 0.5, 0], [0, 1, 0], [0.3, 0.7, 0]])


def test_a_bone_that_drops_out_of_the_four_is_at_nothing_when_it_does():
    """2.67.3: the GLB keeps four bones of a vertex. Where the fourth and the fifth change places from one vertex to the next
    (the arm and the head at the collar) the weights must not jump: the neckline stood in bumps with the arms raised"""
    import os, sys
    import pose_view
    sys.path.insert(0, os.path.join(os.path.dirname(pose_view.__file__), 'steps'))
    import skin_smooth
    t = np.linspace(0, 1, 201)[:, None]                                # along a line of vertices: five bones, the last two change places
    D = (1 - t) * [0.5, 0.2, 0.14, 0.1, 0.06] + t * [0.5, 0.2, 0.14, 0.06, 0.1]
    top, w = skin_smooth.four(D)
    full = np.zeros_like(D); np.put_along_axis(full, top, w, 1)
    assert abs(np.diff(full, axis=0)).max() < 0.005 and abs(full.sum(1) - 1).max() < 1e-9 and w.min() >= 0
    top, w = skin_smooth.four(np.full((1, 5), 0.2)); assert abs(w - 0.25).max() < 1e-9
    top, w = skin_smooth.four(np.array([[0.7, 0.3, 0, 0, 0]])); assert abs(w[0, :2] - [0.7, 0.3]).max() < 1e-9
