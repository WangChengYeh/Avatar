"""Gate 4: is the result as bright as the photos it was made from, and did the bake have to push a photo to the end of
its range to make it so.

The user, 2026-12-02, with the result in an app and its arms lowered: "手臂黑", then "Check 沒看到？". Nothing looked:
the pieces of gate 4 (part_compare) compare where skin, cloth and hair lie, and skin a third darker is still skin; the
view from above was not among the views compared; and no check reads the factors the bake solves. The top of the arms
of Gemini avatar_001 was painted by the view from above at 0.80, the floor of the range, for weeks.

Two things, both read from what a run leaves behind:
- factors(work): the brightness factor the bake gave every photo (colour_gain.json). One at the end of the range
  (bake33.BALANCE) is a photo the bake could not bring into line, or a way of measuring that does not hold for it.
- compare(work, photos, glb): the result seen by every photo's camera beside that photo, both blurred: how much darker
  or brighter the figure is as a whole, and how much of it differs by more than a quarter-stop. The bake changes the
  brightness of photos on purpose (a ring drawn brighter than the level one is brought down), so this warns and does
  not fail: it is the table a person or Claude reads.

usage: python brightness_compare.py WORK PHOTOS GLB"""
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'steps'))
import ease

RANGE = (0.8, 1.25)                                              # bake33.BALANCE: the two ends a factor is held between
AT_END = 0.005                                                   # this near an end counts as at it
OFF_WARN = ease.rule('gate4.BRIGHT_OFF_WARN', 12.0)              # the whole figure darker / brighter than its photo, of 255
AREA_WARN = ease.rule('gate4.BRIGHT_AREA_WARN', 0.30)            # the share of the figure more than STEP off its photo
STEP = 25.0                                                      # of 255
BLUR = 8.0                                                       # px of 1024: the photo's detail and a small shift are not the point
RINGS = (('水平全身', lambda n: n[:2].isdigit()), ('俯角 30°', lambda n: n.startswith('el30')), ('仰角 20°', lambda n: n.startswith('low20')),
         ('俯視', lambda n: n == 'top'), ('頭部放大圖', lambda n: n.startswith('head')))


def factors(work):
    """{'level', 'line', 'at_end': [(photo, factor)]} from the bake's colour_gain.json; None when the bake left none"""
    f = os.path.join(work, 'colour_gain.json')
    if not os.path.isfile(f):
        return None
    g = json.load(open(f))
    if not g:
        return None
    end = [(n, v) for n, v in sorted(g.items()) if v <= RANGE[0] * (1 + AT_END) or v >= RANGE[1] * (1 - AT_END)]
    lo, hi = min(g, key=g.get), max(g, key=g.get)
    if end:
        return dict(level='FAIL', at_end=end,
                    line='[FAIL] 照片的亮度係數: ' + '、'.join(f'{n} {v:.2f}' for n, v in end) + f' 壓在範圍的盡頭（{RANGE[0]:g}–{RANGE[1]:g}）：'
                         '這張照片的亮度程式調不回來，或是量它的方法對它不成立；它畫到的表面會比別處暗或亮')
    return dict(level='PASS', at_end=[], line=f'[PASS] 照片的亮度係數: {len(g)} 張都在範圍內（{RANGE[0]:g}–{RANGE[1]:g}；最低 {lo} {g[lo]:.2f}，最高 {hi} {g[hi]:.2f}）')


def view(photo, mask, result, shown):
    """(how much brighter the figure is in the result than in the photo, of 255; the share of it more than STEP darker;
    the share more than STEP brighter), or None when the two share too little"""
    both = cv2.erode((mask & shown).astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
    if both.sum() < 2000:
        return None
    w = both.astype(np.float32)
    soft = lambda im: cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) * w, (0, 0), BLUR) / np.maximum(cv2.GaussianBlur(w, (0, 0), BLUR), 1e-3)
    d = (soft(result) - soft(photo))[both]
    return float(np.median(d)), float((d < -STEP).mean()), float((d > STEP).mean())


def compare(work, photos, glb, size=1024):
    """{'views': {photo: (off, darker, brighter)}, 'rings': [{'ring', 'level', 'line'}]}"""
    import part_compare
    V, F, _, skin = part_compare.load_glb(glb, textured=True)
    cams = json.load(open(os.path.join(work, 'cams33.json'))); views = {}
    import figure_photos
    P = figure_photos.Photos(photos, work)
    for n, c in cams.items():
        # the photo with its light undone, where the run made one (figure_photos): the result has the light undone too.
        # Before 2.57.0 the result was compared with the photo as drawn, so a light the bake had rightly removed showed
        # as a difference, and this could only warn
        ph = P.corrected(n) if P.has_corrected(n) else P.original(n); mk = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0)
        if ph is None or mk is None:
            continue
        ph = cv2.resize(ph, (size, size)); mk = cv2.resize(mk, (size, size)) > 127
        im, shown = part_compare.paint(V, F, skin, c, size=size, full=size)
        r = view(ph, mk, im, shown)
        if r is not None:
            views[n] = r
    rings = []
    for name, has in RINGS:
        mine = {n: r for n, r in views.items() if has(n)}
        if not mine:
            continue
        worst = max(mine, key=lambda n: max(abs(mine[n][0]) / OFF_WARN, (mine[n][1] + mine[n][2]) / AREA_WARN))
        off, dark, bright = mine[worst]; bad = abs(off) > OFF_WARN or dark + bright > AREA_WARN
        rings.append(dict(ring=name, level='WARN' if bad else 'PASS', worst=worst,
                          line=f'[{"WARN" if bad else "PASS"}] 成品和照片的亮度 {name}（{len(mine)} 張）: 差最多的是 {worst}：整個人物{"亮" if off > 0 else "暗"} {abs(off):.0f}／255，'
                               f'有 {100 * dark:.0f}% 的面積暗超過 {STEP:g}、{100 * bright:.0f}% 亮超過 {STEP:g}'
                               f'（整體差應 ≤ {OFF_WARN:g}，差超過 {STEP:g} 的面積應 ≤ {100 * AREA_WARN:.0f}%；程式會刻意調照片的亮度，所以只提醒）'))
    return dict(views=views, rings=rings)


if __name__ == '__main__':
    f = factors(sys.argv[1])
    print(f['line'] if f else '（沒有 colour_gain.json）')
    for r in compare(*sys.argv[1:4])['rings']:
        print(r['line'])
