import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps'))
import uv_alone


def test_a_face_under_another_moves_to_an_empty_spot():
    a = np.array([[0.1, 0.1], [0.2, 0.1], [0.1, 0.2]]); b = a + 0.4; uv = np.stack([a, b, a + 0.002])
    assert uv_alone.covered(uv).tolist() == [True, False, False]
    tri = np.concatenate([uv, np.zeros((3, 3, 1))], 2)
    out = uv_alone.spread(uv, tri, log=lambda *_: None)
    assert not uv_alone.covered(out).any()
    assert np.allclose(out[1:], uv[1:])                                 # the rest of the layout stays
    assert out.min() >= 0 and out.max() <= 1
    e = lambda t: sorted(np.linalg.norm(t - np.roll(t, 1, 0), axis=1))
    assert np.allclose(e(out[0]), e(uv[0]), atol=1e-6)                  # its own shape, the scale of the rest


def test_nothing_covered_changes_nothing():
    uv = np.array([[[0.1, 0.1], [0.2, 0.1], [0.1, 0.2]], [[0.5, 0.5], [0.6, 0.5], [0.5, 0.6]]])
    assert uv_alone.spread(uv, np.concatenate([uv, np.zeros((2, 3, 1))], 2)) is uv
