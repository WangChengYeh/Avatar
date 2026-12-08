"""ChatGPT avatar_001 Release 0.7's defects (2.66.115)"""
import os, sys
import numpy as np
import trimesh
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body3d')
sys.path[:0] = [ROOT, os.path.join(ROOT, 'steps')]
import garment_edges as ge
import headfuse as hf


def patch():
    """a sheet of skin with a pink top below y = 1.0 in the middle of it, and the model's own labels"""
    x, y = np.meshgrid(np.arange(-.15, .15, .001), np.arange(.9, 1.1, .001))
    X = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]; lab = ((X[:, 1] < 1.0) & (np.abs(X[:, 0]) < .08)).astype(np.uint8)
    skin, pink = np.array([150., 190, 225]), np.array([120., 100, 180])
    return X, lab, np.where(lab[:, None] == 1, pink, skin).astype(np.float32), skin, pink


def test_a_tooth_torn_in_the_top_is_mended(monkeypatch):
    X, lab, want, skin, pink = patch(); monkeypatch.setattr(ge, 'parts', lambda work, P: lab)
    C = want.copy(); conf = np.ones(len(X), np.float32)
    tooth = (np.abs(X[:, 0]) < .003) & (X[:, 1] > .994) & (X[:, 1] < 1.0)
    C[tooth] = skin; conf[tooth] = .05                      # a tooth of skin no photo saw well
    assert ge.clean('', X, C, np.zeros(len(X), int), conf, log=lambda *_: None) > 0
    deep = tooth & (X[:, 1] < .997)
    assert np.abs(C[deep] - pink).mean() < np.abs(C[deep] - skin).mean()
    far = (np.abs(X[:, 1] - 1.0) > .03) & (np.abs(X[:, 0]) < .05)
    assert np.abs(C[far] - want[far]).max() < 3             # nothing away from the edge


def test_a_top_the_colour_of_skin_is_left(monkeypatch):
    X, lab, want, skin, _ = patch(); monkeypatch.setattr(ge, 'parts', lambda work, P: lab)
    C = np.tile(skin, (len(X), 1)).astype(np.float32); before = C.copy()
    assert ge.clean('', X, C, np.zeros(len(X), int), np.ones(len(X)), log=lambda *_: None) == 0
    assert (C == before).all()


def test_a_thin_ear_is_kept_and_the_cheek_is_not():
    head = trimesh.creation.icosphere(4, .075); head.vertices += (0, 1.5, 0)
    ear = trimesh.creation.box((.016, .05, .003)); L, R = ear.copy(), ear.copy()
    L.vertices += (-.082, 1.5, 0); R.vertices += (.082, 1.5, 0)
    lo = np.array([-.12, 1.35, -.12]); n = (97, 121, 97)
    out = hf.ears_solid(trimesh.util.concatenate([head, L, R]), 1.43, 1.53, lo, n)
    at = lambda p: out[tuple(np.round((np.array(p) - lo) / hf.VS).astype(int))]
    assert at((.085, 1.5, 0)) and at((-.085, 1.5, 0)) and not at((0, 1.5, .075))


def test_the_neck_takes_the_heads_outline_at_the_cut(tmp_path):
    f = tmp_path / 'model_neck.npz'
    np.savez(f, neck_y=np.array([1.3, 1.35]), neck_r=np.full((2, 36), .09), neck_c=np.zeros((2, 2)))
    a = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    V = np.c_[.01 + .05 * np.cos(a), np.full(720, 1.35), .05 * np.sin(a)]
    assert hf.neck_ring(str(tmp_path), V, 1.35)
    d = np.load(f); assert np.allclose(d['neck_r'], .05, atol=.002) and np.allclose(d['neck_c'][0], (.01, 0), atol=.001)
    assert not hf.neck_ring(str(tmp_path / 'none'), V, 1.35)
