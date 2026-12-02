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

    def measured(self):
        """True when this run has measured the light of its photos (the bake has run)"""
        return bool(self._gain or self._side)

    def to_compare(self, name):
        """the picture a result is compared with: the corrected one once the run has measured the light (an error when
        that photo's is missing), the photo as drawn before that (a check run by hand on a folder without a bake)"""
        if self.measured() and self.light(name) is not None:
            return self.corrected(name)
        return self.original(name)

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


def undo(im, person, turned, gain=1.0, side=0.0):
    """a photo with its light undone: every pixel of the figure times gain x exp(-side x how far its surface is turned
    to the camera's right). The background stays as drawn, and so does the rim where figure and background mix: a
    factor below 1 on the white next to her drew a grey line round the darkened side"""
    out = np.clip(im.astype(np.float32) * (gain * np.exp(-side * turned))[..., None], 0, 255)
    a_ = cv2.GaussianBlur(cv2.erode(person.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 1.0)[..., None]
    return (a_ * out + (1 - a_) * im).astype(np.uint8)


def side_from_mirror(im_a, turned_a, person_a, im_b, turned_b, person_b, axis):
    """the light from the side of two pictures that should be mirror images of each other about the column `axis`: a
    front or back photo and itself (her left and right halves), a left photo and the right one. What is turned to the
    camera's right in one is turned to its left in the other; with one light beside the camera the first is brighter
    by exp(side x the difference of the two turns). (side, the pixels it was read from)"""
    W = im_a.shape[1]; M = np.float32([[-1, 0, 2 * axis], [0, 1, 0]])
    flip = lambda x, how=cv2.INTER_LINEAR: cv2.warpAffine(x, M, (W, x.shape[0]), flags=how)
    soft = lambda x: np.log(np.maximum(cv2.GaussianBlur(x.astype(np.float32).sum(2), (0, 0), 4), 1))
    both = cv2.erode((person_a & (flip(person_b.astype(np.uint8), cv2.INTER_NEAREST) > 0)).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
    d = (soft(im_a) - soft(flip(im_b)))[both]; x = (turned_a - flip(turned_b))[both]
    keep = (np.abs(d - np.median(d)) < 0.35) & (np.abs(x) > 0.3) if len(d) else np.zeros(0, bool)      # not a strap against skin; turned enough to tell
    if keep.sum() < 2000:
        return None, int(keep.sum())
    return float((d[keep] * x[keep]).sum() / (x[keep] ** 2).sum()), int(keep.sum())


STAGE_MAX = 0.40           # as bake33.SIDE_MAX: more than this is not undone here either
NO_LIGHT = 0.01            # a side light below this is none: the corrected picture is the original, byte for byte
USED = 'photos_corrected'  # in a run's output folder: the photos the run works on
RECORD = 'photo_light.json'


ROUNDS = 4                 # the light is read, undone, and read again


def stage_light(images, masks, V, F, cam_of, axis):
    """the light of a ring of photos while they are being drawn, before any result exists: ({angle: {'side', 'by'}},
    {angle: how far each pixel's surface is turned to its camera's right}).
    images, masks: {angle: BGR, outline}; V, F: the model under them; cam_of(angle): its camera for a picture
    cam['size'] large; axis: the column the ring's pictures mirror about. A front or back photo is read against itself,
    a photo to one side against the photo to the other; a photo with nothing to be read against takes the mean of the
    others ('by': 'itself' | 'pair' | 'others'), since the image tool lights every photo of a set the same way (Gemini
    avatar_001: +0.21 in all eight).
    It is undone and read again, up to ROUNDS times, until a reading finds less than NO_LIGHT more. That adds little
    (Gemini avatar_001: 0.13 after one reading, 0.15 after four, where the whole set on the finished surface gives
    0.21): what is left is what the model under the photo cannot tell, and the texture step undoes it"""
    turned = {a: _turned_right(V, F, cam_of(a), images[a].shape[0], cam_of(a).get('size', images[a].shape[0]))[0] for a in images}
    person = {a: masks[a] > 0 for a in images}
    out = {}; now = dict(images)
    for _ in range(ROUNDS):
        more = {}
        for a in sorted(images):
            b = (360 - a) % 360
            if b not in images or a in more:
                continue
            s_, n = side_from_mirror(now[a], turned[a], person[a], now[b], turned[b], person[b], axis)
            if s_ is not None:
                for k in {a, b}:
                    more[k] = (s_, n, 'itself' if a == b else 'pair')
        if not more or max(abs(v[0]) for v in more.values()) < NO_LIGHT:
            for k, (s_, n, by) in more.items():
                out.setdefault(k, dict(side=0.0, by=by, pixels=n))
            break
        for k, (s_, n, by) in more.items():
            total = float(np.clip(out.get(k, {}).get('side', 0.0) + s_, -STAGE_MAX, STAGE_MAX))
            out[k] = dict(side=total, by=by, pixels=n)
            now[k] = undo(images[k], person[k], turned[k], 1.0, total)
    known = [v['side'] for v in out.values()]
    for a in images:
        if a not in out and known:
            out[a] = dict(side=float(np.mean(known)), by='others', pixels=0)
    return out, turned


def prepare(photos, dst, say=print):
    """the photos a run works on, made from the photos as drawn before anything else looks at them (the person,
    2026-12-03: 「原圖只是記錄AI 給的，實際用的都是修正過的」): all 33 into `dst` with their light undone, and what was done
    to each in dst/photo_light.json. Returns dst.
    The level photos and the head close-ups are each read against their mirror, on the model as their own camera sees
    it (stage_light). The two tilted rings take the level photos' mean (the image tool lights a set one way). The view
    from above is copied as drawn: its light is a slope across the picture, which the texture step undoes.
    A photo that cannot be read (no front photo to stand the model by, another size) is copied as drawn and marked so"""
    import shutil
    import guides
    import shape_guide
    import check_turnaround as ct
    try:
        import figure_model                            # a figure with a locked model: its own model under the photos
        figure_model.use(photos=photos)
    except ImportError:
        pass
    os.makedirs(dst, exist_ok=True)
    P = guides.Photos(photos); got, turned = P.light(); record = {}; plan = {}
    m0 = P.mask(guides.FULL[0]); L = guides.front_lines(m0) if m0 is not None else None
    mean = float(np.mean([v['side'] for v in got.values()])) if got else 0.0
    for n, v in got.items():
        plan[n] = (v['side'], v['by'], turned[n])
    if L and got:
        V, F, Lm = shape_guide.model_surface(L); H, W = m0.shape[:2]
        same = lambda n: P.has(n) and P.original(n) is not None and P.original(n).shape[:2] == (H, W)
        for ring, tilt in ct.RING_TILT.items():        # from above and from below at an angle: the level photos' light
            for a in guides.ANGLES:
                n = f'{ring}_{a:03d}deg'
                if same(n):
                    cam = dict(shape_guide.spec_camera(float(a), tilt, Lm), size=H)
                    plan[n] = (mean, 'level photos', _turned_right(V, F, cam, H, H)[0])
        # the close-ups: the same-angle level camera four times nearer, aimed 12.8 cm below the top of the head
        half = W / ct.HEAD_ZOOM / 2; cy = L['top'] + 0.128 * ct.SPEC_HEIGHT / 1.65 * L['s']
        def head_cam(a):
            c = shape_guide.spec_camera(float(a), 0.0, Lm)
            return dict(c, s=c['s'] * ct.HEAD_ZOOM, cu=ct.HEAD_ZOOM * (c['cu'] - (W / 2 - half)), cv=ct.HEAD_ZOOM * (c['cv'] - (cy - half)), size=H)
        heads = {a: P.original(f'head_{a:03d}deg') for a in guides.ANGLES if same(f'head_{a:03d}deg')}
        if heads:
            hg, ht = stage_light(heads, {a: P.mask(f'head_{a:03d}deg') for a in heads}, V, F, head_cam, W / 2)
            for a, v in hg.items():
                plan[f'head_{a:03d}deg'] = (v['side'], v['by'], ht[a])
        # the view from above is left as drawn here. What it has is not a light from the side of her surfaces (the tops
        # of both arms face the camera alike) but a slope across the picture: Gemini avatar_001, the arm at the right
        # end 19 % brighter than the one at the left. The bake undoes that along the arms (bake33 CURVE), on the surface
        if same('top'):
            plan['top'] = (0.0, 'the texture step', None)
    for f in sorted(os.listdir(photos)):
        n, ext = os.path.splitext(f)
        if ext.lower() != '.jpg':
            continue
        side, by, t = plan.get(n, (0.0, 'not read', None))
        change = t is not None and abs(side) >= NO_LIGHT
        if change:
            cv2.imwrite(os.path.join(dst, f), undo(P.original(n), P.mask(n), t, 1.0, side), [cv2.IMWRITE_JPEG_QUALITY, 97])
        else:
            shutil.copyfile(os.path.join(photos, f), os.path.join(dst, f))       # nothing to undo: the same file
        record[n] = dict(side=round(float(side), 4), by=by, changed=bool(change))
    json.dump(record, open(os.path.join(dst, RECORD), 'w'), ensure_ascii=False, indent=1)
    unread = sorted(n for n, v in record.items() if v['by'] == 'not read')
    say(f'照片：{len(record)} 張，{sum(v["changed"] for v in record.values())} 張的光修正了（水平那一圈的側光平均 {mean:+.2f}），放在 {dst}；原圖只是紀錄，沒有動'
        + (f'；量不到光、照原樣複製的：{"、".join(unread)}' if unread else ''))
    return dst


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
        person = cv2.resize(mk, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        out = undo(im, person, f, lt['gain'], lt['side'])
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
