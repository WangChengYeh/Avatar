#!/usr/bin/env python3
"""figure_photos.py — the one place the 33 photos of a figure are read from: as the image tool drew them, and corrected.

The person, 2026-12-03: 「使用模型的部分有模組化，使用33照片也要模組化，AI 畫出圖是一張原圖，修正後的是另一張正確圖」,
and: 「重畫之後，光不對就要check」. The image tool draws every photo with its own light (Gemini avatar_001: the right of
the frame 24 % brighter than what faces the camera, in every level photo; the spec is a soft light from all round that
stays in the studio). The bake has undone that since 2.46.0, on the texture alone: every other program went on reading
the photo as drawn, so the result (light undone) was compared with photos that still had it.

Two pictures of every photo, and who uses which:
    original(name)    as the image tool drew it: the file in the photos folder, never changed. What the photo check
                      (gate 1) judges, what the outline is cut from, what the person looked at.
    corrected(name)   the same picture with its light undone: brightness as the front photo's, no light from the side.
                      Made once per run, after the bake has measured the light (write), kept in WORK/photos_corrected.
                      What the result is compared with.
    light(name)       what was measured and undone: {'gain', 'side', 'left'} ('left': what is still there afterwards)

    write(photos, work)        make the corrected pictures of a run (run_all, after the bake)
    rows(work)                 the check of the light, photo by photo (gate 4)

The numbers are the bake's (colour_gain.json, colour_side.json, colour_left.json): measured in one place, used by all."""
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'steps'))
import ease

FOLDER = 'photos_corrected'
# the light from the side of a photo, as the bake solves it: its brightness is exp(side x (how far the surface is turned
# to the camera's right, -1 .. 1)) times the surface's own. 0.05 is 5 % from facing to turned right
LIGHT_PASS = ease.rule('gate4.LIGHT_SIDE_PASS', 0.05)      # this little: as the spec asks, nothing to undo worth the name
LIGHT_FAIL = ease.rule('gate4.LIGHT_SIDE_FAIL', 0.38)      # this much is the end of what the bake undoes (bake33.SIDE_MAX 0.40): not corrected in full
LEFT_FAIL = ease.rule('gate4.LIGHT_LEFT_FAIL', 0.05)       # still there after the correction: the correction did not hold for this photo
RINGS = (('水平全身', lambda n: n[:2].isdigit()), ('俯角 30°', lambda n: n.startswith('el30')), ('仰角 20°', lambda n: n.startswith('low20')),
         ('頭部放大圖', lambda n: n.startswith('head')))


def _json(work, name):
    f = os.path.join(work or '', name)
    return json.load(open(f)) if work and os.path.isfile(f) else {}


class Photos:
    """the photos of one figure in one run. folder: the photos as drawn; work: the run's work folder, or None before
    a run has measured the light"""

    def __init__(self, folder, work=None):
        self.folder, self.work = folder, work
        self._gain, self._side, self._left = _json(work, 'colour_gain.json'), _json(work, 'colour_side.json'), _json(work, 'colour_left.json')

    def path(self, name):
        return os.path.join(self.folder, name + '.jpg')

    def original(self, name):
        """the photo as the image tool drew it (BGR), or None"""
        return cv2.imread(self.path(name))

    def has_corrected(self, name):
        return bool(self.work) and os.path.isfile(os.path.join(self.work, FOLDER, name + '.jpg'))

    def corrected(self, name):
        """the photo with its light undone (BGR). No such picture (the run has not measured the light yet, or this
        photo was not among those it balanced): an error, not the original in its place"""
        if not self.has_corrected(name):
            raise FileNotFoundError(f'{name}: 沒有修正過光的那一張（{os.path.join(self.work or "?", FOLDER)}）；先跑完貼圖那一步')
        return cv2.imread(os.path.join(self.work, FOLDER, name + '.jpg'))

    def light(self, name):
        """{'gain': the factor that brings its brightness to the front photo's, 'side': the light from its camera's
        right that was undone, 'left': what a second measurement still finds}; None where the bake measured nothing"""
        if name not in self._gain and name not in self._side:
            return None
        return dict(gain=float(self._gain.get(name, 1.0)), side=float(self._side.get(name, 0.0)),
                    left=(float(self._left[name]) if name in self._left else None))


def _turned_right(V, F, cam, size, full):
    """for every pixel of a photo, how far the surface it shows is turned to the camera's right (-1 .. 1), and where
    the model is. Flat faces, smoothed; spread a little past the model's outline (the photo's own outline is not it)"""
    import camera
    import part_compare
    tri = V[F]; N = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    g = np.clip(N @ camera.axes(cam['phi'], cam['th'])[0] * 100 + 128, 0, 255).astype(np.uint8)
    im, mk = part_compare.render(V, F, np.stack([g, g, g], 1), cam, size, full)
    f = (im[..., 0].astype(np.float32) - 128) / 100; f[~mk] = 0
    w = cv2.GaussianBlur(mk.astype(np.float32), (0, 0), 6)
    return cv2.GaussianBlur(f, (0, 0), 6) / np.maximum(w, 1e-3), w > 0.02


def write(photos, work, mesh=None, say=print):
    """the corrected picture of every photo the bake measured, into WORK/photos_corrected; returns their names.
    mesh: the run's surface in the frame of its cameras (body_mh.ply of the MakeHuman template, else body33s.ply)"""
    import trimesh
    P = Photos(photos, work)
    cams = _json(work, 'cams33.json')
    mesh = mesh or next((os.path.join(work, f) for f in ('body_mh.ply', 'body33s.ply') if os.path.isfile(os.path.join(work, f))), None)
    if not cams or not mesh or not (P._gain or P._side):
        say('figure_photos: 這一次沒有量到光（沒有 colour_gain.json／colour_side.json）或沒有網格：沒有修正的照片'); return []
    m = trimesh.load(mesh, process=False); V, F = np.asarray(m.vertices, float), np.asarray(m.faces)
    dst = os.path.join(work, FOLDER); os.makedirs(dst, exist_ok=True); done = []
    for n, c in sorted(cams.items()):
        lt = P.light(n); im = P.original(n); mk = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0)
        if lt is None or im is None or mk is None:
            continue
        f, near = _turned_right(V, F, c, im.shape[0], mk.shape[0])
        k = lt['gain'] * np.exp(-lt['side'] * f)
        out = np.clip(im.astype(np.float32) * k[..., None], 0, 255)
        # the background stays as drawn, and so does the rim where figure and background mix: a factor below 1 on
        # the white next to her drew a grey line round the darkened side (Gemini avatar_001, 04_135deg_back_left)
        person = cv2.resize(mk, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        a_ = cv2.GaussianBlur(cv2.erode(person.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 1.0)[..., None]
        out = a_ * out + (1 - a_) * im
        cv2.imwrite(os.path.join(dst, n + '.jpg'), out.astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 97]); done.append(n)
    say(f'figure_photos: {len(done)} 張照片的光修正好了，放在 {dst}（原圖沒有動）')
    return done


def rows(work):
    """the check of the light, one row per ring of photos (the worst photo of each): [{'ring', 'level', 'worst', 'line'}].
    PASS: no light from the side worth undoing. WARN: there was, and the program undid it (the corrected picture is
    the one compared from here on). FAIL: more than the program undoes, or still there after the correction: that
    photo is drawn again with the light of the spec"""
    P = Photos('', work); out = []
    for ring, has in RINGS:
        mine = {n: P.light(n) for n in sorted(set(P._gain) | set(P._side)) if has(n)}
        if not mine:
            continue
        def level(lt):
            if abs(lt['side']) >= LIGHT_FAIL or (lt['left'] is not None and abs(lt['left']) > LEFT_FAIL):
                return 'FAIL'
            return 'WARN' if abs(lt['side']) > LIGHT_PASS else 'PASS'
        order = {'FAIL': 2, 'WARN': 1, 'PASS': 0}
        worst = max(mine, key=lambda n: (order[level(mine[n])], abs(mine[n]['side'])))
        lv, lt = level(mine[worst]), mine[worst]
        n_bad = sum(1 for v in mine.values() if level(v) != 'PASS')
        pct = 100 * (np.exp(abs(lt['side'])) - 1)
        msg = (f'[{lv}] 照片的光 {ring}（{len(mine)} 張）: 側光最大的是 {worst}：轉向相機{"右" if lt["side"] > 0 else "左"}邊的面比正對相機的面亮 {pct:.0f}%'
               f'（側光 {lt["side"]:+.2f}；應 ≤ {LIGHT_PASS:g}，≥ {LIGHT_FAIL:g} 判 FAIL：規格是四面八方固定的柔光，光不跟著相機轉）')
        if lt['left'] is not None:
            msg += f'；修正之後再量還剩 {lt["left"]:+.2f}（> {LEFT_FAIL:g} 判 FAIL）'
        if lv == 'WARN':
            msg += f' → {n_bad} 張的光不是規格的光，程式修正了（{FOLDER}/ 裡是修正後的那一張，成品和它比；原圖沒有動）。重畫這幾張時光要照場景那一段'
        elif lv == 'FAIL':
            msg += ' → 這張的光程式修不回來，重畫：光照場景那一段，四面八方均勻，光不跟著相機轉'
        out.append(dict(ring=ring, level=lv, worst=worst, value=round(lt['side'], 4), line=msg))
    return out


if __name__ == '__main__':
    if len(sys.argv) > 2:
        write(sys.argv[2], sys.argv[1])
    for r in rows(sys.argv[1]):
        print(r['line'])
