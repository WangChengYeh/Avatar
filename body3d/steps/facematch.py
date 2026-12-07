"""The light drawn on the face in the close-ups, made the same in all (2.66.126). The image tool lights every
close-up a little differently (Gemini avatar_001 v193-v200: neighbours 11-16 of 255 apart on the same skin, through
three redraws), and where two meet the face comes out in patches. The five close-ups that see the face are compared
on the skin they share: each place's common colour is the mean of them all, those facing it most counting most, and of
the same place on the other half of the face (a face lit from one side is levelled). Each photo's broad difference (FAR)
from it is taken off in Lab, so nothing turns grey; where nothing is shared it fades out; below the chin, on hair and in
detail finer than FAR nothing is changed. The bake and the check before it read WORK/matched/<photo>.png.
    python facematch.py WORK_DIR PHOTOS"""
import json, os, shutil, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
VIEWS = (0, 45, 90, 270, 315)
TWIN = 0.006           # m: the same place on the other half of the face is within this
FAR = 0.010            # m: broader than this is light, finer is the face
FADE = 0.012           # m: how far past the shared skin the change fades out
MOST = (12.0, 5.0, 5.0)     # L (0-100), a, b: no pixel is changed by more
ODD = 18.0             # L: further apart than this is not light but a feature out of place
LEAST = 300            # points two close-ups must share
CHIN = (0.015, 0.0)    # m above the chin: all of it, none of it


def field(shape, col, row, delta, s):
    """(h, w, 3): the broad delta (points at col, row) over the photo of s px/m, faded where there are no points"""
    h, w = shape; k = 4; H, W = h // k + 1, w // k + 1
    i = np.clip((row / k).astype(int), 0, H - 1) * W + np.clip((col / k).astype(int), 0, W - 1)
    have = (np.bincount(i, minlength=H * W) > 0).reshape(H, W).astype(np.float32)
    n = np.maximum(np.bincount(i, minlength=H * W), 1)
    mean = np.stack([np.bincount(i, delta[:, c], H * W) / n for c in range(3)], -1).reshape(H, W, 3).astype(np.float32)
    blur = lambda a, r: cv2.GaussianBlur(a, (0, 0), max(r * s / k, 0.5))
    wide = blur(have, FAR)
    d = blur(mean * have[..., None], FAR) / np.maximum(wide, 1e-4)[..., None]
    solid = cv2.morphologyEx(have, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    on = np.clip(2 * blur(solid, FADE), 0, 1); on = on * on * (3 - 2 * on)
    return cv2.resize(d * on[..., None], (w, h), interpolation=cv2.INTER_LINEAR)


def apply(image, d, weight):
    """image BGR uint8, its Lab moved by -d where weight"""
    import skin_tone
    lab = skin_tone.lab_of(image.astype(np.float32))
    return np.clip(skin_tone.bgr_of(lab - np.clip(d, -np.array(MOST), np.array(MOST)) * weight[..., None]), 0, 255).round().astype(np.uint8)


def main(work, photos):
    import check_turnaround as ct, skin_tone
    work, photos = Path(work), Path(photos); out = work / 'matched'
    shutil.rmtree(out, ignore_errors=True)
    cams = json.loads((work / 'cams33.json').read_text()); name = 'head_{:03d}deg'.format
    if name(0) not in cams or not (work / 'uvmesh.npz').is_file() or not (work / 'face_lm33.npy').is_file():
        return
    with np.load(work / 'uvmesh.npz') as m:
        P, N = ct.head_surface_samples(m['pos'], m['nrm'], m['tri'])
    c0 = cams[name(0)]; chin = float((c0['cv'] - np.load(work / 'face_lm33.npy')[152, 1]) / c0['s'])
    k = P[:, 1] > chin; P, N = P[k], N[k]
    seen = {}
    def look(a, image):
        c = cams[name(a)]; grey, mask = ct.read_view(photos, work, name(a))
        col, row, _, ok = ct.projected_samples(P, N, c, cv2.GaussianBlur(grey, (0, 0), 3), mask)
        col, row = ct.camera_project(P, c)
        ok = ok & (np.einsum('ij,ij->i', N, ct.camera_toward(P, c)) > 0.4)
        soft = cv2.GaussianBlur(image, (0, 0), 3)
        xy = [np.clip(np.round(v).astype(int), 0, n - 1) for v, n in ((row, image.shape[0]), (col, image.shape[1]))]
        bgr = soft[xy[0], xy[1]].astype(np.float32)
        seen[a] = col, row, skin_tone.lab_of(bgr), ok & (skin_tone.skin_weight(bgr) > 0.5) & (bgr @ [0.114, 0.587, 0.299] > 100)
    images = {}
    for a in VIEWS:
        image = cv2.imread(str(photos / f'{name(a)}.jpg'))
        if name(a) in cams and image is not None:
            images[a] = image; look(a, image)
    if len(images) < 2:
        return
    from scipy.spatial import cKDTree
    far, twin = cKDTree(P).query(P * [-1, 1, 1]); far = far < TWIN
    total, weight = np.zeros((len(P), 3)), np.zeros(len(P))
    for a, (_, _, lab, ok) in seen.items():
        w = ok * np.clip(np.einsum('ij,ij->i', N, ct.camera_toward(P, cams[name(a)])) - 0.4, 0, 1)
        for v, l in ((w, lab), (w[twin] * far, lab[twin])):
            total += v[:, None] * l; weight += v
    known = weight > 0.05; target = total / np.maximum(weight, 1e-6)[:, None]
    for a, image in images.items():
        col, row, lab, ok = seen[a]; d = lab - target; ok = ok & known
        if ok.sum() < LEAST:
            continue
        ok &= np.abs(d[:, 0] - np.median(d[ok, 0])) < ODD
        c = cams[name(a)]
        f = field(image.shape[:2], col[ok], row[ok], d[ok], c['s'])
        y = (c['cv'] - np.arange(image.shape[0])) / c['s'] - chin
        w = skin_tone.skin_weight(image.astype(np.float32)).astype(np.float32)
        w = cv2.GaussianBlur(w, (0, 0), max(0.0015 * c['s'], 1)) * np.clip((y - CHIN[1]) / (CHIN[0] - CHIN[1]), 0, 1)[:, None]
        new = apply(image, f, w); out.mkdir(exist_ok=True); cv2.imwrite(str(out / f'{name(a)}.png'), new)
        look(a, new)
        e = (seen[a][2] - target)[ok]
        print(f'facematch {name(a)}: L from the common light {np.median(np.abs(d[ok, 0])):.1f} -> {np.median(np.abs(e[:, 0])):.1f}, '
              f'mean change {-np.mean(d[ok], 0).round(1)}, {int(ok.sum())} points', flush=True)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
