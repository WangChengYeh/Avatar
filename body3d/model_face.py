"""the model's face and neck fitted to the five head close-ups (front: the whole face ring, the lips, the named points; 45, 90, 270,
315 deg: the outline of the face against the background down to the turn into the neck, and its named points), and the sheet
Claude reviews before the model is locked (the person, 2026-12-04).
usage: python body3d/model_face.py WORK OUT.json [START.json|-] [ROUNDS] [PHOTOS_DIR]     writes OUT.json and OUT_turns.jpg, prints the points' table"""
import sys, os, json
_HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(_HERE, 'steps')); sys.path.insert(0, _HERE)
import numpy as np, cv2, trimesh, camera, model_build as mb
work, out = sys.argv[1], sys.argv[2]; OUT = out; _a = ['x', work, out] + sys.argv[3:4]; ROUNDS = int(sys.argv[4]) if len(sys.argv) > 4 else 6
P2 = lambda a,b: (a,b,False); L2 = lambda a,b: (a,b,True)
S = {  # signed sliders: +1 first target, -1 second
 'head-fat':P2('head/head-fat-incr','head/head-fat-decr'), 'head-depth':P2('head/head-scale-depth-incr','head/head-scale-depth-decr'),
 'head-back':P2('head/head-back-scale-depth-incr','head/head-back-scale-depth-decr'), 'head-h':P2('head/head-scale-horiz-incr','head/head-scale-horiz-decr'),
 'head-v':P2('head/head-scale-vert-incr','head/head-scale-vert-decr'), 'head-angle':P2('head/head-angle-in','head/head-angle-out'),
 'chin-width':P2('chin/chin-width-incr','chin/chin-width-decr'), 'chin-jaw':P2('chin/chin-jaw-drop-incr','chin/chin-jaw-drop-decr'),
 'chin-bones':P2('chin/chin-bones-incr','chin/chin-bones-decr'), 'chin-prom':P2('chin/chin-prominent-incr','chin/chin-prominent-decr'),
 'chin-prog':P2('chin/chin-prognathism-incr','chin/chin-prognathism-decr'), 'chin-h':P2('chin/chin-height-incr','chin/chin-height-decr'),
 'cheek-bones':L2('cheek/{s}-cheek-bones-incr','cheek/{s}-cheek-bones-decr'), 'cheek-vol':L2('cheek/{s}-cheek-volume-incr','cheek/{s}-cheek-volume-decr'),
 'cheek-inner':L2('cheek/{s}-cheek-inner-incr','cheek/{s}-cheek-inner-decr'), 'cheek-y':L2('cheek/{s}-cheek-trans-up','cheek/{s}-cheek-trans-down'),
 'fore-z':P2('forehead/forehead-trans-forward','forehead/forehead-trans-backward'), 'fore-nub':P2('forehead/forehead-nubian-incr','forehead/forehead-nubian-decr'),
 'fore-v':P2('forehead/forehead-scale-vert-incr','forehead/forehead-scale-vert-decr'), 'fore-temple':P2('forehead/forehead-temple-incr','forehead/forehead-temple-decr'),
 'nose-depth':P2('nose/nose-scale-depth-incr','nose/nose-scale-depth-decr'), 'nose-z':P2('nose/nose-trans-forward','nose/nose-trans-backward'),
 'nose-point':P2('nose/nose-point-up','nose/nose-point-down'), 'nose-base':P2('nose/nose-base-up','nose/nose-base-down'),
 'nose-hump':P2('nose/nose-hump-incr','nose/nose-hump-decr'), 'nose-curve':P2('nose/nose-curve-convex','nose/nose-curve-concave'),
 'nose-greek':P2('nose/nose-greek-incr','nose/nose-greek-decr'), 'nose-h':P2('nose/nose-scale-horiz-incr','nose/nose-scale-horiz-decr'),
 'nose-v':P2('nose/nose-scale-vert-incr','nose/nose-scale-vert-decr'), 'nose-y':P2('nose/nose-trans-up','nose/nose-trans-down'),
 'nose-vol':P2('nose/nose-volume-incr','nose/nose-volume-decr'), 'nose-w1':P2('nose/nose-width1-incr','nose/nose-width1-decr'),
 'nose-w2':P2('nose/nose-width2-incr','nose/nose-width2-decr'), 'nose-w3':P2('nose/nose-width3-incr','nose/nose-width3-decr'),
 'mouth-depth':P2('mouth/mouth-scale-depth-incr','mouth/mouth-scale-depth-decr'), 'mouth-z':P2('mouth/mouth-trans-forward','mouth/mouth-trans-backward'),
 'mouth-h':P2('mouth/mouth-scale-horiz-incr','mouth/mouth-scale-horiz-decr'), 'mouth-v':P2('mouth/mouth-scale-vert-incr','mouth/mouth-scale-vert-decr'),
 'mouth-y':P2('mouth/mouth-trans-up','mouth/mouth-trans-down'), 'lip-up-vol':P2('mouth/mouth-upperlip-volume-incr','mouth/mouth-upperlip-volume-decr'),
 'lip-lo-vol':P2('mouth/mouth-lowerlip-volume-incr','mouth/mouth-lowerlip-volume-decr'),
 'eye-y':L2('eyes/{s}-eye-trans-up','eyes/{s}-eye-trans-down'), 'eye-x':L2('eyes/{s}-eye-trans-out','eyes/{s}-eye-trans-in'), 'eye-scale':L2('eyes/{s}-eye-scale-incr','eyes/{s}-eye-scale-decr'),
 'brow-y':P2('eyebrows/eyebrows-trans-up','eyebrows/eyebrows-trans-down'),
 # one-sided shapes: only 0..1 (second target is the same: the solver is bounded at 0)
 'oval':P2('head/head-oval','head/head-oval'), 'round':P2('head/head-round','head/head-round'), 'square':P2('head/head-square','head/head-square'),
 'triangular':P2('head/head-triangular','head/head-triangular'), 'inv-tri':P2('head/head-invertedtriangular','head/head-invertedtriangular'),
 'diamond':P2('head/head-diamond','head/head-diamond'), 'rect':P2('head/head-rectangular','head/head-rectangular'), 'chin-tri':P2('chin/chin-triangle','chin/chin-triangle')}
ONE = {'oval','round','square','triangular','inv-tri','diamond','rect','chin-tri'}
S.update({'philtrum':P2('mouth/mouth-philtrum-volume-incr','mouth/mouth-philtrum-volume-decr'), 'lip-up-h':P2('mouth/mouth-upperlip-height-incr','mouth/mouth-upperlip-height-decr'),
 'lip-lo-h':P2('mouth/mouth-lowerlip-height-incr','mouth/mouth-lowerlip-height-decr'), 'lip-up-mid':P2('mouth/mouth-upperlip-middle-up','mouth/mouth-upperlip-middle-down'),
 'lip-lo-mid':P2('mouth/mouth-lowerlip-middle-up','mouth/mouth-lowerlip-middle-down'), 'mouth-angles':P2('mouth/mouth-angles-up','mouth/mouth-angles-down'),
 'laugh-lines':P2('mouth/mouth-laugh-lines-out','mouth/mouth-laugh-lines-in'),
 'smile':P2('expression/units/asian/mouth-corner-puller','expression/units/asian/mouth-corner-puller'), 'retract':P2('expression/units/asian/mouth-retraction','expression/units/asian/mouth-retraction')})
S.update({'neck-z':P2('neck/neck-trans-forward','neck/neck-trans-backward'), 'neck-depth':P2('neck/neck-scale-depth-incr','neck/neck-scale-depth-decr'),
 'neck-back':P2('neck/neck-back-scale-depth-incr','neck/neck-back-scale-depth-decr'), 'neck-w':P2('neck/neck-scale-horiz-incr','neck/neck-scale-horiz-decr'),
 'neck-len':P2('neck/neck-scale-vert-incr','neck/neck-scale-vert-decr'), 'neck-y':P2('neck/neck-trans-up','neck/neck-trans-down'),
 'neck-double':P2('neck/neck-double-incr','neck/neck-double-decr'), 'head-z':P2('head/head-trans-forward','head/head-trans-backward')})
ONE = ONE | {'smile','retract'}
S.update({'eye-push1':L2('eyes/{s}-eye-push1-out','eyes/{s}-eye-push1-in'), 'eye-push2':L2('eyes/{s}-eye-push2-out','eyes/{s}-eye-push2-in'),
 'eye-bag':L2('eyes/{s}-eye-bag-out','eyes/{s}-eye-bag-in'), 'brow-z':P2('eyebrows/eyebrows-trans-forward','eyebrows/eyebrows-trans-backward'),
 'brow-angle':P2('eyebrows/eyebrows-angle-up','eyebrows/eyebrows-angle-down')})       # the depth of the eye socket, the brow ridge
# her ears (the person, 2026-12-05: 「模型的耳朵沒有調整？」): seen against the background in the front close-up only
S.update({'ear-scale':L2('ears/{s}-ear-scale-incr','ears/{s}-ear-scale-decr'), 'ear-v':L2('ears/{s}-ear-scale-vert-incr','ears/{s}-ear-scale-vert-decr'),
 'ear-y':L2('ears/{s}-ear-trans-up','ears/{s}-ear-trans-down'), 'ear-z':L2('ears/{s}-ear-trans-forward','ears/{s}-ear-trans-backward'),
 'ear-rot':L2('ears/{s}-ear-rot-forward','ears/{s}-ear-rot-backward'), 'ear-wing':L2('ears/{s}-ear-wing-incr','ears/{s}-ear-wing-decr'),
 'ear-lobe':L2('ears/{s}-ear-lobe-incr','ears/{s}-ear-lobe-decr')})
SKIP = ('head-angle','head-back'); names = [k for k in S if not k.startswith(SKIP)]
CAP = 0.6
fr = mb._Frame(os.path.join(work,'mh_prep.npz'), 1024)
fd = np.load(os.path.join(_HERE, 'data', 'mh_face.npz')); cams = json.load(open(os.path.join(work,'cams33.json')))
c0 = cams['head_000deg']; lm0 = np.load(os.path.join(work,'face_lm33.npy'))
px = np.c_[(lm0[:,0]-c0['cu'])/c0['s'], (c0['cv']-lm0[:,1])/c0['s']]
HH = np.load(os.path.join(work,'fused_head.npz')); ycut = float(HH['cut'])
body = np.load(os.path.join(work,'mh_prep.npz'))['body']
def landmarks(V): return (V[fd['tri']]*fd['w'][...,None]).sum(1)
V0 = fr.mesh({}, {}); Tl0 = landmarks(V0); mx, my = Tl0[:,:2].mean(0), px.mean(0)
sc = float(np.sqrt(((px-my)**2).sum()/((Tl0[:,:2]-mx)**2).sum()))
side = {n: (cams[n], cv2.imread(os.path.join(work,f'mask_{n}.png'),0) > 127) for n in ('head_090deg','head_270deg')}
def place(V, dz):   # the similarity that puts the model's head on the frontal close-up; dz: front to back
    return sc*(V - [mx[0], mx[1], 0]) + [my[0], my[1], dz]
face = body & (V0[:,1] > Tl0[152,1]-0.02)
def side_edge_model(Vw, c, rows, dirn):
    col, row = camera.project(Vw[face], c); out = np.full(len(rows), np.nan)
    for i, r in enumerate(rows):
        k = np.abs(row - r) < 3
        if k.sum() > 3: out[i] = col[k].max() if dirn > 0 else col[k].min()
    return out
def side_edge_photo(m, rows, dirn):
    out = np.full(len(rows), np.nan)
    for i, r in enumerate(rows):
        xs = np.flatnonzero(m[int(r)])
        if len(xs): out[i] = xs[-1] if dirn > 0 else xs[0]
    return out
# front to back: where the model's profile lies best on the side photos' (median over the face rows), found once
def setup():
    W0 = place(V0, 0.0); L0 = landmarks(W0); info = {}
    for n, (c, m) in side.items():
        cn, rn = camera.project(L0[[1, 10, 152]], c); cb, _ = camera.project(np.array([[my[0], L0[1,1], -0.10]]), c)
        dirn = 1.0 if cn[0] > cb[0] else -1.0
        rows = np.linspace(rn[1] + 0.012*c['s'], rn[2] - 0.004*c['s'], 80)     # forehead (landmark 10) down to the chin
        info[n] = (dirn, rows, side_edge_photo(m, rows, dirn))
    return info
# each close-up is drawn on its own, and the AI may set the head a few millimetres higher or lower in one than in the
# front (the person, 2026-12-04, on c7's sheet: 「這個要修offset」). All close-ups share one camera, so nothing moved them up or
# down. Each view gets its own up/down place, found from what the face fit does not move: the diagonals from the eyes, brows
# and nose (MediaPipe), the sides from the profile from the forehead down to the upper lip (the nose's tip and underside
# fix the height); found once on the locked model, before anything below reads the cameras
VSHIFT = {}
if os.environ.get('FACE_VSHIFT', '1') != '0':
    _Wv = place(V0, 0.0); _Lv = landmarks(_Wv)
    _inner = np.unique(np.concatenate([fd[k] for k in ('eye_l', 'eye_r', 'brow_l', 'brow_r', 'nose')]))
    for _n, _f in (('head_045deg', 'face_lm33_045.npy'), ('head_315deg', 'face_lm33_315.npy')):
        _p = os.path.join(work, _f)
        if not os.path.exists(_p): continue
        _lm = np.load(_p); _k = _inner[(_Lv[_inner, 0] > my[0] - 0.005) if _n == 'head_045deg' else (_Lv[_inner, 0] < my[0] + 0.005)]
        _col, _row = camera.project(_Lv[_k], cams[_n]); _dy = float(np.median(_lm[_k, 1] - _row))
        cams[_n] = dict(cams[_n], cv=cams[_n]['cv'] + _dy); VSHIFT[_n] = _dy
    for _n in ('head_090deg', 'head_270deg'):
        _c = cams[_n]; _m = cv2.imread(os.path.join(work, f'mask_{_n}.png'), 0) > 127
        _cn, _rn = camera.project(_Lv[[1, 10, 0]], _c); _cb, _ = camera.project(np.array([[my[0], _Lv[1,1], -0.10]]), _c)
        _d = 1.0 if _cn[0] > _cb[0] else -1.0; _best = None
        for _dy in np.arange(-0.025, 0.02501, 0.0005)*_c['s']:
            _c2 = dict(_c, cv=_c['cv'] + _dy); _rows = np.linspace(_rn[1] + _dy, _rn[2] + _dy, 70)
            _mo = side_edge_model(_Wv, _c2, _rows, _d); _ph = side_edge_photo(_m, _rows, _d); _r = _ph - _mo; _r = _r[np.isfinite(_r)]
            if len(_r) < 40: continue
            _cost = float(np.mean(np.abs(_r - np.median(_r))))
            if _best is None or _cost < _best[0]: _best = (_cost, float(_dy))
        if _best is None: continue
        cams[_n] = dict(_c, cv=_c['cv'] + _best[1]); VSHIFT[_n] = _best[1]
    print('each close-up set up/down by ' + ', '.join(f'{k[5:8]}: {v/cams[k]["s"]*1000:+.1f} mm' for k, v in VSHIFT.items()) + ' (+ lower)', flush=True)
side = {n_: (cams[n_], m_) for n_, (c_, m_) in side.items()}
INFO = setup()
def dz_of(w):
    W = place(fr.mesh(w, S), 0.0); ds = []
    for n, (c, m) in side.items():
        dirn, rows, ph = INFO[n]; mo = side_edge_model(W, c, rows, dirn)
        ds.append(np.nanmedian(dirn*(ph - mo))/c['s'])
    return float(np.mean(ds))
vis45 = {}
for n, f in (('head_045deg','face_lm33_045.npy'), ('head_315deg','face_lm33_315.npy')):
    p = os.path.join(work, f)
    if os.path.exists(p): vis45[n] = np.load(p)
# ---- the person's loop: front -> model -> side -> model -> 45 deg -> model -> back to the front
m45 = {n: cv2.imread(os.path.join(work, f'mask_{n}.png'), 0) > 127 for n in vis45}
LW = np.full(468, 0.3)
for k_, v_ in (('oval',2.0),('nose',1.0),('eye_l',0.5),('eye_r',0.5),('brow_l',0.5),('brow_r',0.5),('lips',0.0)): LW[np.unique(fd[k_])] = v_
M0 = cv2.imread(os.path.join(work, 'mask_head_000deg.png'), 0) > 127; LMW = 0.3
def edge45(W, Lm, n):
    """the outline of the face against the background at 45 deg (brow down to the chin, on the nose's side): photo - model, mm"""
    c = cams[n]; cn, rn = camera.project(Lm[[1, 10, 152]], c); cb, _ = camera.project(np.array([[my[0], Lm[1,1], -0.10]]), c)
    dirn = 1.0 if cn[0] > cb[0] else -1.0
    rows = np.linspace(rn[1] + 0.02*c['s'], rn[2] - 0.004*c['s'], 60)
    return dirn*(side_edge_model(W, c, rows, dirn) - side_edge_photo(m45[n], rows, dirn))/c['s']*1000
ROWS45 = None
def parts(w, dz):
    W = place(fr.mesh(w, S), dz); Lm = landmarks(W); out = {}
    fe = []
    for dirn in (1.0, -1.0):                                           # the front: the outline of cheek and jaw, both sides
        _, rn = camera.project(Lm[[1, 152]], c0); rows = np.linspace(rn[0], rn[1] - 0.006*c0['s'], 40)
        fe.append(np.clip(np.nan_to_num(dirn*(side_edge_model(W, c0, rows, dirn) - side_edge_photo(M0, rows, dirn))/c0['s']*1000), -20, 20))
    out['front'] = np.concatenate([LMW*(LW[:,None]*1000*(Lm[:,:2] - px)).ravel(), 2.0*np.concatenate(fe)])
    s = []
    for n, (c, m) in side.items():
        dirn, rows, ph = INFO[n]; s.append(1000*np.nan_to_num(dirn*(side_edge_model(W, c, rows, dirn) - ph)/c['s']))
    out['side'] = np.concatenate(s)
    q = []
    for n, lm in vis45.items():
        c = cams[n]; col, row = camera.project(Lm, c); near = (Lm[:,0] > my[0]-0.01) if n == 'head_045deg' else (Lm[:,0] < my[0]+0.01)
        d = np.c_[col - lm[:,0], row - lm[:,1]]/c['s']*1000; d[~near] = 0; q.append(0.5*LMW*(LW[:,None]*np.clip(d, -15, 15)).ravel())
        q.append(1.5*np.clip(np.nan_to_num(edge45(W, Lm, n)), -20, 20))
    out['45'] = np.concatenate(q)
    return out
def say(tag, w, dz):
    p = parts(w, dz); fo = np.abs(p['front'][936:])/2.0; p['front'] = p['front'][:936]/LMW; a = np.hypot(*p['front'].reshape(-1,2).T); oval = np.unique(fd['oval']); s = np.abs(p['side']); q = p['45']
    e = np.abs(np.concatenate([q[936:996], q[-60:]]))/1.5
    print(f'{tag:>10}: front jaw outline {fo[fo>0].mean():.1f}, worst {fo.max():.1f}; points {a.mean():.1f} | side line {s[s>0].mean():.1f}, worst {s.max():.1f} | 45 outline {e[e>0].mean():.1f}, worst {e.max():.1f}', flush=True)
# her head is a little tilted in the front photo: turn the photo's points (and mask, and picture) upright, about the face's middle
_P = np.c_[px[:,0]*c0['s'] + c0['cu'], c0['cv'] - px[:,1]*c0['s']]; _Q = np.c_[Tl0[:,0], -Tl0[:,1]]
_keep = np.setdiff1d(np.arange(468), np.unique(fd['lips'])); _A = _P[_keep] - _P[_keep].mean(0); _B = _Q[_keep] - _Q[_keep].mean(0)
_U, _, _Vt = np.linalg.svd(_A.T @ _B); _R = (_U @ _Vt).T
if np.linalg.det(_R) < 0: _R = (_U @ np.diag([1, -1]) @ _Vt).T
ROLL = float(np.degrees(np.arctan2(_R[1,0], _R[0,0]))); _c = _P.mean(0); M0 = np.c_[_R, _c - _R @ _c]
_P2 = _P @ _R.T + (_c - _R @ _c); px[:] = np.c_[(_P2[:,0] - c0['cu'])/c0['s'], (c0['cv'] - _P2[:,1])/c0['s']]
print(f'front photo: head rolled {ROLL:+.2f} deg; turned upright for the comparison', flush=True)
from scipy.optimize import lsq_linear
face = body & (V0[:,1] > Tl0[152,1]-0.07)                             # down to the neck: the turn under the chin is on the outline
F = np.load(os.path.join(work, 'mh_prep.npz'))['faces']; F = F[face[F].all(1)]
USE = ('head_045deg', 'head_090deg', 'head_270deg', 'head_315deg'); GUARD = ('head_000deg',); CHECK = ()
PH = {n: cv2.imread(os.path.join(work, f'mask_{n}.png'), 0) > 127 for n in USE + GUARD + CHECK}
PH['head_000deg'] = cv2.warpAffine(PH['head_000deg'].astype(np.uint8)*255, M0, PH['head_000deg'].shape[::-1]) > 127
def model_mask(W, c, shape):
    col, row = camera.project(W, c); m = np.zeros(shape, np.uint8); P = np.c_[col, row].round().astype(np.int32)
    cv2.fillPoly(m, list(P[F]), 255); return m > 0
def edge(m, rows, dirn):
    out = np.full(len(rows), np.nan)
    for i, r in enumerate(rows):
        xs = np.flatnonzero(m[int(r)])
        if len(xs): out[i] = xs[-1] if dirn > 0 else xs[0]
    return out
W0_ = place(V0, dz_of({k: 0.0 for k in names})); L0_ = landmarks(W0_); PLAN = {}
for n in PH:                                                           # rows and sides are fixed once, from the locked model
    c = cams[n]; cn, rn = camera.project(L0_[[1, 10, 152]], c); cb, _ = camera.project(np.array([[my[0], L0_[1,1], -0.10]]), c)
    a = int(n[5:8]); both = a in (0, 180); top = rn[0] if a in (0, 135, 180, 225) else rn[1]       # from the nose down where hair and ears sit above
    dirs = (1.0, -1.0) if both else ((1.0,) if cn[0] > cb[0] else (-1.0,))
    rows = np.linspace(top, rn[2] + 0.020*c['s'], 60); PLAN[n] = [(d, rows, edge(PH[n], rows, d)) for d in dirs]
# her ears against the background in the front close-up, from the eyes down to under the nose, both sides
EW = float(os.environ.get('FACE_EAR', 1.0))
def _ear_plan():
    c = cams['head_000deg']; _, rr = camera.project(L0_[[33, 263, 2]], c)
    rows = np.linspace(min(rr[0], rr[1]), rr[2], 30)
    return [(d, rows, edge(PH['head_000deg'], rows, d)) for d in (1.0, -1.0)]
EAR_PLAN = _ear_plan()
def ears(W):
    c = cams['head_000deg']; mm = model_mask(W, c, PH['head_000deg'].shape)
    return np.concatenate([np.nan_to_num(d*(edge(mm, rows, d) - ph)/c['s']*1000) for d, rows, ph in EAR_PLAN])
OV = np.unique(fd['oval']); LIPS = np.array([61,146,91,181,84,17,314,405,321,375,291,409,270,269,267,0,37,39,40,185]); OW = 0.1*LW; OW[OV] = 1.5; OW[LIPS] = 1.5; CHIN = OV[np.argsort(px[OV,1])[:11]]; OW[CHIN] = 2.5
def lips45(Lm):
    out = []
    for n, lm in vis45.items():
        c = cams[n]; col, row = camera.project(Lm[np.r_[LIPS, CHIN]], c); out.append(np.clip(np.c_[col - lm[np.r_[LIPS, CHIN],0], row - lm[np.r_[LIPS, CHIN],1]]/c['s']*1000, -max(12, PCLIP), max(12, PCLIP)).ravel())
    return np.concatenate(out)
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d
def curve(m, r0, r1, d):
    """the edge of a mask on side d, every pixel row r0..r1: protrusion d*col (px), nan where empty"""
    sub = m[r0:r1]; has = sub.any(1); first = sub.argmax(1); last = sub.shape[1] - 1 - sub[:, ::-1].argmax(1)
    x = np.where(has, (last if d > 0 else first).astype(float), np.nan)*d; ok = np.isfinite(x)
    if ok.sum() < 10: return None
    x = np.interp(np.arange(len(x)), np.flatnonzero(ok), x[ok]); return gaussian_filter1d(x, 2.5)
def turns(x, s, front):
    """the turning points of an outline: (kind, row index, protrusion px)"""
    if x is None: return []
    if front:                                                          # the jaw's corner: farthest from the chord nose-height -> chin
        m_ = int(0.76*len(x)); i = np.arange(m_); ch = x[0] + (x[m_-1] - x[0])*i/(m_ - 1); k = int(np.argmax(np.abs(x[:m_] - ch))); return [('k', k, x[k])]
    out = []
    for kind, y in (('max', x), ('min', -x)):
        pk, _ = find_peaks(y, prominence=0.0012*s, distance=max(3, int(0.006*s)))
        out += [(kind, int(p), x[int(p)]) for p in pk]
    return out
TP = {}
for n in PH:
    c = cams[n]; TP[n] = []
    for d, rows, ph in PLAN[n]:
        r0, r1 = int(rows[0]), int(rows[-1]); x = curve(PH[n], r0, r1, d); TP[n].append((d, r0, r1, x, turns(x, c['s'], n in GUARD)))
def turn_res(W, n, mm=None):
    c = cams[n]; mm = model_mask(W, c, PH[n].shape) if mm is None else mm; out = []; pts = []
    for d, r0, r1, xp, tp in TP[n]:
        xm = curve(mm, r0, r1, d); tm = turns(xm, c['s'], n in GUARD)
        for kind, r, v in tp:
            cand = [(abs(r2 - r), r2, v2) for k2, r2, v2 in tm if k2 == kind and abs(r2 - r) < (0.03 if n in GUARD else 0.012)*c['s']]
            if cand and xm is not None: _, r2, v2 = min(cand); out += [(r2 - r)/c['s']*1000, (v2 - v)/c['s']*1000]; pts.append((d, r0 + r, v*d, r0 + r2, v2*d))
            else: out += [0.0, 0.0 if xm is None else float(np.clip((xm[r] - v)/c['s']*1000, -10, 10))]; pts.append((d, r0 + r, v*d, None, None))
    return np.clip(np.array(out), -PCLIP, PCLIP), pts
# the face's edge on the front, measured on the model the way it is measured on the photo (the person, 2026-12-05: 「成品臉寬
# 4%，眼睛的比例就會比較小」). MediaPipe puts the photo's oval on the visible edge of her face, where it turns away; the
# model's oval was its fixed points on the mesh, which lie inside the model's own visible edge (Gemini r1: 2.7 mm a side),
# so the fit read the model 0.7 mm a side narrower than the photo while it was 2.2 mm wider, and the product's face came
# out 4 % wider than hers with her eyes in the same place. Each round the model is drawn from the front and MediaPipe
# finds its oval; how far that lies from the fixed points is added to them (OVB) for the round
OVB = np.zeros((468, 2)); _FQ = np.load(os.path.join(work, 'mh_prep.npz'))['faces']
def seen_oval(W):
    import face_points
    return face_points.seen_oval(W, _FQ, body, landmarks(W), OV)
SEEN = os.environ.get('FACE_OVAL_SEEN', '1') != '0'
def outl(W, n):
    c = cams[n]; mm = model_mask(W, c, PH[n].shape)
    return np.concatenate([np.nan_to_num(d*(edge(mm, rows, d) - ph)/c['s']*1000) for d, rows, ph in PLAN[n]])
def resid(w, dz, views=USE):
    W = place(fr.mesh(w, S), dz); Lm = landmarks(W)
    return np.concatenate([np.clip(outl(W, n), -20, 20) for n in views] + [FW*np.clip(outl(W, g), -20, 20) for g in GUARD] + [(FW*OW[:,None]*1000*(Lm[:,:2] + OVB - px)).ravel(), LW45*lips45(Lm)] + [TW*(FW if n in GUARD else 1.0)*turn_res(W, n)[0] for n in USE + GUARD] + [EW*np.clip(ears(W), -20, 20)] + ([SIDE_UP*side_heights(W)[0]] if SIDE_UP else []) + ([SIDE_IN*side_inner(W, Lm)[0]] if SIDE_IN and NI else []))
def say(tag, w, dz):
    W = place(fr.mesh(w, S), dz); t = []
    for n in GUARD + USE + CHECK:
        d = np.abs(outl(W, n)); d = d[d > 0]; t.append(f'{n[5:8]} {np.median(d):.1f}/{np.percentile(d, 90):.1f}')
    tr = np.concatenate([turn_res(W, n)[0] for n in USE + GUARD]).reshape(-1,2); th = np.hypot(*tr.T); t.insert(0, f'turning points ({len(th)}) {np.median(th):.1f}/{th.max():.1f}')
    Lm_ = landmarks(W); l0 = 1000*np.hypot(*(Lm_[LIPS,:2] - px[LIPS]).T); c0_ = 1000*np.hypot(*(Lm_[CHIN,:2] - px[CHIN]).T); l45 = np.hypot(*lips45(Lm_).reshape(-1,2).T); t.insert(0, f'lips front {np.median(l0):.1f}/{l0.max():.1f} chin front {np.median(c0_):.1f}/{c0_.max():.1f} lips+chin 45 {np.median(l45):.1f}/{np.percentile(l45,90):.1f}')
    o = 1000*np.hypot(*(landmarks(W)[OV,:2] + OVB[OV] - px[OV]).T); t.insert(0, f'front face shape {np.median(o):.1f}/{np.percentile(o, 90):.1f}')
    e_ = np.abs(ears(W)); t.append(f'ears front {np.median(e_):.1f}/{np.percentile(e_, 90):.1f}')
    _h = side_heights(W)[1]
    if _h: t.append('side heights (+ model lower) ' + ' '.join(f'{v_}:{k_} {dy:+.1f}' for (v_, k_), dy in _h.items()))
    _i = side_inner(W)[1] if NI else {}
    if _i: t.append('side inner (forward, lower) ' + ' '.join(f'{v_}:{k_} {a_:+.1f},{b_:+.1f}' for (v_, k_), (a_, b_) in _i.items()))
    if SEEN:                                           # how much wider the model's face is than hers, a side, as MediaPipe sees both
        Lw = landmarks(W)[:, :2] + OVB; mid = (px[33, 0] + px[263, 0]) / 2; sd = OV[np.abs(px[OV, 0] - mid) > 0.035]
        t.insert(1, f'face wider a side {1000*np.median((Lw[sd, 0] - px[sd, 0])*np.sign(px[sd, 0] - mid)):+.1f}')
    print(f'{tag:>8}: ' + ' | '.join(t), flush=True)

# ---- turning points as corners of the outline itself (a 2-D line), so the chin and the turn under it count too
XC = {}
for n in PH:
    c = cams[n]; cb, _ = camera.project(np.array([[my[0], L0_[1,1], -0.10]]), c); XC[n] = float(cb[0])
def contour(m, n, d, r0, r1):
    c = cams[n]; sub = np.ascontiguousarray(m[r0:r1]).astype(np.uint8); cs, _ = cv2.findContours(sub, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs: return None
    P = max(cs, key=len)[:, 0, :].astype(float); keep = (P[:,1] > 0) & (P[:,1] < sub.shape[0]-1) & ((P[:,0] - XC[n])*d > 0)
    if keep.sum() < 20 or keep.all(): return None
    i0 = int(np.flatnonzero(~keep)[0]); P = np.roll(P, -i0, 0); keep = np.roll(keep, -i0)
    edges = np.flatnonzero(np.diff(np.r_[0, keep.astype(int), 0])); runs = edges.reshape(-1, 2); a, b = runs[np.argmax(runs[:,1] - runs[:,0])]; P = P[a:b]
    if P[0,1] > P[-1,1]: P = P[::-1]
    s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; u = np.arange(0, s_[-1], 1.0)
    P = np.c_[np.interp(u, s_, P[:,0]), np.interp(u, s_, P[:,1])]; sg = 0.0025*c['s']
    return np.c_[gaussian_filter1d(P[:,0], sg), gaussian_filter1d(P[:,1], sg) + r0]
def corners(P, s, d):
    if P is None: return []
    k = max(3, int(0.006*s)); a = P[k:-k] - P[:-2*k]; b = P[2*k:] - P[k:-k]
    ang = np.arctan2(a[:,0]*b[:,1] - a[:,1]*b[:,0], (a*b).sum(1))*d
    out = []
    for sign in (1, -1):
        pk, _ = find_peaks(sign*ang, height=0.30, distance=k, prominence=0.12)
        out += [(sign, P[p + k, 0], P[p + k, 1]) for p in pk]
    return out
TPC = {}
for n in USE:
    c = cams[n]; TPC[n] = []
    for d, rows, ph in PLAN[n]:
        r0, r1 = int(rows[0]), int(rows[-1]); P = contour(PH[n], n, d, r0, r1); TPC[n].append((d, r0, r1, corners(P, c['s'], d)))
_front_turn_res = turn_res
def turn_res(W, n, mm=None):
    if n in GUARD: return _front_turn_res(W, n, mm)
    c = cams[n]; mm = model_mask(W, c, PH[n].shape) if mm is None else mm; out = []; pts = []
    for d, r0, r1, tp in TPC[n]:
        Pm = contour(mm, n, d, r0, r1); tm = corners(Pm, c['s'], d)
        for sign, x, y in tp:
            cand = [(np.hypot(x2 - x, y2 - y), x2, y2) for s2, x2, y2 in tm if s2 == sign and np.hypot(x2 - x, y2 - y) < 0.014*c['s']]
            if cand: _, x2, y2 = min(cand); out += [(x2 - x)/c['s']*1000, (y2 - y)/c['s']*1000]; pts.append((d, y, x, y2, x2))
            elif Pm is not None: q = Pm[np.argmin(np.hypot(Pm[:,0] - x, Pm[:,1] - y))]; out += [(q[0] - x)/c['s']*1000, (q[1] - y)/c['s']*1000]; pts.append((d, y, x, None, None))
            else: out += [0.0, 0.0]; pts.append((d, y, x, None, None))
    return np.clip(np.array(out), -PCLIP, PCLIP), pts

# ---- named points of the face (the person, 2026-12-04: nose tip, chin tip, the hollow at the eye ... found, matched, looked at)
from face_points import named, FRONT_LM, SOFT, UPDOWN, inner_side
NP = {}
for n in USE:
    c = cams[n]; d, rows, ph = PLAN[n][0]; NP[n] = (d, int(rows[0]), int(rows[-1]), named(contour(PH[n], n, d, int(rows[0]), int(rows[-1])), c['s'], d, n[5:8] in ('090', '270')))
# the points inside the face on the sides (the person, 2026-12-07: 「側臉不只輪廓，眼尾、嘴尾...幾個重要點都要match」): the
# outline has no eye or mouth corner. They are read off her picture (face_points.inner_side) and on the model are its
# MediaPipe points (the one of each pair that faces the camera); both where they stand along the face and how high, in mm.
# FACE_SIDE_IN: how much they count (3; 0: not at all). The eyebrow's tail too (「眉毛有嗎？」)
SIDE_IN = float(os.environ.get('FACE_SIDE_IN', 3)); INNER = {'eye-tail': ((130,), (359,)), 'mouth-corner': ((61,), (291,)), 'brow-tail': ((46, 70), (276, 300))}   # the brow's tail: between its lower and upper edge
_PHOTOS = sys.argv[5] if len(sys.argv) > 5 else os.path.join(os.path.dirname(os.path.abspath(work)), 'photos')
NI = {}
for n in USE:
    if n[5:8] not in ('090', '270') or not os.path.exists(os.path.join(_PHOTOS, n + '.jpg')): continue
    d_, r0_, r1_, tp_ = NP[n]; img_ = cv2.imread(os.path.join(_PHOTOS, n + '.jpg'))
    if img_ is None or img_.shape[:2] != PH[n].shape: continue
    NI[n] = (d_, inner_side(img_, PH[n], d_, tp_, cams[n]['s']))
def side_inner(W, Lm=None):
    Lm = landmarks(W) if Lm is None else Lm; out, said = [], {}
    for n, (d_, pts) in NI.items():
        c = cams[n]
        for name, ids in INNER.items():
            if name not in pts: continue
            a_, b_ = (Lm[list(g_)].mean(0) for g_ in ids); m_ = (a_ + b_)/2   # the model is the same on both sides, but MediaPipe's 130 is
            z_ = max(a_[2], b_[2])                                               # mapped 28 mm behind 359, into the socket: the less deep one is the lid
            q = max((np.array([[p_[0], m_[1], z_]]) for p_ in (a_, b_)), key=lambda q_: float(camera.depth(q_, c)[0]))
            col, row = camera.project(q, c)
            dx = d_*(col[0] - pts[name][0])/c['s']*1000; dy = (row[0] - pts[name][1])/c['s']*1000   # + : the model's is forward / lower
            out += [dx, dy]; said[(n[5:8], name)] = (dx, dy)
    return np.clip(np.array(out), -PCLIP, PCLIP), said
_knee = _front_turn_res
def turn_res(W, n, mm=None):
    c = cams[n]; mm = model_mask(W, c, PH[n].shape) if mm is None else mm; out = []; pts = []
    if n in GUARD:
        Lm = landmarks(W); col, row = camera.project(Lm, c)
        for name, i in FRONT_LM.items():
            x, y = px[i,0]*c['s'] + c['cu'], c['cv'] - px[i,1]*c['s']; sx = 0.0 if name in UPDOWN else 1.0
            out += [sx*(col[i] - x)/c['s']*1000, (row[i] - y)/c['s']*1000]; pts.append((name, x, y, float(x + sx*(col[i] - x)), float(row[i])))
        return np.clip(np.array(out), -PCLIP, PCLIP), pts
    d, r0, r1, tp = NP[n]; Pm = contour(mm, n, d, r0, r1); tm = named(Pm, c['s'], d, n[5:8] in ('090', '270'))
    for name, (x, y) in tp.items():
        if name in SOFT and Pm is not None:                              # no exact place along the line: how far the model's line is from her point
            q = Pm[np.argmin(np.hypot(Pm[:,0] - x, Pm[:,1] - y))]; out += [(q[0] - x)/c['s']*1000, (q[1] - y)/c['s']*1000]; pts.append((name, x, y, float(q[0]), float(q[1])))
        elif name in tm: x2, y2 = tm[name]; out += [(x2 - x)/c['s']*1000, (y2 - y)/c['s']*1000]; pts.append((name, x, y, x2, y2))
        elif Pm is not None: q = Pm[np.argmin(np.hypot(Pm[:,0] - x, Pm[:,1] - y))]; out += [(q[0] - x)/c['s']*1000, (q[1] - y)/c['s']*1000]; pts.append((name, x, y, None, None))
        else: out += [0.0, 0.0]; pts.append((name, x, y, None, None))
    return np.clip(np.array(out), -PCLIP, PCLIP), pts
# the heights of the face's parts read off the side views (the person, 2026-12-07: 「調臉的程式要看側臉調高度，眼窩、鼻子、
# 嘴、下巴」). On the sides most of these points are SOFT: the model's line is matched to the nearest point of hers, which
# says how far forward a part stands and almost nothing of how high it is (along a profile the nearest point slides up
# and down the line). Here each one is found on both lines (face_points.named) and only its height is compared, in mm,
# + when the model's lies lower. FACE_SIDE_UP: how much these count (3; 0: not at all, as before 2026-12-07)
SIDE_UP = float(os.environ.get('FACE_SIDE_UP', 3))
LW45 = float(os.environ.get('FACE_LIPS45', 1.0))   # how much the diagonals' lips and chin (MediaPipe) count: 1 against the front's 3 (FACE_FRONT); ChatGPT v173's lips at 45/315 stayed 6.6 mm off at 3 (the person, 2026-12-07: 「所以嘴唇完全亂掉」)
# all 11 named points of a side close-up (the person, 2026-12-07: 「要11 points 高度 compare」: with 5, the lips and the jaw
# slid up or down along her line for free)
HEIGHTS = ('forehead', 'eye-hollow', 'nose-tip', 'under-nose', 'upper-lip', 'mouth', 'lower-lip', 'lip-chin-hollow', 'chin-tip', 'chin-under', 'neck-turn')
def side_heights(W):
    out, said = [], {}
    for n in USE:
        if n[5:8] not in ('090', '270'): continue
        c = cams[n]; mm = model_mask(W, c, PH[n].shape); d, r0, r1, tp = NP[n]; tm = named(contour(mm, n, d, r0, r1), c['s'], d, True)
        for name in HEIGHTS:
            if name in tp and name in tm:
                dy = (tm[name][1] - tp[name][1])/c['s']*1000; out.append(dy); said[(n[5:8], name)] = dy
            elif name in tp:
                out.append(0.0)
    return np.clip(np.array(out), -PCLIP, PCLIP), said
# FACE_FRONT: the front's outline and points count this many times (ChatGPT c5: the sides pulled the nose tip 6.7 mm up);
# FACE_PCLIP: a point's distance is cut at this many mm (at 10 the sides' under-nose, 13-19 mm off, had no gradient; c5)
FW = float(os.environ.get('FACE_FRONT', 1.0)); PCLIP = float(os.environ.get('FACE_PCLIP', 10)); TRUST = 4.0; CAP = float(os.environ.get('FACE_CAP', 0.8)); TW = 3.0
SOFT_CAP = {'laugh-lines': 0.25, 'retract': 0.35, 'smile': 0.45}   # pushed further the face looks old (2026-12-04, round 1)
HI = np.array([min(CAP, SOFT_CAP.get(k, CAP)) for k in names])      # FACE_CAP: how far any slider may go. 0.6 keeps the face pretty (2026-12-04); lifted to the whole range on 2026-12-05 the face aged (cheeks in lumps, deep laugh lines) and the person kept r1 (decision 24 A)
# no slider may move the face the way it ages (2026-12-04, ChatGPT c3: double chin, hollow cheeks, laugh lines, mouth corners down)
_AGE = {'neck-double': (-1, 0), 'cheek-vol': (0, 1), 'laugh-lines': (0, 1), 'mouth-angles': (0, 1), 'eye-bag': (0, 1e-6)}
for _k in [k for k in os.environ.get('FACE_HOLD', '').split(',') if k]: _AGE[_k] = (0, 1e-6)   # sliders that change the skull and so the hair, which no face term sees
AGE_LO = np.array([_AGE.get(k, (-1, 1))[0] for k in names], float); AGE_HI = np.array([_AGE.get(k, (-1, 1))[1] for k in names], float)
w = {k: 0.0 for k in names}
if len(_a) > 3 and _a[3] != '-': w.update({k: v for k, v in json.load(open(_a[3]))['weights'].items() if k in w})
# a drawn "45 deg" close-up is not exactly at 45 deg: find how far each diagonal photo is turned, and look at the model from there
TURN_MAX = float(os.environ.get('FACE_TURN_MAX', 6))   # degrees; v130's close-ups pushed a search of 15 to its ends (-11, +15) and put the model 10 mm beside the face
_Ws = place(fr.mesh(w, S), dz_of(w)); _Hc = _Ws[face].mean(0)[None]; TURNED = {}; _CAM0 = {k: dict(v) for k, v in cams.items()}
def _cam(c, dphi):
    c2 = dict(c, phi=c['phi'] + dphi); c2['cu'] = c['cu'] + float(camera.project(_Hc, c)[0][0] - camera.project(_Hc, c2)[0][0]); return c2
_Ls = landmarks(_Ws); _inner = np.setdiff1d(np.arange(468), np.r_[np.unique(fd['oval']), np.unique(fd['lips'])])
_near = {'head_045deg': _inner[_Ls[_inner, 0] > my[0] - 0.005], 'head_315deg': _inner[_Ls[_inner, 0] < my[0] + 0.005]}
for _n in ('head_045deg', 'head_315deg'):
    _c0 = cams[_n]; _best = None
    for _d in np.arange(-TURN_MAX, TURN_MAX + 0.01, 1.0):
        cams[_n] = _cam(_c0, _d); _col, _row = camera.project(_Ls[_near[_n]], cams[_n]); _cost = float(np.median(np.hypot(_col - vis45[_n][_near[_n], 0], _row - vis45[_n][_near[_n], 1])))       # by the features inside the face, not by the outline: the outline is what is being fitted
        if _best is None or _cost < _best[0]: _best = (_cost, float(_d))
    cams[_n] = _cam(_c0, _best[1]); TURNED[_n] = _best[1]
print('the diagonal photos are turned by ' + ', '.join(f'{k[5:8]}: {v:+.0f} deg' for k, v in TURNED.items()) + ' from their names', flush=True)
# each close-up is drawn on its own: the AI may set the head a few millimetres further forward or back in one than in
# another (Gemini v130: the two side close-ups put it 10 mm apart, and the diagonals wanted it 12 mm further back
# than both). A view keeps its own sideways place, found from what the shape fit does not move: the diagonals from
# the features inside the face (MediaPipe), the sides from the line of the face as a whole (a shift only, never its shape)
SHIFTED = {}
if os.environ.get('FACE_SHIFT', '1') != '0':
    _dz = dz_of(w); _Ws = place(fr.mesh(w, S), _dz); _Ls = landmarks(_Ws)
    for _n in ('head_045deg', 'head_315deg'):
        if _n in vis45:
            _col, _row = camera.project(_Ls[_near[_n]], cams[_n]); _dx = float(np.median(vis45[_n][_near[_n], 0] - _col))
            cams[_n] = dict(cams[_n], cu=cams[_n]['cu'] + _dx); SHIFTED[_n] = _dx / cams[_n]['s'] * 1000
    for _n, (_c, _m) in side.items():
        _dirn, _rows, _ph = INFO[_n]; _mo = side_edge_model(_Ws, cams[_n], _rows, _dirn); _dx = float(np.nanmedian(_ph - _mo))
        cams[_n] = dict(cams[_n], cu=cams[_n]['cu'] + _dx); SHIFTED[_n] = _dx / cams[_n]['s'] * 1000
# the diagonals' turn by their outline, with the face as it starts (the person, 2026-12-07: 「整個線跑掉的要檢查角度對不對」).
# The turn found from the features inside the face went the wrong way at 315: Gemini Release 0.8 and ChatGPT v173 both
# came out -6 deg (the end of the search), where the whole line stood off the photo (5.0 and 15.7 mm median); turned
# by 0 and +6 instead the same locked face lay 1.6 and 2.0 mm from it, and 045 (+2, +6) was already right. The outline
# is what the fit moves, so the turn is chosen once, before the rounds, from the starting face, and then kept
TURN_BY = os.environ.get('FACE_TURN_BY', 'outline')
if TURN_BY == 'outline':
    _Ws = place(fr.mesh(w, S), dz_of(w)); _Ls = landmarks(_Ws)
    for _n in ('head_045deg', 'head_315deg'):
        if _n not in vis45 or _n not in PLAN:
            continue
        _best = None
        for _d in np.arange(-TURN_MAX, TURN_MAX + 0.01, 1.0):
            _c = _cam(_CAM0[_n], _d); _col, _row = camera.project(_Ls[_near[_n]], _c); _dx = float(np.median(vis45[_n][_near[_n], 0] - _col))
            cams[_n] = dict(_c, cu=_c['cu'] + _dx); _cost = float(np.median(np.abs(outl(_Ws, _n))))
            if _best is None or _cost < _best[0]: _best = (_cost, float(_d), cams[_n], _dx / _c['s'] * 1000)
        cams[_n] = _best[2]; TURNED[_n] = _best[1]; SHIFTED[_n] = _best[3]
    print('by their outline the diagonal photos are turned by ' + ', '.join(f'{k[5:8]}: {TURNED[k]:+.0f} deg' for k in ('head_045deg', 'head_315deg') if k in TURNED), flush=True)
# the same for the side close-ups (2026-12-07): the eye's and the mouth's corner and the brow's tail stand 30-60 mm to
# the side of the profile line, so how far the photo is turned moves them along the face against the line; ChatGPT
# v173's cameras stood at 100 and 280 deg and the three points came out 15-20 mm apart between the two sides. The turn
# whose points, with the line kept in place, lie nearest hers
if SIDE_IN and NI and os.environ.get('FACE_SIDE_TURN', '1') != '0':
    _Ws = place(fr.mesh(w, S), dz_of(w)); _Ls = landmarks(_Ws)
    for _n in NI:
        _c0 = cams[_n]; _best = None
        for _d in np.arange(-TURN_MAX, TURN_MAX + 0.01, 1.0):     # the same limit as the diagonals: at 12 v173's 090 went to the end
            cams[_n] = _cam(_c0, _d)
            if _n in side:
                _dirn, _rows, _ph = INFO[_n]; _mo = side_edge_model(_Ws, cams[_n], _rows, _dirn); cams[_n] = dict(cams[_n], cu=cams[_n]['cu'] + float(np.nanmedian(_ph - _mo)))
            _r = side_inner(_Ws, _Ls)[0].reshape(-1, 2); _r = [a_ for (k_, a_) in zip(side_inner(_Ws, _Ls)[1], _r) if k_[0] == _n[5:8]]
            _cost = float(np.mean([np.hypot(*a_) for a_ in _r])) if _r else 0.0
            if _best is None or _cost < _best[0]: _best = (_cost, float(_d), cams[_n])
        cams[_n] = _best[2]; TURNED[_n] = _best[1]
    print('the side photos are turned by ' + ', '.join(f'{k[5:8]}: {TURNED[k]:+.0f} deg' for k in NI) + ' from their cameras', flush=True)
    side = {n_: (cams[n_], m_) for n_, (c_, m_) in side.items()}
    print('each close-up set sideways by ' + ', '.join(f'{k[5:8]}: {v:+.1f} mm' for k, v in SHIFTED.items()), flush=True)
if os.environ.get('FACE_ROLL_SCAN'):
    # is a side close-up's head nodded against the model's? the side photo's outline turned in its own plane about the
    # head's middle, -6..+6 deg, its named points' heights against the locked model's at each turn (+ model lower)
    _W0 = place(fr.mesh({k: 0.0 for k in names}, S), dz_of({k: 0.0 for k in names}))
    for n in USE:
        c = cams[n]; d, r0, r1, _ = NP[n]; mm0 = model_mask(_W0, c, PH[n].shape); tm = named(contour(mm0, n, d, r0, r1), c['s'], d, n[5:8] in ('090', '270'))
        col, row = camera.project(_W0[face].mean(0)[None], c); piv = (float(col[0]), float(row[0]))
        for ang in range(-6, 7):
            R = cv2.getRotationMatrix2D(piv, ang, 1.0); m2 = cv2.warpAffine(PH[n].astype(np.uint8), R, PH[n].shape[::-1], flags=cv2.INTER_NEAREST) > 0
            tp = named(contour(m2, n, d, r0, r1), c['s'], d, n[5:8] in ('090', '270'))
            hs = {k: (tm[k][1] - tp[k][1])/c['s']*1000 for k in HEIGHTS + ('forehead', 'brow', 'cheek') if k in tm and k in tp}
            print(f'ROLL {n[5:8]} {ang:+d}: ' + ' '.join(f'{k.split("-")[0]}{"_" + k.split("-")[1] if "-" in k else ""} {v:+.1f}' for k, v in hs.items()) + f' | mean|h| {np.mean(np.abs(list(hs.values()))):.1f}', flush=True)
    sys.exit(0)
W_START = dict(w); dz = dz_of(w); lb = np.array([0.0 if k in ONE else -1.0 for k in names]); print('median/90% mm; outlines used: 000 045 090 270 315')
if SEEN:
    OVB[:] = seen_oval(place(fr.mesh({k: 0.0 for k in names}, S), dz_of({k: 0.0 for k in names})))
    print(f'the model\'s face edge as MediaPipe sees it lies {1000*np.median(np.abs(OVB[OV, 0])):.1f} mm (median) from its fixed oval points', flush=True)
say('locked', {k: 0.0 for k in names}, dz_of({k: 0.0 for k in names}))
if SEEN:
    OVB[:] = seen_oval(place(fr.mesh(w, S), dz))
say('start', w, dz)
for it in range(ROUNDS):
    if SEEN and it:
        OVB[:] = seen_oval(place(fr.mesh(w, S), dz))
    r0 = resid(w, dz); n_ = len(names); A = np.zeros((len(r0), n_)); x0 = np.array([w[k] for k in names])
    for j, k in enumerate(names):
        hi = min(1.0, w[k]+0.3); lo = max(lb[j], w[k]-0.3); A[:, j] = (resid(dict(w, **{k: hi}), dz) - resid(dict(w, **{k: lo}), dz))/(hi - lo)
    g = TRUST*np.sqrt(len(r0)/n_)
    sol = lsq_linear(np.vstack([A, g*np.eye(n_)]), np.concatenate([A@x0 - r0, g*x0]), bounds=(np.maximum(np.maximum(lb, -HI), AGE_LO), np.minimum(HI, AGE_HI)))
    w = dict(zip(names, x0 + np.clip(sol.x - x0, -0.25, 0.25))); dz = dz_of(w); say(f'round {it+1}', w, dz)
print('sliders that moved: ' + ', '.join(f'{k} {v:+.2f}' for k, v in sorted(w.items(), key=lambda kv: -abs(kv[1])) if abs(v) > 0.1))
json.dump(dict(weights={k: round(float(v),3) for k,v in w.items()}, targets=mb.as_targets({k:v for k,v in w.items() if k not in ONE}, {k:S[k] for k in S if k not in ONE}) | {S[k][0]: round(float(w[k]),3) for k in ONE if w[k] > 0.02}, dz=dz, scale=sc), open(OUT,'w'), indent=1, ensure_ascii=False)

P_ = sys.argv[5] if len(sys.argv) > 5 else os.path.join(os.path.dirname(os.path.abspath(work)), 'photos')      # the head close-ups the sheet is drawn on
EYE_R = [33,7,163,144,145,153,154,155,133,173,157,158,159,160,161,246]; EYE_L = [263,249,390,373,374,380,381,382,362,398,384,385,386,387,388,466]
LIP_R = [0,37,39,40,185,61,146,91,181,84,17]; LIP_L = [0,267,269,270,409,291,375,321,405,314,17]
RING = [61,146,91,181,84,17,314,405,321,375,291,409,270,269,267,0,37,39,40,185]
def draw(w, dz):
    W = place(fr.mesh(w, S), dz); Lm = landmarks(W); tiles = []
    for n in ('head_000deg', 'head_045deg', 'head_090deg', 'head_270deg', 'head_315deg'):
        c = cams[n]; im = cv2.imread(f'{P_}/{n}.jpg'); H = PH[n].shape
        if im is None: im = np.full(H + (3,), 255, np.uint8)
        if im.shape[:2] != H: im = cv2.resize(im, H[::-1])
        if n == 'head_000deg': im = cv2.warpAffine(im, M0, H[::-1], borderValue=(255, 255, 255))
        im = (im*0.5 + 127).astype(np.uint8); mm = model_mask(W, c, H); th = max(2, H[0]//350); res, pts = turn_res(W, n, mm)
        for d, r0, r1, xp, tp in TP[n]:
            xm = curve(mm, r0, r1, d)
            for x, colr in ((xp, (0, 170, 0)), (xm, (0, 0, 230))):
                if x is not None: cv2.polylines(im, [np.c_[x*d, np.arange(r0, r0 + len(x))].astype(np.int32)], False, colr, th, cv2.LINE_AA)
        for j, (name, x_, y_, x2, y2) in enumerate(pts):
            cv2.circle(im, (int(x_), int(y_)), th*3, (0, 110, 0), -1, cv2.LINE_AA)
            if x2 is not None: cv2.line(im, (int(x_), int(y_)), (int(x2), int(y2)), (255, 0, 255), th, cv2.LINE_AA); cv2.circle(im, (int(x2), int(y2)), th*2, (0, 0, 200), -1, cv2.LINE_AA)
            dd = np.hypot(*res[2*j:2*j+2]); raw = 0.0 if x2 is None else float(np.hypot(x2 - x_, y2 - y_))/c['s']*1000; TABLE.append((TAG[0], n[5:8], name, 'MISSING' if x2 is None else f'{dd:.1f} (raw {raw:.1f})'))
            cv2.putText(im, str(j + 1), (int(x_) + (th*6 if n != 'head_000deg' else th*4)*(1 if (n == 'head_000deg' or NP[n][0] < 0) else -3), int(y_) + th*3), cv2.FONT_HERSHEY_SIMPLEX, th*0.28, (120, 0, 120), max(1, th//2), cv2.LINE_AA)
        lmP = np.c_[px[:,0]*c['s'] + c['cu'], c['cv'] - px[:,1]*c['s']] if n == 'head_000deg' else (vis45[n][:, :2] if n in vis45 else None)
        if lmP is not None:
            col, row = camera.project(Lm, c); lmM = np.c_[col, row]
            for p, colr in ((lmP, (0, 170, 0)), (lmM, (0, 0, 230))): cv2.polylines(im, [p[RING].astype(np.int32)], True, colr, th, cv2.LINE_AA)
            if n == 'head_000deg':
                order = OV[np.argsort(np.arctan2(*(px[OV] - px[OV].mean(0)).T))]
                for p, colr in ((lmP, (0, 170, 0)), (lmM, (0, 0, 230))): cv2.polylines(im, [p[order].astype(np.int32)], True, colr, th, cv2.LINE_AA)
        if n in NI:                                                        # the points inside the face on the sides (the person, 2026-12-09: 「側面要補上眼睛的眼尾、嘴尾」)
            said = side_inner(W, Lm)[1]
            for name, (x_, y_) in NI[n][1].items():
                dx, dy = said[(n[5:8], name)]; x2, y2 = x_ + NI[n][0]*dx*c['s']/1000, y_ + dy*c['s']/1000
                cv2.circle(im, (int(x_), int(y_)), th*3, (0, 110, 0), -1, cv2.LINE_AA); cv2.line(im, (int(x_), int(y_)), (int(x2), int(y2)), (255, 0, 255), th, cv2.LINE_AA); cv2.circle(im, (int(x2), int(y2)), th*2, (0, 0, 200), -1, cv2.LINE_AA)
                cv2.putText(im, f'{name} {np.hypot(dx, dy):.0f}', (int(min(x_, x2)) if NI[n][0] < 0 else int(min(x_, x2)) - th*45, int(min(y_, y2)) - th*4), cv2.FONT_HERSHEY_SIMPLEX, th*0.22, (120, 0, 120), max(1, th//2), cv2.LINE_AA)
                TABLE.append((TAG[0], n[5:8], name, f'{np.hypot(dx, dy):.1f} (forward {dx:+.1f}, lower {dy:+.1f})'))
            col, row = camera.project(Lm, c); sd = -1 if camera.depth(Lm[[33]], c)[0] > camera.depth(Lm[[263]], c)[0] else 1
            for ring in (EYE_R if sd < 0 else EYE_L, LIP_R if sd < 0 else LIP_L):          # the model's eye and the near half of its lips
                cv2.polylines(im, [np.c_[col, row][ring].astype(np.int32)], ring in (EYE_R, EYE_L), (0, 0, 230), max(1, th//2), cv2.LINE_AA)
        e = np.hypot(*res.reshape(-1, 2).T); cn, rn = camera.project(Lm[[1, 10, 152]], c); cb, _ = camera.project(np.array([[my[0], Lm[1,1], -0.10]]), c)
        y0, y1 = int(rn[1] - 0.04*c['s']), int(rn[2] + 0.05*c['s']); x = int(cn[0]) if n == 'head_000deg' else int((cn[0] + cb[0])/2); h = y1 - y0
        tl = cv2.resize(im[max(0, y0):y1, max(0, x - h//2):x + h//2], (480, 480)); cv2.putText(tl, f'{n[5:8]}: {len(e)} points, worst {e.max():.1f} mm' if len(e) else n[5:8], (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2); tiles.append(tl)
    return tiles
TABLE = []; TAG = ['x']
z = {k: 0.0 for k in names}
# tall: one row an angle, the locked model on the left and the fitted one on the right (the person reads on a phone held
# upright, 2026-12-07: 「臉輪廓圖程式要改成直的」)
TAG[0] = 'locked'; _lt = draw(z, dz_of(z)); TAG[0] = 'fitted'; _ft = draw(w, dz)
for _t, _s in [(t_, 'locked') for t_ in _lt] + [(t_, 'fitted') for t_ in _ft]:
    cv2.putText(_t, _s, (8, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
cv2.imwrite(OUT.replace('.json', '_turns.jpg'), np.vstack([np.hstack([a_, np.full((480, 8, 3), 255, np.uint8), b_]) for a_, b_ in zip(_lt, _ft)]), [cv2.IMWRITE_JPEG_QUALITY, 90])

rowsT = {}
for tag, v, name, dd in TABLE: rowsT.setdefault((v, name), {})[tag] = dd
order = []
for tag, v, name, dd in TABLE:
    if (v, name) not in order: order.append((v, name))
print('POINTS view | # | name | locked mm | fitted mm')
cnt = {}
for v, name in order:
    cnt[v] = cnt.get(v, 0) + 1; print(f'POINTS {v} | {cnt[v]} | {name} | {rowsT[(v, name)].get("locked")} | {rowsT[(v, name)].get("fitted")}')
