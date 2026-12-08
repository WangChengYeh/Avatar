"""Skin tone of the body against her original look (2.66.107).

The person, 2026-12-07, on Gemini avatar_001 (decision 50): "Check 要做，但是鎖住，所以不重生圖，上色時要修正".
Gemini drew the body darker than her look image IMG_4852 (skin below the face L* 56 against 71) while the face
close-ups match it (67 against 64); the photos are frozen, so the bake brings the body's skin to the look instead.

measure(image, below)  the median Lab of the skin in a picture, below a fraction of its height (the face left out)
match(final, X, cut, target)  in the bake: skin texels below the chin take the target's lightness and colour

The target sits in the model lock as "skin": {"L", "a", "b"} (python body3d/skin_tone.py LOOK.jpg prints it); a lock
without it bakes as before. CIE Lab, L 0-100, a and b around 0.

    python body3d/skin_tone.py IMG_4852.JPG [--below 0.33]       the target for a model lock
    python body3d/skin_tone.py photo.jpg --below 0.22 --target lock.json   a photo against it (numbers only)
"""
import json, sys
import cv2, numpy as np

HUE = (3, 20)          # OpenCV hue (0-180) of skin; the pink top is ~170, the hair 8-15 but dark (V) or saturated
SAT = (35, 170)
VAL = 100         # value (0-255): dark brown hair is 60-80; the skin she was drawn with ~140-200
GAIN = (0.8, 1.4)      # how far the lightness may be pulled
SHIFT = 8.0            # and a, b at most this far


def lab_of(bgr):
    """uint8 or float 0-255 BGR, any shape (..., 3) -> float Lab (L 0-100)"""
    a = np.asarray(bgr, np.float32).reshape(-1, 1, 3) / 255.0
    return cv2.cvtColor(np.clip(a, 0, 1), cv2.COLOR_BGR2LAB).reshape(np.shape(bgr))


def bgr_of(lab):
    a = np.asarray(lab, np.float32).reshape(-1, 1, 3)
    return (np.clip(cv2.cvtColor(a, cv2.COLOR_LAB2BGR), 0, 1) * 255).reshape(np.shape(lab))


def skin_weight(bgr):
    """0..1 per pixel: how much this colour is skin (soft at the edges of the hue and saturation bands)"""
    hsv = cv2.cvtColor(np.clip(np.asarray(bgr, np.float32), 0, 255).astype(np.uint8).reshape(-1, 1, 3),
                       cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(np.float32)
    h, s, v = hsv[:, 0], hsv[:, 1], hsv[:, 2]

    def band(x, lo, hi, soft):
        return np.clip((x - lo + soft) / soft, 0, 1) * np.clip((hi + soft - x) / soft, 0, 1)
    return (band(h, HUE[0], HUE[1], 2) * band(s, SAT[0], SAT[1], 12) * np.clip((v - VAL + 15) / 15, 0, 1)).reshape(np.shape(bgr)[:-1])


NEAR_TOP = 8.0         # a, b: a top this close to the skin in colour cannot be told from it by colour
VOX = 0.003            # m: neighbours on this grid decide together


def against_top(bgr, X, top, low):
    """0..1 per texel: skin and not the top, or None when the two cannot be told apart. `top`: the texels under the
    model's top. A fixed hue band called part of a warm pink strap skin, texel by texel, and lightened it in patches
    (Gemini avatar_001 Releases 0.9, 0.10). Here each texel lies somewhere between the top's own colour and the skin's
    (Lab a, b: shading does not count), and neighbours decide together, so an edge stays one line."""
    from scipy import ndimage as ndi
    w = skin_weight(bgr); sure = (w > 0.5) & (low > 0.5) & ~top
    if top.sum() < 500 or sure.sum() < 1000:
        return None
    ab = lab_of(bgr)[:, 1:]; cs = np.median(ab[sure], 0); ct = np.median(ab[top], 0); d = cs - ct; n = float(np.hypot(*d))
    if n < NEAR_TOP:
        return None
    t = np.clip((ab - ct) @ d / n ** 2, 0, 1)                        # 0 the top's colour, 1 the skin's
    k = np.flatnonzero(low > 0); g = (X[k] - X[k].min(0)) / VOX + 2; ijk = np.floor(g + 0.5).astype(int); dims = tuple(ijk.max(0) + 4)
    at = np.ravel_multi_index(ijk.T, dims); size = int(np.prod(dims))
    num = ndi.gaussian_filter(np.bincount(at, t[k], size).reshape(dims).astype(np.float32), 1.0, truncate=2.5)
    den = ndi.gaussian_filter(np.bincount(at, minlength=size).reshape(dims).astype(np.float32), 1.0, truncate=2.5)
    # read between the grid's points: read at the nearest one, the edge of the strap came out in steps
    near = np.concatenate([ndi.map_coordinates(num, c.T, order=1) / np.maximum(ndi.map_coordinates(den, c.T, order=1), 1e-6)
                           for c in np.array_split(g, max(1, len(g) // 1_000_000))])
    out = np.zeros(len(bgr), np.float32); out[k] = smoothstep(0.3, 0.7, near)
    v = cv2.cvtColor(np.clip(bgr, 0, 255).astype(np.uint8).reshape(-1, 1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)[:, 2].astype(np.float32)
    return out * np.clip((v - VAL + 15) / 15, 0, 1)                  # dark hair and the trousers stay


def measure(img, below=0.0):
    """median Lab of the skin in a picture below `below` of its height -> dict(L, a, b, n)"""
    w = skin_weight(img)
    w[:int(below * img.shape[0])] = 0
    m = w > 0.5
    if m.sum() < 200:
        return None
    lab = lab_of(img)[m]
    L, a, b = np.median(lab, 0)
    return dict(L=round(float(L), 1), a=round(float(a), 1), b=round(float(b), 1), n=int(m.sum()))


def smoothstep(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def match(final, X, cut, target, log=print, top=None, chin=None):
    """final: (N, 3) BGR 0-255 texel colours (changed in place); X: (N, 3) texel positions, y up, metres;
    cut: height of the neck cut (fused_head.npz). Skin below the chin is brought to target; the face is not touched:
    the ramp runs from 2 cm to 6 cm above the neck cut (Gemini avatar_001: neck cut 1.38 m, chin about 1.44 m).
    top: which texels lie under the model's top (garment_edges.parts == 1), to tell the skin from it (against_top)
    chin: the height of her chin, m: the ramp ends under it (a chin nearer the neck cut came out pale)"""
    hi = cut + 0.06 if chin is None else min(cut + 0.06, chin - 0.004)
    low = (1 - smoothstep(min(cut + 0.02, hi - 0.03), hi, X[:, 1])).astype(np.float32)
    w = skin_weight(final).astype(np.float32) * low
    if top is not None:
        t = against_top(final, X, top, low)
        if t is not None:
            w = t * low
    sel = w > 0.5
    if sel.sum() < 1000:
        log('膚色：下巴以下找不到皮膚，不調')
        return None
    lab = lab_of(final[sel])
    L0, a0, b0 = np.median(lab, 0)
    gain = float(np.clip(target['L'] / max(L0, 1.0), *GAIN))
    da = float(np.clip(target['a'] - a0, -SHIFT, SHIFT)); db = float(np.clip(target['b'] - b0, -SHIFT, SHIFT))
    k = np.nonzero(w > 0.01)[0]
    for a0_ in range(0, len(k), 2_000_000):
        kk = k[a0_:a0_ + 2_000_000]
        lab = lab_of(final[kk]); ww = w[kk, None]
        new = lab.copy(); new[:, 0] = np.clip(lab[:, 0] * gain, 0, 100); new[:, 1] += da; new[:, 2] += db
        final[kk] = (1 - ww) * final[kk] + ww * bgr_of(new)
    log('膚色：下巴以下的皮膚 L* %.1f a %.1f b %.1f → 目標 L* %.1f a %.1f b %.1f（亮度 ×%.2f，%d 個貼圖點）'
        % (L0, a0, b0, target['L'], target['a'], target['b'], gain, int(sel.sum())))
    return dict(L=float(L0), a=float(a0), b=float(b0), gain=gain, da=da, db=db)


FACE_NEAR = 0.005      # m: how far round a texel counts


def match_face(final, X, cut, target, log=print, chin=None):
    """the face's skin after match(): where the close-ups were drawn darker and greyer than the body now is, the face is
    lifted to the target's lightness and colour (Gemini avatar_001 v200: face L* 63 b 12.5 beside
    a body of L* 71 b 16, in her look the same skin). Never darkened, never made less warm; the light and the features
    on it stay, all of it moves together. It takes over where match()'s ramp ends."""
    hi = cut + 0.06 if chin is None else min(cut + 0.06, chin - 0.004)
    up = smoothstep(min(cut + 0.02, hi - 0.03), hi, X[:, 1]).astype(np.float32)
    k = np.flatnonzero(up > 0)
    w = skin_weight(final[k]).astype(np.float32)
    if (w > 0.5).sum() < 1000:
        return None
    # neighbours decide together: the bright strands in the hair are not skin, the lips and the rims of the eyes go along
    from scipy import ndimage as ndi
    g = (X[k] - X[k].min(0)) / VOX + 2; ijk = np.floor(g + 0.5).astype(int); dims = tuple(ijk.max(0) + 4)
    at = np.ravel_multi_index(ijk.T, dims); size = int(np.prod(dims)); blur = lambda v: ndi.gaussian_filter(v, FACE_NEAR / VOX)
    num = blur(np.bincount(at, w, size).reshape(dims).astype(np.float32)); den = blur(np.bincount(at, minlength=size).reshape(dims).astype(np.float32))
    read = lambda v: np.concatenate([ndi.map_coordinates(v, c.T, order=1) for c in np.array_split(g, max(1, len(g) // 1_000_000))])
    skin = smoothstep(0.35, 0.75, read(num) / np.maximum(read(den), 1e-6)).astype(np.float32)
    sel = (w > 0.5) & (skin > 0.5) & (up[k] > 0.5); w = skin * up[k]
    if sel.sum() < 1000:
        return None
    lab = lab_of(final[k])
    L0, a0, b0 = np.median(lab[sel], 0)
    gain = float(np.clip(target['L'] / max(L0, 1.0), 1.0, 1.15))
    da, db = (float(np.clip(target[c] - v, 0, SHIFT)) for c, v in (('a', a0), ('b', b0)))
    lab[:, 0] = np.minimum(lab[:, 0] * gain, 97); lab[:, 1] += da; lab[:, 2] += db
    final[k] = (1 - w[:, None]) * final[k] + w[:, None] * bgr_of(lab)
    log('膚色：臉 L* %.1f a %.1f b %.1f，亮度 ×%.2f、a %+.1f、b %+.1f' % (L0, a0, b0, gain, da, db))
    return dict(L=float(L0), a=float(a0), b=float(b0), gain=gain, da=da, db=db)


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('image')
    ap.add_argument('--below', type=float, default=0.33, help='leave out the top of the picture (the face), as a fraction')
    ap.add_argument('--target', help='a model lock with "skin": print the difference')
    a = ap.parse_args()
    img = cv2.imread(a.image)
    if img is None:
        sys.exit(f'讀不到 {a.image}')
    m = measure(img, a.below)
    if m is None:
        sys.exit('找不到皮膚')
    print(json.dumps({'skin': {k: m[k] for k in 'Lab'}}, ensure_ascii=False))
    if a.target:
        t = json.load(open(a.target)).get('skin')
        if t:
            print('[INFO] 膚色：照片 L* %.1f，目標 L* %.1f（差 %+.1f）；a %+.1f、b %+.1f'
                  % (m['L'], t['L'], m['L'] - t['L'], m['a'] - t['a'], m['b'] - t['b']))
