"""The named points of a face's outline, and what Claude's review of the model-against-photos sheet has to say before a
model is locked (the person, 2026-12-04: 「把鼻尖，下巴尖，眼凹…完整找出位置，match，Claude 要用看的，確認這張圖是好的」,
「要有這張圖，Claude review，過了才能把模型lock」). Used by model_face.py, which fits the model and draws the sheet."""
import os
import re

import numpy as np
from scipy.signal import find_peaks

LIMIT_MM = 5.0                                          # a view passes the numbers when its outline (worst tenth) and every named
                                                        # point are within this; Claude still has to look (my figure, 2026-12-04:
                                                        # the person gave no number)
VIEWS = ('000', '045', '090', '270', '315')             # the head close-ups the sheet shows


def named(P, s, d, side):
    """P: the outline top -> bottom, a point every pixel along it (contour() gives that). s: pixels per metre. d: +1 when the
    face looks toward larger x. side: True for 90/270 (the profile), False for 45/315. name -> (x, y)"""
    if P is None or len(P) < 50: return {}
    p = P[:,0]*d; y = P[:,1]; n = len(P); out = {}; mm = s/1000.0
    i_men = int(np.argmax(p + y)); out['chin-under'] = i_men                               # the corner of the chin, down and forward
    rest = np.arange(i_men + 1, n)
    if len(rest) > 5: out['neck-turn'] = int(rest[np.argmin((p + y)[rest])])
    up = np.arange(0, i_men)
    if side:
        i_tip = int(up[np.argmax(p[up])]); out['nose-tip'] = i_tip
        a = np.arange(max(0, i_tip - int(60*mm)), i_tip)
        if len(a) > 5:
            i_nas = int(a[np.argmin(p[a])]); out['eye-hollow'] = i_nas
            b = np.arange(0, i_nas)
            if len(b) > 5: out['forehead'] = int(b[np.argmax(p[b])])
        seg = np.arange(i_tip + 1, i_men); L = len(seg)
        if L > 30:                                                       # by place along nose tip -> under the chin: always found, on both
            f = lambda a_, b_: seg[int(a_*L):max(int(a_*L) + 2, int(b_*L))]
            i_sn = int(f(0, .35)[np.argmin(p[f(0, .35)])]); out['under-nose'] = i_sn
            i_pg = int(f(.70, 1)[np.argmax(p[f(.70, 1)])]); out['chin-tip'] = i_pg
            c = np.arange(seg[int(.50*L)], i_pg); i_lm = int(c[np.argmin(p[c])]) if len(c) > 2 else None
            c = np.arange(i_sn, seg[int(.50*L)]); i_ul = int(c[np.argmax(p[c])]); out['upper-lip'] = i_ul
            if i_lm is not None:
                out['lip-chin-hollow'] = i_lm; c = np.arange(i_ul, i_lm)
                mn, _ = find_peaks(-p[c], prominence=0.2*mm)
                if len(mn):
                    out['mouth'] = int(c[mn[0]]); e = np.arange(c[mn[0]], i_lm); out['lower-lip'] = int(e[np.argmax(p[e])])
    else:
        third = max(5, len(up)//3)
        i_brow = int(np.argmax(p[:third])); out['brow'] = i_brow
        c = np.arange(i_brow, min(len(up), i_brow + int(45*mm)))
        if len(c) > 5:
            i_eye = int(c[np.argmin(p[c])]); out['eye-hollow'] = i_eye
            e = np.arange(i_eye, min(len(up), i_eye + int(60*mm)))
            if len(e) > 5: out['cheek'] = int(e[np.argmax(p[e])])
    return {k: (float(P[i,0]), float(P[i,1])) for k, i in out.items()}
FRONT_LM = {'nose-tip': 1, 'chin-under': 152, 'mouth-L': 61, 'mouth-R': 291, 'eye-out-L': 130, 'eye-out-R': 359, 'eye-in-L': 133, 'eye-in-R': 362,
            'nose-wing-L': 98, 'nose-wing-R': 327, 'brow-L': 105, 'brow-R': 334}       # MediaPipe's points, the front close-up
                                                        # (33, the usual outer corner, sits on a part of the model no slider moves)
SOFT = {'forehead', 'cheek', 'upper-lip', 'lower-lip', 'mouth', 'lip-chin-hollow', 'chin-tip'}     # broad rises and dips: no exact place along
                                                        # the line (her two side photos put the same one 13 mm apart), so what counts
                                                        # is how far the model's line passes from her point
UPDOWN = {'brow-L', 'brow-R'}                           # from the front the eyebrow is hair in the picture; the surface under it only has a height


def review_gaps(path):
    """what Claude's review of the sheet lacks before the model may be locked: [] when it may. The review names each of the
    five views with 過 or 不過 on its own line (`000：過，…`) and ends with a line `結論：過`"""
    if not path or not os.path.isfile(path):
        return ['沒有 review 的檔']
    text = open(path, encoding='utf-8').read(); gaps = []
    for v in VIEWS:
        m = re.search(rf'^\W*{v}\D{{0,3}}[：:]\s*(不過|過)', text, re.M)
        if not m: gaps.append(f'{v}° 沒有寫過或不過')
        elif m.group(1) == '不過': gaps.append(f'{v}° 不過')
    if not re.search(r'^\W*結論[：:]\s*過', text, re.M): gaps.append('結論不是「過」')
    return gaps


def seen_oval(W, faces, body, Lm, oval, px_m=6000.0):
    """(468, 2): where MediaPipe sees the edge of the model's face from the front, less the fixed points of its oval
    (Lm: the 468 landmarks as fixed points on the mesh W, x across and y up in metres, z toward the camera or away);
    across only, on the sides of the face (more than 35 mm from its middle), zero elsewhere and all zero when no face is
    found. The person, 2026-12-05: 「成品臉寬4%，眼睛的比例就會比較小」. MediaPipe puts a photo's oval on the visible edge of
    her face, where it turns away; the fixed points lie inside the model's own visible edge (Gemini r1: 2.7 mm a side),
    so a fit that compares them with the photo's oval leaves the model's face wider than hers. Under the chin a grey
    drawing has no edge against the neck to see, and the height is left to the fixed points"""
    import cv2
    import facemesh
    W = np.asarray(W, float); oval = np.asarray(oval)
    mid = (Lm[33, 0] + Lm[263, 0]) / 2; toward = float(np.sign(Lm[1, 2] - Lm[33, 2])) or 1.0
    head = np.asarray(body, bool) & (W[:, 1] > Lm[152, 1] - 0.05) & (np.abs(W[:, 0] - mid) < 0.12)
    # lit the way the spec lights every photo and every model picture (docs/Workflow-and-Validation.md, 光線: even
    # all-round soft light fixed to her, no light from one side): lighting.all_round_light over her whole figure.
    # The person, 2026-12-05, on a drawing lit from the upper left: 「這個不對」「燈光有規範？」 (it made the two sides of
    # her face differ by 3 mm)
    import lighting
    b = np.asarray(body, bool); tri = np.r_[faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]]; tri = tri[b[tri].all(1)]
    lo, tall = W[b, 1].min(), float(np.ptp(W[b, 1])); Vn = (W - [(W[b, 0].min() + W[b, 0].max()) / 2, lo, 0]) / tall
    T_ = Vn[tri]; nrm = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-12
    if (np.einsum('ij,ij->i', nrm, T_.mean(1) - Vn[b].mean(0)) > 0).mean() < 0.5:
        nrm = -nrm
    shade = lighting.all_round_light(Vn, tri, nrm, b)
    on = head[tri].all(1) & (nrm[:, 2] * toward > 0); P, shade = W[tri[on]], shade[on]
    x0, y1 = W[head, 0].min() - 0.02, W[head, 1].max() + 0.02
    wd, hd = int((W[head, 0].max() - x0 + 0.02) * px_m), int((y1 - W[head, 1].min() + 0.02) * px_m)
    im = np.full((hd, wd, 3), 255, np.uint8)
    for i in np.argsort(toward * P[:, :, 2].mean(1)):         # far to near
        g = 255 * float(shade[i])
        cv2.fillConvexPoly(im, np.c_[(P[i, :, 0] - x0) * px_m, (y1 - P[i, :, 1]) * px_m].astype(np.int32),
                           (int(g * .80), int(g * .86), int(g * .97)))
    out = np.zeros((len(Lm), 2))
    try:
        L = facemesh.find(im)
    except Exception:
        L = None
    if L is not None:
        # one value a side, the median of its points: point by point MediaPipe wanders 1-3 mm on a grey drawing, and
        # the warp that puts them on her photo's points bent the jaw and drew a thread down from the ear (v151)
        # and one value for both: each side's median was 5 and 1.7 mm on r1, and the face slid 1.5 mm sideways off her
        # eyes (v151). The edge is as far out on both sides; the mean of the two moves them alike
        mp = L[:, 0] * wd / px_m + x0
        sides = [oval[Lm[oval, 0] - mid < -0.035], oval[Lm[oval, 0] - mid > 0.035]]
        out_ = [float(np.median((mp[sd] - Lm[sd, 0]) * np.sign(Lm[sd, 0] - mid))) for sd in sides if len(sd) >= 3]
        if out_:
            o = float(np.mean(out_))
            for sd in sides:
                out[sd, 0] = o * np.sign(Lm[sd, 0] - mid)
    return out


def inner_side(img, mask, d, pts, s):
    """the points inside the face on a side (90/270) close-up, which the outline does not have (the person, 2026-12-07:
    「側臉不只輪廓，眼尾、嘴尾...幾個重要點都要match」). MediaPipe finds no face in a profile, so they are read off the
    picture near the outline's own points: the eye's tail is the back end of the dark of the eye (lashes and iris) at
    the height of the eye hollow; the mouth's corner is the back end of the lips' red at the height of the mouth.
    img: BGR, mask: the head's mask, d: +1 when the face looks toward larger x, pts: named() of this outline in the
    picture's own rows, s: pixels per metre. name -> (x, y); a point not found is left out"""
    import cv2
    from scipy import ndimage
    from scipy.ndimage import gaussian_filter1d
    mm = s/1000.0; H, W = mask.shape; out = {}
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(float); grey = lab[..., 0]; red = lab[..., 1]

    def front_x(y):                                       # the outline's x at row y
        r = mask[int(np.clip(y, 0, H - 1))]; xs = np.flatnonzero(r)
        return None if not xs.size else float(xs.max() if d > 0 else xs.min())

    def window(y, h_mm, back0, back1):
        x0 = front_x(y)
        if x0 is None: return None
        ys = np.arange(int(max(0, y - h_mm*mm)), int(min(H, y + h_mm*mm)))
        a, b = x0 - d*back1*mm, x0 - d*back0*mm; xs = np.arange(int(max(0, min(a, b))), int(min(W, max(a, b))))
        return (ys, xs) if len(ys) > 3 and len(xs) > 3 else None

    if 'eye-hollow' in pts and 'under-nose' in pts:
        y_e = pts['eye-hollow'][1] + 5.5*mm                  # the eye: from 3 mm over the hollow to 14 mm under it (the brow is higher)
        win = window(y_e, 8.5, 5, 45)
        if win:
            ys, xs = win; sub = grey[np.ix_(ys, xs)]; skin = np.median(grey[np.ix_(ys, xs)][mask[np.ix_(ys, xs)]])
            dark = (sub < 0.6*skin) & mask[np.ix_(ys, xs)]
            lab_, n_ = ndimage.label(dark)
            if n_:
                k = 1 + int(np.argmax(ndimage.sum(dark, lab_, range(1, n_ + 1)))); yy, xx = np.nonzero(lab_ == k)
                if len(yy) >= 15:
                    i = int(np.argmin(xx*d))                # the back end
                    out['eye-tail'] = (float(xs[xx[i]]), float(ys[yy[i]]))
    if 'eye-hollow' in pts:                                # the eyebrow: followed column by column from the front, its back end
        y_h = pts['eye-hollow'][1]; x0 = front_x(y_h)
        if x0 is not None:
            r_a, r_b = int(max(0, y_h - 30*mm)), int(min(H, y_h - 9*mm)); prev = None; miss = 0; last = None
            for k in range(int(3*mm), int(50*mm)):
                x = int(round(x0 - d*k))
                if not 0 <= x < W: break
                col = gaussian_filter1d(grey[r_a:r_b, x], 1.5); okm = mask[r_a:r_b, x]
                if okm.sum() < 0.8*len(okm):
                    if last is not None: miss += 1
                    if miss > 3: break
                    continue
                lo_ = 0 if prev is None else max(0, prev - 2); hi_ = len(col) if prev is None else min(len(col), prev + 3)
                r = lo_ + int(np.argmin(col[lo_:hi_])); contrast = np.percentile(col, 80) - col[r]   # once found, follow it (hair above may be darker)
                good = contrast > 8 and 2 < r < len(col) - 3 and (prev is None or abs(r - prev) <= max(2, 0.6*mm))
                if good:
                    prev, last, miss = r, (float(x), float(r_a + r)), 0
                elif last is not None:
                    miss += 1
                    if miss > int(1.5*mm): break
            if last is not None and prev is not None:
                out['brow-tail'] = last
    if 'mouth' in pts or 'upper-lip' in pts:
        y_m = pts['mouth'][1] if 'mouth' in pts else pts['upper-lip'][1] + 4*mm
        win = window(y_m, 9, 1, 35)
        if win:
            ys, xs = win; m_ = mask[np.ix_(ys, xs)]; sub = red[np.ix_(ys, xs)]
            skin = np.median(sub[m_]); lip = (sub > skin + 9) & m_
            lab_, n_ = ndimage.label(lip)
            if n_:
                k = 1 + int(np.argmax(ndimage.sum(lip, lab_, range(1, n_ + 1)))); yy, xx = np.nonzero(lab_ == k)
                if len(yy) >= 15:
                    back = xx*d; far = back <= np.percentile(back, 2)   # the back end of the red, not one stray pixel
                    out['mouth-corner'] = (float(xs[int(np.median(xx[far]))]), float(ys[int(np.median(yy[far]))]))
    return out
