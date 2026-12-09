"""The lower edge of a garment on a leg, drawn as one line.

The user, 2026-12-02, with the result in an app: "衣服不對，幫忙檢查". Her leggings end at the ankle in a straight hem
in every photo; in the result the hem was a staircase, up to 3 cm high, slanting across the shin. Each texel of the
surface takes the photo that faces it most; the photos do not agree to the centimetre on where the hem is (they are
drawn, not taken), so round the leg the hem jumps wherever the winning photo changes.

even(points, colour): on each lower leg apart, the surface is split into the two colours found there (cloth and skin);
the height of the edge between them is read in every direction round the leg, the heights are evened out round the
leg (a middle value over a quarter turn: a hem may slant, it does not jump; one that rises and falls by no more
than LEVEL_MAX is level), and the texels that are on the wrong side
of the evened edge take the colour of the right side. A leg with one colour (bare, or covered to the foot) is left
alone, and so is an edge that would have to move further than MOVE_MAX."""
import cv2
import numpy as np

ZONE = (0.03, 0.26)          # of the body's height, from the floor: where the hem of trousers, leggings or a long skirt lies
BINS = 48                    # directions round the leg
APART = 28.0                 # the two colours are two things from this distance in Lab on (cloth and skin; shades of one are closer)
SHARE_MIN = 0.06             # each of the two has at least this share of the zone
WINDOW = 13                  # directions the middle value is taken over (a quarter turn)
LEVEL_MAX = 0.05             # metres: an edge that rises and falls by no more than this round one leg is a level hem the photos
                             # place differently (Gemini avatar_001: 3.1 and 3.4 cm, her leggings' hems level in all 24 photos)
PAIR_MAX = 0.03              # metres: two level hems, one on each leg, no further apart than this are one pair at one height
MOVE_MAX = 0.04              # metres an edge may be moved in one direction
EDGE = 0.008                 # metres: this near the edge as painted the two colours are mixed
NEXT = 0.03                  # metres beyond the recoloured band that its new colour is read over
SOFT = 0.002                 # metres over which the two colours are mixed at the evened edge


def _lab(colour_bgr):
    return cv2.cvtColor(np.clip(colour_bgr, 0, 255).astype(np.uint8).reshape(-1, 1, 3), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)


def edge_heights(theta_bin, y, upper):
    """the height in each direction that best parts the upper colour from the lower one; nan where a direction has
    only one of them"""
    out = np.full(BINS, np.nan)
    for b in range(BINS):
        q = theta_bin == b
        if q.sum() < 20 or upper[q].all() or not upper[q].any():
            continue
        o = np.argsort(y[q]); yy = y[q][o]; up = upper[q][o].astype(np.int64)
        wrong = np.cumsum(up) + (len(up) - np.arange(1, len(up) + 1) - (up.sum() - np.cumsum(up)))    # upper below + lower above, the cut after each texel
        k = int(np.argmin(wrong)); out[b] = yy[k] if k + 1 >= len(yy) else 0.5 * (yy[k] + yy[k + 1])
    return out


def at_edge(tb, y, h):
    """which texels lie on the edge as the photos painted it, its steps from one direction to the next included: the
    two colours are mixed there, and once the edge is moved what is left is a thin brown line (Gemini avatar_001
    Release 0.11: an orange line above each hem and a small square on her right ankle)"""
    three = np.stack([np.roll(h, k) for k in (-1, 0, 1)])
    lo = np.where(np.isfinite(three), three, np.inf).min(0); hi = np.where(np.isfinite(three), three, -np.inf).max(0)
    return (y > lo[tb] - EDGE) & (y < hi[tb] + EDGE)


def colours(tb, colour, use, whole):
    """per direction the middle colour of the texels `use`, evened over the directions next to it; `whole` where a
    direction has none"""
    out = np.array([np.median(colour[q], 0) if q.sum() >= 20 else whole for q in (use & (tb == b) for b in range(BINS))])
    return sum(np.roll(out, k, 0) for k in (-1, 0, 1)) / 3


def evened(h):
    """the heights round the leg without their jumps: the middle value over WINDOW directions, then a short mean"""
    ok = np.isfinite(h)
    if ok.sum() < BINS // 2:
        return None
    filled = np.interp(np.arange(BINS), np.nonzero(ok)[0], h[ok], period=BINS)
    idx = (np.arange(BINS)[:, None] + np.arange(-(WINDOW // 2), WINDOW // 2 + 1)[None, :]) % BINS
    med = np.median(filled[idx], 1)
    idx = (np.arange(BINS)[:, None] + np.arange(-2, 3)[None, :]) % BINS
    out = med[idx].mean(1)
    if np.ptp(out) <= LEVEL_MAX:                    # the photos disagreeing, not a hem cut on a slant: one height all round
        out[:] = np.median(filled)
    return out


def edges(points, colour, log=lambda *a: None):
    """{leg: what was read of the garment's lower edge on it, or None when the lower leg has one colour}: the texels of
    the zone (sel), their places (P), which are the upper colour, their direction round the leg (tb), the edge's
    height in each direction (h) and evened (new), and which texels are neither colour (off)"""
    y0 = float(points[:, 1].min()) if len(points) else 0.0; height = float(np.ptp(points[:, 1])) if len(points) else 1.0; legs = {}
    for side, sg in (('左腿', 1), ('右腿', -1)):
        sel = np.nonzero((points[:, 0] * sg > 0) & (points[:, 1] > y0 + ZONE[0] * height) & (points[:, 1] < y0 + ZONE[1] * height)
                         & (np.abs(points[:, 0]) < 0.25 * height))[0]
        legs[side] = None
        if len(sel) < 2000:
            continue
        P = points[sel]; lab = _lab(colour[sel])
        pick = np.random.default_rng(0).choice(len(sel), min(len(sel), 60000), replace=False)
        _, lbl, cen = cv2.kmeans(lab[pick], 2, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 3, cv2.KMEANS_PP_CENTERS)
        share = np.bincount(lbl.ravel(), minlength=2) / len(pick)
        if np.linalg.norm(cen[0] - cen[1]) < APART or share.min() < SHARE_MIN:
            log(f'hem {side}: one colour on the lower leg, left alone'); continue
        which = np.argmin(np.linalg.norm(lab[:, None, :] - cen[None], axis=2), 1)
        top = int(P[which == 1, 1].mean() > P[which == 0, 1].mean()); upper = which == top
        axis = np.array([np.median(P[:, 0]), np.median(P[:, 2])])
        tb = (np.floor((np.arctan2(P[:, 2] - axis[1], P[:, 0] - axis[0]) + np.pi) / (2 * np.pi) * BINS).astype(int)) % BINS
        h = edge_heights(tb, P[:, 1], upper); new = evened(h)
        if new is None:
            log(f'hem {side}: no edge found round the leg, left alone'); continue
        far = np.linalg.norm(lab - cen[which], axis=1) / np.linalg.norm(cen[0] - cen[1])
        off = (far > 0.5) | at_edge(tb, P[:, 1], h)     # neither colour: the two mixed, or a smudge
        legs[side] = dict(sel=sel, P=P, upper=upper, tb=tb, h=h, new=new, off=off)
    return legs


def even(points, colour, log=print):
    """colour (float, BGR, one row per texel at `points`) with the hems of the lower legs evened; returns how many
    texels changed colour on each leg"""
    y0 = float(points[:, 1].min()); read = edges(points, colour, log); changed = {s: 0 for s in read}
    legs = {s: d for s, d in read.items() if d is not None}
    level = [s for s, d in legs.items() if np.ptp(d['new']) == 0]
    if len(level) == 2 and abs(legs[level[0]]['new'][0] - legs[level[1]]['new'][0]) <= PAIR_MAX:
        both = 0.5 * (legs[level[0]]['new'][0] + legs[level[1]]['new'][0])                    # a pair of trouser legs ends at one height
        for s in level:
            legs[s]['new'][:] = both
    for side, d in legs.items():
        sel, P, upper, tb, h, new, off = (d[k] for k in ('sel', 'P', 'upper', 'tb', 'h', 'new', 'off'))
        move = np.abs(np.where(np.isfinite(h), h, new) - new)
        if move.max() > MOVE_MAX:
            log(f'hem {side}: the edge would have to move {100 * move.max():.1f} cm, left alone'); continue
        up_col = np.median(colour[sel][upper], 0); low_col = np.median(colour[sel][~upper], 0)
        y = P[:, 1]; reach = move.max() + 0.015; mine = colour[sel]
        up_col = colours(tb, mine, upper & ~off & (y > new[tb] + reach) & (y < new[tb] + reach + NEXT), up_col)
        low_col = colours(tb, mine, ~upper & ~off & (y < new[tb] - reach) & (y > new[tb] - reach - NEXT), low_col)
        axis = np.median(P[:, 0]), np.median(P[:, 2])                                       # between two directions, between their colours
        t = (np.arctan2(P[:, 2] - axis[1], P[:, 0] - axis[0]) + np.pi) / (2 * np.pi) * BINS - 0.5
        b0 = np.floor(t).astype(int); t = (t - b0)[:, None]; mix = lambda c: (1 - t) * c[b0 % BINS] + t * c[(b0 + 1) % BINS]
        up_col, low_col = mix(up_col), mix(low_col)
        f = np.clip((P[:, 1] - new[tb]) / SOFT * 0.5 + 0.5, 0, 1)[:, None]                 # 1 above the evened edge
        band = np.abs(P[:, 1] - new[tb]) < move.max() + 0.015                               # only near the edge: the rest keeps its own colour
        wrong = band & ((upper & (f[:, 0] < 0.5)) | (~upper & (f[:, 0] > 0.5)) | (np.abs(f[:, 0] - 0.5) < 0.5) | off)
        colour[sel[wrong]] = (f[wrong] * up_col[wrong] + (1 - f[wrong]) * low_col[wrong]).astype(colour.dtype)
        changed[side] = int(wrong.sum())
        log(f'hem {side}: the edge was between {100 * (np.nanmin(h) - y0):.1f} and {100 * (np.nanmax(h) - y0):.1f} cm from the floor '
            f'({100 * (np.nanmax(h) - np.nanmin(h)):.1f} cm apart), evened to {100 * (new.min() - y0):.1f}-{100 * (new.max() - y0):.1f} cm; '
            f'{changed[side]} texels recoloured')
    return changed


WAIST = 0.05                 # metres above and below the top of her model's trousers: where their edge is looked for
WAIST_MOVE = 0.03            # metres the waist's edge may be moved in one direction


def waist(points, colour, part, log=print):
    """the top edge of the trousers as one line round the waist, in place (2.67.1; ChatGPT avatar_001 Release 1.5: a step
    in front, where the photo that paints it changes). part: per point 0 her skin, 1 the top, 2 the trousers
    (garment_edges.parts). The edge's height, read in every direction, is drawn again as a curve that rises and falls at
    most twice round the body; texels on its wrong side take the colour of the right one. Returns how many changed"""
    low = part == 2
    if low.sum() < 2000:
        return 0
    top = float(np.percentile(points[low, 1], 99.5)); wide = np.abs(points[low & (points[:, 1] > top - 0.03), 0]).max() + 0.02
    sel = np.nonzero((np.abs(points[:, 1] - top) < WAIST) & (np.abs(points[:, 0]) < wide) & (part != 1))[0]
    if len(sel) < 2000:
        return 0
    P = points[sel]; y = P[:, 1]; lab = _lab(colour[sel])
    skin, cloth = np.median(lab[y > top + 0.7 * WAIST], 0), np.median(lab[y < top - 0.7 * WAIST], 0)
    n2 = float(((skin - cloth) ** 2).sum())
    if n2 < APART ** 2:
        log('waist: the trousers and the skin have one colour, left alone'); return 0
    t = (lab - cloth) @ (skin - cloth) / n2; upper = t > 0.5
    ang = np.arctan2(P[:, 2] - np.median(P[:, 2]), P[:, 0] - np.median(P[:, 0]))
    tb = np.floor((ang + np.pi) / (2 * np.pi) * BINS).astype(int) % BINS
    h = edge_heights(tb, y, upper); ok = np.isfinite(h)
    if ok.sum() < 0.75 * BINS:
        log('waist: no edge found round the body, left alone'); return 0
    basis = lambda a: np.stack([np.ones_like(a), np.cos(a), np.sin(a), np.cos(2 * a), np.sin(2 * a)], -1)
    mid = (np.arange(BINS) + 0.5) / BINS * 2 * np.pi - np.pi; A, w = basis(mid[ok]), np.ones(ok.sum())
    for _ in range(10):                                     # a direction off the curve by 5 mm and more counts for less
        q = np.linalg.lstsq(A * w[:, None], h[ok] * w, rcond=None)[0]; w = 1 / np.sqrt(1 + ((A @ q - h[ok]) / 0.005) ** 2)
    move = np.abs(h[ok] - A @ q)
    if move.max() > WAIST_MOVE:
        log(f'waist: the edge would have to move {100 * move.max():.1f} cm, left alone'); return 0
    off = y - basis(ang) @ q; reach = move.max() + 0.006; mine = colour[sel]
    up_col = colours(tb, mine, upper & (off > reach) & (off < reach + NEXT), np.median(mine[upper], 0))
    low_col = colours(tb, mine, ~upper & (off < -reach) & (off > -reach - NEXT), np.median(mine[~upper], 0))
    u = (ang + np.pi) / (2 * np.pi) * BINS - 0.5; b0 = np.floor(u).astype(int); u = (u - b0)[:, None]
    mix = lambda c: (1 - u) * c[b0 % BINS] + u * c[(b0 + 1) % BINS]
    f = np.clip(off / SOFT * 0.5 + 0.5, 0, 1)
    k = np.clip((reach + 0.004 - np.abs(off)) / 0.004, 0, 1)      # the whole band: what is left of the old edge shows as a thin line
    want = f[:, None] * mix(up_col) + (1 - f[:, None]) * mix(low_col)
    colour[sel] = (mine + k[:, None] * (want - mine)).astype(colour.dtype)
    log(f'waist: the edge was up to {1000 * move.max():.0f} mm off its line; {int((k > 0.5).sum())} texels recoloured')
    return int((k > 0.5).sum())
