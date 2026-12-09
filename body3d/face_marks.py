"""the 468 face landmarks as fixed points on the model's skin (data/mh_face.npz: a triangle and weights each), put right.

They were found by MediaPipe on a grey picture of the model and kept where a line from the front meets the skin. Two faults
(2026-12-09, the person: 「眼睛的調整在哪裡」):
- the model's skin has no eyeballs and its mouth is open: 19 of the 32 points of the eyelids fell through onto the back of
  the sockets, 30 mm behind the lids, and points of the inner lips onto the throat. No slider moved them, and the warp that
  puts the model's face on her photo (headfuse.fit_template) bent the sockets and not the lids
- MediaPipe saw the grey face turned: brows 1.9 mm, eyes 1.4, the mouth 0 mm to one side of a model that is symmetric
Here each point is averaged with its mirror, and one that fell through is the skin nearest the opening.
usage: python body3d/face_marks.py [OUT.npz]     (puts data/mh_face.npz right, on data/mh_template.npz. Done once, 2026-12-09)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
import numpy as np

# MediaPipe's rings of the two eyes, from the outer corner over the upper lid; the same place in both is the same point mirrored
EYES = [[33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7],
        [263, 466, 388, 387, 386, 385, 384, 398, 362, 382, 381, 380, 374, 373, 390, 249]]
MIDDLE = [0, 1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 94, 151, 152, 164, 168, 175, 195, 197, 199, 200]
FRONT = 0.045          # m from the middle: the face that looks to the front; beyond it turns away and the depth is kept
FELL = 0.012           # m behind the skin within AROUND: an opening, not the skin
AROUND = 0.006


def mirrors():
    """each landmark's mirror. MediaPipe numbers one half of the face, then the other in the same order"""
    side = np.setdiff1d(np.arange(468), MIDDLE); half = len(side) // 2; m = np.arange(468); m[side[:half]] = side[half:]; m[side[half:]] = side[:half]
    return m


def at(V, fd):
    return (V[fd['tri']] * fd['w'][..., None]).sum(1)


class Front:
    """the skin as seen from the front: hit(x, y) is (triangle, weights, depth) of the first skin met there, or None"""

    def __init__(self, T):
        self.T = T; self.lo, self.hi = T[:, :, :2].min(1), T[:, :, :2].max(1)

    def hit(self, xy):
        k = np.flatnonzero((self.lo <= xy + 1e-9).all(1) & (self.hi >= xy - 1e-9).all(1)); t = self.T[k]; a, b, c = t[:, 0], t[:, 1], t[:, 2]
        d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        with np.errstate(all='ignore'):
            v = ((xy[0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (xy[1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / d
            w = ((b[:, 0] - a[:, 0]) * (xy[1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (xy[0] - a[:, 0])) / d
        ok = np.flatnonzero((v >= -1e-7) & (w >= -1e-7) & (v + w <= 1 + 1e-7) & (np.abs(d) > 1e-14))
        if not len(ok):
            return None
        W = np.c_[1 - v[ok] - w[ok], v[ok], w[ok]]; z = (W * t[ok][:, :, 2]).sum(1); i = int(z.argmax())
        return int(k[ok[i]]), W[i], float(z[i])

    def skin(self, xy):
        """hit, or where an opening is, the skin nearest it"""
        turn = [np.array([np.cos(t), np.sin(t)]) for t in np.linspace(0, 2 * np.pi, 48, endpoint=False)]
        near = [self.hit(xy + r * t) for r in (AROUND / 2, AROUND) for t in turn[::4]]; near = [h[2] for h in near if h is not None]
        if not near:
            return self.hit(xy)
        floor = max(near) - FELL
        for r in np.arange(0, AROUND + 1e-9, .0002):
            for t in turn if r else turn[:1]:
                h = self.hit(xy + r * t)
                if h is not None and h[2] > floor: return h
        return None


def nearest(T, p):
    """(triangle, weights) of the skin's point nearest p"""
    from trimesh import triangles as tr
    q = tr.closest_point(T, np.broadcast_to(p, (len(T), 3))); k = int(np.argmin(((q - p) ** 2).sum(1)))
    return k, tr.points_to_barycentric(T[k:k + 1], q[k:k + 1])[0]


def right(V, F, fd):
    """(tri, w) of the 468 points on the symmetric skin V, F"""
    L = at(V, fd); m = mirrors(); S = (L + L[m] * [-1, 1, 1]) / 2; mid = V[F].mean(1)
    F = F[(mid[:, 1] > L[:, 1].min() - .05) & (mid[:, 1] < L[:, 1].max() + .05) & (np.abs(mid[:, 0]) < .12)]; T = V[F]; seen = Front(T); tri, w = np.array(fd['tri']), np.array(fd['w'], float)
    for i in range(468):
        if m[i] < i:
            continue                                                   # the first of a pair, then its mirror
        h = seen.skin(S[i, :2]) if abs(S[i, 0]) < FRONT else nearest(T, S[i])
        if h is None:
            raise RuntimeError(f'face_marks: no skin near landmark {i}')
        k, w[i] = h[0], h[1]; tri[i] = F[k]
        if m[i] != i:
            k, w[m[i]] = nearest(T, (V[tri[i]] * w[i][:, None]).sum(0) * [-1, 1, 1]); tri[m[i]] = F[k]
    return tri, w


if __name__ == '__main__':
    sys.path.insert(0, HERE); import shape_guide
    d = np.load(os.path.join(HERE, 'data', 'mh_template.npz')); p = d['posed'].astype(float); src = os.path.join(HERE, 'data', 'mh_face.npz'); fd = dict(np.load(src))
    V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]; tri, w = right(V, shape_guide.template_faces(d), fd); old = at(V, fd)
    new = at(V, dict(tri=tri, w=w)); move = 1000 * np.linalg.norm(new - old, axis=1)
    print(f'moved: median {np.median(move):.1f} mm, most {move.max():.1f} mm; lids now at depth {1000 * new[np.ravel(EYES), 2].min():.0f}-{1000 * new[np.ravel(EYES), 2].max():.0f} mm')
    np.savez_compressed(sys.argv[1] if len(sys.argv) > 1 else src, **dict(fd, tri=tri.astype(fd['tri'].dtype), w=w.astype(fd['w'].dtype)))
