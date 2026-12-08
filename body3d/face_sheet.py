"""Two pictures of the finished face against its head close-ups (docs/Acceptance.md; the person, 2026-12-09: 「把各個關鍵點點出來，
才看的出來哪些點跑掉」「臉部輪廓圖match 的圖呢？」):

  points    every key point, numbered, on the photo and on the finished model, joined, with the mm between them
  outline   the line of the face (not the hair), photo green and finished model red, with the mm at each height

Both are found on the model as it was finished: drawn with the photo's own camera, then read the way the photo is read.
usage: python body3d/face_sheet.py RUN_OUTPUT PHOTOS POINTS.jpg OUTLINE.jpg"""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, 'steps'), HERE]
import cv2
import numpy as np
import client_report as cr
import face_points

NEAR, OFF = 3.0, face_points.LIMIT_MM                   # mm: over the first it is worth a look, over the second the point has drifted
GREEN, AMBER, RED, INK, GREY = (0, 150, 0), (0, 130, 235), (0, 0, 215), (40, 40, 40), (150, 150, 150)
FACE = {0: '正面', 45: '左前 45°', 315: '右前 315°'}; SIDE = {90: '左側面 90°', 270: '右側面 270°'}; VIEWS = {**FACE, **SIDE}
# what is compared from the front and the diagonals: MediaPipe's landmarks (left and right are hers)
MARKS = (('右眉尾', 70), ('右眉頭', 107), ('左眉頭', 336), ('左眉尾', 300), ('右眼尾', 33), ('右上眼皮', 159), ('右下眼皮', 145), ('右眼頭', 133),
         ('左眼頭', 362), ('左上眼皮', 386), ('左下眼皮', 374), ('左眼尾', 263), ('鼻根', 168), ('鼻尖', 1), ('右鼻翼', 98), ('左鼻翼', 327),
         ('右嘴角', 61), ('上唇', 0), ('下唇', 17), ('左嘴角', 291), ('下巴', 152))
# from the side: the turns of the profile (face_points.named) and what lies inside it (inner_side)
PROFILE = {'forehead': '額頭', 'eye-hollow': '眼凹', 'nose-tip': '鼻尖', 'under-nose': '鼻下', 'upper-lip': '上唇', 'mouth': '嘴縫', 'lower-lip': '下唇',
           'lip-chin-hollow': '唇下凹', 'chin-tip': '下巴尖', 'chin-under': '下巴底', 'neck-turn': '脖子轉角', 'brow-tail': '眉尾', 'eye-tail': '眼尾', 'mouth-corner': '嘴角'}
EDGE = (('眉高的輪廓', (105, 334)), ('眼高的輪廓', (33, 263)), ('鼻高的輪廓', (2,)), ('嘴高的輪廓', (61, 291)))     # the diagonals' far edge at four heights of the front photo
LEFT_OVAL = [389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152]   # the edge of the face, temple to chin
RIGHT_OVAL = [162, 127, 234, 93, 132, 58, 172, 136, 150, 149, 176, 148, 152]
PARTS = ('額頭', '眉眼', '鼻', '嘴', '下巴')
MM, WIDE, TALL = 3.8, 190, 215                          # px a mm, and the window of a tile (mm)


def edge(mask, d, middle, rows, s):
    """the line of the mask on the side the face points to (d: +1 toward larger x), top -> bottom, a point every px; None without one"""
    from scipy.ndimage import gaussian_filter1d
    r0, r1 = (int(np.clip(r, 0, mask.shape[0])) for r in rows); sub = np.ascontiguousarray(mask[r0:r1]).astype(np.uint8)
    cs = cv2.findContours(sub, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0] if sub.size else []
    if not cs: return None
    P = max(cs, key=len)[:, 0].astype(float); keep = (P[:, 1] > 0) & (P[:, 1] < len(sub) - 1) & ((P[:, 0] - middle) * d > 0)
    if keep.sum() < 20 or keep.all(): return None
    i = int(np.flatnonzero(~keep)[0]); P, keep = np.roll(P, -i, 0), np.roll(keep, -i)
    a, b = max(np.flatnonzero(np.diff(np.r_[0, keep.astype(int), 0])).reshape(-1, 2), key=lambda r: r[1] - r[0]); P = P[a:b]
    if P[0, 1] > P[-1, 1]: P = P[::-1]
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; u = np.arange(0, along[-1], 1.); k = max(.5, .001 * s)
    return np.c_[gaussian_filter1d(np.interp(u, along, P[:, 0]), k), gaussian_filter1d(np.interp(u, along, P[:, 1]), k) + r0]


def chin_tip(P, named, d):
    """the chin's tip is what stands out farthest from the straight line between the hollow under the lip and the bottom of the chin (the
    most forward point of the two is the hollow's own end when the chin lies back, as it does in a smile)"""
    if P is None or not {'lip-chin-hollow', 'chin-under'} <= set(named): return
    a, b = (np.array(named[k]) for k in ('lip-chin-hollow', 'chin-under')); part = P[(P[:, 1] >= a[1]) & (P[:, 1] <= b[1])]
    if len(part) > 5:
        t = (b - a) / (np.hypot(*(b - a)) + 1e-9); named['chin-tip'] = tuple(float(v) for v in part[np.argmax(((part - a) @ np.array([t[1], -t[0]])) * d)])


def same_place(photo, model, p, s, half=11, reach=11):
    """(where the model shows what the photo shows at p, px, how alike they are, 0-1): the piece of the photo around p looked for on the
    model, at three sizes of piece, the middle of the three answers. half, reach: mm"""
    mm = s / 1000; lab = [cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_BGR2LAB), (0, 0), 1.0).astype(np.float32) for x in (photo, model)]; got = []
    for h in (half * .8, half, half * 1.25):
        h, g = int(h * mm), int(reach * mm); x, y = np.round(p).astype(int); pad = h + g + 2
        a, b = (cv2.copyMakeBorder(i, pad, pad, pad, pad, cv2.BORDER_REPLICATE) for i in lab); x, y = x + pad, y + pad
        if not (pad <= x < a.shape[1] - pad and pad <= y < a.shape[0] - pad): return None, 0.
        t, w = a[y - h:y + h + 1, x - h:x + h + 1], b[y - h - g:y + h + g + 1, x - h - g:x + h + g + 1]
        res = sum(cv2.matchTemplate(w[..., c].copy(), t[..., c].copy(), cv2.TM_CCOEFF_NORMED) for c in (0, 1)) / 2
        _, m, _, at = cv2.minMaxLoc(res); got.append((at[0] - g, at[1] - g, m))
    got = np.array(got); return np.asarray(p) + np.median(got[:, :2], 0), float(got[:, 2].min() if np.ptp(got[:, :2], 0).max() < 4 * mm else 0)


def found(photo, model, p, s):
    """(same_place of p, is it sure): sure when the pieces look alike and looking from there back on the photo ends where it began. The two
    sets of MediaPipe's landmarks are no measure at 45 deg: they put the nose of the model 6.9 mm off where the picture itself
    is 0.5 mm off (the person, 2026-12-09: 「有錯，怎麼位移這麼大」). What is not sure is said, not counted"""
    q, alike = same_place(photo, model, p, s)
    if q is None or alike < .62: return p, False
    back, again = same_place(model, photo, q, s)
    return q, back is not None and float(np.hypot(*(back - p)) / s * 1000) < 1.5


def dense(P):
    return np.concatenate([np.linspace(a, b, max(2, int(np.hypot(*(b - a)) * 2))) for a, b in zip(P[:-1], P[1:])])


def side_eye(im, mask, d, hollow, s):
    """the edge of the eye in a side close-up, px, read the same way on the photo and on the model; None when there is none. MediaPipe
    finds no face in a profile, but the eye is what is dark (iris, lash line) or grey (its white) among the skin. The lashes
    and the fold of the lid are thin and are dropped. hollow: the eye hollow of the outline (face_points.named)"""
    k = 4 / (s / 1000) * 2                                      # 8 px a mm
    mm = s / 1000; x0 = hollow[0] - d * 48 * mm if d > 0 else hollow[0] - 2 * mm; w, h = 50 * mm, 34 * mm; y0 = hollow[1] - 12 * mm
    M = np.float32([[k, 0, -x0 * k], [0, k, -y0 * k]]); size = (int(w * k), int(h * k))
    c = cv2.warpAffine(im, M, size, flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)); inside = cv2.warpAffine(mask.astype(np.uint8) * 255, M, size) > 127
    inside = cv2.erode(inside.astype(np.uint8), np.ones((13, 13))) > 0; lab = cv2.cvtColor(c, cv2.COLOR_BGR2LAB).astype(float); chroma = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    if inside.sum() < 100: return None
    skin, hue = np.median(lab[..., 0][inside]), np.median(chroma[inside]); eye = (((lab[..., 0] < .64 * skin) | ((chroma < .52 * hue) & (lab[..., 0] < .97 * skin))) & inside).astype(np.uint8)
    disc = lambda p: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (p, p))
    eye = cv2.morphologyEx(cv2.morphologyEx(eye, cv2.MORPH_CLOSE, disc(9)), cv2.MORPH_OPEN, disc(9)); n, at, st, mid = cv2.connectedComponentsWithStats(eye)
    good = [i for i in range(1, n) if st[i, 4] > 8 * 64 and st[i, 1] + st[i, 3] > 14 * 8 and mid[i][1] > 9 * 8]      # at least 8 mm², not the eyebrow above it
    if not good: return None
    big = (at == max(good, key=lambda i: st[i, 4])).astype(np.uint8); tall = np.flatnonzero(big.sum(0) >= 28)                # the lashes ahead of the eye: under 3.5 mm tall
    if len(tall) and d > 0: big[:, tall[-1] + 1:] = 0
    elif len(tall): big[:, :tall[0]] = 0
    P = cv2.convexHull(max(cv2.findContours(big, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len))[:, 0]
    return P / k + [x0, y0]


def side_mouth(im, mask, d, named, s):
    """the edge of the lips in a side close-up, px: what is red or (the teeth) grey beside the outline from under the nose to the hollow
    under the lip; None when there is none"""
    if not {'under-nose', 'lip-chin-hollow'} <= set(named): return None
    mm = s / 1000; k = 8 / mm; a, b = named['under-nose'], named['lip-chin-hollow']; front = max(d * a[0], d * b[0]) * d; x0 = front - d * 34 * mm if d > 0 else front - 6 * mm
    y0 = a[1]; size = (int(40 * mm * k), int((b[1] - a[1]) * k)); M = np.float32([[k, 0, -x0 * k], [0, k, -y0 * k]])
    if size[1] < 40: return None
    c = cv2.warpAffine(im, M, size, flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)); inside = cv2.warpAffine(mask.astype(np.uint8) * 255, M, size) > 127
    lab = cv2.cvtColor(c, cv2.COLOR_BGR2LAB).astype(float); red = lab[..., 1] - 128; yellow = lab[..., 2] - 128
    if inside.sum() < 100: return None
    sr, sy = np.median(red[inside]), np.median(yellow[inside]); lip = (((red - sr > 7) | (np.hypot(red, yellow) < .5 * np.hypot(sr, sy)) | (lab[..., 0] < .5 * np.median(lab[..., 0][inside]))) & (cv2.erode(inside.astype(np.uint8), np.ones((5, 5))) > 0)).astype(np.uint8)
    disc = lambda p: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (p, p)); lip = cv2.morphologyEx(cv2.morphologyEx(lip, cv2.MORPH_CLOSE, disc(13)), cv2.MORPH_OPEN, disc(11))
    n, at, st, _ = cv2.connectedComponentsWithStats(lip)
    if n < 2 or st[1:, 4].max() < 25 * 64: return None
    both = np.isin(at, [i for i in range(1, n) if st[i, 4] > 6 * 64])                     # the teeth part the two lips: every piece over 6 mm²
    return cv2.convexHull(np.argwhere(both)[:, ::-1].astype(np.int32))[:, 0] / k + [x0, y0]


def frames(view):
    """[(photo's frame, model's frame)] of the eyes and the mouth, px; one that is not found is None"""
    if view['side']:
        both = ((view['photo'], view['mask']), (view['model'], view['model_mask'])); N = view['named']
        return [tuple(side_eye(i, m, view['d'], n['eye-hollow'], view['s']) if 'eye-hollow' in n else None for (i, m), n in zip(both, N)),
                tuple(side_mouth(i, m, view['d'], n, view['s']) for (i, m), n in zip(both, N))]
    import headfuse, face_marks
    return [tuple(None if L is None else L[ring] for L in view['lm']) for ring in (*face_marks.EYES, headfuse.LIPS)]


def gap(line, P):
    """from each of P to the nearest of the line"""
    from scipy.spatial import cKDTree
    return cKDTree(line).query(P)[0]


def shade(mm):
    return GREY if np.isnan(mm) else RED if abs(mm) > OFF else AMBER if abs(mm) > NEAR else GREEN


def key_points(view):
    """[(name, photo xy, model xy, mm)] of one view"""
    rows = []; s = view['s'] / 1000; a, b = view['lm']
    if view['side']:
        names, (p, q) = PROFILE, view['named']
    else:
        names, (p, q) = {}, view['named']
        if a is not None and b is not None:
            for n, i in MARKS:
                q, sure = found(view['photo'], view['model'], a[i], view['s']); rows.append((n, a[i], q if sure else b[i], float(np.hypot(*(q - a[i])) / s) if sure else np.nan))
            P, Q = view['edge']
            if view['angle'] and P is not None and Q is not None:
                for (n, _), y in zip(EDGE, view['heights']):     # the edge has few turns here: how far apart the two are straight across
                    x, z = (e[np.abs(e[:, 1] - y) < 1.5] for e in (P, Q))
                    if len(x) and len(z):
                        x, z = (np.array([(e[:, 0].max() if view['d'] > 0 else e[:, 0].min()), y]) for e in (x, z)); rows.append((n, x, z, float(abs(z[0] - x[0]) / s)))
    for k, n in names.items():
        if k in p and k in q:
            x, y = np.array(p[k]), np.array(q[k])
            if k in face_points.SOFT | {'neck-turn'}:                       # a broad rise has no exact place along the line: how far the model's line passes from it
                y = view['edge'][1][np.argmin(np.hypot(*(view['edge'][1] - x).T))]
            rows.append((n, x, y, float(np.hypot(*(y - x)) / s)))
    return rows


def outlines(view):
    """[(photo line, model line, mm at each point of the model's line: + the model stands out)]"""
    s = view['s'] / 1000; out = []; a, b = view['lm']; P, Q = view['edge']
    if view['angle'] and P is not None and Q is not None:
        y0, y1 = max(P[0, 1], Q[0, 1]), min(P[-1, 1], Q[-1, 1]); P, Q = (x[(x[:, 1] >= y0) & (x[:, 1] <= y1)] for x in (P, Q))
        m = view['mask']; ij = Q.round().astype(int); inside = m[ij[:, 1].clip(0, len(m) - 1), ij[:, 0].clip(0, m.shape[1] - 1)]
        out.append((P, Q, gap(P, Q) / s * np.where(inside, -1, 1)))
    if not view['side'] and a is not None and b is not None:
        ring = LEFT_OVAL + RIGHT_OVAL[-2::-1]; poly = a[ring].astype(np.float32).reshape(-1, 1, 2)
        far = max((LEFT_OVAL, RIGHT_OVAL), key=lambda o: a[o, 0].mean() * view['d'])
        for o in (LEFT_OVAL, RIGHT_OVAL):
            if out and view['angle'] and o is far: continue       # the far side is the edge measured above
            p, q = dense(a[o]), dense(b[o])
            sign = [1 if cv2.pointPolygonTest(poly, (float(x), float(y)), False) < 0 else -1 for x, y in q]
            out.append((p, q, gap(p, q) / s * np.array(sign)))
    return out


def read(run, photos, turned=True):
    """the five views: the photo, the model drawn by its camera, and what is found on both. turned: seen from where the photo's camera
    really stood (photo_angle.py), not from the angle in its name"""
    import camera, facemesh, part_compare, photo_angle
    work = os.path.join(run, 'work'); glb = sorted(glob.glob(os.path.join(run, '*_rigged.glb')))
    if not glb: raise SystemExit(f'{run} 沒有成品（*_rigged.glb）')
    cams = json.load(open(os.path.join(work, 'cams33.json'))); V, F, _, skin = part_compare.load_glb(glb[0], textured=True)
    lm = np.load(os.path.join(work, 'face_lm33.npy')); c0 = cams['head_000deg']; up = lambda *i: float(np.mean((c0['cv'] - lm[list(i), 1]) / c0['s']))
    brow, nose, lip, chin = up(105, 334), up(6), up(2), up(152); cuts = (brow + .012, nose - .012, lip, up(17))          # the heights between PARTS
    pose = photo_angle.poses(run, photos, V, F) if turned else {}; ahead = float(np.percentile(V[(V[:, 1] > chin) & (V[:, 1] < brow), 2], 95))
    for a in VIEWS:
        n = f'head_{a:03d}deg'; c = cams[n]; p = pose.get(n); m = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0); im = cv2.imread(os.path.join(photos, n + '.jpg'))
        if im is None or m is None: raise SystemExit(f'沒有 {n} 的照片或遮罩')
        size = len(m); im = cv2.resize(im, (m.shape[1], size), interpolation=cv2.INTER_AREA)
        if p: c = p['cam']
        drawn, dm = part_compare.paint(V, F, skin, c, size, size)
        if p: drawn, dm = photo_angle.tipped(drawn, p), photo_angle.tipped(dm.astype(np.uint8), p, False) > 0
        d = 1 if camera.axes(c['phi'], c['th'])[0][2] > 0 else -1; side = a in SIDE; row = lambda y: float(camera.project(np.array([[0, y, ahead if p else 0]]), c)[1][0]); rows = row(brow + .035), row(chin - .03)
        find = lambda x: (lambda L: None if L is None else L[:, :2] * [x.shape[1], x.shape[0]])(facemesh.find(x))
        pic = m > 127; band = np.flatnonzero(pic[int(row(nose))]); middle = float(band.mean()) if len(band) else c['cu']
        E = [None if a == 0 else edge(x, d, middle, rows, c['s']) for x in (pic, dm)]
        N = [face_points.named(x, c['s'], d, side) if x is not None else {} for x in E]
        if side:
            for e, x in zip(E, N): chin_tip(e, x, d)
            for k, (x, y) in enumerate(((im, pic), (drawn, dm))):
                if N[k]: N[k].update(face_points.inner_side(x, y, d, N[k], c['s']))
        ll = (None, None) if side else (find(im), find(drawn))
        if side: front = (E[0][:, 0].max() if d > 0 else E[0][:, 0].min()) if E[0] is not None else middle; cx = front - d * .065 * c['s']
        elif ll[0] is not None:
            xs = np.r_[ll[0][:, 0], E[0][:, 0] if E[0] is not None else ll[0][:1, 0]]; cx = float(xs.min() + xs.max()) / 2
        else: cx = middle
        yield dict(angle=a, turn=p['turn'] if p else None, side=side, d=d, s=c['s'], photo=im, model=drawn, mask=pic, model_mask=dm, edge=E, named=N, lm=ll, cuts=[row(y) for y in cuts], heights=[row(up(*i)) for _, i in EDGE],
                   centre=(cx, (row(brow + .05) + row(chin - .035)) / 2))


def window(view, im):
    """the face's part of a picture at MM px a mm, and what takes a point of the picture there"""
    z = MM * 1000 / view['s']; w, h = int(WIDE * MM), int(TALL * MM); t = np.array([w / 2, h / 2]) - np.array(view['centre']) * z
    o = cv2.warpAffine(im, np.float32([[z, 0, t[0]], [0, z, t[1]]]), (w, h), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
    return o, lambda p: tuple(int(v) for v in np.round(np.array(p) * z + t))


def number(im, at, text, colour):
    for c, w in (((255, 255, 255), 5), (colour, 2)): cv2.putText(im, text, (at[0] + 8, at[1] - 6), 0, .62, c, w, cv2.LINE_AA)


def title(text, w, px=28, colour=INK):
    return cr.put_label(np.full((px + 14, w, 3), 255, np.uint8), text, px, colour)


def place(view):
    return '' if not view.get('turn') else f'（相機實際在 {view["angle"] + view["turn"][0]:.0f}°）'


def points_tile(view, rows):
    A, to = window(view, view['photo']); B, _ = window(view, view['model'])
    draw = lambda im, P, colour, wide: P is not None and cv2.polylines(im, [np.array([to(v) for v in P])], True, colour, wide, cv2.LINE_AA)
    for p, q in frames(view):
        draw(A, p, GREEN, 2); draw(B, p, (0, 200, 0), 2); draw(B, q, RED, 2)
    for i, (_, p, q, mm) in enumerate(rows, 1):
        cv2.circle(A, to(p), 5, GREEN, -1, cv2.LINE_AA); number(A, to(p), str(i), INK)
        if np.isnan(mm): number(B, to(p), f'{i}: ?', GREY); continue
        c = shade(mm); cv2.line(B, to(p), to(q), c, 2, cv2.LINE_AA); cv2.circle(B, to(p), 6, (0, 200, 0), 2, cv2.LINE_AA); cv2.circle(B, to(q), 5, c, -1, cv2.LINE_AA)
        number(B, to(q), f'{i}: {mm:.1f}' if mm > NEAR else str(i), c)
    w = A.shape[1] * 2 + 8; sure = [r for r in rows if not np.isnan(r[3])]; bad = sum(r[3] > OFF for r in sure)
    head = title(f'{VIEWS[view["angle"]]}{place(view)}：{len(sure)} 點，跑掉 {bad} 點；平均 {np.mean([r[3] for r in sure]) if sure else 0:.1f} mm' + (f'；{len(rows) - len(sure)} 點量不準，不算' if len(sure) < len(rows) else ''), w)
    cells = [title(f'{i} {n}  ' + ('量不準' if np.isnan(mm) else f'{mm:.1f} mm'), w // 4, 24, shade(mm)) for i, (n, _, _, mm) in enumerate(rows, 1)]
    cells += [np.full_like(title('', w // 4, 24), 255)] * (-len(cells) % 4); grid = [np.hstack(cells[i:i + 4]) for i in range(0, len(cells), 4)]
    grid = [np.hstack([g, np.full((len(g), w - g.shape[1], 3), 255, np.uint8)]) for g in grid]
    return np.vstack([head, np.hstack([A, np.full((len(A), 8, 3), 255, np.uint8), B])] + grid + [np.full((20, w, 3), 255, np.uint8)])


def outline_tile(view, lines):
    """the tile and {part of the face: mean mm} (the size, not the direction)"""
    pale = (view['photo'] * .55 + 115).astype(np.uint8); im, to = window(view, pale); parts = {k: [] for k in PARTS}
    for p, q, mm in lines:
        for x, c, t in ((p, GREEN, 6), (q, RED, 2)): cv2.polylines(im, [np.array([to(v) for v in x])], False, c, t, cv2.LINE_AA)
        for y, v in zip(q[:, 1], mm): parts[PARTS[int(np.searchsorted(view['cuts'], y))]].append(abs(v))
        step = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))] / view['s'] * 1000
        for at in np.arange(6, step[-1], 13):
            i = int(np.searchsorted(step, at)); x, y = to(q[i]); out = 1 if q[i, 0] > view['centre'][0] else -1
            if not (0 < x < im.shape[1] and 14 < y < im.shape[0]): continue
            cv2.line(im, (x, y), (x + out * 14, y), shade(mm[i]), 1, cv2.LINE_AA); number(im, (max(-6, x + (10 if out > 0 else -76)), y + 12), f'{mm[i]:+.1f}', shade(mm[i]))
    for pair in frames(view):
        for x, c, t in zip(pair, (GREEN, RED), (4, 2)):
            if x is not None: cv2.polylines(im, [np.array([to(v) for v in x])], True, c, t, cv2.LINE_AA)
    w = im.shape[1]; every = np.abs(np.concatenate([x[2] for x in lines])) if lines else np.zeros(1); got = {k: float(np.mean(v)) for k, v in parts.items() if v}
    return np.vstack([title(f'{VIEWS[view["angle"]]}{place(view)}  平均 {every.mean():.1f}，最多 {every.max():.1f} mm', w), im, title('　'.join(f'{k} {v:.1f}' for k, v in got.items()), w, 24)]), got


def save(out, im):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if not cv2.imwrite(out, im, [cv2.IMWRITE_JPEG_QUALITY, 90]): raise SystemExit(f'寫不出 {out}')


def measure(run, photos):
    """what sheets() says, without the pictures"""
    return {v['angle']: figures(key_points(v), outline_tile(v, outlines(v))[1], v) for v in read(run, photos)}


def figures(rows, parts, view):
    return dict(turn=view['turn'], points=[[n, None if np.isnan(mm) else round(mm, 1)] for n, _, _, mm in rows], outline={k: round(x, 1) for k, x in parts.items()})


def sheets(run, photos, points, outline):
    """draw both; {angle: {'points': [[name, mm]], 'outline': {part: mm}}}"""
    pt, ot, said = [], [], {}
    for v in read(run, photos):
        rows = key_points(v); pt.append(points_tile(v, rows)); t, parts = outline_tile(v, outlines(v)); ot.append(t)
        said[v['angle']] = figures(rows, parts, v)
    w = pt[0].shape[1]
    save(points, np.vstack([title('關鍵點　左：照片（綠點）　右：成品（綠圈＝照片的位置，實心點＝成品的位置）', w),
                            title(f'綠 ≤ {NEAR:g} mm　橘 {NEAR:g}–{OFF:g} mm　紅 > {OFF:g} mm＝跑掉　灰 ?＝量不準', w)] + pt))
    ot += [np.full_like(ot[0], 255)] * (len(ot) % 2); w = ot[0].shape[1] * 2
    save(outline, np.vstack([title('臉部輪廓　綠粗線＝照片，紅細線＝成品；數字是 mm，＋成品凸出、－成品凹進', w),
                             title('斜面和側面的外緣是剪影，其餘是臉的邊（不含頭髮）', w, 24)] + [np.hstack(ot[i:i + 2]) for i in range(0, len(ot), 2)]))
    return said


if __name__ == '__main__':
    if len(sys.argv) != 5: sys.exit(__doc__)
    for a, r in sheets(*sys.argv[1:]).items():
        bad = [f'{n} {mm}' for n, mm in r['points'] if mm is not None and mm > OFF]
        print(f'{a:03d}: {len(r["points"])} 點，跑掉 {len(bad)}（{"、".join(bad)}）；輪廓 {r["outline"]}')
