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


def match(final, X, cut, target, log=print):
    """final: (N, 3) BGR 0-255 texel colours (changed in place); X: (N, 3) texel positions, y up, metres;
    cut: height of the neck cut (hull_head.npz). Skin below the chin is brought to target; the face is not touched:
    the ramp runs from 2 cm to 6 cm above the neck cut (Gemini avatar_001: neck cut 1.38 m, chin about 1.44 m)."""
    low = (1 - smoothstep(cut + 0.02, cut + 0.06, X[:, 1])).astype(np.float32)
    w = skin_weight(final).astype(np.float32) * low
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
