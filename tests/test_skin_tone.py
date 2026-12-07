"""skin_tone (2.66.107): the bake brings the skin below the chin to the lock's target, and leaves the face, the pink
top and the hair alone."""
import os, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import skin_tone  # noqa: E402

DARK_SKIN = (95, 120, 160)      # BGR, L* about 53
PINK_TOP = (140, 120, 190)
HAIR = (30, 45, 75)
TARGET = dict(L=70.3, a=8.5, b=15.2)


def texels(colour, y, n=4000):
    X = np.zeros((n, 3), np.float32); X[:, 1] = y
    return np.tile(np.array(colour, np.float32), (n, 1)), X


def test_skin_below_the_chin_reaches_the_target():
    c, X = texels(DARK_SKIN, 1.0)
    L0 = skin_tone.lab_of(c)[0, 0]
    assert L0 < 60
    r = skin_tone.match(c, X, 1.38, TARGET, log=lambda *_: None)
    lab = skin_tone.lab_of(c)
    assert r is not None
    assert abs(np.median(lab[:, 0]) - TARGET['L']) < 1.5
    assert abs(np.median(lab[:, 1]) - TARGET['a']) < 1.5 and abs(np.median(lab[:, 2]) - TARGET['b']) < 1.5


def test_face_top_and_hair_left_alone():
    skin, Xs = texels(DARK_SKIN, 1.0)
    face, Xf = texels(DARK_SKIN, 1.50, 500)
    top, Xt = texels(PINK_TOP, 1.1, 500)
    hair, Xh = texels(HAIR, 1.2, 500)
    c = np.concatenate([skin, face, top, hair]); X = np.concatenate([Xs, Xf, Xt, Xh])
    before = c.copy()
    skin_tone.match(c, X, 1.38, TARGET, log=lambda *_: None)
    n = len(skin)
    assert np.abs(c[n:] - before[n:]).max() < 1.0          # face above the ramp, the top, the hair: unchanged
    assert np.abs(c[:n] - before[:n]).max() > 10


def test_measure_leaves_out_the_top_of_the_picture():
    img = np.full((200, 100, 3), 255, np.uint8)
    img[:60] = (60, 90, 200)           # a light face up top, left out
    img[100:] = DARK_SKIN
    m = skin_tone.measure(img, below=0.33)
    assert m and abs(m['L'] - skin_tone.lab_of(np.array([DARK_SKIN], np.float32))[0, 0]) < 1.0


def test_a_warm_pink_strap_is_not_taken_for_skin():
    """Gemini avatar_001 Releases 0.9, 0.10: parts of the pink strap, warm in the light, were called skin texel by texel
    and lightened in patches"""
    rng = np.random.default_rng(1); n = 20000
    X = np.c_[rng.uniform(-.1, .1, n), rng.uniform(1.0, 1.2, n), np.zeros(n)].astype(np.float32)
    strap = np.abs(X[:, 0]) < 0.03
    c = np.where(strap[:, None], np.array([112, 112, 176], np.float32), np.array(DARK_SKIN, np.float32)) + rng.normal(0, 6, (n, 3)).astype(np.float32)
    before = c.copy()
    skin_tone.match(c, X, 1.38, TARGET, log=lambda *_: None, top=strap & (np.abs(X[:, 0]) < 0.02))
    d = np.abs(c - before).max(1)
    assert np.percentile(d[np.abs(X[:, 0]) < 0.02], 99) < 3 and np.median(d[np.abs(X[:, 0]) > 0.045]) > 20


def test_a_chin_close_to_the_neck_cut_is_left_alone():
    skin, Xs = texels(DARK_SKIN, 1.0); chin, Xc = texels(DARK_SKIN, 1.41, 500)
    c = np.concatenate([skin, chin]); X = np.concatenate([Xs, Xc]); before = c.copy()
    skin_tone.match(c, X, 1.38, TARGET, log=lambda *_: None, chin=1.41)
    assert np.abs(c[len(skin):] - before[len(skin):]).max() < 1.0


def test_the_face_is_lifted_to_the_target_and_hair_is_left():
    import numpy as np, skin_tone as st
    n = 20000; r = np.random.default_rng(1)
    X = np.c_[r.uniform(-.06, .06, n), r.uniform(1.46, 1.64, n), r.uniform(0.08, 0.083, n)]
    c = np.tile(st.bgr_of(np.array([[63.0, 7.5, 14]])), (n, 1)).astype(np.float32); hair = X[:, 1] > 1.58
    c[hair] = (30, 40, 60); strand = hair & (r.random(n) < 0.1); c[strand] = (100, 125, 150); before = c.copy()
    st.match_face(c, X, 1.38, dict(L=71, a=8.4, b=16), chin=1.44)
    L, a, b = np.median(st.lab_of(c[X[:, 1] < 1.56]), 0)
    assert abs(L - 71) < 1 and abs(b - 16) < 0.5
    assert np.abs(c - before)[X[:, 1] > 1.60].max() < 1
