"""The model's hair fine-tuned to the photos drawn so far (the person, 2026-12-06, decision 33 A: 「背面照之後調頭髮的寬度
和高度；兩張側面照之後再調髮髻的大小和位置（也要 review）」). The body is fitted to the front photo (model_build.fit);
from behind it has the same outline, so the back photo adds only the hair: seen from straight behind the bun lies over
the head (shrunk by 40 % it moved 92 px of a 1024 px back photo), so the back and front tune the hair's size and
height, and the two side photos, where the bun stands out, its size and place.

fit(P, angles, keys, start) moves the hair_fit parameters `keys` (model_wear.adjust) from `start` so the model's
outline above the shoulders lies on the photos' at `angles`: the mean overlap (IoU) of the head band, by coordinate
descent with halving steps. The model is the one guides.the_model loaded; it is put back as it was"""
import numpy as np

STAGES = {'round': ((0, 90, 180, 270), ('scale', 'shift_y', 'bun_y', 'bun_z', 'bun_scale', 'shift_z')),
          'back': ((0, 180), ('scale', 'shift_y')),
          'sides': ((0, 90, 180, 270), ('bun_y', 'bun_z', 'bun_scale', 'shift_z')),
          # after the head close-ups (stage 1.5): the whole head again, the hair on all eight level photos (the person,
          # 2026-12-07: 「頭部放大圖畫完之後：整個頭，用微整型，包含頭髮」)
          # The bun is not moved here: moved, the hair under it stayed and tore off into a tail on the side views, and
          # the hair was made wider with its height, over the temples and the ears (ChatGPT avatar_001 v173,
          # 2026-12-07 「頭髮有對嗎？」). HEADS_START: the bun as the asset has it, changed softly; its width tuned apart
          'heads': ((0, 45, 90, 135, 180, 225, 270, 315), ('scale', 'scale_x', 'shift_y', 'shift_z', 'bun_scale'))}
HEADS_START = {'bun_mm': [0.0, 0.0, 0.0], 'bun_depth': 1.0, 'bun_turn_deg': 0.0, 'bun_soft_mm': [0, 25], 'bun_near_mm': 60}
STEP = {'scale': 0.03, 'scale_x': 0.03, 'shift_y': 3.0, 'shift_z': 3.0, 'bun_y': 6.0, 'bun_z': 6.0, 'bun_scale': 0.08}
LIMIT = {'scale': (0.85, 1.2), 'scale_x': (0.85, 1.2), 'shift_y': (-25, 25), 'shift_z': (-25, 25), 'bun_y': (-70, 40), 'bun_z': (-40, 40), 'bun_scale': (0.5, 1.6)}


def get(fit, k):
    fit = fit or {}
    if k in ('scale', 'scale_x'):                     # scale: the height and depth; scale_x: the width (a list [x, y, z])
        sc = fit.get('scale', 1.0)
        return float(sc[0 if k == 'scale_x' else 1]) if isinstance(sc, (list, tuple)) else float(sc)
    if k == 'bun_scale':
        return float(fit.get('bun_scale', 1.0))
    vec, i = ('shift_mm', 'xyz'.index(k[-1])) if k.startswith('shift') else ('bun_mm', 'xyz'.index(k[-1]))
    return float((list(fit.get(vec) or [0, 0, 0]) + [0, 0, 0])[i])


def put(fit, k, x):
    fit = dict(fit or {})
    if k in ('scale', 'scale_x'):
        sc = fit.get('scale', 1.0)
        v = [float(c) for c in sc] if isinstance(sc, (list, tuple)) else [float(sc)] * 3
        if k == 'scale_x':
            v[0] = round(float(x), 4)
        elif isinstance(sc, (list, tuple)):
            v[1] = v[2] = round(float(x), 4)
        else:
            fit['scale'] = round(float(x), 4)
            return fit
        fit['scale'] = v
        return fit
    if k == 'bun_scale':
        fit[k] = round(float(x), 4)
        return fit
    vec, i = ('shift_mm', 'xyz'.index(k[-1])) if k.startswith('shift') else ('bun_mm', 'xyz'.index(k[-1]))
    v = (list(fit.get(vec) or [0, 0, 0]) + [0, 0, 0])[:3]; v[i] = round(float(x), 2); fit[vec] = v
    return fit


def head_band(mask, L):
    """the part of a figure's outline above the shoulders: the band from the head top 0.16 of the height down, within
    0.15 of the height of the middle"""
    h = L['floor'] - L['top']; rows = np.flatnonzero(mask.any(1))
    if not len(rows):
        return np.zeros_like(mask)
    t = rows[0]; out = np.zeros_like(mask); c = int(L['cx']); w = int(0.15 * h)
    out[t:int(t + 0.16 * h), max(0, c - w):c + w] = mask[t:int(t + 0.16 * h), max(0, c - w):c + w]
    return out


def fit(P, angles, keys, start, render=None, rounds=3, say=lambda *a: None, close=False):
    """(the tuned hair_fit, its mean head-band IoU, the IoU it started from). render(angle, hair_fit) -> a mask the size
    of the photos (default: the model picture of guides/shape_guide with that hair_fit). close: measured on the head
    close-ups (head_<angle>deg) against the model drawn in their frame (close_mask), not on the full-body photos, whose
    head is a few dozen pixels: there a smaller bun scored higher than her own (ChatGPT avatar_001 v173, bun_scale
    0.825 against a bun as large as the asset's)"""
    import guides
    if close:
        names = {a: f'head_{a:03d}deg' for a in angles}
        masks = {a: P.mask(names[a]) > 0 for a in angles if P.has(names[a]) and P.has(guides.FULL[a]) and P.mask(names[a]) is not None}
        band = {a: guides.head_rows(m) for a, m in masks.items()}
        want = {a: m[band[a]] for a, m in masks.items()}
        cut = lambda a, m: m[band[a]]
        if render is None:
            render = lambda a, f, shape: close_mask(P, a, f, shape)
    else:
        L = guides.front_lines(P.mask(guides.FULL[0]))
        masks = {a: P.mask(guides.FULL[a]) > 0 for a in angles if P.has(guides.FULL[a])}
        want = {a: head_band(m, L) for a, m in masks.items()}
        cut = lambda a, m: head_band(m, L)
        if render is None:
            render = model_mask
    def score(fit_):
        s = []
        for a in masks:
            got = cut(a, render(a, fit_, masks[a].shape))
            u = (got | want[a]).sum()
            s.append((got & want[a]).sum() / u if u else 0.0)
        return float(np.mean(s)) if s else 0.0
    cur = dict(start or {}); best = s0 = score(cur); steps = {k: STEP[k] for k in keys}
    for _ in range(rounds):
        for k in keys:
            for sgn in (1, -1):
                moved = False
                for _ in range(8):                     # on along this way while it gets better
                    x = min(max(get(cur, k) + sgn * steps[k], LIMIT[k][0]), LIMIT[k][1])
                    if x == get(cur, k):
                        break
                    trial = put(cur, k, x); s = score(trial)
                    if s <= best + 1e-4:
                        break
                    cur, best, moved = trial, s, True; say(f'{k} {x:g}: {s:.4f}')
                if moved:
                    break
        steps = {k: v / 2 for k, v in steps.items()}
    return cur, best, s0


def close_mask(P, angle, hair_fit, shape, k=2):
    """the outline of the loaded model wearing `hair_fit` in the frame of the head close-up at `angle` (guides.head_warp:
    the full-body photo's head enlarged 4x), drawn `k` times the full-body photo's size. Not scaled onto her head as the
    close-ups' base is (guides.fit_head): its size is what is tuned"""
    import cv2, guides, shape_guide
    kept = shape_guide.HAIR_FIT
    try:
        shape_guide.use_model(shape_guide.TEMPLATE, place=shape_guide.PLACE, wear=shape_guide.WEAR, colours=shape_guide.TINT, hair_fit=hair_fit)
        M = guides.head_warp(P, angle); H, W = P.image(guides.FULL[angle]).shape[:2]
        a_, th_ = guides.model_camera(guides.FULL[angle])
        big = shape_guide.model_picture(H * k, guides.FRONT_HEIGHT[0], a_, th_)
        big = big[0] if isinstance(big, tuple) else big
        M2 = M.copy(); M2[:, :2] /= k
        pic = cv2.warpAffine(big, M2, (W, H), flags=cv2.INTER_AREA, borderValue=(255, 255, 255))
        if pic.shape[:2] != tuple(shape):
            pic = cv2.resize(pic, (shape[1], shape[0]))
        return cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY) < 245
    finally:
        shape_guide.use_model(shape_guide.TEMPLATE, place=shape_guide.PLACE, wear=shape_guide.WEAR, colours=shape_guide.TINT, hair_fit=kept)


def model_mask(angle, hair_fit, shape):
    """the outline of the loaded model wearing `hair_fit`, from the camera of the full-body photo at `angle`"""
    import cv2, guides, shape_guide
    kept = shape_guide.HAIR_FIT
    try:
        shape_guide.use_model(shape_guide.TEMPLATE, place=shape_guide.PLACE, wear=shape_guide.WEAR, colours=shape_guide.TINT, hair_fit=hair_fit)
        a_, th_ = guides.model_camera(guides.FULL[angle])
        pic = shape_guide.model_picture(shape[0], guides.FRONT_HEIGHT[0], a_, th_)
        pic = pic[0] if isinstance(pic, tuple) else pic
        if pic.shape[:2] != tuple(shape):
            pic = cv2.resize(pic, (shape[1], shape[0]))
        return cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY) < 245
    finally:
        shape_guide.use_model(shape_guide.TEMPLATE, place=shape_guide.PLACE, wear=shape_guide.WEAR, colours=shape_guide.TINT, hair_fit=kept)
