"""Gate 4: are the features of the face where the photos have them, and do they have the photos' shape?

Why: the comparison by region (part_compare.py) splits a head into hair and skin only. A nose that is bent, a mouth
that stands out of the profile, an eye a centimetre off are skin on skin: none of it is counted. The user asked
(2026-11-29): the nose must not be distorted, the ears must keep their curve; where is that checked? Nowhere, so far.

What:
1. The three close-ups that show the face (front, 45, 315 deg): the finished model is drawn with the photo's
   registered camera, the 468 face landmarks are found in the photo and in the drawing, and each feature (eyes,
   brows, nose, mouth) is compared twice: where it sits (the mean offset of its landmarks, mm) and its shape (what
   is left after moving it onto the photo's, rms mm).
2. The two side close-ups (90, 270 deg): the line of the face. Row by row between brow and chin, how far the
   model's outline lies from the photo's on the side the face points to (mm), in three bands: brow, nose, mouth
   and chin.
Not in it yet: the ears (no landmarks; planned: the pattern of light and dark inside a box at the ear).

Calibrated on 2026-11-29 (body3d 2.41.0), the largest value of any feature in any view:
    perfect photos (luna, synth1, synth2)   place 5.4 mm   shape 2.0 mm   profile band 1.9 mm (luna, synth1), 4.3 mm
                                            (synth2, run with --force: its cameras are not locked)
    Gemini avatar_001 v026                  place 14.7 mm  shape 4.2 mm   profile band 1.2 mm
    the same photos with body3d 2.38.0      place 11.0 mm  shape 4.0 mm   profile band 17.8 mm
usage: python feature_compare.py WORK PHOTOS MODEL.glb"""
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'steps'))
import camera
import part_compare
sys.path.insert(0, HERE)
import ease
import facemesh

PLACE_PASS, PLACE_FAIL = ease.rule('gate4.PLACE_PASS', 6.0), ease.rule('gate4.PLACE_FAIL', 9.0)            # mm: a feature's place against the photo
SHAPE_PASS, SHAPE_FAIL = ease.rule('gate4.SHAPE_PASS', 2.2), ease.rule('gate4.SHAPE_FAIL', 3.5)            # mm rms: its shape
LINE_PASS, LINE_FAIL = ease.rule('gate4.LINE_PASS', 4.5), ease.rule('gate4.LINE_FAIL', 7.0)              # mm: a band of the side outline of the face
PERFECT = {'place': 5.4, 'shape': 2.0, 'line': 4.3}
FACE_VIEWS = ('head_000deg', 'head_045deg', 'head_315deg')
SIDE_VIEWS = ('head_090deg', 'head_270deg')
BANDS = ('眉', '鼻', '嘴與下巴')
BROW_Y, CHIN_Y = 0.982, 0.873                # of the figure's height: the rows of the face in a side view
NOSE = [1, 2, 4, 5, 6, 19, 94, 97, 98, 168, 195, 197, 326, 327, 48, 64, 278, 294, 115, 344]


def features():
    """name -> landmark indices (MediaPipe face mesh)"""
    P = facemesh.POINTS
    return {'左眼': P['LEFT_EYE'], '右眼': P['RIGHT_EYE'], '左眉': P['LEFT_EYEBROW'], '右眉': P['RIGHT_EYEBROW'], '鼻': NOSE, '嘴': P['LIPS']}


def place_and_shape(photo_lm, model_lm, px_per_mm, groups):
    """{feature: (offset mm, shape rms mm)} of two landmark sets (N, 2) in the same picture frame"""
    out = {}
    for name, idx in groups.items():
        d = (np.asarray(model_lm, float)[idx] - np.asarray(photo_lm, float)[idx]) / px_per_mm
        off = d.mean(0)
        out[name] = (float(np.hypot(*off)), float(np.sqrt(((d - off) ** 2).sum(1).mean())))
    return out


def side_line(photo, model, face_right, rows, px_per_mm):
    """how far the model's outline lies in front of the photo's on the side the face points to, mean per band
    (mm, + = the model stands out). photo, model: boolean masks; rows: (first, last) between brow and chin"""
    d = []
    for y in range(int(rows[0]), int(rows[1])):
        a, b = np.flatnonzero(photo[y]), np.flatnonzero(model[y])
        if len(a) and len(b):
            d.append((b[-1] - a[-1]) if face_right else (a[0] - b[0]))
    if len(d) < 3:
        return None
    d = np.array(d, float) / px_per_mm
    return [float(part.mean()) for part in np.array_split(d, 3)]


def face_rows(work, cams):
    """the heights (m) of her brows and her chin, from the frontal close-up's landmarks (work/face_lm33.npy, the
    reconstruction's); None without them. The fixed shares of the figure's height (BROW_Y, CHIN_Y) put the brows
    7.7 cm too high on Gemini avatar_001 v150 (her bun counts in the height): the 'brow' band measured the hair at the
    top of her forehead, 7.5-9.2 mm behind the photos, where the brows themselves were 1.9-2.3 mm"""
    try:
        lm = np.load(os.path.join(work, 'face_lm33.npy')); c0 = cams['head_000deg']
        fd = np.load(os.path.join(HERE, 'data', 'mh_face.npz'))
        y = (c0['cv'] - lm[:, 1]) / c0['s']
        brow = float(y[np.unique(np.r_[fd['brow_l'].ravel(), fd['brow_r'].ravel()])].mean()); chin = float(y[152])
        return (brow, chin) if brow > chin else None
    except (OSError, KeyError, IndexError, ValueError):
        return None


def _level(value, lo, hi):
    return 'FAIL' if value > hi else 'WARN' if value > lo else 'PASS'


def _worse(a, b):
    return max(a, b, key=('PASS', 'WARN', 'FAIL').index)


def compare(work, photos, glb):
    """{'views': [{view, kind: 'face' | 'side', level, features | bands, worst, ...}], 'level'}"""
    if facemesh.available():
        raise RuntimeError(facemesh.available())
    cams = json.load(open(os.path.join(work, 'cams33.json')))
    V, F, _, skin = part_compare.load_glb(glb, textured=True)
    height = float(V[:, 1].max() - V[:, 1].min()); floor = float(V[:, 1].min())
    groups = features()

    def landmarks(im):
        L = facemesh.find(im); h, w = im.shape[:2]
        return None if L is None else L[:, :2] * [w, h]

    rows = []
    for n in FACE_VIEWS:
        im = cv2.imread(os.path.join(photos, n + '.jpg'))
        if im is None or n not in cams:
            continue
        full = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0).shape[0]
        drawn, _ = part_compare.paint(V, F, skin, cams[n], im.shape[0], full)
        a, b = landmarks(im), landmarks(drawn)
        if a is None or b is None:
            rows.append(dict(view=n, kind='face', level='WARN', features={}, worst='',
                             note='找不到臉：' + ('照片' if a is None else '成品')))
            continue
        res = place_and_shape(a, b, cams[n]['s'] * im.shape[0] / full / 1000, groups)
        level = 'PASS'
        for place, shape in res.values():
            level = _worse(level, _worse(_level(place, PLACE_PASS, PLACE_FAIL), _level(shape, SHAPE_PASS, SHAPE_FAIL)))
        worst = max(res, key=lambda k: max(res[k][0] / PLACE_FAIL, res[k][1] / SHAPE_FAIL))
        rows.append(dict(view=n, kind='face', level=level, worst=worst,
                         features={k: [round(v[0], 1), round(v[1], 1)] for k, v in res.items()}))
    for n in SIDE_VIEWS:
        m = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0)
        if m is None or n not in cams:
            continue
        c = cams[n]; shape = m.shape
        col, row = camera.project(V, c)
        drawn = np.zeros(shape, np.uint8)
        for t in np.round(np.stack([col, row], 1)[F[(V[F][:, :, 1] > floor + 0.82 * height).any(1)]]).astype(np.int32):
            cv2.fillConvexPoly(drawn, t, 1)
        ys = [camera.project(np.array([[0.0, v, 0.0]]), c)[1][0] for v in (face_rows(work, cams) or (floor + BROW_Y * height, floor + CHIN_Y * height))]
        bands = side_line(m > 127, drawn > 0, camera.axes(c['phi'], c['th'])[0][2] > 0, (min(ys), max(ys)), c['s'] / 1000)
        if bands is None:
            rows.append(dict(view=n, kind='side', level='WARN', bands={}, worst='', note='量不到側臉的線'))
            continue
        level = 'PASS'
        for v in bands:
            level = _worse(level, _level(abs(v), LINE_PASS, LINE_FAIL))
        rows.append(dict(view=n, kind='side', level=level, worst=BANDS[int(np.argmax(np.abs(bands)))],
                         bands={k: round(v, 1) for k, v in zip(BANDS, bands)}))
    level = 'PASS'
    for r in rows:
        level = _worse(level, r['level'])
    return dict(views=rows, level=level)


def lines(res):
    """the report lines of the acceptance: one per close-up"""
    out = []
    for r in res['views']:
        if r.get('note'):
            out.append(f'[{r["level"]}] {r["view"]} 五官: {r["note"]}，這一張沒有比')
            continue
        if r['kind'] == 'face':
            txt = '、'.join(f'{k} 位置差 {v[0]:.1f} mm／形狀差 {v[1]:.1f} mm' for k, v in r['features'].items())
            rule = (f'位置應 ≤ {PLACE_PASS:g} mm，> {PLACE_FAIL:g} mm 判 FAIL；形狀應 ≤ {SHAPE_PASS:g} mm，> {SHAPE_FAIL:g} mm 判 FAIL；'
                    f'完美照片 ≤ {PERFECT["place"]:g}／{PERFECT["shape"]:g} mm')
            tip = f'成品在這個角度的「{r["worst"]}」和照片差最多。先看第 2 關的「正面／斜面一致性」：這張放大圖和正面放大圖對不上時要重畫這一張；對得上，就是模型的臉在這個方向的形狀不對'
        else:
            txt = '、'.join(f'{k} {v:+.1f} mm' for k, v in r['bands'].items())
            rule = (f'側臉的線，正值是成品比照片凸出；每一段應在 ±{LINE_PASS:g} mm 內，超過 ±{LINE_FAIL:g} mm 判 FAIL；'
                    f'完美照片 ±{PERFECT["line"]:g} mm 內')
            tip = f'成品的側臉在「{r["worst"]}」這一段和照片的輪廓差最多：是模型臉部的前後位置（深度）不對'
        msg = f'[{r["level"]}] {r["view"]} 五官: {txt}（{rule}）'
        if r['level'] != 'PASS':
            msg += ' → ' + tip
        out.append(msg)
    return out


if __name__ == '__main__':
    result = compare(*sys.argv[1:4])
    print('\n'.join(lines(result)))
    sys.exit(1 if result['level'] == 'FAIL' else 0)
