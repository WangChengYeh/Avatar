"""Two things about the clothes that the garment edges against the photos do not see.

The user, 2026-12-02, with the result in an app: "衣服不對，幫忙檢查". The edge of each garment against the level photos
(part_compare, a mean distance in mm) passed, and the result had a staircase for a hem and a light stripe down the
inside of one thigh. Both are measured here on the result alone, no photo needed:

- hems(glb): on each lower leg that ends in a garment, the height of the garment's lower edge in every direction
  round the leg, and how far the highest is from the lowest (steps/hems.py reads it; the bake evens it).
- between_legs(glb): the inside of the thighs (what faces the other leg) against the range of colours the rest of
  the legs has at the same heights: no photo sees it, and it is filled in from around it, so it has no colour of its own.

usage: python clothes_check.py GLB"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'steps'))
import ease
import hems as hem_edges
import part_compare

HEM_PASS, HEM_FAIL = ease.rule('gate4.HEM_STEP_PASS', 1.0), ease.rule('gate4.HEM_STEP_FAIL', 2.0)             # cm between the highest and the lowest of a hem round one leg
INNER_PASS, INNER_FAIL = ease.rule('gate4.INNER_LEG_PASS', 12.0), ease.rule('gate4.INNER_LEG_FAIL', 20.0)       # of 255: the inside of the thighs against the legs
THIGH = (0.28, 0.44)                                             # of the height, from the floor: knee to crotch
PER_FACE = 40                                                    # colours read on each triangle


def surface(path, keep):
    """points on the triangles `keep` picks (a function of centres, normals, height -> mask), with the colour and the
    normal at each"""
    V, F, _, skin = part_compare.load_glb(path, textured=True); UV, which, texs = skin
    tri = V[F]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
    cen = tri.mean(1)
    if (np.einsum('ij,ij->i', n, cen - V.mean(0)) > 0).mean() < 0.5:
        n = -n
    floor = float(V[:, 1].min()); height = float(np.ptp(V[:, 1]))
    q = np.nonzero(keep(cen - [0, floor, 0], n, height))[0]
    rng = np.random.default_rng(0); P, C, N = [], [], []
    for f in q:
        b = rng.dirichlet([1, 1, 1], size=PER_FACE); tex = texs[which[f]]; h, w = tex.shape[:2]; uv = b @ UV[f]
        P.append(b @ tri[f]); N.append(np.repeat(n[f][None], PER_FACE, 0))
        C.append(tex[np.clip(((1 - uv[:, 1]) * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)])
    if not P:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)), floor, height
    return np.concatenate(P), np.concatenate(C).astype(np.float32), np.concatenate(N), floor, height


def hems(path):
    """[{'leg', 'level', 'low', 'high', 'step', 'line'}], one for each lower leg with a garment's edge on it"""
    P, C, _, floor, height = surface(path, lambda c, n, H: (c[:, 1] > hem_edges.ZONE[0] * H) & (c[:, 1] < hem_edges.ZONE[1] * H) & (np.abs(c[:, 0]) < 0.25 * H))
    rows = []
    for leg, d in hem_edges.edges(P, C).items():
        if d is None:
            continue
        h = d['h'][np.isfinite(d['h'])]
        if len(h) < hem_edges.BINS // 2:
            continue
        low, high = 100 * (np.percentile(h, 5) - floor), 100 * (np.percentile(h, 95) - floor); step = high - low
        level = 'PASS' if step <= HEM_PASS else 'WARN' if step <= HEM_FAIL else 'FAIL'
        rows.append(dict(leg=leg, level=level, low=low, high=high, step=step,
                         line=f'[{level}] 褲腳的邊 {leg}: 繞腿一圈，邊的高度從離地 {low:.1f} 到 {high:.1f} 公分，差 {step:.1f} 公分'
                              f'（應 ≤ {HEM_PASS:g}，> {HEM_FAIL:g} 判 FAIL：照片裡的褲腳是一條線，差這麼多就是鋸齒或斜的）'))
    return rows


def between_legs(path):
    """{'level', 'off', 'inner', 'legs', 'line'} or None when there is nothing between the legs to read"""
    def keep(c, n, H):
        return (c[:, 1] > THIGH[0] * H) & (c[:, 1] < THIGH[1] * H) & (np.abs(c[:, 0]) < 0.25 * H)
    P, C, N, floor, height = surface(path, keep)
    if len(P) < 1000:
        return None
    lum = C @ [0.114, 0.587, 0.299]; inner = (-np.sign(P[:, 0]) * N[:, 0] > 0.7) & (np.abs(P[:, 0]) < 0.04 * height)
    if inner.sum() < 300:
        return None
    worst, where = -1.0, None
    for lo in np.arange(THIGH[0], THIGH[1] - 0.039, 0.04):         # in steps of height: a hem may cross the thigh
        band = (P[:, 1] - floor > lo * height) & (P[:, 1] - floor <= (lo + 0.04) * height)
        if (band & inner).sum() < 60 or (band & ~inner).sum() < 200:
            continue
        # against the range of the rest of the legs at this height, not their middle: where the edge of a garment crosses
        # the thigh the rest has two colours, and the inside has the same two (the synthetic figure's shorts, 113 of 255
        # from the middle and nothing wrong). What counts is a colour the rest of the leg does not have
        rest = lum[band & ~inner]; lo_, hi_ = np.percentile(rest, 3), np.percentile(rest, 97); mid = float(np.median(rest))
        off = max(np.percentile(lum[band & inner], 97) - hi_, lo_ - np.percentile(lum[band & inner], 3), 0.0)
        if off > worst:
            worst, where = float(off), (100 * lo * height, mid)
    if where is None:
        return None
    level = 'PASS' if worst <= INNER_PASS else 'WARN' if worst <= INNER_FAIL else 'FAIL'
    return dict(level=level, off=worst, at=where[0], legs=where[1],
                line=f'[{level}] 兩腿之間的顏色: 大腿內側和同一段腿的其他地方最多超出 {worst:.0f}／255（離地 {where[0]:.0f} 公分那一段，腿是 {where[1]:.0f}；'
                     f'應 ≤ {INNER_PASS:g}，> {INNER_FAIL:g} 判 FAIL：沒有照片看得到大腿內側，顏色不一樣就是別處的顏色漏進來）')


if __name__ == '__main__':
    for r in hems(sys.argv[1]):
        print(r['line'])
    r = between_legs(sys.argv[1])
    if r:
        print(r['line'])
