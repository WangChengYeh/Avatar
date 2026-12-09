"""MakeHuman template: the head is the model's own head and hair, fitted to this face. Runs between mh_fit.py (fused_head.npz:
the neck's cut) and mh_build.py (which puts fused_head.npz on the body).
    python headfuse.py WORK_DIR PHOTO_DIR

  1. the template's head onto this face: the 468 landmarks of the frontal close-up (face_lm33.npy) against the same
     468 on the template (data/mh_face.npz): one scale and a shift from x, y; depth from the side close-ups' outlines;
     then a smooth warp that puts each landmark where the photo has it (x, y only, fading out 3-8 cm from the face).
  2. the model's hair on it, both slid front to back onto the side close-ups' outlines.
  3. the two as one surface (voxels of VS: gaps between hair and scalp closed), which is moved onto the outlines of the
     eight head close-ups (head_outline.py).
No frontal landmarks, or a fit that is not plausible: the run stops and says so."""
import glob, json, os, shutil, sys
import cv2, numpy as np, trimesh
from scipy import ndimage as ndi
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree
from skimage import measure
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import camera, head_outline

VS = 0.0025            # voxel, m
HAIR_GAP = 0.010       # m: half the widest gap between the model's bun and her head that is filled (bridged)
EAR_OUT = 0.014        # m: the template's ears are moved out to the photos' width by this much at most (ears_out)
EAR_IN = 0.022         # m: how far inside the rim of the ear that move dies out
FOLD_WIDE = 0.028      # m: folds round the mouth narrower than this are filled (mouth_filled)
LIPS = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]      # MediaPipe's outer lip line
FOLD_MAX = 0.008       # m: by this much at most
FADE = (0.03, 0.08)    # the landmark warp is whole up to 3 cm from the nearest landmark and gone at 8 cm
BEHIND_EAR = 0.005     # from this far behind the ears' middle backward the carved head is kept whole (m)
INSIDE = (('eyes', 'high-poly'), ('teeth', 'teeth_base'))       # MakeHuman's accessories (the person, 2026-12-09: 「牙齒配件有開嗎？」)
EYE_IN = 0.0           # m: the eyeballs this far back
EYE_FADE, EYE_MOST = 0.012, 0.004   # eyes_out (m)
EYES_WIDE = 0.054      # face_back at the eyes: as wide as they are
RIM_WIDE, RIM_MOST, RIM_TURNS = 0.016, 0.006, 60   # hair_rim, rim_eased
MOUTH_MOST, MOUTH_WIDE = 0.005, 0.028     # mouth_seen: how far (m) and how wide from the middle (m)
INNER_LIPS = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95]      # MediaPipe
FACE_BACK, FACE_WIDE = 0.004, 0.030   # face_back: how far (m) and how wide from the middle (m)
SMOOTH_MOVE = 0.004    # the smoothing moves a vertex this far at most (m); 99.9 % of them move under 2 mm (Gemini avatar_001, Release 0.7 photos)
SIDE_MAX = 0.012       # the line of the face from the side moves the template's face by this much at most (m)
SIDE_WIDE = 0.035      # ... whole on the middle line of the face, nothing this far to either side (m)
SIDE_DEEP = 0.045      # ... and only this far back from the tip of the nose (m)
SIDE_ENDS = 0.008      # ... fading in over this much at the chin and at the top of the forehead (m)
RIM_UP = 0.03          # an open edge this far above the neck cut at most is the neck's rim (m)
WIG_SLIDE = 0.08       # the model's head with its hair is slid front to back by this much at most to lie on the side close-ups' outlines (m)
WIG_KEPT = 0.8         # less of the model's hair's surface than this on the head kept: the hair came off it
SCALE_OK = (0.85, 1.2)                 # a fitted scale outside this is not a fit: the run stops
SIDE_REG_MAX = 0.025  # a side close-up is moved onto the head front to back by this much at most (m)
UPDOWN_MAX = 0.025    # a face close-up is moved up or down onto the head by this much at most (m)


def register_heights(V, cams, work, px, say=print):
    """each face close-up's own height on the result's head (vertices V, the cameras' frame; px: the frontal close-up's
    landmarks in that frame).

    The eight close-ups share one camera (headreg33), and once the photos pass, the ring is locked: face33 may only
    turn the 3/4 close-ups, never move them. The AI does not draw every close-up with the head at one height (ChatGPT
    avatar_001 v119/v120: the 45 deg close-up 10 mm, the 315 deg one 20 mm, the sides 6-7 mm higher than the front;
    Gemini v135 about 5 mm). Their eyes, nose and mouth are painted that far from the head's, and the fit of the
    model's face measures the offset instead of the shape (the person on the outline sheet, 2026-12-04: 「這個要修
    offset」). Each is moved up or down, never scaled or turned: a 3/4 close-up by the height of the eyes, brows and
    nose (its own MediaPipe points against the front's, put on the head), a side close-up by the line of the face
    from the forehead to the upper lip, where the brow and the nose's tip and underside fix the height. At most
    UPDOWN_MAX."""
    moved = {}
    fd = np.load(os.path.join(HERE, '..', 'data', 'mh_face.npz'))
    inner = np.unique(np.concatenate([fd[k] for k in ('eye_l', 'eye_r', 'brow_l', 'brow_r', 'nose')]))
    tree = cKDTree(V[:, :2]); L3 = np.full((len(px), 3), np.nan)
    for i in inner:                                      # each front point on the head: the front-most surface under it
        k = tree.query_ball_point(px[i, :2], 0.002)
        if k:
            L3[i] = np.r_[px[i, :2], V[k, 2].max()]
    have = inner[np.isfinite(L3[inner, 0])]
    for n, a in (('head_045deg', '045'), ('head_315deg', '315')):
        f = os.path.join(work, f'face_lm33_{a}.npy')
        if n not in cams or not os.path.exists(f) or len(have) < 20:
            continue
        c = cams[n]; lm = np.load(f); toward = camera.axes(c['phi'], c['th'])[2]
        near = have[(L3[have] - L3[have].mean(0)) @ toward > 0]          # the half of the face that looks at this camera
        if len(near) < 10:
            continue
        _, row = camera.project(L3[near], c)
        d = float(np.clip(np.median(lm[near, 1] - row), -UPDOWN_MAX * c['s'], UPDOWN_MAX * c['s']))
        c['cv'] = float(c['cv']) + d; moved[n] = round(1000 * d / c['s'], 1)
    top, low = float(px[10, 1]), float(px[0, 1])                      # the forehead's landmark, the upper lip
    band = V[(V[:, 1] > low - 0.03) & (V[:, 1] < top + 0.03)]
    for n in ('head_090deg', 'head_270deg'):
        f = os.path.join(work, f'mask_{n}.png')
        if n not in cams or not os.path.exists(f) or len(band) < 50:
            continue
        c = cams[n]; m = cv2.imread(f, 0) > 127
        ahead = float(np.sign(camera.project(np.array([[0.0, 0.0, 0.1]]), c)[0][0] - camera.project(np.zeros((1, 3)), c)[0][0]))
        if not ahead:
            continue
        col, row0 = camera.project(band, c); best = None; lim = UPDOWN_MAX * c['s']
        for d in np.arange(-lim, lim + 1e-6, 0.0005 * c['s']):           # the height whose line of the face fits best
            row = row0 + d; gaps = []
            for r in np.arange(c['cv'] - top * c['s'] + d, c['cv'] - low * c['s'] + d, 2.0):
                ri = int(round(r)); k = np.abs(row - r) < 2
                if k.sum() < 3 or not 0 <= ri < m.shape[0]:
                    continue
                xs = np.flatnonzero(m[ri])
                if len(xs):
                    gaps.append((xs[-1] if ahead > 0 else xs[0]) - (col[k].max() if ahead > 0 else col[k].min()))
            if len(gaps) < 20:
                continue
            g = np.array(gaps); cost = float(np.mean(np.abs(g - np.median(g))))
            if best is None or cost < best[0] - 1e-6 or (cost < best[0] + 1e-6 and abs(d) < abs(best[1])):
                best = (cost, float(d))
        if best is not None:
            c.setdefault('ring', dict(cu=float(c['cu']), cv=float(c['cv'])))     # the shared ring's, before this one moved
            c['cv'] = float(c['cv']) + best[1]; moved[n] = round(1000 * best[1] / c['s'], 1)
    if moved:
        json.dump(cams, open(os.path.join(work, 'cams33.json'), 'w'), indent=1)
        say('headfuse: the face close-ups put on the head up or down (+ lower): ' + ', '.join(f'{k[5:8]} {v:+.1f} mm' for k, v in moved.items()))
    return moved


def register_sides(V, cams, work, chin_y, nose_y, say=print):
    """each side close-up's own place front to back, on the result's head (vertices V, the cameras' frame).

    The eight close-ups share one camera (headreg33). The AI does not draw the two side close-ups with the face in one place (Gemini avatar_001
    v135: the 270 deg one 14 mm before the head, the 90 deg one 4 mm). The other's face then lies beside the head's
    face: its pixels are painted off the face and the front close-up's are stretched round the side (the person saw
    「側臉把正面的臉包上去」), and the check of the line of the face measures the offset, not the shape (270 deg: brow
    -20, nose -11, mouth and chin -14 mm). Each side close-up is moved so that its face, from under the nose to the
    chin, lies on the head's; the lines' middle difference is the move, at most SIDE_REG_MAX."""
    moved = {}
    for n in ('head_090deg', 'head_270deg'):
        f = os.path.join(work, f'mask_{n}.png')
        if n not in cams or not os.path.exists(f):
            continue
        c = cams[n]; m = cv2.imread(f, 0) > 127
        ahead = float(np.sign(camera.project(np.array([[0.0, 0.0, 0.1]]), c)[0][0] - camera.project(np.zeros((1, 3)), c)[0][0]))
        band = V[(V[:, 1] > chin_y) & (V[:, 1] < nose_y)]
        if not ahead or len(band) < 50:
            continue
        col, row = camera.project(band, c)
        gaps = []
        for r in range(int(row.min()) + 2, int(row.max()) - 1, 2):
            k = np.abs(row - r) < 2
            xs = np.flatnonzero(m[r]) if 0 <= r < m.shape[0] else []
            if k.sum() < 3 or not len(xs):
                continue
            model = col[k].max() if ahead > 0 else col[k].min()
            seen = xs[-1] if ahead > 0 else xs[0]
            gaps.append(seen - model)
        if len(gaps) < 8:
            continue
        g = float(np.clip(np.median(gaps), -SIDE_REG_MAX * c['s'], SIDE_REG_MAX * c['s']))
        c.setdefault('ring', dict(cu=float(c['cu']), cv=float(c['cv'])))         # the shared ring's, before this one moved
        c['cu'] = float(c['cu']) + g; moved[n] = round(1000 * g / c['s'], 1)
    if moved:
        json.dump(cams, open(os.path.join(work, 'cams33.json'), 'w'), indent=1)
        say('headfuse: the side close-ups put on the head front to back (from under the nose to the chin): ' + ', '.join(f'{k[5:8]} {v:+.1f} mm' for k, v in moved.items()))
    return moved


def project(P, c):
    return np.c_[camera.project(P, c)][:, :2]


def photo(folder, name):
    for f in sorted(glob.glob(os.path.join(folder, name + '.*'))):
        im = cv2.imread(f)
        if im is not None:
            return im
    return None


def seen_profile(cams, work, x_mid):
    """heights (m) -> how far her face stands out there (m, toward the front), read from the side close-ups' outlines
    with their own cameras: where both see it, their mean"""
    sides = []
    for n in ('head_090deg', 'head_270deg'):
        f = os.path.join(work, f'mask_{n}.png')
        if n in cams and os.path.exists(f):
            c = cams[n]; p = np.radians(c['phi'])
            if abs(np.sin(p)) > 0.5 and not c.get('th'):
                sides.append((c, cv2.imread(f, 0) > 127, p))

    def at(ys):
        out = []
        for c, m, p in sides:
            ahead = -1 if np.sin(p) > 0 else 1                           # the face's side of the picture
            z = np.full(len(ys), np.nan)
            for i, y in enumerate(ys):
                r = int(round(c['cv'] - y * c['s']))
                xs = np.flatnonzero(m[r]) if 0 <= r < m.shape[0] else []
                if len(xs):
                    col = xs[-1] if ahead > 0 else xs[0]
                    z[i] = (c['cu'] + c['s'] * x_mid * np.cos(p) - col) / (c['s'] * np.sin(p))
            out.append(z)
        if not out:
            return np.full(len(ys), np.nan)
        with np.errstate(all='ignore'):
            return np.nanmean(np.array(out), axis=0)
    return at


EDGE_SEEN = True                 # the template's face edge as MediaPipe sees it, not its fixed oval points (2.66.24)


def fit_template(V, faces, body, fd, px, ycut, seen, side=False):
    """the template's head (vertices V, pipeline frame) onto the face whose landmarks are px (m, frontal x, y).
    seen: heights -> how far the face stands out there (m, the side close-ups' outlines). side: the line of the face seen
    from the side (forehead, nose, lips, chin) is taken from them too"""
    tri = np.array([t for f in faces if body[f].all() for t in (f[[0, 1, 2]], f[[0, 2, 3]])])
    T = trimesh.Trimesh(V, tri[(V[tri][:, :, 1] > ycut - 0.06).all(1)], process=False)
    Tl = (V[fd['tri']] * fd['w'][..., None]).sum(1)
    edge = 0.0
    if EDGE_SEEN and 'oval' in getattr(fd, 'files', fd):
        # the edge of the face where the photo's is (the person, 2026-12-05: 「成品臉寬4%，眼睛的比例就會比較小」).
        # MediaPipe puts the photo's oval on the visible edge of her face, where it turns away. The template's oval is
        # fixed points on the mesh, and after the face is fitted (Gemini r1: fuller cheeks) they lie inside its own
        # visible edge: the warp below put them on her edge and the model's edge 3 mm a side outside it (the product's
        # face 4-5 % wider than her photo from the temples to the chin, her eyes in the same place). The template is
        # drawn from the front and MediaPipe finds its oval the way it found hers; across, on the sides of the face,
        # that is the template's oval here
        try:
            if os.path.join(HERE, '..') not in sys.path:
                sys.path.insert(0, os.path.join(HERE, '..'))
            import face_points
            seen_ = face_points.seen_oval(V, faces, body, Tl, np.unique(fd['oval']))
            edge = float(np.median(np.abs(seen_[seen_[:, 0] != 0, 0]))) if seen_.any() else 0.0
            Tl = Tl.copy(); Tl[:, :2] += seen_
        except Exception:
            edge = 0.0
    X, Y = Tl[:, :2], px
    mx, my = X.mean(0), Y.mean(0)
    sc = float(np.sqrt(((Y - my) ** 2).sum() / ((X - mx) ** 2).sum()))
    tc, to = np.array([mx[0], mx[1], 0.0]), np.array([my[0], my[1], 0.0])
    t0 = sc * (T.vertices - tc) + to
    ys = np.linspace(px[152, 1] + 0.01, px[:, 1].max() - 0.03, 25)                    # chin to brow

    def profile(v):
        out = []
        for y in ys:
            z = v[(np.abs(v[:, 0] - my[0]) < 0.012) & (np.abs(v[:, 1] - y) < 0.004)][:, 2]
            out.append(z.max() if len(z) else np.nan)
        return np.array(out)
    dz = float(np.nanmedian(seen(ys) - profile(t0)))
    if not np.isfinite(dz):
        return None, None
    t0[:, 2] += dz
    L = sc * (Tl - tc) + to + np.array([0, 0, dz])
    res = np.c_[px - L[:, :2], np.zeros(len(px))]
    d = RBFInterpolator(L, res, kernel='thin_plate_spline', smoothing=2e-5, degree=1)(t0)
    far = cKDTree(L).query(t0)[0]
    d *= np.clip(1 - (far - FADE[0]) / (FADE[1] - FADE[0]), 0, 1)[:, None]
    line = {}
    if side:
        # the line of her face from the side. The landmarks say where her features are seen from the front; how far
        # each stands out they do not say, and the template's own nose, lips and forehead are another face's. The
        # side close-ups do: along the middle of the face its front is their outline. Gemini
        # avatar_001 v124: against that line the model's lips stood 7-8 mm too far out and its forehead 5 mm too far
        # in, so her nose stood 5 mm before her lips where the photos have 12-14 (the person: 「五官不夠立體」)
        ys = np.linspace(px[152, 1] - 0.004, px[:, 1].max() + 0.012, 70)
        gap = seen(ys) - profile(t0)
        ok = np.isfinite(gap)
        if ok.sum() >= 30:
            gap = np.interp(ys, ys[ok], gap[ok])
            gap = np.clip(np.convolve(np.pad(gap, 3, mode='edge'), np.ones(7) / 7, mode='valid'), -SIDE_MAX, SIDE_MAX)
            gap *= np.clip(np.minimum(ys - ys[0], ys[-1] - ys) / SIDE_ENDS, 0, 1)            # nothing at the chin's and the forehead's end
            across = 0.5 * (1 + np.cos(np.pi * np.clip(np.abs(t0[:, 0] - my[0]) / SIDE_WIDE, 0, 1)))    # whole on the middle line, none SIDE_WIDE away
            front = np.clip((t0[:, 2] - (np.nanmax(profile(t0)) - SIDE_DEEP)) / 0.01, 0, 1)   # the front of the face only
            d[:, 2] += np.interp(t0[:, 1], ys, gap, left=0.0, right=0.0) * across * front
            at = lambda i: round(1000 * float(np.interp(px[i, 1], ys, gap)), 1)
            line = dict(side_line_mm=dict(forehead=at(10), nose_bridge=at(168), nose_tip=at(1), upper_lip=at(0), lower_lip=at(17)))
    return trimesh.Trimesh(t0 + d, T.faces, process=False), dict(
        scale=sc, shift_mm=[round(1000 * float(v), 1) for v in (my[0] - mx[0], my[1] - mx[1], dz)],
        landmarks_off_mm=round(1000 * float(np.median(np.linalg.norm(res[:, :2], axis=1))), 1), eyes=None,
        face_edge_seen_mm=round(1000 * edge, 1), **line)


def solid(mesh, lo, n, samples=1500000):
    """voxels inside a head mesh that is open at the neck (the floor of the box closes it)"""
    P, _ = trimesh.sample.sample_surface(mesh, samples, seed=1)
    ijk = np.round((P - lo) / VS).astype(int)
    ok = ((ijk >= 0) & (ijk < n)).all(1)
    S = np.zeros(n, bool); S[tuple(ijk[ok].T)] = True
    # the rim of the open neck is not flat: it stands up to 7 mm above the cut, and where it does the surface ends
    # above the floor. Each point of the rim is taken straight down to the floor, a skirt that closes the gap (Gemini
    # avatar_001 v123, 2026-12-04: the gap was wide enough at the back of the neck for the outside to run in, no voxel
    # was left inside, and marching cubes stopped the run on an empty volume)
    e = mesh.edges_sorted
    u, c = np.unique(e, axis=0, return_counts=True)
    rim = u[c == 1]
    if len(rim):
        a, b = mesh.vertices[rim[:, 0]], mesh.vertices[rim[:, 1]]
        R = np.concatenate([a + (b - a) * t for t in np.linspace(0, 1, 8)])
        rj = np.round((R - lo) / VS).astype(int)
        for i, j, k in rj[((rj >= 0) & (rj < n)).all(1) & (rj[:, 1] * VS < RIM_UP)]:     # the neck's rim, not the edge of a hair
            S[i, :j + 1, k] = True
    S = ndi.binary_dilation(S, iterations=1)
    wall = S.copy(); wall[:, 0, :] = True
    lab, _ = ndi.label(~wall)
    inside = ~(lab == lab[0, -1, 0]) & ~wall
    return ndi.binary_dilation(inside, iterations=1) | (S & ndi.binary_dilation(inside, iterations=2))


def bridged(new, where, reach=HAIR_GAP):
    """the voxels with the narrow gaps inside `where` closed: behind the ears a bun that stands off the nape left slits
    one could see through from the side, and pale streaks of the scalp beside the ear (Gemini avatar_001 Release 0.10).
    The photos show hair there. A gap up to twice `reach` wide is filled; the outside of a convex head does not move"""
    r = reach / VS; p = int(np.ceil(r)) + 2; a = np.pad(new, p)
    grown = ndi.distance_transform_edt(~a) <= r
    closed = ndi.distance_transform_edt(grown) > r
    return new | (closed[p:-p, p:-p, p:-p] & where)


def tunnel_filled(new, where):
    """the voxels with the tunnel from side to side between the bun and the nape filled: wider than bridged closes, it was a
    hole behind each ear with a dark wall at its end (Gemini avatar_001 v200; 2.66.128). What the head goes all round in a
    slice seen from the side is inside it; then the pockets left at its two mouths are closed again"""
    out = new | (np.stack([ndi.binary_fill_holes(a) for a in new]) & where)
    return bridged(out, where, 0.016) if (out != new).any() else out


def ears_out(T, seen, chin_y, brow_y):
    """the template's ears moved out to the photos' width, in place; {mm moved left, right}. Seen from the front the
    sides of the head between brow and upper lip end in the ears (seen: points on the frontal close-up's outline). ChatGPT avatar_001
    Release 0.7: the model's ears drew in toward the lobe, 8-13 mm a side short, and the hair above hung past them
    (it read as hair too wide). Only outward, at most EAR_OUT, whole at the rim of the ear and nothing EAR_IN inside it"""
    V = np.asarray(T.vertices).copy(); C = np.asarray(seen); used = np.unique(T.faces)
    ys = np.arange(chin_y + 0.5 * (brow_y - chin_y), brow_y - 0.005, 0.004); out = {}
    for side, name in ((-1, 'left'), (1, 'right')):
        wide = lambda P: np.array([(side * P[np.abs(P[:, 1] - y) < 0.005, 0]).max(initial=-1.0) for y in ys])
        skin, seen = wide(V[used]), wide(C); ok = (skin > 0) & (seen > 0)
        if ok.sum() < 5:
            continue
        # one straight tilt, so the ear keeps its shape: pushed height by height it came apart
        gap = np.clip(np.polyval(np.polyfit(ys[ok], np.clip(seen - skin, 0, EAR_OUT)[ok], 1), ys), 0, EAR_OUT)
        rim = np.interp(V[:, 1], ys, skin); w = np.clip(1 - (rim - side * V[:, 0]) / EAR_IN, 0, 1)
        top = used[(V[used, 1] > ys[len(ys) // 2]) & (V[used, 1] < ys[-1])]             # the ear is the widest there
        ze = float(np.median(V[top[np.argsort(-side * V[top, 0])[:30]], 2]))
        w = w * np.clip((0.028 - np.abs(V[:, 2] - ze)) / 0.012, 0, 1)                  # not the cheek before it
        w = w * w * (3 - 2 * w) * np.clip((V[:, 1] - ys[0]) / 0.012, 0, 1) * np.clip((ys[-1] + 0.01 - V[:, 1]) / 0.012, 0, 1)
        V[:, 0] += side * w * np.interp(V[:, 1], ys, gap)
        out[name] = round(1000 * float(gap.max()), 1)
    T.vertices = V
    return out


def ears_solid(T, chin_y, brow_y, lo, n):
    """voxels of the template's ears, rim and all. An ear is thinner than the voxels can hold an inside of (solid), and the
    head lost most of both: ChatGPT avatar_001 Release 0.7, the ears flat against the head"""
    P, _ = trimesh.sample.sample_surface(T, 1200000, seed=1)
    y0 = chin_y + 0.4 * (brow_y - chin_y); ok = (P[:, 1] > y0) & (P[:, 1] < brow_y + 0.01); keep = np.zeros(len(P), bool)
    for side in (-1, 1):
        q = np.flatnonzero(ok & (side * P[:, 0] > 0) & (P[:, 1] > 0.5 * (y0 + brow_y)))
        if len(q) < 500:
            continue
        ze = float(np.median(P[q[np.argsort(-side * P[q, 0])[:400]], 2]))
        keep |= ok & (side * P[:, 0] > 0.055) & (np.abs(P[:, 2] - ze) < 0.035)
    out = np.zeros(n, bool); ijk = np.round((P[keep] - lo) / VS).astype(int); ijk = ijk[((ijk >= 0) & (ijk < n)).all(1)]
    out[tuple(ijk.T)] = True
    return ndi.binary_closing(np.pad(out, 3), iterations=2)[3:-3, 3:-3, 3:-3]


def face_solid(T, px, lo, n):
    """voxels of the template's nose and lips, filled back from what is seen from the front. The lips of a model with an open
    smile are thinner than the voxels can hold an inside of (solid), as the ears are: they were gone from the side, the
    mouth 6 mm back and the tip of the nose 2, and the side close-ups, put on that mouth, missed the forehead by 4 mm
    (Gemini avatar_001 v200; 2.66.129)"""
    P, _ = trimesh.sample.sample_surface(T, 1200000, seed=1)
    x_mid, top, low = float(px[:, 0].mean()), float(px[168, 1]), float(px[152, 1]) + 0.012
    P = P[(np.abs(P[:, 0] - x_mid) < 0.036) & (P[:, 1] > low) & (P[:, 1] < top) & (P[:, 2] > 0)]
    ijk = np.round((P - lo) / VS).astype(int); ijk = ijk[((ijk >= 0) & (ijk < n)).all(1)]
    z = np.full((n[0], n[1]), -1); np.maximum.at(z, (ijk[:, 0], ijk[:, 1]), ijk[:, 2])
    # between the lips the teeth come as far out as they are; the fold under the lower lip stays, or her chin is gone
    ys = np.arange(n[1]) * VS + lo[1]; mouth = (ys < px[0, 1]) & (ys > px[17, 1])
    has = z >= 0; z = np.where(has & mouth[None, :], ndi.grey_closing(z, size=(3, 7)), z)
    iz = np.arange(n[2])[None, None, :]
    return has[:, :, None] & (iz <= z[:, :, None]) & (iz > z[:, :, None] - 8)


def mouth_filled(new, px, lo):
    """the voxels with the folds around the mouth filled from the front. A model locked with a smile has the fold from the
    nose to the chin cut up to 8 mm deep round the mouth (ChatGPT avatar_001 Release 0.7, mouth-corner-puller 0.42): the
    photos show a soft one, and from the side the painted lips fell into the cut. The face's depth is closed over
    FOLD_WIDE, by FOLD_MAX at most, between the nose and the chin"""
    x_mid, under_nose, chin = float(px[:, 0].mean()), float(px[2, 1]), float(px[152, 1])
    n = new.shape; xs = np.arange(n[0]) * VS + lo[0]; ys = np.arange(n[1]) * VS + lo[1]
    z = np.where(new.any(2), n[2] - 1 - new[:, :, ::-1].argmax(2), 0).astype(np.float32)
    k = int(FOLD_WIDE / VS) | 1
    yy, xx = np.ogrid[-(k // 2):k // 2 + 1, -(k // 2):k // 2 + 1]
    c = ndi.gaussian_filter(ndi.grey_closing(z, footprint=xx ** 2 + yy ** 2 <= (k // 2) ** 2), 1.2)
    ramp = lambda v: np.clip(v, 0, 1)
    w = ramp((0.052 - np.abs(xs - x_mid)) / 0.012)[:, None] * (ramp((under_nose + 0.004 - ys) / 0.008) * ramp((ys - chin) / 0.008))[None, :]
    # the lips and the groove above them stay: filled as well, the lips were gone from the side
    lips = (px[LIPS] * 10000).astype(np.int32)
    far = np.array([[-cv2.pointPolygonTest(lips, (float(x * 10000), float(y * 10000)), True) / 10000 for y in ys] for x in xs])
    middle = ramp((np.abs(xs - x_mid) - 0.010) / 0.010)[:, None]
    w = w * ramp((far - 0.002) / 0.006) * np.maximum(middle, 0.6 * (ys < px[17, 1])[None, :])
    add = np.clip(c - z, 0, FOLD_MAX / VS) * w
    iz = np.arange(n[2])[None, None, :]
    return new | ((iz > z[:, :, None] - 6) & (iz <= np.round(z + add)[:, :, None]) & (add > 0.3)[:, :, None])


def neck_ring(work, V, ycut):
    """model_neck.npz (the model's neck, which mh_build draws the body's neck onto) with the fused head's own outline
    at the cut instead, so that the head and the body meet in one line. True when written"""
    f = os.path.join(work, 'model_neck.npz')
    if not os.path.exists(f):
        return False
    d = np.load(f); R = V[(V[:, 1] < ycut + 0.005)][:, [0, 2]]; nd = d['neck_r'].shape[1]
    if len(R) < nd:
        return False
    c = (R.min(0) + R.max(0)) / 2; q = R - c; r = np.hypot(q[:, 0], q[:, 1])
    j = np.floor((np.arctan2(q[:, 1], q[:, 0]) + np.pi) / (2 * np.pi) * nd).astype(int) % nd
    ring = np.array([np.percentile(r[j == k], 80) if (j == k).any() else np.nan for k in range(nd)]); ok = np.isfinite(ring)
    if ok.sum() < nd / 2:
        return False
    at = np.arange(nd); ring = np.interp(at, np.r_[at[ok] - nd, at[ok], at[ok] + nd], np.tile(ring[ok], 3))
    ring = ndi.gaussian_filter1d(ring, 1.0, mode='wrap')
    np.savez(f, neck_y=d['neck_y'], neck_r=np.tile(ring, (len(d['neck_y']), 1)), neck_c=np.tile(c, (len(d['neck_y']), 1)))
    return True


def front_edge(mask, c):
    """points (m) on the outline of the frontal close-up: the left and the right edge of every row"""
    if mask is None:
        return np.zeros((0, 3))
    rows = np.flatnonzero(mask.any(1)); a = mask[rows].argmax(1); b = mask.shape[1] - 1 - mask[rows][:, ::-1].argmax(1); y = (c['cv'] - rows) / c['s']
    return np.vstack([np.c_[(e - c['cu']) / c['s'], y, np.zeros(len(y))] for e in (a, b)])


def side_seen(masks, cams, x_mid, lo, n):
    """the head's outline from the side (up, front to back) on the voxels' grid: what both side close-ups show of it"""
    ys, zs = (np.arange(n[j]) * VS + lo[j] for j in (1, 2)); out = np.ones((n[1], n[2]), bool); g = np.stack(np.meshgrid(ys, zs, indexing='ij'), -1).reshape(-1, 2)
    for k in ('head_090deg', 'head_270deg'):
        if k in masks:
            u, v = camera.project(np.c_[np.full(len(g), x_mid), g], cams[k]); m = masks[k]
            u, v = np.round(u).astype(int), np.round(v).astype(int); ok = (u >= 0) & (u < m.shape[1]) & (v >= 0) & (v < m.shape[0])
            out &= (ok & (m[np.clip(v, 0, m.shape[0] - 1), np.clip(u, 0, m.shape[1] - 1)] > 0)).reshape(out.shape)
    return out


def hair_kept(new, wig, lo, n, samples=20000):
    """the share of the hair's surface that is part of the head kept (voxels new, box lo, n): under WIG_KEPT the hair
    has come off the head and been dropped with the smaller pieces"""
    P, _ = trimesh.sample.sample_surface(wig, samples, seed=3)
    ijk = np.round((P - lo) / VS).astype(int)
    ok = ((ijk >= 0) & (ijk < n)).all(1)
    near = ndi.binary_dilation(new, iterations=2)
    return float(near[tuple(ijk[ok].T)].mean()) if ok.any() else 0.0


def model_hair(work):
    """the name of the hair the figure's model wears (model_wear), or None: run_all copies the locked model to
    WORK/mh_model.json, and its build names the hair"""
    try:
        return (json.load(open(os.path.join(work, 'mh_model.json'), encoding='utf-8')).get('build') or {}).get('hair') or None
    except (OSError, ValueError):
        return None


def side_line(work):
    """is the template's face moved onto the side close-ups' line here? With the model's hair on, and only when the
    model's face is not its own already fitted one (the lock's "face", tuned on the five close-ups and reviewed): that
    face follows the side photos, and the line moved it a second time (Gemini avatar_001 Release 0.10, 2026-12-07:
    forehead -6.9, upper lip -8.8 mm; from the side the mouth stood open and the brow and nose jutted out)"""
    try:
        face = json.load(open(os.path.join(work, 'mh_model.json'), encoding='utf-8')).get('face')
    except (OSError, ValueError):
        face = None
    return bool(model_hair(work)) and not face


def model_hair_fit(work):
    """how the model's hair is made to lie on her photos (model_wear.fitted), from WORK/mh_model.json's build, or None"""
    try:
        sys.path.insert(0, os.path.join(HERE, '..'))
        import model_wear
        return model_wear.fitted((json.load(open(os.path.join(work, 'mh_model.json'), encoding='utf-8')).get('build') or {}))
    except (OSError, ValueError, ImportError):
        return None


def smoothed(M, ycut):
    """Taubin-smooth the fused head in place with each vertex moved at most SMOOTH_MOVE and none below the cut again:
    on a few vertices that marching cubes leaves on one point, Taubin's steps grow instead of settling. Gemini
    avatar_001 (Release 0.7's photos, the model's mouth smiling, 2026-12-06) had two thrown 7 and 20 cm down the back
    of the neck: a strand of skin from the bun to the shoulders. {how many were capped, 99.9th percentile of the move}"""
    V0 = np.asarray(M.vertices).copy()
    trimesh.smoothing.filter_taubin(M, iterations=20)
    step = np.asarray(M.vertices) - V0; far = np.linalg.norm(step, axis=1)
    V = V0 + step * np.minimum(1.0, SMOOTH_MOVE / np.maximum(far, 1e-12))[:, None]
    V[:, 1] = np.maximum(V[:, 1], ycut); M.vertices = V
    return dict(smooth_capped=int((far > SMOOTH_MOVE).sum()), smooth_p999_mm=round(1000 * float(np.percentile(far, 99.9)), 2))


def face_back(M, T, px, seen=None):
    """the fused head's nose, lips and chin put back on the template's own surface, in place; the largest move, mm. The
    voxels are VS wide, closed and smoothed: they drew the line from the nose to the chin straight, the lips and the
    fold under them gone from the side (ChatGPT avatar_001 Release 1.6). Only the depth, at most FACE_BACK, whole in the
    middle and nothing at FACE_WIDE; the folds beside the mouth stay filled (mouth_filled) and the gap between the lips
    is closed as face_solid closes it"""
    teeth = None; step = 0.0008; mid, top, low = float(px[:, 0].mean()), float(px[168, 1]) + 0.01, float(px[152, 1])
    xs = np.arange(mid - EYES_WIDE - 0.01, mid + EYES_WIDE + 0.01, step); ys = np.arange(low - 0.01, top + 0.01, step)
    P = trimesh.sample.sample_surface(T, 3000000, seed=1)[0]
    if len(T.vertices) > 19000:                                          # the model's eyeballs and teeth, laid on it as its hair is
        import model_wear
        for kind, name in INSIDE:
            v, f = model_wear.on(kind, name, np.asarray(T.vertices))
            q = trimesh.sample.sample_surface(trimesh.Trimesh(v, f, process=False), 600000, seed=1)[0]
            if kind == 'teeth':
                teeth = q
            else:
                P = np.vstack([P, q - [0, 0, EYE_IN]])

    def front(P):                                                        # the front-most surface, over x and y
        P = P[P[:, 2] > 0.0]; i, j = np.round((P[:, 0] - xs[0]) / step).astype(int), np.round((P[:, 1] - ys[0]) / step).astype(int)
        ok = (i >= 0) & (i < len(xs)) & (j >= 0) & (j < len(ys)); H = np.full((len(xs), len(ys)), -1.0); np.maximum.at(H, (i[ok], j[ok]), P[ok, 2])
        return ndi.grey_closing(H, size=(5, 5))
    H = front(P); mouth = (ys < px[0, 1]) & (ys > px[17, 1])
    H = np.where(mouth[None, :], ndi.gaussian_filter(ndi.grey_closing(H, size=(7, 9)), 2), H); H = ndi.gaussian_filter(H, 1.6)
    if seen is not None and teeth is not None:
        H = mouth_seen(H, front(teeth), xs, ys, px, seen)
    ey = px[[33, 133, 263, 362], 1].mean(); soft = ndi.gaussian_filter(ndi.grey_closing(H, size=(9, 9)), 2.6)
    far = np.clip((np.abs(xs - mid) - 0.010) / 0.004, 0, 1)[:, None] * np.clip((0.017 - np.abs(ys - ey)) / 0.005, 0, 1)[None, :]; H = H + far * (soft - H)      # the nose keeps its edge
    V = np.asarray(M.vertices); h = ndi.map_coordinates(H, [(V[:, 0] - xs[0]) / step, (V[:, 1] - ys[0]) / step], order=1, cval=-1.0)
    ramp = lambda a: np.clip(a, 0, 1)
    wide = 0.016 + (FACE_WIDE - 0.016) * ramp((px[1, 1] + 0.004 - V[:, 1]) / 0.012)
    ey = px[[33, 133, 263, 362], 1].mean(); eye = ramp((0.017 - np.abs(V[:, 1] - ey)) / 0.008); wide = wide + (EYES_WIDE - wide) * eye
    w = ramp((wide - np.abs(V[:, 0] - mid)) / 0.010) * ramp((top - V[:, 1]) / 0.012) * ramp((V[:, 1] - low - 0.005) / 0.010)
    d = h - V[:, 2]; w = w * ramp((0.010 - np.abs(d)) / 0.005) * (V[:, 2] > 0) * (np.asarray(M.vertex_normals)[:, 2] > 0.15)
    d = np.clip(d, -FACE_BACK - 0.004 * eye, FACE_BACK) * w
    for _ in range(3):                                                  # neighbours move together: no jag where the normals turn away
        e = M.edges_unique; n_ = np.bincount(e.ravel(), minlength=len(V)); d = 0.5 * d + 0.5 * (np.bincount(e[:, 0], d[e[:, 1]], len(V)) + np.bincount(e[:, 1], d[e[:, 0]], len(V))) / np.maximum(n_, 1)
    M.vertices = V + np.c_[np.zeros((len(V), 2)), d]
    return round(1000 * float(np.abs(d).max()), 2)



def eyes_out(M, px, out):
    """her eyes moved forward by `out` metres on the fused head, in place (the lock's "eyes_out": read off the side close-ups,
    docs/Model-Tuning.md; no slider of MakeHuman's moves a whole eye front to back). Whole inside the lids, nothing at the
    brows, on the cheeks and within 10 mm of the middle of the nose; (the largest move, mm)"""
    V = np.asarray(M.vertices); w = np.zeros(len(V)); ease = lambda a: 0.5 - 0.5 * np.cos(np.pi * np.clip(a, 0, 1)); mid = float(px[[6, 168, 197], 0].mean())
    for a, b, up, low in ((33, 133, 159, 145), (263, 362, 386, 374)):
        c = (px[[a, b]].mean(0) + px[[up, low]].mean(0)) / 2; half = abs(px[a, 0] - px[b, 0]) / 2
        far = np.hypot(np.maximum(np.abs(V[:, 0] - c[0]) - 0.6 * half, 0), np.maximum(np.abs(V[:, 1] - c[1]) - 0.005, 0))
        w = np.maximum(w, ease(1 - far / EYE_FADE))
    w *= ease((np.abs(V[:, 0] - mid) - 0.010) / 0.008) * (V[:, 2] > 0) * np.clip(np.asarray(M.vertex_normals)[:, 2] / 0.3, 0, 1)
    M.vertices = V + np.c_[np.zeros((len(V), 2)), float(out) * w]
    return round(1000 * float(np.abs(out * w).max()), 2)


def model_eyes_out(work):
    """the lock's "eyes_out", m (0 when it has none), never more than EYE_MOST"""
    try:
        out = float(json.load(open(os.path.join(work, 'mh_model.json'), encoding='utf-8')).get('eyes_out') or 0)
    except (OSError, ValueError, TypeError):
        return 0.0
    return float(np.clip(out, -EYE_MOST, EYE_MOST))


def mouth_seen(H, B, xs, ys, px, seen):
    """H (the face's depth over xs, ys) with the mouth matched to her side close-ups: the line from under the nose to the
    chin is theirs, and between her lips (the front close-up's inner edge) are the teeth (B: the model's teeth's depth),
    at the depth their line has there. The model's teeth lay 10 mm behind its lips and its lips were nearly shut, where the
    photos smile with the teeth 6 mm behind the upper lip and 1 behind the lower: from the side one straight slope (ChatGPT
    avatar_001; the person, 2026-12-09: 「牙齒的match 要重做」)"""
    ramp = lambda a: np.clip(a, 0, 1); m = float(px[[0, 13, 14, 17], 0].mean()); at = np.abs(xs - m) < 0.0025; line = H[at].mean(0)
    s = np.asarray(seen(ys), float); span = (ys < px[2, 1] + 0.004) & (ys > px[152, 1] + 0.004); ok = np.isfinite(s) & (line > 0)
    if (ok & span).sum() < 30:
        return H
    s = np.interp(ys, ys[ok], s[ok]); gap = s - line; gap = gap - np.median(gap[span & ok])     # how it lies, not how far out the head is
    gap = np.clip(ndi.gaussian_filter1d(gap, 0.8), -MOUTH_MOST, MOUTH_MOST) * ramp((px[2, 1] + 0.004 - ys) / 0.006) * ramp((ys - px[152, 1] - 0.004) / 0.008)
    inner = px[INNER_LIPS]; hole = np.array([[cv2.pointPolygonTest((inner * 1e5).astype(np.int32), (float(x * 1e5), float(y * 1e5)), True) / 1e5 for y in ys] for x in xs])
    hole = ramp(hole / 0.0012 + 0.5)
    lips = H + gap[None, :] * (0.5 * (1 + np.cos(np.pi * ramp(np.abs(xs - m) / MOUTH_WIDE))))[:, None]
    # the teeth: their own curve across, as far out as her side line is between the lips
    k = (ys < px[13, 1] - 0.001) & (ys > px[14, 1] + 0.001); arch = np.where(B[:, k].max(1) > 0, B[:, k].max(1), np.nan) if k.any() else None
    if arch is None or not np.isfinite(arch[at]).any():
        return lips
    good = np.isfinite(arch); arch = ndi.gaussian_filter1d(np.interp(xs, xs[good], arch[good]), 2)
    out = float(np.median((line + gap)[k])) - float(arch[at].mean())
    return lips + hole * (np.minimum((arch + out)[:, None], lips) - lips)


def hair_rim(M, T, wig, px, ear_z):
    """0-1 per vertex of the fused head: how near the edge of the hair over the forehead and above the ears. The hair
    is whatever lies nearer the model's hair than its skin"""
    from scipy.spatial import cKDTree
    V = np.asarray(M.vertices); d = [cKDTree(trimesh.sample.sample_surface(m, 400000, seed=1)[0]).query(V)[0] for m in (wig, T)]
    hair = d[0] < d[1]; E = M.edges_unique; n = len(V)
    edge = np.zeros(n, bool); edge[E[hair[E[:, 0]] != hair[E[:, 1]]].ravel()] = True
    t = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1)
    ahead = t(ear_z + 0.018, ear_z + 0.030, V[:, 2])                       # before the ear, down to the nose; never on it
    edge &= ((V[:, 1] > px[9, 1] - 0.005) & (V[:, 2] > ear_z - 0.02)) | ((V[:, 1] > px[2, 1]) & (ahead > 0))
    if not edge.any():
        return np.zeros(n)
    return t(RIM_WIDE, 0.003, cKDTree(V[edge]).query(V)[0]) * np.maximum(t(px[9, 1] - 0.004, px[9, 1] + 0.006, V[:, 1]), ahead)


def rim_eased(M, w):
    """the step at the edge of the hair made a slope, in place (the model's hair stands 4-5 mm off her forehead: from the
    side a notch with a black edge, from the front a helmet; ChatGPT avatar_001 Release 1.6). The largest move, mm"""
    import scipy.sparse as sp
    V0 = np.asarray(M.vertices).copy(); V = V0.copy(); E = M.edges_unique; n = len(V)
    A = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    A = sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    for _ in range(RIM_TURNS):
        V = V + 0.5 * w[:, None] * (A @ V - V)
    D = V - V0; far = np.linalg.norm(D, axis=1)
    M.vertices = V0 + D * np.minimum(1, RIM_MOST / np.maximum(far, 1e-9))[:, None]
    return round(1000 * float(np.minimum(far, RIM_MOST).max()), 1)


def fuse(work, photos, say=print, hair_fit=True):
    need = [os.path.join(work, f) for f in ('face_lm33.npy', 'mh_prep.npz', 'fused_head.npz', 'cams33.json')]
    lost = [os.path.basename(f) for f in need if not os.path.exists(f)]
    if lost:
        raise SystemExit(f'headfuse: {", ".join(lost)} missing: no head without it')
    cams = json.load(open(need[3])); prep = np.load(need[1], allow_pickle=True)
    gl = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]]; bl = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]
    ycut = float(np.load(need[2])['cut']); masks_ = head_outline.masks_of(work, cams)
    fd = np.load(os.path.join(HERE, '..', 'data', 'mh_face.npz'))
    lm = np.load(need[0]); c0 = cams['head_000deg']
    px = np.c_[(lm[:, 0] - c0['cu']) / c0['s'], (c0['cv'] - lm[:, 1]) / c0['s']]
    moved = {}
    if model_hair(work):
        # each face close-up is put on the template's head (up or down, then the sides front to back) before the line
        # of the face is taken from the side close-ups: their heights differ by up to 20 mm (ChatGPT avatar_001 v120)
        T0, h0 = fit_template(gl(prep['posed']), prep['faces'], prep['body'], fd, px, ycut, seen_profile(cams, work, float(px[:, 0].mean())))
        if T0 is not None and SCALE_OK[0] < h0['scale'] < SCALE_OK[1]:
            moved['closeup_heights_mm'] = register_heights(np.asarray(T0.vertices), cams, work, px, say)
            moved['side_cams_first_mm'] = register_sides(np.asarray(T0.vertices), cams, work, float(px[152, 1]), float(px[1, 1]), say)
    Ta, how = fit_template(gl(prep['posed']), prep['faces'], prep['body'], fd, px, ycut, seen_profile(cams, work, float(px[:, 0].mean())), side=side_line(work))
    if Ta is not None:
        how.update(moved)
    if Ta is None or not SCALE_OK[0] < how['scale'] < SCALE_OK[1]:
        raise SystemExit(f'headfuse: the template does not fit this face ({how})')
    tops = [(c['cv'] - np.flatnonzero(masks_[k].any(1))[0]) / c['s'] for k, c in cams.items() if k in masks_ and masks_[k].any()]
    lo = np.array([-0.135, ycut, -0.20]); hi = np.array([0.135, max(tops + [Ta.vertices[:, 1].max()]) + 0.012, 0.15])
    # the model wears a hair: the person, 2026-12-03: 「改用模型的頭髮」; every photo is drawn on that model
    wig = None
    if model_hair(work):
        try:
            sys.path.insert(0, os.path.join(HERE, '..'))
            import model_wear
            wv, wf = model_wear.on('hair', model_hair(work), np.asarray(Ta.vertices), fit=model_hair_fit(work) if hair_fit else None)
            wig = trimesh.Trimesh(wv, wf, process=False)
            how['ears_out_mm'] = ears_out(Ta, front_edge(masks_.get('head_000deg'), c0), float(px[152, 1]), float(px[9, 1]))
            # front to back, the head with its hair on goes where its side outline lies best on the side close-ups'
            box = lambda: (np.minimum(lo, np.r_[wig.vertices[:, 0].min() - 0.012, lo[1], wig.vertices[:, 2].min() - WIG_SLIDE - 0.012]),
                           np.maximum(hi, wig.vertices.max(0) + [0.012, 0.012, WIG_SLIDE + 0.012]))
            lo_, hi_ = box(); n_ = np.ceil((hi_ - lo_) / VS).astype(int) + 1
            side_h = side_seen(masks_, cams, float(px[:, 0].mean()), lo_, n_); side_m = solid(trimesh.util.concatenate([Ta, wig]), lo_, n_).any(0)
            def lies(k):                                # overlap of the two side outlines with the model's slid k voxels
                m = np.zeros_like(side_m)
                if k >= 0:
                    m[:, k:] = side_m[:, :side_m.shape[1] - k]
                else:
                    m[:, :k] = side_m[:, -k:]
                return (m & side_h).sum() / max(1, (m | side_h).sum())
            reach = int(WIG_SLIDE / VS); k = max(range(-reach, reach + 1), key=lies)
            how.update(wig_slide_mm=round(1000 * k * VS, 1), wig_side_overlap=round(float(lies(k)), 3), wig_side_overlap_before=round(float(lies(0)), 3))
            for mesh_ in (Ta, wig):
                mesh_.vertices = np.asarray(mesh_.vertices) + [0, 0, k * VS]
            lo, hi = box()
        except (OSError, KeyError, ValueError) as error:
            raise SystemExit(f"headfuse: the model's hair {model_hair(work)} could not be laid on the head ({error})")
    # the model's head and hair as they were laid on the product: gate 4 parts the product by them (part_compare.model_zones;
    # the person, 2026-12-05: 「不要再用顏色區分」「有輪廓圖」)
    np.savez_compressed(os.path.join(work, 'model_head.npz'), head_v=np.asarray(Ta.vertices, np.float32), head_f=np.asarray(Ta.faces, np.int32),
                        wig_v=np.asarray(wig.vertices if wig is not None else np.zeros((0, 3)), np.float32),
                        wig_f=np.asarray(wig.faces if wig is not None else np.zeros((0, 3)), np.int32), cut=np.float32(ycut))
    n = np.ceil((hi - lo) / VS).astype(int) + 1
    OT = solid(Ta, lo, n)
    OT = ndi.binary_closing(np.pad(OT, 4), iterations=2)[4:-4, 4:-4, 4:-4]
    # the eye sockets (the template's eyeballs are not part of its skin): the front of the face as a height map, closed
    zi = np.where(OT.any(2), n[2] - 1 - OT[:, :, ::-1].argmax(2), 0).astype(np.float32)
    k = int(0.03 / VS); zc = ndi.gaussian_filter(ndi.grey_closing(zi, size=(k, k)), 1.5)
    xs, ys = np.arange(n[0]) * VS + lo[0], np.arange(n[1]) * VS + lo[1]
    eyes = px[np.unique(np.r_[fd['eye_l'].ravel(), fd['eye_r'].ravel()])]
    band = ((ys[None, :] > eyes[:, 1].min() - 0.012) & (ys[None, :] < eyes[:, 1].max() + 0.012)
            & (xs[:, None] > eyes[:, 0].min() - 0.008) & (xs[:, None] < eyes[:, 0].max() + 0.008))
    kk = np.arange(n[2])[None, None, :]
    OT |= (band & (zc > zi + 0.5))[:, :, None] & (kk <= zc[:, :, None]) & (kk >= zi[:, :, None] - 6)
    # where the ears are, front to back: the template's widest points at the height of the eyes (the whole head mesh's
    # widest points are at the base of the neck, which is what this took until 2.44.2)
    eye_y = px[np.unique(np.r_[fd['eye_l'].ravel(), fd['eye_r'].ravel()]), 1]
    band = Ta.vertices[(Ta.vertices[:, 1] > eye_y.min() - 0.03) & (Ta.vertices[:, 1] < eye_y.max() + 0.02)]
    side = np.abs(band[:, 0] - px[:, 0].mean())
    zear = float(np.median(band[side > 0.9 * side.max(), 2]))
    zs = np.arange(n[2]) * VS + lo[2]; new = OT
    if wig is not None:
        new = solid(trimesh.util.concatenate([Ta, wig]), lo, n) | OT
        new = ndi.binary_closing(np.pad(new, 3), iterations=2)[3:-3, 3:-3, 3:-3]         # between the scalp and the hair
        worn = new
        new = tunnel_filled(bridged(new, (zs < zear - BEHIND_EAR)[None, None, :]), (zs < zear - BEHIND_EAR)[None, None, :])
        # ... but not where the two side close-ups see past the head: the notch between the bun and the head was filled 10 mm deep
        if 'head_090deg' in masks_ and 'head_270deg' in masks_:
            new = worn | (new & ndi.binary_dilation(side_seen(masks_, cams, float(px[:, 0].mean()), lo, n))[None, :, :])
        # a slit in the model's hair over the forehead came out as a nub on the crown (ChatGPT avatar_001, the nose re-tuned)
        over = (np.arange(n[1]) * VS + lo[1] > float(px[10, 1]) + 0.015)[None, :, None] & (zs > zear)[None, None, :]
        new = ndi.binary_fill_holes(bridged(new, over, 0.008))
        new |= ears_solid(Ta, float(px[152, 1]), float(px[9, 1]), lo, n) | face_solid(Ta, px, lo, n)
        new = ndi.binary_fill_holes(ndi.binary_closing(np.pad(new, 3), iterations=1)[3:-3, 3:-3, 3:-3])
        new = mouth_filled(new, px, lo)
    new = ndi.binary_closing(new, iterations=1)
    lab, k = ndi.label(new)
    if k > 1:
        new = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
    if wig is not None:
        how['wig_kept'] = round(hair_kept(new, wig, lo, n), 3)
        if how['wig_kept'] < WIG_KEPT and hair_fit and model_hair_fit(work):
            # a hair_fit that lifts the hair off the scalp further than the closing bridges leaves it a piece of its
            # own, and only the largest piece is kept (Gemini avatar_001 v144, 2026-12-05: the hair scaled 12 % and
            # moved 12 mm sideways came off, the result's head was bald, 4.81 -> 4.00 L): the hair as the model wears it
            say(f'headfuse: the model\'s hair with its hair_fit {model_hair_fit(work)} came off the head ({100 * how["wig_kept"]:.0f}% '
                f'of it kept): built again without the hair_fit')
            return fuse(work, photos, say, hair_fit=False)
    vol = ndi.gaussian_filter(np.pad(new, 1).astype(np.float32), 1.1)
    vol[:, :2, :] = vol[:, 2:3, :]                                   # open at the neck
    mv, mf, _, _ = measure.marching_cubes(vol, 0.5)
    M = trimesh.Trimesh((mv - 1) * VS + lo, mf[:, ::-1], process=True)
    M.update_faces(~(M.vertices[M.faces][:, :, 1] < ycut + VS * 0.6).all(1)); M.remove_unreferenced_vertices()
    M.vertices[:, 1] = np.maximum(M.vertices[:, 1], ycut)
    how.update(smoothed(M, ycut))
    if wig is not None:
        how['face_back_mm'] = face_back(M, Ta, px, seen_profile(cams, work, float(px[:, 0].mean()))); rim = hair_rim(M, Ta, wig, px, zear)
    if True:
        if len(masks_) >= 4:                                         # the photos' outlines (head_outline)
            how['diagonals_placed'] = head_outline.placed(np.asarray(M.vertices), np.asarray(M.faces), cams, masks_, ycut, float(px[168, 1])); json.dump(cams, open(need[3], 'w'), indent=1)
            say(f"headfuse: the diagonal close-ups' size (%) and place across (mm): {how['diagonals_placed']}")
            V0 = np.asarray(M.vertices).copy(); V1, a_, b_ = head_outline.head(V0, M.faces, cams, masks_, ycut, zear, float(px[152, 1]), float(px[9, 1]), float(px[10, 1])); V1 = head_outline.corners_back(V1, px, zear); V1 = head_outline.jaw_seen(V1, cams, masks_, ycut, zear, px); M.vertices = V1
            mh = os.path.join(work, 'model_head.npz'); d_ = dict(np.load(mh))
            for k_ in ('head_v', 'wig_v'):
                if len(d_[k_]):
                    d_[k_] = head_outline.carried(d_[k_], V0, V1).astype(np.float32)
            np.savez_compressed(mh, **d_); how['outline_mm'] = [round(a_, 2), round(b_, 2)]
            say(f"headfuse: the head onto the close-ups' outlines: {a_:.1f} -> {b_:.1f} mm off on average, moved {1000 * np.linalg.norm(V1 - V0, axis=1).max():.0f} mm at most")
    if model_eyes_out(work):
        how['eyes_out_mm'] = eyes_out(M, px, model_eyes_out(work))
    side_lm = {k: os.path.join(work, f'face_lm33_{k[5:8]}.npy') for k in head_outline.EDGE_OF_EYE}
    M.vertices, how['eye_edge_mm'] = head_outline.eye_edge(M.vertices, np.asarray(M.faces), cams, masks_, {k: np.load(f)[:, :2] for k, f in side_lm.items() if os.path.exists(f)}, px, zear)
    say(f"headfuse: the outline beside the far eye, mm off (before, after): {how['eye_edge_mm']}")
    if wig is not None:
        how['rim_mm'] = rim_eased(M, rim)
    litre = lambda o: float(o.sum() * VS ** 3 * 1000)
    how['ear_z_mm'] = round(1000 * zear, 1)
    how.update(template_l=round(litre(OT), 2), new_l=round(litre(new), 2), vertices=len(M.vertices))
    how['hair'] = model_hair(work) if wig is not None else None
    if not 0.8 * litre(OT) < litre(new) <= 3 * litre(OT) or len(M.vertices) < 2000:
        raise SystemExit(f'headfuse: the fused head is not plausible ({how})')
    np.savez(need[2], v=bl(np.asarray(M.vertices)), f=np.asarray(M.faces), cut=ycut)
    how['neck_ring'] = neck_ring(work, np.asarray(M.vertices), ycut)
    how['side_cams_mm'] = register_sides(np.asarray(M.vertices), cams, work, float(px[152, 1]), float(px[1, 1]), say)
    json.dump(how, open(os.path.join(work, 'headfuse.json'), 'w'), indent=1)
    if wig is not None:
        if how.get('side_line_mm'):
            say('headfuse: the line of the face from the side follows the side close-ups: ' + ', '.join(f'{k} {v:+.1f} mm' for k, v in how['side_line_mm'].items()))
        say(f'headfuse: the head is the model\'s, with the model\'s hair {how["hair"]}; slid {how["wig_slide_mm"]:+.1f} mm front to back '
            f'onto the side close-ups\' outlines (overlap {how["wig_side_overlap_before"]:.3f} -> {how["wig_side_overlap"]:.3f})')
    say('headfuse: template head on the face: scale %.3f, shift mm %s, landmarks off %.1f mm before the warp; %.2f L, %d vertices' % (
        how['scale'], how['shift_mm'], how['landmarks_off_mm'], how['new_l'], how['vertices']))
    return how


if __name__ == '__main__':
    fuse(sys.argv[1], sys.argv[2])
