import os, sys
import numpy as np, trimesh
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body3d', 'steps'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'steps'))
import headfuse


def test_rim_eased_moves_only_what_is_weighted_and_within_its_limit():
    M = trimesh.creation.icosphere(subdivisions=4, radius=0.1); V0 = np.asarray(M.vertices).copy()
    bump = V0[:, 1] > 0.05; V0[bump] *= 1.05; M.vertices = V0
    w = (np.abs(V0[:, 1] - 0.05) < 0.016).astype(float)
    headfuse.rim_eased(M, w); far = np.linalg.norm(np.asarray(M.vertices) - V0, axis=1)
    assert far[w == 0].max() == 0 and 0.0005 < far.max() <= headfuse.RIM_MOST + 1e-9


def test_rim_eased_without_a_rim_changes_nothing():
    M = trimesh.creation.icosphere(subdivisions=2, radius=0.1); V0 = np.asarray(M.vertices).copy()
    assert headfuse.rim_eased(M, np.zeros(len(V0))) == 0 and np.array_equal(M.vertices, V0)
