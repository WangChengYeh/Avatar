"""MakeHuman template: the head is the template's own head fitted to this face, with the carved head kept where the
photos show hair. Runs between mh_fit.py (which exports the carved head, hull_head.npz) and mh_build.py (which puts
hull_head.npz on the body).
    python headfuse.py WORK_DIR PHOTO_DIR

Why (2026-12-01, Gemini avatar_001 v073 / v079): a head carved from silhouettes has no hollows. Between the cheek and
the ear, under the jaw and behind the ear the carved surface is a flat fill, and the cheek's skin of the side photos is
painted on it: seen from the front the face is wider, the jaw square, the ears gone. The outline of the head was right
in every photo, so no check failed. The template has those hollows; it has no hair.

What it does:
  1. the template's head onto this face: the 468 landmarks of the frontal close-up (face_lm33.npy) against the same
     468 on the template (data/mh_face.npz): one scale and a shift from x, y; depth from the carved profile down the
     middle of the face; then a smooth warp that puts each landmark where the photo has it (x, y only, fading out
     3-8 cm from the face). Before the fit the template's face sat 16-19 mm higher than the photo's and was 8% longer.
  2. both heads as voxels (VS). Skin or hair is read on the carved surface from the head close-up that faces each
     point most; inside the face (brow line to chin) and under the jaw in front of the ears it is skin whatever the
     colour (eyes, brows, nostrils and shadows are dark too).
  3. the new head = the template's, plus what the carved head has beyond it under hair; never outside the carved
     head (so every outline stays the photo's). The neck joint keeps the carved cross-section.
     The middle of the face (the landmarks without the face's outline) stays the carved face with its relief:
     the features are this person's there; the template gives the sides, the ears, under the jaw and the neck.
  4. the carved head is kept as hull_head_carved.npz; hull_head.npz is replaced.
No frontal landmarks (no face found), or the fitted head comes out implausible: nothing is changed and it says so."""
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
SKIN_Y, SKIN_CR = 105, (135, 180)      # luma and red-difference of skin in the close-ups (YCrCb)
HAIR_VOTE = 120        # neighbours on the carved surface that vote on hair or skin (about 9 mm around a point)
CORE_BLEND = 0.012     # the carved middle of the face gives way to the template over this width (m)
BEHIND_EAR = 0.005     # from this far behind the ears' middle backward the carved head is kept whole (m)
NECK_KEEP = 0.006      # the carved cross-section is kept this far above the neck cut (m)
SMOOTH_MOVE = 0.004    # the smoothing moves a vertex this far at most (m); 99.9 % of them move under 2 mm (Gemini avatar_001, Release 0.7 photos)
SIDE_MAX = 0.012       # the line of the face from the side moves the template's face by this much at most (m)
SIDE_WIDE = 0.035      # ... whole on the middle line of the face, nothing this far to either side (m)
SIDE_DEEP = 0.045      # ... and only this far back from the tip of the nose (m)
SIDE_ENDS = 0.008      # ... fading in over this much at the chin and at the top of the forehead (m)
RIM_UP = 0.03          # an open edge this far above the neck cut at most is the neck's rim (m)
WIG_SLIDE = 0.08       # the model's head with its hair is slid front to back by this much at most to lie on the carved head's side outline (m)
WIG_MORE = 1.5         # the model's head with its hair may hold this many times the carved head's volume at most
WIG_KEPT = 0.8         # less of the model's hair's surface than this on the head kept: the hair came off it
SCALE_OK = (0.85, 1.2)                 # a fitted scale outside this is not a fit: keep the carved head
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

    The eight close-ups share one camera (headreg33), and the head is put front to back where the carved face is: along
    the middle of the face, the carved head is bounded by both side close-ups' outlines, so it follows the one whose
    face lies further back. The AI does not draw the two side close-ups with the face in one place (Gemini avatar_001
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
    with their own cameras: where both see it, their mean. The carved head's middle line is bounded by both outlines and
    so follows the one whose face lies further back, and it is carved with the shared camera, before any close-up is put
    on the head (ChatGPT avatar_001 v120: the side close-ups 6-7 mm too high, the line of the face then followed them
    and her nose stood 10 mm out of the side photos once they were put right)"""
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


def fit_template(V, faces, body, fd, px, carved, ycut, side=False, seen=None):
    """the template's head (vertices V, pipeline frame) onto the face whose landmarks are px (m, frontal x, y).
    side: the line of the face seen from the side (forehead, nose, lips, chin) is taken from the carved head too, or,
    given seen (heights -> how far the face stands out there, m), from the side close-ups themselves"""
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
    dz = float(np.nanmedian(profile(carved.vertices) - profile(t0)))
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
        # carved head knows: along the middle of the face its front is the outline of the two side close-ups. Gemini
        # avatar_001 v124: against that line the model's lips stood 7-8 mm too far out and its forehead 5 mm too far
        # in, so her nose stood 5 mm before her lips where the photos have 12-14 (the person: 「五官不夠立體」)
        ys = np.linspace(px[152, 1] - 0.004, px[:, 1].max() + 0.012, 70)
        gap = (seen(ys) if seen is not None else profile(carved.vertices)) - profile(t0)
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


def ears_out(T, carved, chin_y, brow_y):
    """the template's ears moved out to the photos' width, in place; {mm moved left, right}. Seen from the front the
    sides of the head between brow and upper lip end in the ears, and the carved head has their width. ChatGPT avatar_001
    Release 0.7: the model's ears drew in toward the lobe, 8-13 mm a side short, and the hair above hung past them
    (it read as hair too wide). Only outward, at most EAR_OUT, whole at the rim of the ear and nothing EAR_IN inside it"""
    V = np.asarray(T.vertices).copy(); C = np.asarray(carved.vertices); used = np.unique(T.faces)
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
    """hull_neck.npz (mh_fit's carved neck, which mh_build draws the body's neck onto) with the fused head's own outline
    at the cut instead, so that the head and the body meet in one line. True when written"""
    f = os.path.join(work, 'hull_neck.npz')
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


def fuse(work, photos, say=print, hair_fit=True):
    need = [os.path.join(work, f) for f in ('face_lm33.npy', 'mh_prep.npz', 'hull_head.npz', 'cams33.json')]
    if not all(os.path.exists(f) for f in need):
        say('headfuse: no frontal landmarks or no template here: the carved head is kept'); return None
    cams = json.load(open(need[3])); prep = np.load(need[1], allow_pickle=True)
    keep_ = os.path.join(work, 'hull_head_carved.npz')
    if not os.path.exists(keep_):
        shutil.copyfile(need[2], keep_)
    HH = np.load(keep_)
    gl = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]]; bl = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]
    ycut = float(HH['cut'])
    H = trimesh.Trimesh(gl(HH['v']), HH['f'], process=False)
    fd = np.load(os.path.join(HERE, '..', 'data', 'mh_face.npz'))
    lm = np.load(need[0]); c0 = cams['head_000deg']
    px = np.c_[(lm[:, 0] - c0['cu']) / c0['s'], (c0['cv'] - lm[:, 1]) / c0['s']]
    moved = {}
    if model_hair(work):
        # each face close-up is put on the template's head (up or down, then the sides front to back) before the line
        # of the face is taken from the side close-ups: their heights differ by up to 20 mm (ChatGPT avatar_001 v120)
        T0, h0 = fit_template(gl(prep['posed']), prep['faces'], prep['body'], fd, px, H, ycut)
        if T0 is not None and SCALE_OK[0] < h0['scale'] < SCALE_OK[1]:
            moved['closeup_heights_mm'] = register_heights(np.asarray(T0.vertices), cams, work, px, say)
            moved['side_cams_first_mm'] = register_sides(np.asarray(T0.vertices), cams, work, float(px[152, 1]), float(px[1, 1]), say)
    Ta, how = fit_template(gl(prep['posed']), prep['faces'], prep['body'], fd, px, H, ycut, side=side_line(work),
                           seen=seen_profile(cams, work, float(px[:, 0].mean())) if moved else None)
    if Ta is not None:
        how.update(moved)
    if Ta is None or not SCALE_OK[0] < how['scale'] < SCALE_OK[1]:
        say(f'headfuse: the template does not fit this face ({how}): the carved head is kept')
        shutil.copyfile(keep_, need[2]); return None
    lo = np.array([-0.135, ycut, -0.20]); hi = np.array([0.135, H.vertices[:, 1].max() + 0.012, 0.15])
    # a model that wears a hair: the head of the result is the model's own head with the model's own hair on it. The
    # person, 2026-12-03: 「改用模型的頭髮」; every photo is drawn on that model and measured against it. Until
    # 2026-12-04 the result's head was still carved from the eight close-ups, whose heads differ in size by up to 7.7 %
    # (Gemini avatar_001 v124), with the face pushed in by up to 19 mm: from the side her face was flat and her bun
    # was two or three lumps, on a figure whose model has a profile and one round bun
    wig = None
    if model_hair(work):
        try:
            sys.path.insert(0, os.path.join(HERE, '..'))
            import model_wear
            wv, wf = model_wear.on('hair', model_hair(work), np.asarray(Ta.vertices), fit=model_hair_fit(work) if hair_fit else None)
            wig = trimesh.Trimesh(wv, wf, process=False)
            how['ears_out_mm'] = ears_out(Ta, H, float(px[152, 1]), float(px[9, 1]))
            # front to back, the template's head was put where the carved face is (fit_template's dz), and that face
            # is pushed in. With its hair on, the model's head has an outline of its own from the side: it goes where
            # that outline lies best on the carved head's, which is what the side photos show (Gemini avatar_001
            # v124: without this the head sat behind the photos' and the side views lost 2-3 times the pixels)
            box = lambda: (np.minimum(lo, np.r_[wig.vertices[:, 0].min() - 0.012, lo[1], wig.vertices[:, 2].min() - WIG_SLIDE - 0.012]),
                           np.maximum(hi, wig.vertices.max(0) + [0.012, 0.012, WIG_SLIDE + 0.012]))
            lo_, hi_ = box(); n_ = np.ceil((hi_ - lo_) / VS).astype(int) + 1
            side_h = solid(H, lo_, n_).any(0); side_m = solid(trimesh.util.concatenate([Ta, wig]), lo_, n_).any(0)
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
        except Exception as error:                     # an asset that is not there: the carved hair, as before
            say(f'headfuse: the model\'s hair {model_hair(work)} could not be laid on the head ({error}): the carved hair is kept'); wig = None
    # the model's head and hair as they were laid on the product: gate 4 parts the product by them (part_compare.model_zones;
    # the person, 2026-12-05: 「不要再用顏色區分」「有輪廓圖」)
    np.savez_compressed(os.path.join(work, 'model_head.npz'), head_v=np.asarray(Ta.vertices, np.float32), head_f=np.asarray(Ta.faces, np.int32),
                        wig_v=np.asarray(wig.vertices if wig is not None else np.zeros((0, 3)), np.float32),
                        wig_f=np.asarray(wig.faces if wig is not None else np.zeros((0, 3)), np.int32), cut=np.float32(ycut))
    n = np.ceil((hi - lo) / VS).astype(int) + 1
    OH, OT = solid(H, lo, n), solid(Ta, lo, n)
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
    # hair or skin on the carved surface
    hp, hf = trimesh.sample.sample_surface(H, 300000, seed=2); hn = H.face_normals[hf]
    best = np.full(len(hp), -1.0); col = np.zeros((len(hp), 3)); seen = 0
    for a in range(0, 360, 45):
        name = f'head_{a:03d}deg'; im = photo(photos, name)
        if im is None or name not in cams:
            continue
        seen += 1
        im = cv2.GaussianBlur(im, (0, 0), 2)
        f_ = hn @ np.array([np.sin(np.radians(a)), 0, np.cos(np.radians(a))])
        uv = project(hp, cams[name])
        u = np.clip(uv[:, 0].round().astype(int), 0, im.shape[1] - 1); v = np.clip(uv[:, 1].round().astype(int), 0, im.shape[0] - 1)
        take = f_ > best; best[take] = f_[take]; col[take] = im[v[take], u[take]]
    if seen < 4:
        say(f'headfuse: only {seen} head close-ups to tell hair from skin: the carved head is kept')
        shutil.copyfile(keep_, need[2]); return None
    ycc = cv2.cvtColor(col.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2YCrCb).reshape(-1, 3)
    skin = (ycc[:, 0] > SKIN_Y) & (ycc[:, 1] > SKIN_CR[0]) & (ycc[:, 1] < SKIN_CR[1])
    brow_y = px[np.unique(np.r_[fd['brow_l'].ravel(), fd['brow_r'].ravel()]), 1].max()
    poly = cv2.convexHull((px[px[:, 1] < brow_y + 0.004] * 10000).astype(np.int32))
    inface = np.array([cv2.pointPolygonTest(poly, (float(q[0] * 10000), float(q[1] * 10000)), False) >= 0 for q in hp[:, :2]]) & (hn[:, 2] > 0.1)
    # where the ears are, front to back: the template's widest points at the height of the eyes (the whole head mesh's
    # widest points are at the base of the neck, which is what this took until 2.44.2)
    eye_y = px[np.unique(np.r_[fd['eye_l'].ravel(), fd['eye_r'].ravel()]), 1]
    band = Ta.vertices[(Ta.vertices[:, 1] > eye_y.min() - 0.03) & (Ta.vertices[:, 1] < eye_y.max() + 0.02)]
    side = np.abs(band[:, 0] - px[:, 0].mean())
    zear = float(np.median(band[side > 0.9 * side.max(), 2]))
    inface |= (hp[:, 1] < px[152, 1] + 0.015) & (hp[:, 2] > zear - 0.01)
    skin |= inface
    tr = cKDTree(hp)
    hair = ((~skin)[tr.query(hp, k=HAIR_VOTE)[1]].mean(1) > 0.5) & ~inface
    # the new head
    g = np.argwhere(OH & ~OT)
    hv = np.zeros(n, bool); hv[tuple(g[hair[tr.query(g * VS + lo)[1]]].T)] = True
    new = (OT & ndi.binary_dilation(OH, iterations=1)) | ndi.binary_opening(hv, iterations=1)
    # the middle of the face stays the carved one (with its relief): eyes, nose and mouth are measured against the
    # photos there, and the template's are another person's (Gemini v092 with the template's face everywhere: the nose
    # 7.5 mm flatter than the side photo, the eyes 8-9 mm off in the 3/4 close-up). The template gives what carving
    # cannot: the sides of the face, the ears, under the jaw, the neck
    oval = np.unique(fd['oval']); inner = np.setdiff1d(np.arange(len(px)), oval)
    core = cv2.convexHull((px[inner] * 10000).astype(np.int32))
    gx, gy = np.meshgrid(xs, ys, indexing='ij')
    dcore = np.array([cv2.pointPolygonTest(core, (float(a * 10000), float(b * 10000)), True) for a, b in zip(gx.ravel(), gy.ravel())]).reshape(gx.shape) / 10000
    wcore = np.clip(dcore / CORE_BLEND + 0.5, 0, 1)                    # 1 inside the core, 0 outside, over CORE_BLEND
    zs = np.arange(n[2]) * VS + lo[2]
    front = (zs > zear - 0.02)[None, None, :]                       # from 2 cm behind the ears' middle forward
    fh = ndi.gaussian_filter(OH.astype(np.float32), 0.8); ft = ndi.gaussian_filter(new.astype(np.float32), 0.8)
    mix = wcore[:, :, None] * fh + (1 - wcore[:, :, None]) * ft
    new = np.where(front, mix > 0.5, new)
    # behind the ears the carved head stays as well: the back and the sides of the neck and the backs of the ears are
    # convex, carving has them right, and the template's are thinner and flatter (Gemini v093-v097, the back close-up:
    # the photo's ears stand out and its neck is wider than the result's, the head 11% off against a limit of 9)
    new |= OH & (zs < zear - BEHIND_EAR)[None, None, :]
    if wig is not None:
        new = solid(trimesh.util.concatenate([Ta, wig]), lo, n) | OT
        new = ndi.binary_closing(np.pad(new, 3), iterations=2)[3:-3, 3:-3, 3:-3]         # between the scalp and the hair
        new = tunnel_filled(bridged(new, (zs < zear - BEHIND_EAR)[None, None, :]), (zs < zear - BEHIND_EAR)[None, None, :])
        new |= ears_solid(Ta, float(px[152, 1]), float(px[9, 1]), lo, n) | face_solid(Ta, px, lo, n)
        new = ndi.binary_fill_holes(ndi.binary_closing(np.pad(new, 3), iterations=1)[3:-3, 3:-3, 3:-3])
        new = mouth_filled(new, px, lo)
    low = ys < ycut + NECK_KEEP
    if wig is None:
        new[:, low, :] = OH[:, low, :]
    # with the model's hair on, the head is the model's down to the cut. The carved cross-section kept there is up to
    # 10 mm wider than the model's neck: a flange round her neck, seen as small bumps (ChatGPT avatar_001 Release 0.7);
    # the body's neck is drawn onto the model's instead (neck_ring)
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
    if wig is not None:                                              # the photos' outlines (head_outline)
        masks_ = head_outline.masks_of(work, cams)
        if len(masks_) >= 4:
            V0 = np.asarray(M.vertices).copy(); V1, a_, b_ = head_outline.head(V0, M.faces, cams, masks_, ycut, zear, float(px[152, 1]), float(px[9, 1]), float(px[10, 1])); V1 = head_outline.corners_back(V1, px, zear); M.vertices = V1
            mh = os.path.join(work, 'model_head.npz'); d_ = dict(np.load(mh))
            for k_ in ('head_v', 'wig_v'):
                if len(d_[k_]):
                    d_[k_] = head_outline.carried(d_[k_], V0, V1).astype(np.float32)
            np.savez_compressed(mh, **d_); how['outline_mm'] = [round(a_, 2), round(b_, 2)]
            say(f"headfuse: the head onto the close-ups' outlines: {a_:.1f} -> {b_:.1f} mm off on average, moved {1000 * np.linalg.norm(V1 - V0, axis=1).max():.0f} mm at most")
    litre = lambda o: float(o.sum() * VS ** 3 * 1000)
    how['ear_z_mm'] = round(1000 * zear, 1)
    how.update(carved_l=round(litre(OH), 2), template_l=round(litre(OT), 2), new_l=round(litre(new), 2),
               taken_off_l=round(litre(OH & ~new), 2), hair_share=round(float(hair.mean()), 2), vertices=len(M.vertices))
    how['hair'] = model_hair(work) if wig is not None else 'carved'
    if not 0.5 * litre(OH) < litre(new) <= (WIG_MORE if wig is not None else 1.02) * litre(OH) or len(M.vertices) < 2000:
        say(f'headfuse: the fused head is not plausible ({how}): the carved head is kept')
        shutil.copyfile(keep_, need[2]); return None
    np.savez(need[2], v=bl(np.asarray(M.vertices)), f=np.asarray(M.faces), cut=HH['cut'])
    if wig is not None:
        how['neck_ring'] = neck_ring(work, np.asarray(M.vertices), ycut)
        how['side_cams_mm'] = register_sides(np.asarray(M.vertices), cams, work, float(px[152, 1]), float(px[1, 1]), say)
    json.dump(how, open(os.path.join(work, 'headfuse.json'), 'w'), indent=1)
    if wig is not None:
        if how.get('side_line_mm'):
            say('headfuse: the line of the face from the side follows the side close-ups: ' + ', '.join(f'{k} {v:+.1f} mm' for k, v in how['side_line_mm'].items()))
        say(f'headfuse: the head is the model\'s, with the model\'s hair {how["hair"]}; slid {how["wig_slide_mm"]:+.1f} mm front to back '
            f'onto the carved head\'s side outline (overlap {how["wig_side_overlap_before"]:.3f} -> {how["wig_side_overlap"]:.3f})')
    say('headfuse: template head on the face: scale %.3f, shift mm %s, landmarks off %.1f mm before the warp; carved %.2f L -> %.2f L '
        '(%.2f L taken off; hair on %.0f%% of the carved surface); %d vertices' % (
            how['scale'], how['shift_mm'], how['landmarks_off_mm'], how['carved_l'], how['new_l'], how['taken_off_l'], 100 * how['hair_share'], how['vertices']))
    return how


if __name__ == '__main__':
    fuse(sys.argv[1], sys.argv[2])
