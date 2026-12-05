"""the light every model picture is drawn under, and the grey picture MediaPipe reads the model's face edge from
(face_points.seen_oval): even all-round soft light fixed to the room (docs/Workflow-and-Validation.md, 光線). Its own
module so that the face code does not import the guides (shape_guide imports part_compare, gate 4's code: a change
there reran every reconstruction from the uv step, run_all.STEP_SCRIPTS)"""
import cv2
import numpy as np

LIGHTS = 160           # the directions the light comes from, all round and above and below, fixed to the room
LIGHT_GRID = 640       # cells across each light's depth map (the figure is 1 tall: 2.3 mm a cell)
LIGHT_BIAS = 0.008     # a point this far behind the nearest surface still counts as lit (of her height)
SHADE = (0.56, 0.30)   # the darkest place, and how much lighter the open surface is (times the colour)
_LIGHT = {}


def all_round_light(V, F, n, body):
    """the shade of every triangle under light that comes from everywhere and is fixed to the room, not to the camera:
    how much of the lights around a point reach it. Open surface is all one grey; what is hidden from most of them is
    darker (under the chin, the armpit, between the legs, between the fingers, the eye sockets) - from whichever
    camera it is seen, so the 33 model pictures agree. The user, 2026-12-02: "是不是應該多光源？", "上方來的柔光，
    會不會下面變暗了？" (light from above: faces turned up 0.94, level 0.79, down 0.65), "是不是光要弱一點，看的清楚？"
    (middle grey: the edge against the white ground and the features stay clear).
    Until 1.9.0 the light came from the camera's upper right (0.30 r + 0.45 u + 0.84 f): the right half of every model
    picture 5-22% brighter than the left, front and back alike, and an image tool that draws on the picture took the
    light with it. Gemini avatar_001: the right side of all eight level photos 9-14% brighter, the surface two
    neighbouring photos share 13 / 255 brighter in the first, all the way round (check_turnaround 光線跟著相機轉).
    V: the figure 1 tall, standing on y = 0. The answer is kept: every guide of a set asks for the same figure"""
    import scipy.sparse as sp
    key = (len(V), len(F), round(float(np.abs(V[body]).sum()), 6))
    if key in _LIGHT:
        return _LIGHT[key]
    N = len(V); tri = V[F]; cen = tri.mean(1)
    fn = n * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1, keepdims=True)
    vn = np.zeros((N, 3))
    for k in range(3):
        np.add.at(vn, F[:, k], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    i = np.r_[F[:, 0], F[:, 1], F[:, 2], F[:, 1], F[:, 2], F[:, 0]]; j = np.r_[F[:, 1], F[:, 2], F[:, 0], F[:, 0], F[:, 1], F[:, 2]]
    A = sp.csr_matrix((np.ones(len(i)), (i, j)), shape=(N, N)); A.data[:] = 1
    W = sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    half = np.random.default_rng(0).normal(size=(LIGHTS // 2, 3)); half /= np.linalg.norm(half, axis=1, keepdims=True)
    dirs = np.r_[half, half * [-1, 1, 1]]              # every light has its mirror: neither side of her is the brighter
    pts = np.r_[V[body], cen]; G = LIGHT_GRID; num = np.zeros(N); den = np.zeros(N)
    for dv in dirs:
        a1 = np.cross(dv, [0, 1, 0] if abs(dv[1]) < 0.9 else [1, 0, 0]); a1 /= np.linalg.norm(a1); a2 = np.cross(dv, a1)
        cell = lambda Q: (np.clip(((Q @ a2) + 0.75) / 1.5 * G, 0, G - 1).astype(int), np.clip(((Q @ a1) + 0.75) / 1.5 * G, 0, G - 1).astype(int))
        zb = np.full((G, G), -9.0, np.float32); np.maximum.at(zb, cell(pts), (pts @ dv).astype(np.float32))
        zb = cv2.dilate(zb, np.ones((3, 3), np.uint8)); cosv = np.clip(vn @ dv, 0, None)
        num += cosv * ((V @ dv) >= zb[cell(V)] - LIGHT_BIAS); den += cosv
    lit = num / np.maximum(den, 1e-9)
    for _ in range(24):
        lit = 0.5 * lit + 0.5 * (W @ lit)
    lo, hi = np.percentile(lit[body], 0.3), np.percentile(lit[body], 90); lit = np.clip((lit - lo) / (hi - lo), 0, 1) ** 0.55
    shade = SHADE[0] + SHADE[1] * lit
    P = V.copy()                                       # the small things as well: eyes, nose, mouth, fingers
    for _ in range(6):
        P = 0.5 * P + 0.5 * (W @ P)
    c = np.einsum('ij,ij->i', P - V, vn); c /= max(np.percentile(np.abs(c[body]), 97), 1e-9)
    shade = np.clip(shade - 0.04 * np.clip(c, -0.8, 1.0), 0.48, 0.95)
    _LIGHT.clear(); _LIGHT[key] = shade[F].mean(1)
    return _LIGHT[key]
