#!/usr/bin/env python3
"""ai_request.py — 交給 AI 的工作單（docs/SOP.md：人只準備輸入與 token，修圖、改程式都由 AI 做）

AI 修圖單（照片的問題，交給 AI 生圖／修圖）：

    OUT/ai_fix_request/
        AI修圖單.md                 每一張要修的照片：問題、怎麼修、量到的數字
        photos/                     要修的原圖
        reference/                  參考圖（放大圖：同角度全身圖的頭部，依規格裁切放大 4 倍，臉應該在的位置）

AI 改 code 單（程式的問題，交給 AI 寫程式）：
    OUT/ai_code_request/
        AI改code單.md               每一項：原因所在的階段、原因、路徑與數字、要改的檔、要補的檢查、驗收方式
        diagnosis.json / gates.json / run_all.log   重現與驗證用

一次只出一個階段的單（診斷 SOP：前面階段先修）：照片有問題時只出 AI 修圖單，程式的單等照片修好、重跑後再出。
run_all.py 在關卡未通過時自動產生，並放進該階段的結果包；也可以單獨執行：
    python ai_request.py PHOTOS OUT_DIR          # 讀 OUT_DIR/diagnosis.json
    python ai_request.py --closeup PHOTOS ANGLE OUT.jpg   # 同角度全身圖的頭依規格放大 4 倍（放大圖應該的樣子）
"""
import json
import os
import re
import shutil
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_turnaround as ct          # noqa: E402

FULL = {0: '01_000deg_front', 45: '02_045deg_front_left', 90: '03_090deg_left', 135: '04_135deg_back_left',
        180: '05_180deg_back', 225: '06_225deg_back_right', 270: '07_270deg_right', 315: '08_315deg_front_right'}


def upstream_rank(photo):
    """how far up a photo is in 'one makes two, two make four, four make eight' (guides.STAGES): the front photo 0,
    the back 1, the left side 2, the right side 2.5, the left diagonals 3, the right ones 3.5, the close-ups 4, the
    top view 5, the tilted rings 6; anything else 9. A photo is drawn from the ones above it, so those are mended
    first"""
    m = re.match(r'\d{2}_(\d{3})deg', photo)
    if m:
        a = int(m.group(1))
        return {0: 0.0, 180: 1.0, 90: 2.0, 270: 2.5, 45: 3.0, 135: 3.0, 225: 3.5, 315: 3.5}.get(a, 9.0)
    if photo.startswith('head_'):
        return 4.0
    if photo == 'top':
        return 5.0
    if re.match(r'(el30|low20)_', photo):
        return 6.0
    return 9.0


def photos_of(leaf):
    """the photo files a leaf asks to redraw"""
    text = leaf['item'] + ' ' + leaf['action']
    names = set(re.findall(r'head_\d{3}deg|el30_\d{3}deg|low20_\d{3}deg|\d{2}_\d{3}deg_[a-z_]+|top', text))
    m = re.search(r'head (\d+)°', leaf['item'])
    if m:
        names.add(f'head_{int(m.group(1)):03d}deg')
    m = re.search(r'全身／頭部一致性 (\d+)°', leaf['item'])
    if m:
        names.add(f'head_{int(m.group(1)):03d}deg')
    # the two photos of a pair whose turning axis is off the middle of the frame (Gemini avatar_001 v044-v049: the
    # main ring's 135° / 315° pair was 45 mm off and named no photo, so it was never on the sheet; the head photos
    # after it were mended round after round against two full-body photos that did not agree)
    m = re.match(r'(主環|俯角環|仰角環) (\d+)° / (\d+)° 置中', leaf['item'])
    if m:
        for a in (int(m.group(2)), int(m.group(3))):
            names.add(FULL[a] if m.group(1) == '主環' else f'{"el30" if m.group(1) == "俯角環" else "low20"}_{a:03d}deg')
    if not names:
        # an item that measures two photos against each other and names neither: the one drawn later is the one to
        # mend (it was drawn from the other; guides.STAGES), both when they are of one stage. Gemini avatar_001
        # v094 / v098 / v099: "腳間距 45° vs 225°" and "主環 225° / 主環 270° 表面亮度" came on the sheet as
        # "（未指定照片）", the 225° photo that had just been redrawn was never asked for again, and the rounds ran out
        cand = [FULL[int(a)] if ring == '主環' else f'{ring}_{int(a):03d}deg'
                for ring, a in re.findall(r'(主環|el30|low20) ?(\d+)°', leaf['item']) if ring != '主環' or int(a) in FULL]
        # the build of the two side views or of the front and the back (check 7): ChatGPT avatar_001 v123-v133, the
        # side views' chests 6 % apart, named no photo and was never on the sheet; ten rounds went by around it
        pair = re.match(r'(左側 vs 右側|正面 vs 背面) ', leaf['item'])
        if pair:
            cand = [FULL[a] for a in {'左側 vs 右側': (90, 270), '正面 vs 背面': (0, 180)}[pair.group(1)]]
        if not cand:
            m = re.match(r'(?:腳間距 |腳踝 )?(\d+)° vs (\d+)°', leaf['item'])
            cand = [FULL[int(a)] for a in m.groups() if int(a) in FULL] if m else []
        if cand and re.match(r'(腳間距|腳踝) \d+° vs \d+°', leaf['item']):
            # the feet of two opposite photos: both, each drawn to its own model picture. Gemini avatar_001 v180-v181:
            # 腳踝 45° vs 225° named the 225° photo (drawn later); it was redrawn to its model and measured as before
            # (8.74 % against 8.19 %), the 45° one being the one off the model. Which of the two is wrong is not in
            # the item; both drawn to the model meet
            names.update(cand)
        elif cand:
            last = max(upstream_rank(p) for p in cand)
            names.update(p for p in cand if upstream_rank(p) == last)
    return sorted(names)


def closeup_reference(photos, angle):
    """what the close-up at this angle should look like by the spec: the full-body view's head region (aimed at the
    head centre on the axis, frame BODY_FRAME / HEAD_ZOOM wide), enlarged HEAD_ZOOM times"""
    full = cv2.imread(os.path.join(photos, FULL[angle] + '.jpg'))
    if full is None:
        return None
    m = ct.segment(full)[0]
    rows = np.flatnonzero(m.any(1))
    t, b = rows[0], rows[-1]
    s = (b - t) / ct.SPEC_HEIGHT
    H, W = full.shape[:2]
    cx, cy = W / 2, t + 0.128 * ct.SPEC_HEIGHT / 1.65 * s
    half = W / ct.HEAD_ZOOM / 2
    M = np.float32([[ct.HEAD_ZOOM, 0, -ct.HEAD_ZOOM * (cx - half)], [0, ct.HEAD_ZOOM, -ct.HEAD_ZOOM * (cy - half)]])
    return cv2.warpAffine(full, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))


def facing_reversed(im, ref, margin=0.05):
    """a close-up drawn the wrong way round: the outline of its head (the top 45 % of the frame from the crown, scaled
    to one size) lies on the spec reference's (closeup_reference) better mirrored than as it is. ChatGPT avatar_001
    v124-v125: head_270deg drawn facing left like the 90 deg one, head_135deg and head_315deg each like the opposite
    diagonal. The sheet handed the drawn photo back as the base and five rounds redrew it the same wrong way: as drawn
    0.70-0.76 against 0.89-0.98 mirrored; the right ones (ChatGPT v121-v125, Gemini v144, v148) 0.87-0.99 as drawn
    and at most 0.78 mirrored. The front and the back are nearly their own mirror and are never taken as reversed"""
    def head(x):
        m = ct.segment(x)[0]
        rows = np.flatnonzero(m.any(1))
        if len(rows) < 10:
            return None
        band = m[rows[0]:rows[0] + int(0.45 * m.shape[0])]
        cols = np.flatnonzero(band.any(0))
        if len(cols) < 10:
            return None
        return cv2.resize(band[:, cols[0]:cols[-1] + 1].astype(np.uint8), (128, 128), interpolation=cv2.INTER_NEAREST) > 0
    if im is None or ref is None:
        return False
    a, b = head(im), head(ref)
    if a is None or b is None:
        return False
    iou = lambda x, y: (x & y).sum() / max(1, (x | y).sum())
    return bool(iou(a[:, ::-1], b) > iou(a, b) + margin)


PAIR_SOURCE = {'07_270deg_right': '03_090deg_left', '05_180deg_back': '01_000deg_front'}   # drawn on the flip of


def pair_lines(photos, p, source, dst):
    """the sheet's lines for a view whose build differs from the view it is drawn from (check 7): which part, thicker
    or thinner, by how much, and that view flipped as what its body should look like. ChatGPT avatar_001 v136-v138:
    told only to "redraw the one that differs most", the right side was drawn 14 % thinner at the chest and the gap
    to the left side went from 6 % to 19 %"""
    a, b = cv2.imread(os.path.join(photos, p + '.jpg')), cv2.imread(os.path.join(photos, source + '.jpg'))
    if a is None or b is None:
        return []
    try:
        wa, wb = ct.build_widths(ct.segment(a)[0]), ct.build_widths(ct.segment(b)[0])
    except Exception:
        return []
    k = int(np.argmax(np.abs(wa / wb - 1))); diff = float(wa[k] / wb[k] - 1); part = ['胸', '腰', '臀', '大腿', '小腿'][k]
    cv2.imwrite(os.path.join(dst, 'reference', p + '_應該的身形.jpg'), b[:, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
    return [f'- **方向**：這張的{part}比 `{source}.jpg` {"薄" if diff < 0 else "厚"} {abs(100 * diff):.0f}%：'
            f'把{part}畫{"厚" if diff < 0 else "薄"}，和它一樣（不要往另一個方向改）',
            f'- **參考圖**：`reference/{p}_應該的身形.jpg` 是 `{source}.jpg` 左右翻過來：身體的外形（胸、腰、臀、腿的前後厚度）照它；'
            '臉、頭髮、手臂、衣服的樣子照原本這張']


def tilted_reference(photos, name, vs=0.01):
    """the tilted photo with the outline the level ring implies (green): the body the eight level photos carve,
    seen by the spec camera of this tilted view. Where the person reaches past the green line, the level ring and
    this photo disagree and the reconstruction cuts the body."""
    m_ = re.match(r'(el30|low20)_(\d{3})deg$', name)
    if not m_:
        return None
    ring, a = m_.group(1), int(m_.group(2))
    im = cv2.imread(os.path.join(photos, name + '.jpg'))
    if im is None:
        return None
    masks = {}
    for ang, f in FULL.items():
        full = cv2.imread(os.path.join(photos, f + '.jpg'))
        if full is None:
            return None
        masks[ang] = ct.segment(full)[0]
    hs = [np.ptp(np.flatnonzero(m.any(1))) for m in masks.values()]
    s = float(np.median(hs)) / ct.SPEC_HEIGHT
    xs = np.arange(-0.95, 0.95, vs) + vs / 2; ys = np.arange(0, 1.72, vs) + vs / 2; zs = np.arange(-0.42, 0.42, vs) + vs / 2
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    Q = np.stack([X.ravel(), Y.ravel() - ct.SPEC_HEIGHT / 2, Z.ravel()], 1)
    votes = np.zeros(len(Q), np.uint8)
    for ang, m in masks.items():
        H, W = m.shape; r, u = ct._spec_axes(ang, 0.0)
        c = np.round(W / 2 + s * (Q @ r)).astype(int); w = np.round(H / 2 - s * (Q @ u)).astype(int)
        ok = (c >= 0) & (c < W) & (w >= 0) & (w < H)
        votes += ok & (m[np.clip(w, 0, H - 1), np.clip(c, 0, W - 1)] > 0)
    P = Q[votes >= len(masks) - 1]
    H, W = im.shape[:2]; r, u = ct._spec_axes(a, ct.RING_TILT[ring])
    c = np.round(W / 2 + s * (P @ r)).astype(int); w = np.round(H / 2 - s * (P @ u)).astype(int)
    ok = (c >= 0) & (c < W) & (w >= 0) & (w < H)
    sil = np.zeros((H, W), np.uint8); sil[w[ok], c[ok]] = 255
    k = 2 * int(np.ceil(s * vs)) + 1
    sil = cv2.morphologyEx(sil, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    cnt, _ = cv2.findContours(sil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = im.copy()
    cv2.drawContours(out, cnt, -1, (0, 170, 0), max(3, W // 500))
    return out


def _full_body_view(name):
    """(azimuth, tilt) of a full-body photo by its name, or None"""
    m_ = re.match(r'(el30|low20)_(\d{3})deg$', name)
    if m_:
        return int(m_.group(2)), ct.RING_TILT[m_.group(1)]
    m_ = re.match(r'\d{2}_(\d{3})deg_', name)
    return (int(m_.group(1)), 0.0) if m_ else None


def _level_masks(photos):
    good = {}
    for ang, f in FULL.items():
        full = cv2.imread(os.path.join(photos, f + '.jpg'))
        if full is not None:
            good[ang] = dict(m=ct.segment(full)[0], name=f + '.jpg')
    return good


_FEET_CUT = {}


def _tilted_masks(photos):
    extra = {}
    for ring in ct.RING_TILT:
        for a in range(0, 360, 45):
            im = cv2.imread(os.path.join(photos, f'{ring}_{a:03d}deg.jpg'))
            if im is not None:
                extra.setdefault(ring, {})[a] = dict(m=ct.segment(im)[0], name=f'{ring}_{a:03d}deg.jpg')
    return extra


def feet_cut(photos, good=None):
    """{(ring, angle): (share of the level ring's feet this photo removes, mask of the feet it does not show)} from
    the all-view hull; worked out once per photo folder"""
    key = os.path.abspath(photos)
    if key not in _FEET_CUT:
        good = good or _level_masks(photos); extra = _tilted_masks(photos); out = {}
        if len(good) == 8 and extra:
            ct.all_view_hull(good, extra, feet=out)
        _FEET_CUT[key] = out
    return _FEET_CUT[key]


def feet_reference(photos, name, good=None):
    """the feet of this full-body photo, enlarged, with the reference feet (orange line: the feet the level front,
    back and side photos agree on, seen from this photo's angle), what the photo draws outside them (red) and the
    feet the other photos show and this one does not (blue: what it carves away)"""
    view = _full_body_view(name)
    im = cv2.imread(os.path.join(photos, name + '.jpg'))
    if view is None or im is None:
        return None
    fr = ct.feet_reference(good or _level_masks(photos))
    if not fr:
        return None
    share, T, out = ct.feet_outside(ct.segment(im)[0], fr[0], fr[1], view[0], view[1])
    if not T.any():
        return None
    pic = im.copy()
    ring = re.match(r'(el30|low20)_', name)
    miss = feet_cut(photos, good).get((ring.group(1) if ring else 'main', view[0]), (0.0, None))[1]
    if miss is not None and miss.shape == out.shape:
        miss = (miss > 0) & ~(ct.segment(im)[0] > 0)                 # where the others have a foot and this photo none
        pic[miss] = (0.35 * pic[miss] + 0.65 * np.array((230, 120, 30))).astype(np.uint8)
        out = out & ~miss
    else:
        miss = np.zeros(out.shape, bool)
    pic[out] = (0.35 * pic[out] + 0.65 * np.array((40, 40, 230))).astype(np.uint8)
    cnt, _ = cv2.findContours(T, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(pic, cnt, -1, (0, 140, 255), max(3, im.shape[1] // 600))
    ys, xs = np.nonzero(T | out.astype(np.uint8) | miss.astype(np.uint8))
    half = int(max(np.ptp(xs), np.ptp(ys)) * 0.75) + 60
    cy, cx = int(ys.mean()), int(xs.mean())
    y0, x0 = max(0, min(im.shape[0] - 2 * half, cy - half)), max(0, min(im.shape[1] - 2 * half, cx - half))
    crop = pic[y0:y0 + 2 * half, x0:x0 + 2 * half]
    return cv2.resize(crop, (1024, 1024), interpolation=cv2.INTER_CUBIC)


def coverage_overview(photos):
    """the eight level photos with what the all-view hull does not cover in red: where the body is carved away"""
    good = _level_masks(photos)
    extra = _tilted_masks(photos)
    if len(good) < 8 or not extra:
        return None
    lost = ct.all_view_hull(good, extra)[3]
    tiles = []
    for a in sorted(good):
        m = lost[a]['mask']; t = cv2.resize(cv2.imread(os.path.join(photos, FULL[a] + '.jpg')), (m.shape[1], m.shape[0]))
        t[m] = (40, 40, 230)
        cv2.putText(t, f'{a} deg', (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2, cv2.LINE_AA)
        tiles.append(t)
    return np.vstack([np.hstack(tiles[:4]), np.hstack(tiles[4:])])


def arm_reference(photos, name):
    """the tilted photo with its arm_mask drawn in orange: where the arms should be"""
    im = cv2.imread(os.path.join(photos, name + '.jpg'))
    arm = arm_mask(photos, name)
    if im is None or arm is None:
        return None
    out = im.copy()
    out[arm] = (0.45 * out[arm] + 0.55 * np.array((0, 140, 255))).astype(np.uint8)
    cnt, _ = cv2.findContours(arm.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(out, cnt, -1, (0, 100, 230), max(3, im.shape[1] // 600))
    return out


def arm_angles(photos, name):
    """how each arm of a tilted photo should run and how it is drawn, as the angle above the horizontal of the line from
    the shoulder to the finger tips in the picture (degrees, up positive), for the arm on the left and on the right of
    the picture: {'左': (should, drawn), '右': (...)}; {} when it cannot be measured. ChatGPT avatar_001 v141-v145: the
    sheet said where the arm should be (the orange) and five drawings in a row put the far arm too flat; it said
    neither which arm nor which way nor how much"""
    arm = arm_mask(photos, name)
    im = cv2.imread(os.path.join(photos, name + '.jpg'))
    if arm is None or im is None or not arm.any():
        return {}
    fig = ct.segment(im)[0] > 0
    cols = np.flatnonzero(fig.any(0))
    if len(cols) < 20:
        return {}
    mid = (cols[0] + cols[-1]) / 2; out = {}
    ys, xs = np.nonzero(arm)
    for word, side in (('左', xs < mid), ('右', xs > mid)):
        if side.sum() < 50:
            continue
        x, y = xs[side], ys[side]
        far = np.abs(x - mid); k = far <= np.percentile(far, 3); t = far >= np.percentile(far, 97)
        sx, sy = x[k].mean(), y[k].mean(); tx, ty = x[t].mean(), y[t].mean()          # shoulder end, finger end
        should = float(np.degrees(np.arctan2(sy - ty, abs(tx - sx))))
        fy, fx = np.nonzero(fig)
        tip = fx.argmin() if word == '左' else fx.argmax()                                # the drawn hand: the figure's end
        drawn = float(np.degrees(np.arctan2(sy - fy[tip], abs(fx[tip] - sx))))
        out[word] = (round(should), round(drawn))
    return out


def arm_mask(photos, name, step=0.004):
    """where the arms of this tilted view should be: the arms the front and the top photo give (past 20 cm from the
    axis, height from the front view, depth from the top view), elliptical in cross-section, seen by the spec camera
    of this view, as a mask. R47: a +30° view whose near arm was drawn a few cm too high; the
    hull outline is fat around the arms, so the photo's arm sat inside it and looked right."""
    m_ = re.match(r'(el30|low20)_(\d{3})deg$', name)
    if not m_:
        return None
    ring, a = m_.group(1), int(m_.group(2))
    im = cv2.imread(os.path.join(photos, name + '.jpg'))
    front, top = (cv2.imread(os.path.join(photos, f + '.jpg')) for f in (FULL[0], 'top'))
    if im is None or front is None or top is None:
        return None
    arms = ct.rebuilt_arms(ct.segment(front)[0], ct.segment(top)[0], step)      # the check measures against the same
    if not arms:
        return None
    return ct.arms_seen(arms[0], arms[1], a, ct.RING_TILT[ring], ct.segment(front)[0].shape)


def make(photos, out, leaves, released=()):
    """write OUT/ai_fix_request for the photo leaves; returns its path, or None when no photo has to be redrawn.
    RELEASED: photos that may not be changed any more (the front photo after its review, rule 4): they are never on
    the sheet, the photos after them are mended to agree with them (Gemini v041: the sheet asked for the released
    front photo only, and everything stopped)"""
    todo = sorted([d for d in leaves if d.get('owner') == '照片'],
                  key=lambda d: (d.get('stage', 1), {'高': 0, '中': 1, '低': 2}.get(d.get('confidence'), 3)))
    if not todo:
        return None
    dst = os.path.join(out, 'ai_fix_request')
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    by_photo = {}
    for d in todo:
        for p in photos_of(d) or ['（未指定照片）']:
            if p not in released:
                by_photo.setdefault(p, []).append(d)
    if not by_photo:
        return None
    os.makedirs(os.path.join(dst, 'photos')); os.makedirs(os.path.join(dst, 'reference'))
    lines = ['# AI 修圖單', '',
             '這些照片沒有通過檢查，原因在照片本身。請照下面每一項重畫或修圖，其他照片不要動；',
             '修好後整組 33 張重新跑 `run_all.py`（新的輸出資料夾）。', '',
             '共同規格：同一個人物、同一套衣服與髮型、T-pose；光線固定在人身上；正交投影；',
             '全身圖畫面寬 1.95 m、對準身體中心（離地半個身高）；頭部放大圖是同角度全身圖頭部的 4 倍放大，',
             '對準頭部中心（頭頂下 12.8 cm）。', '']
    lines += ['順序：先修最上游的照片，同一層裡信心高的先修（程式的問題不在這張單上，等照片修好重跑後再看）。', '']
    if released:
        lines += ['**不可以改的照片**：' + '、'.join(f'`{p}.jpg`' for p in released) + '（已經放行）。它是對的那一張：'
                  '下面的照片和它對不上時，改的是下面的照片，照它畫。', '']
    # the photos furthest upstream only (the user, 2026-11-29): when the first photo is wrong, the ones after it are
    # not looked at; it is mended until it is right, then the next two. A later photo is drawn from the earlier
    # ones, so mending it before them is work that has to be done again
    first = min(upstream_rank(p) for p in by_photo)
    later = sorted((p for p in by_photo if upstream_rank(p) > first), key=lambda p: (upstream_rank(p), p))
    now = {p for p in by_photo if upstream_rank(p) == first}
    # a pair that is off the middle together is mended together: the item measures the two photos as one (the mean of
    # their middles), so with the left one alone on the sheet (rank 3.0) and the right one held back (3.5) it could
    # not pass, and the right one never came up (Gemini avatar_001 v055: 45° at +20 px, 225° at +46 px)
    for d in todo:
        ps = [p for p in photos_of(d) if p not in released]
        if '置中' in d['item'] and any(p in now for p in ps):
            now.update(ps)
    later = [p for p in later if p not in now]
    # the close-up of a full-body photo redrawn this round is drawn again from it in the same round: a close-up is the
    # full-body view's head enlarged. Gemini avatar_001 v138-v140: the diagonals were redrawn and their close-ups stayed
    # as they were until checks 11b / 11c called them, a round (about an hour) later
    follow = []
    for p in sorted(now):
        a = next((k for k, v in FULL.items() if v == p), None)
        c = None if a is None else f'head_{a:03d}deg'
        if c and c not in released and c not in now and os.path.exists(os.path.join(photos, c + '.jpg')):
            follow.append((p, a, c))
    later = [p for p in later if p not in {c for _, _, c in follow}]
    by_photo = {p: ds for p, ds in by_photo.items() if p in now}
    todo = [d for d in todo if any(p in by_photo for p in (photos_of(d) or ['（未指定照片）']))]
    lines += ['**這一輪只修最上游的照片**：' + '、'.join(f'`{p}.jpg`' for p in by_photo)
              + ('，和跟著它們重畫的放大圖 ' + '、'.join(f'`{c}.jpg`' for _, _, c in follow) if follow else '') + '。'
              '照片是一張生一張的（正面 → 背面 → 左右側面 → 四張斜角 → 放大圖 → 俯視 → 俯角仰角）：前面的不對，後面的修了也要重來。', '']
    if later:
        lines += ['**先不要動的照片**（它們也沒過，但要等上面的修好、重跑之後再看；有些會跟著變好，有些要照新的重畫）：'
                  + '、'.join(f'`{p}.jpg`' for p in later), '']
    if any('全視角外殼覆蓋' in d['item'] for d in todo):
        ov = coverage_overview(photos)
        if ov is not None:
            cv2.imwrite(os.path.join(dst, 'reference', '外殼覆蓋_少掉的部分.jpg'), ov, [cv2.IMWRITE_JPEG_QUALITY, 90])
            lines += ['**先看這張**：`reference/外殼覆蓋_少掉的部分.jpg`。8 張水平全身照上的紅色，是全部照片一起雕之後沒被蓋住的地方：',
                      '紅色在哪個部位，就是各張照片在那個部位對不上（下面每一項寫了要修哪幾張的哪裡）。', '']
    level_masks = None
    for k, (p, ds) in enumerate(by_photo.items(), 1):
        lines.append(f'## {k}. {p}.jpg')
        src = os.path.join(photos, p + '.jpg')
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dst, 'photos', p + '.jpg'))
        pair = PAIR_SOURCE.get(p)
        if pair and os.path.exists(src) and any(re.match(r'(左側 vs 右側|正面 vs 背面) ', d['item']) for d in ds):
            lines += pair_lines(photos, p, pair, dst)
        hm = re.match(r'head_(\d{3})deg$', p)
        href = closeup_reference(photos, int(hm.group(1))) if hm and int(hm.group(1)) in FULL else None
        if href is not None and os.path.exists(src) and facing_reversed(cv2.imread(src), href):
            # the base handed to the image AI is what the photo should look like, not the one drawn the wrong way
            cv2.imwrite(os.path.join(dst, 'photos', p + '.jpg'), href, [cv2.IMWRITE_JPEG_QUALITY, 95])
            lines += ['- **問題**：臉朝錯邊（信心高）：這張畫成左右相反，左右翻過來才和同角度全身照的頭對得上。照著它重畫，畫幾次都一樣錯',
                      f'- **怎麼修**：**這一張的底圖 `photos/{p}.jpg` 已經換成同角度全身照的頭放大 4 倍**（不是你上次畫的那張）。'
                      '照它重畫：臉朝的方向、髮髻和耳朵在左邊還是右邊、頭的大小和位置都和它一樣，細節畫清楚']
        for d in ds:
            lines += [f'- **問題**：{d["cause"]}（{d["item"]}，信心{d["confidence"]}）', f'- **怎麼修**：{d["action"]}']
            ev = d.get('evidence', {})
            nums = {k: v for k, v in ev.items() if k in ('dy_relative_mm', 'photo_11c_dy_mm', 'line', 'xor_percent', 'extra_px', 'missing_px')}
            if nums:
                lines.append('- **量到的數字**：' + '；'.join(f'{k} = {v}' for k, v in nums.items()))
        if any('腳的位置' in d['action'] for d in ds) and _full_body_view(p):
            level_masks = level_masks or _level_masks(photos)
            fref = feet_reference(photos, p, level_masks)
            if fref is not None:
                cv2.imwrite(os.path.join(dst, 'reference', p + '_腳的位置.jpg'), fref, [cv2.IMWRITE_JPEG_QUALITY, 90])
                lines.append(f'- **腳的參考圖**：`reference/{p}_腳的位置.jpg`（這張照片的腳，放大）：橘線是正面、背面、左右側面四張水平照決定的腳，'
                             '從這個角度看的範圍，是**上限**：腳要畫在橘線以內（斜角看橘線會比真的腳寬，不要填滿）。紅色是這張的腳超出橘線的'
                             '部分：把它收回橘線內，通常是腳尖的朝向、兩腳一前一後、或腳底畫得比其他張低。**藍色是別張照片有腳、這張沒有畫到的地方**'
                             '（腳畫短了、窄了，或整隻腳偏了）：把腳補到藍色的地方，否則一起雕的時候這一塊會被削掉。只改腳，小腿以上不要動。')
        if re.match(r'(el30|low20)_\d{3}deg$', p):
            ref = tilted_reference(photos, p)
            if ref is not None:
                cv2.imwrite(os.path.join(dst, 'reference', p + '_輪廓上限.jpg'), ref, [cv2.IMWRITE_JPEG_QUALITY, 90])
                if any('斜角照手臂' in d['item'] for d in ds):
                    aref = arm_reference(photos, p)
                    if aref is not None:
                        cv2.imwrite(os.path.join(dst, 'reference', p + '_手臂位置.jpg'), aref, [cv2.IMWRITE_JPEG_QUALITY, 90])
                        lines.append(f'- **手臂參考圖**：`reference/{p}_手臂位置.jpg`：橘色是手臂應該在的位置（重建時手臂只用正面與俯視照建，'
                                     '這是它從這個角度看的樣子）。把手臂畫在橘色裡：從斜上方（俯角）看，伸向鏡頭那隻水平的手臂在畫面上'
                                     '會往手的方向斜向下、而且比肩膀低；從斜下方（仰角）看則相反。不要把手臂畫得在畫面上看起來水平或抬高。')
                        way = lambda d: f'往上斜 {d}°' if d > 0 else f'往下斜 {-d}°' if d < 0 else '水平'
                        for word, (should, drawn) in sorted(arm_angles(photos, p).items()):
                            if abs(should - drawn) >= 5:
                                lines.append(f'  - **畫面{word}邊的手臂**（從肩膀到指尖）：要{way(should)}，這張畫成{way(drawn)}：'
                                             f'{"往上抬" if should > drawn else "往下放"} {abs(should - drawn)}°，對齊橘色')
                lines.append(f'- **參考圖**：`reference/{p}_輪廓上限.jpg`：綠線是 8 張水平全身圖用規格相機雕出的外殼、從這個角度看的'
                             '輪廓，是**上限**：人物的位置、大小、俯仰要和綠線一致，整個人要在綠線以內；超出綠線的部分重建時會被切掉。'
                             '真實的身體比綠線瘦（水平環看不到手臂上下、身體斜角的厚度，外殼在那裡是方塊或厚板），所以人物不會貼滿綠線。'
                             '**不要**把綠線填滿、不要用外殼或重建模型渲染／投影產生照片：那樣的照片過不了第 10i 項「斜角照是外殼形狀」。')
        if href is not None:
            ref = href
            if ref is not None:
                cv2.imwrite(os.path.join(dst, 'reference', p + '_應該的樣子.jpg'), ref, [cv2.IMWRITE_JPEG_QUALITY, 90])
                lines.append(f'- **參考圖**：`reference/{p}_應該的樣子.jpg` 是同角度全身圖的頭部依規格放大 4 倍：'
                             '五官的高度、左右位置、頭的大小要和它一樣（細節畫清楚即可）。')
        lines.append('')
    if follow:
        lines += ['## 跟著重畫的放大圖', '',
                  '這幾張是上面重畫的全身照的頭放大 4 倍：全身照一改，它就要照新的重畫，不等下一輪。'
                  '**先把全身照畫好、放進新的 photos 資料夾**，再一張一張做：', '']
        for p, a, c in follow:
            shutil.copy2(os.path.join(photos, c + '.jpg'), os.path.join(dst, 'photos', c + '.jpg'))
            cmd = f'{sys.executable} {os.path.abspath(__file__)} --closeup <新的 photos 資料夾> {a} <新的 photos 資料夾>/../closeup_{a:03d}.jpg'
            lines += [f'- `{c}.jpg`（跟著 `{p}.jpg`）：跑 `{cmd}`，做出它應該的樣子（新的全身照的頭，依規格放大 4 倍）。'
                      '照它重畫：五官的高度、左右位置、頭的大小、臉的朝向和它一樣，細節畫清楚。', '']
    open(os.path.join(dst, 'AI修圖單.md'), 'w', encoding='utf-8').write('\n'.join(lines))
    return dst


# which files hold a stage's check and its program (for the AI that changes the code)
STAGE_FILES = {
    1: ('body3d/check_turnaround.py（照片檢查）', 'AI 生圖規格（docs/Workflow-and-Validation.md#生圖規格）'),
    2: ('body3d/check_turnaround.py 的烘焙前檢查（--head-overlap-work：report_head_overlap 起）、body3d/diagnose.py',
        'body3d/steps/cams33.py、model33.py、refine33.py、headreg33.py、face_landmarks.py、face33.py、camera.py、'
        'mh33.py、mh_prep.py、mh_fit.py、headfuse.py、head_outline.py、mh_build.py'),
    3: ('body3d/verify_glb.py', 'body3d/steps/bake33.py、mh_export.py、skin_smooth.py、glb_unlit.py、glb_lit.py、lashes.py'),
    4: ('body3d/fit_report.py', '最早出錯的那一步（依 README 的 Loop engineering 第 2 步往前找）'),
}


def make_code(out, leaves, photos=None):
    """write OUT/ai_code_request for the program leaves of the earliest stage in the fix order; returns its path or
    None (no program leaf, or photos come first)"""
    todo = [d for d in leaves if d.get('owner') != '照片']
    if not todo or any(d.get('owner') == '照片' for d in leaves):
        return None
    first = min(d.get('stage', 2) for d in todo)
    todo = sorted([d for d in todo if d.get('stage', 2) == first], key=lambda d: d.get('order', 99))
    dst = os.path.join(out, 'ai_code_request')
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    os.makedirs(dst)
    for f in ('diagnosis.json', 'gates.json', 'run_all.log', 'autofix.json'):
        if os.path.exists(os.path.join(out, f)):
            shutil.copy2(os.path.join(out, f), os.path.join(dst, f))
    check_file, code_files = STAGE_FILES.get(first, STAGE_FILES[4])
    L = ['# AI 改 code 單', '',
         f'診斷樹判定下面 {len(todo)} 項是**程式**的問題，原因在**階段 {first}**。照診斷 SOP（docs/Diagnosis-Tree.md#診斷-sop）'
         '在這個階段裡修，完成後開 PR。', '',
         '## 重現', '',
         '```sh', f'python body3d/run_all.py {photos or "PHOTOS"} OUTPUT-新目錄 --name body', '```', '',
         '同一個資料夾裡有 `diagnosis.json`（診斷葉子與數字）、`gates.json`（各關卡數字）、`run_all.log`。', '',
         '## 要修的項目（照順序）', '']
    for k, d in enumerate(todo, 1):
        L += [f'### {k}. {d["item"]}（信心{d["confidence"]}）', '',
              f'- **原因**：{d["cause"]}', f'- **方向**：{d["action"]}',
              f'- **診斷路徑**：{" → ".join(d["path"])}',
              '- **數字**：`' + json.dumps(d.get('evidence', {}), ensure_ascii=False) + '`', '']
    L += ['## 怎麼做（照順序）', '',
          f'1. **補檢查**：在這個階段的檢查（{check_file}）加一項或改一項，讓它抓得到上面的問題：用這組照片會 FAIL，'
          '用兩組完美照片（`tests/data/luna-v1.glb` 與舊測試模型，用 `tests/render_synth.py` 渲染）仍是 0 FAIL／0 WARN。'
          '把新項目的門檻與兩組完美照片的數字寫在程式註解裡。',
          f'2. **修程式**：在這個階段的程式（{code_files}）裡修，不在後面的步驟補。',
          '3. **驗收**：',
          '   - 這組照片：第 1 步的檢查從 FAIL 變 PASS；如果照片本身也有問題，診斷會改出 AI 修圖單，那是下一輪。',
          '   - 兩組完美照片從頭跑 `run_all.py`：四道關卡全部 0 FAIL／0 WARN、可交付。',
          '   - `pytest -q` 相關測試通過；新檢查加一個測試（壞的情況 FAIL、完美照片 PASS）。',
          '4. **開 PR**：寫清楚診斷葉子、補的檢查（前後數字）、改了什麼、驗收結果；更新 CHANGELOG 與 docs/Diagnosis-Tree.md。',
          '5. 這一階段的單做完，用新的輸出資料夾從頭重跑，看新的診斷。', '',
          '不能用手動修正（例如改 cams33.json、改中間檔）代替改程式：那樣的結果無法重現，也不能交付。']
    open(os.path.join(dst, 'AI改code單.md'), 'w', encoding='utf-8').write('\n'.join(L))
    return dst


def main(argv=None):
    a = argv or sys.argv[1:]
    if a and a[0] == '--closeup':
        if len(a) != 4:
            print(__doc__); return 2
        ref = closeup_reference(a[1], int(a[2]))
        if ref is None:
            print(f'{a[1]} 裡沒有 {FULL.get(int(a[2]), a[2])}.jpg'); return 1
        cv2.imwrite(a[3], ref, [cv2.IMWRITE_JPEG_QUALITY, 95]); print(a[3]); return 0
    if len(a) != 2:
        print(__doc__); return 2
    leaves = json.load(open(os.path.join(a[1], 'diagnosis.json')))
    p = make(a[0], a[1], leaves)
    c = make_code(a[1], leaves, a[0])
    print(p or c or '沒有要交給 AI 的工作')
    return 0


if __name__ == '__main__':
    sys.exit(main())
