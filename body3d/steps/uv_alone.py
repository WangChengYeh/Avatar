"""No two faces of a texture on the same texels (2.66.117). Blender's smart_project folds an island over itself where the
surface is crumpled: 32 faces at the tip of Gemini avatar_001's bust lay on one another, took one another's colour, and
the top had a dark patch there. A covered face moves to an empty spot of the sheet; the rest of the
layout stays (packing it all again cost a third of the resolution)."""
import numpy as np

SIZE = 2048


def covered(uv, size=SIZE):
    """which faces (n, 3, 2) lose more than a twentieth of their texels to a later face, as bake33 draws them (a face under half covered still
    showed a dark triangle). Faces under three texels
    are not judged"""
    P = np.asarray(uv, float) * size; ids = np.full((size, size), -1, np.int64); want = np.zeros(len(P), np.int64)
    for i, (a, b, c) in enumerate(P):
        lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c) - 0.5).astype(int), 0)
        hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c) - 0.5).astype(int), size - 1)
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if (hi < lo).any() or abs(d) < 1e-9:
            continue
        x = np.arange(lo[0], hi[0] + 1) + 0.5 - a[0]; y = (np.arange(lo[1], hi[1] + 1) + 0.5 - a[1])[:, None]
        u = (x * (c[1] - a[1]) - y * (c[0] - a[0])) / d; v = ((b[0] - a[0]) * y - (b[1] - a[1]) * x) / d
        ins = (u > 0) & (v > 0) & (u + v < 1)
        want[i] = int(ins.sum()); ids[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1][ins] = i
    own = np.bincount(ids[ids >= 0], minlength=len(P))
    return (want >= 3) & (own < 0.95 * want)


def flat(tri3):
    """(n, 3, 3) faces in space -> (n, 3, 2) their true shapes, lying flat"""
    e1 = tri3[:, 1] - tri3[:, 0]; e2 = tri3[:, 2] - tri3[:, 0]; l1 = np.linalg.norm(e1, axis=1) + 1e-12
    out = np.zeros((len(tri3), 3, 2)); out[:, 1, 0] = l1; out[:, 2, 0] = (e1 * e2).sum(1) / l1
    out[:, 2, 1] = np.linalg.norm(np.cross(e1, e2), axis=1) / l1
    return out


GRID = 1024            # the empty spots are looked for on this grid


def occupied(uv, grid=GRID):
    """(grid, grid) which cells a face touches: its bounding box cell by cell, drawn as a triangle one cell wider all round"""
    occ = np.zeros((grid, grid), bool)
    for a, b, c in np.asarray(uv, float) * grid:
        lo = np.clip(np.floor(np.minimum(np.minimum(a, b), c)).astype(int) - 1, 0, grid - 1)
        hi = np.clip(np.floor(np.maximum(np.maximum(a, b), c)).astype(int) + 1, 0, grid - 1)
        x = np.arange(lo[0], hi[0] + 1) + 0.5; y = (np.arange(lo[1], hi[1] + 1) + 0.5)[:, None]
        ins = np.ones((len(y), x.size), bool); d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); sg = 1 if d >= 0 else -1
        for p, q in ((a, b), (b, c), (c, a)):
            e = q - p; ins &= sg * (e[0] * (y - p[1]) - e[1] * (x - p[0])) >= -1.6 * np.hypot(*e)
        occ[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1] |= ins
    return occ


def place(uv, bad, shapes, grid=GRID):
    """uv (n, 3, 2) with the faces `bad` moved to empty spots, at their `shapes` (len(bad), 3, 2); the largest first. A
    face with no room stays where it was. -> (uv, how many moved)"""
    uv = np.array(uv, float); rest = np.ones(len(uv), bool); rest[bad] = False
    occ = occupied(uv[rest], grid); moved = 0
    size = np.ptp(shapes, axis=1)
    for k in np.argsort(-size.max(1)):
        w, h = (np.ceil(size[k] * grid).astype(int) + 2)
        if w >= grid or h >= grid:
            continue
        I = np.pad(np.cumsum(np.cumsum(occ, 0, dtype=np.int64), 1), ((1, 0), (1, 0)))
        free = np.argwhere(I[h:, w:] - I[:-h, w:] - I[h:, :-w] + I[:-h, :-w] == 0)
        if not len(free):
            occ |= occupied(uv[[bad[k]]], grid)
            continue
        y, x = free[0]; uv[bad[k]] = shapes[k] - shapes[k].min(0) + (np.array([x, y]) + 1) / grid
        occ[y:y + h, x:x + w] = True; moved += 1
    return uv, moved


def spread(uv, tri3, log=print):
    """uv (n, 3, 2) of one texture, tri3 (n, 3, 3) the faces in space -> uv with the covered faces on spots of their own"""
    bad = np.flatnonzero(covered(uv))
    if not len(bad):
        return uv
    t = np.asarray(uv, float); a2 = np.abs((t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 1, 1] - t[:, 0, 1]) * (t[:, 2, 0] - t[:, 0, 0]))
    a3 = np.linalg.norm(np.cross(tri3[:, 1] - tri3[:, 0], tri3[:, 2] - tri3[:, 0]), axis=1)
    out, moved = place(uv, bad, flat(tri3[bad]) * np.sqrt(a2.sum() / a3.sum()))
    log('UV: %d of %d faces lay under another, %d moved to empty spots' % (len(bad), len(uv), moved))
    return out
