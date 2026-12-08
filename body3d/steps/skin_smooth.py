#!/usr/bin/env python3
"""skin_smooth.py — smooth the skin weights around the two shoulder joints and the two hip joints of the rigged GLB, in place.

The user, 2026-12-02, on the yoga coach with the arms raised: "手臂舉直，肩膀有凹洞". The top of the shoulder goes from the
chest's bones to the upper arm's within a few centimetres, on a coarse mesh, and partly on the piece of the head that is
fused on above the neck cut (its weights are the nearest body vertex's: mh_build). Raised 85°, the vertices that follow the
arm drop into the ones that stay: a notch with a jagged edge. Averaging each vertex's weights with its neighbours' a number of
times widens the change from chest to arm, and the shoulder bends as one surface.

    python skin_smooth.py RIGGED.glb [OUT.glb]

The person, 2026-12-06, on the yoga video of Release 0.6: 「看起來程式還有bug」. In 戰士二 (one thigh forward and bent, the
other out to the side) a skin of the leggings hung from the crotch to the bent knee: the vertices at the crotch go from Hips to
one thigh's bone within a centimetre or two, and with the legs 90° apart the triangles between them grew to many times their
area (57 triangles over three times, 222 cm² added, on 0.6). The same smoothing around the two hip joints: 42 cm², and the skin hangs no more.

Vertices at the same place (a UV seam, the join of two primitives) are one vertex here and get the same weights, or the mesh
would open. Only the weights change: no vertex moves, the T-pose is the same to the last bit.

A rig without
all four of these joints is not touched.
"""
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import verify_glb as vg          # noqa: E402

JOINTS = ('LeftArm', 'RightArm', 'LeftUpLeg', 'RightUpLeg')   # shoulders and hips (Mixamo names): the weights are smoothed around them
FULL, NONE = 0.13, 0.24            # metres from the joint: smoothed all the way within FULL, not at all beyond NONE
ROUNDS, STEP = 40, 0.7             # how many times, and how far toward the neighbours' mean each time
ELBOW = 0.015, 0.055               # metres either side of the elbow joint over which the skin goes from the upper arm to the forearm: in its
                                   # crease (the front of the T-pose's arm: wider, a corner of the forearm stood out), on its point (narrower: it was sharp)
THICK, MIDDLE = 0.08, 0.01         # metres: how thick the arm is there, and how far before the joint its middle lies
REACH = 0.045, 0.085               # metres down the upper arm from its joint over which the last of the chest's bones' hold on the skin ends
PIT = 0.0, 0.08                    # metres out from the shoulder joint over which the skin under the arm goes from the chest to the arm
UNDER, WALL = (-0.03, 0.05), (0.07, 0.10)      # metres below the joint: the skin under the arm; the chest's wall, which no arm moves
FMT = {5121: 'B', 5123: 'H', 5125: 'I', 5126: 'f'}


def elbows(D, G, names, at):
    """the skin of each arm goes from the upper arm to the forearm at the elbow joint, the same way on both sides of it: D (the
    weights, one row a place) is changed in place; returns the places changed. The shoulder's smoothing reaches past the elbow
    (24 cm, the elbow is 21 away) and left a quarter of the forearm's turn 4 cm up the upper arm, none below the joint: the
    arm bent like rubber, above its elbow (2.66.144; the person, 2026-12-08: 「前臂跟上臂彎曲的關節點不好」)"""
    changed = np.zeros(len(D), bool)
    for s in ('Left', 'Right'):
        if any(s + b not in names for b in ('Arm', 'ForeArm', 'Hand')):
            continue
        a, f = names.index(s + 'Arm'), names.index(s + 'ForeArm')
        axis = at[s + 'Hand'] - at[s + 'Arm']; axis = axis / np.linalg.norm(axis)
        r = G - at[s + 'ForeArm']; front = np.clip((r[:, 2] - MIDDLE) / THICK + 0.5, 0, 1)
        t = np.clip(r @ axis / (2 * (ELBOW[0] * front + ELBOW[1] * (1 - front))) + 0.5, 0, 1); t = t * t * (3 - 2 * t)
        pool = D[:, a] + D[:, f]; changed |= pool * np.abs(D[:, f] - t * pool) > 1e-6
        D[:, a], D[:, f] = (1 - t) * pool, t * pool
    return changed


def upper_arms(D, G, names, at):
    """the skin of the upper arm follows the arm's own bones alone from REACH on: D is changed in place; returns the places
    changed. The smoothing left the chest's bones a share of it half way to the elbow: with the arms down that skin lay
    between the two turns and the arm was 17 % thinner there (the person, 2026-12-08: 「手臂太細」)"""
    changed = np.zeros(len(D), bool)
    for s in ('Left', 'Right'):
        if any(s + b not in names for b in ('Arm', 'ForeArm')):
            continue
        own = [k for k, x in enumerate(names) if x.startswith(s) and (x[len(s):].startswith(('Arm', 'ForeArm', 'Hand')))]
        a = names.index(s + 'Arm'); axis = at[s + 'ForeArm'] - at[s + 'Arm']; long = np.linalg.norm(axis); r = G - at[s + 'Arm']
        t = r @ (axis / long); t_ = np.clip((t - REACH[0]) / (REACH[1] - REACH[0]), 0, 1); t_ = t_ * t_ * (3 - 2 * t_)
        mine = D[:, own].sum(1); near = np.linalg.norm(r - t[:, None] * (axis / long), axis=1) < 0.075      # (the arm, not the trunk beside it)
        take = np.where(near & (mine > 0.3), t_, 0.0)[:, None]; other = np.ones(len(names), bool); other[own] = False
        give = (D[:, other] * take).sum(1); D[:, other] *= 1 - take; D[:, a] += give; changed |= give > 1e-6
    return changed



def armpits(D, G, names, at):
    """the skin under each arm goes from the chest to the arm in the armpit itself, and the wall of the chest below it stays with
    the chest: D is changed in place; returns the places changed. Between the two turns it hung as a shelf from the chest to the
    arm, and on Gemini avatar_001 one saw through under it (2.66.149; the person, 2026-12-08: 「腋窩不自然」). Turned all the
    way, the arm's skin goes into the chest's and the two meet in a fold"""
    s3 = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    changed = np.zeros(len(D), bool); chest = 'Spine2' if 'Spine2' in names else None
    for s, sg in (('Left', 1), ('Right', -1)):
        if chest is None or any(s + b not in names for b in ('Arm', 'ForeArm')):
            continue
        own = np.array([x.startswith(s) and x[len(s):].startswith(('Arm', 'ForeArm', 'Hand')) for x in names]); a = names.index(s + 'Arm')
        r = G - at[s + 'Arm']; t = sg * r[:, 0]; low = -r[:, 1]
        w = s3(low, *UNDER) * (1 - s3(low, 0.15, 0.20)) * s3(t, -0.08, -0.04) * (1 - s3(t, 0.12, 0.16)) * (1 - s3(np.abs(r[:, 2]), 0.08, 0.12))
        k = np.flatnonzero(w > 0); mine = D[k][:, own].sum(1); goal = (1 - w[k]) * mine + w[k] * s3(t[k], *PIT) * (1 - s3(low[k], *WALL))
        A = D[k] * own; O = D[k] * ~own; none, full = mine < 1e-6, mine > 1 - 1e-6
        A[none], O[full] = 0, 0; A[none, a] = 1; O[full, names.index(chest)] = 1
        D[k] = goal[:, None] * A / A.sum(1, keepdims=True) + (1 - goal)[:, None] * O / O.sum(1, keepdims=True)
        changed[k] |= np.abs(goal - mine) > 1e-6
    return changed


NECK, UP = (0.11, 0.17), (-0.01, 0.02)      # metres from the neck's joint (none above it, or the chin would follow the neck): the neckline, smoothed once more
COLLAR = 0.03, 0.10                # metres from the middle of the body over which the upper arms take hold of the skin of the chest


def collar(D, G, names, at):
    """the skin at the middle of the chest and of the back follows no arm: D is changed in place; returns the places changed.
    The smoothing carried the arms' hold to within a centimetre of the middle, where a vertex has five bones and the GLB keeps
    four: with the arms raised the collar was pulled flat, a tip standing up in its middle (ChatGPT avatar_001 1.3)"""
    own = np.array([x.startswith(('LeftArm', 'RightArm', 'LeftForeArm', 'RightForeArm')) for x in names])
    if 'Spine2' not in names or 'LeftArm' not in at:
        return np.zeros(len(D), bool)
    t = np.clip((np.abs(G[:, 0]) - COLLAR[0]) / (COLLAR[1] - COLLAR[0]), 0, 1); t = t * t * (3 - 2 * t)
    take = np.where(np.abs(G[:, 1] - at['LeftArm'][1]) < 0.25, 1 - t, 0.0)[:, None]; give = (D[:, own] * take).sum(1)
    D[:, own] *= 1 - take; D[:, names.index('Spine2')] += give
    return give > 1e-6


def four(out):
    """the four bones the GLB keeps of each vertex, and their weights: each less the fifth's, so a bone that drops out of the four
    is at nothing when it does. Cut off as they were, two neighbours at the collar kept one 7 % of the arm and the other 7 % of
    the head in its place, and with the arms raised the edge of the neckline stood in bumps a centimetre high (Gemini 1.2)"""
    top = np.argsort(-out, 1)[:, :5]; w = np.take_along_axis(out, top, 1); w4 = w[:, :4] - w[:, 4:]
    flat = w4.sum(1) < 1e-9; w4[flat] = w[flat, :4]                    # (five alike: the four as they are)
    return top[:, :4], w4 / w4.sum(1, keepdims=True)


def smooth(gl, bin_):
    """smooth in the buffer (a bytearray); returns the number of vertices whose weights were smoothed (0: no such rig)"""
    prims = []
    for nd in gl['nodes']:
        if 'mesh' not in nd or 'skin' not in nd:
            continue
        skin = gl['skins'][nd['skin']]
        for p in gl['meshes'][nd['mesh']]['primitives']:
            at = p['attributes']
            if 'JOINTS_0' not in at or 'indices' not in p:
                continue
            W = vg.accessor(gl, bin_, at['WEIGHTS_0']).astype(np.float64)
            prims.append((at, vg.accessor(gl, bin_, at['POSITION']).astype(np.float64), vg.accessor(gl, bin_, at['JOINTS_0']).astype(np.int64),
                          W / np.maximum(W.sum(1, keepdims=True), 1e-12), vg.accessor(gl, bin_, p['indices']).reshape(-1, 3).astype(np.int64), skin))
    if not prims or any(p[5] is not prims[0][5] for p in prims):
        return 0
    skin = prims[0][5]; nj = len(skin['joints']); world, _ = vg.world_matrices(gl)
    at_joint = [world[i][:3, 3] for i in skin['joints'] if gl['nodes'][i].get('name') in JOINTS]
    if len(at_joint) != len(JOINTS):
        return 0                                                       # not these joints by these names: left as it is
    start = np.cumsum([0] + [len(p[1]) for p in prims])
    P = np.concatenate([p[1] for p in prims]); J = np.concatenate([p[2] for p in prims]); W = np.concatenate([p[3] for p in prims])
    F = np.concatenate([p[4] + start[k] for k, p in enumerate(prims)])
    _, inv = np.unique(np.round(P, 4), axis=0, return_inverse=True); inv = inv.ravel(); n = int(inv.max()) + 1
    cnt = np.bincount(inv, minlength=n).astype(float)
    full = np.zeros((len(P), nj)); np.add.at(full, (np.arange(len(P))[:, None].repeat(4, 1), J), W)
    D = np.zeros((n, nj)); np.add.at(D, inv, full); D /= cnt[:, None]
    G = np.zeros((n, 3)); np.add.at(G, inv, P); G /= cnt[:, None]
    e = inv[np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])]; e = e[e[:, 0] != e[:, 1]]
    e = np.unique(np.concatenate([e, e[:, ::-1]]), axis=0)
    dist = np.min([np.linalg.norm(G - c, axis=1) for c in at_joint], axis=0)
    m = 1 - np.clip((dist - FULL) / (NONE - FULL), 0, 1)
    deg = np.maximum(np.bincount(e[:, 0], minlength=n), 1).astype(float)
    def mean(m):
        for _ in range(ROUNDS):
            S = np.zeros_like(D); np.add.at(S, e[:, 0], D[e[:, 1]]); S /= deg[:, None]
            D[:] += (STEP * m)[:, None] * (S - D)
    mean(m)
    names = [gl['nodes'][i].get('name') for i in skin['joints']]
    at_ = {x: world[i][:3, 3] for x, i in zip(names, skin['joints'])}
    bent = upper_arms(D, G, names, at_); bent |= armpits(D, G, names, at_); bent |= elbows(D, G, names, at_)
    bent |= collar(D, G, names, at_)
    if 'Neck' in at_:
        r = G - at_['Neck']; down = 1 - np.clip((r[:, 1] - UP[0]) / (UP[1] - UP[0]), 0, 1)
        near = down * (1 - np.clip((np.linalg.norm(r, axis=1) - NECK[0]) / (NECK[1] - NECK[0]), 0, 1)); mean(near); bent |= near > 0
        bent |= collar(D, G, names, at_)           # (that carried the arms' hold back to the middle: ChatGPT's neckline folded)
    top, w4 = four(D[inv])
    top[w4 == 0] = 0                                                   # glTF: a joint with no weight is joint 0
    touched = (m > 0)[inv] | bent[inv]
    for k, (at, *_x) in enumerate(prims):
        rows = np.flatnonzero(touched[start[k]:start[k + 1]])
        for idx, arr in ((at['JOINTS_0'], top[start[k]:start[k + 1]]), (at['WEIGHTS_0'], w4[start[k]:start[k + 1]])):
            a = gl['accessors'][idx]; v = gl['bufferViews'][a['bufferView']]; f = FMT[a['componentType']]
            off = v.get('byteOffset', 0) + a.get('byteOffset', 0); step = v.get('byteStride') or struct.calcsize('<4' + f)
            if idx == at['WEIGHTS_0'] and f != 'f':                    # normalized integers: the four still add up to the whole
                q = np.floor(arr * (255 if f == 'B' else 65535)); q[:, 0] += (255 if f == 'B' else 65535) - q.sum(1); arr = q
            for i in rows:
                struct.pack_into('<4' + f, bin_, off + i * step, *([float(x) for x in arr[i]] if f == 'f' else [int(x) for x in arr[i]]))
    return int(touched.sum())


def write(gl, bin_, dst):
    js = json.dumps(gl, ensure_ascii=False, separators=(',', ':')).encode('utf-8'); js += b' ' * (-len(js) % 4)
    bin_ = bytes(bin_) + b'\x00' * (-len(bin_) % 4)
    with open(dst, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack('<I4s', len(js), b'JSON')); f.write(js); f.write(struct.pack('<I4s', len(bin_), b'BIN\x00')); f.write(bin_)


def main(argv=None):
    a = (argv or sys.argv)[1:]
    src, dst = a[0], a[1] if len(a) > 1 else a[0]
    gl, bin_ = vg.load_glb(src); bin_ = bytearray(bin_)
    n = smooth(gl, bin_)
    if n or dst != src:
        write(gl, bin_, dst)
    print(f'skin_smooth: {n} 個頂點的骨架權重在肩關節和髖關節周圍抹順了，手肘的過渡對準關節（{FULL * 100:g} 公分內全抹，{NONE * 100:g} 公分外不動；{ROUNDS} 次）' if n
          else 'skin_smooth: 這個骨架沒有 LeftArm／RightArm／LeftUpLeg／RightUpLeg，不動')
    return 0


if __name__ == '__main__':
    sys.exit(main())
