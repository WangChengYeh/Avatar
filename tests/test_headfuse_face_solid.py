import os, sys
import numpy as np, trimesh
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body3d')
sys.path[:0] = [ROOT, os.path.join(ROOT, 'steps')]
import headfuse


def test_a_thin_lip_is_kept_and_nothing_outside_the_face_is_added():
    """Gemini avatar_001 v200: the lips of an open smile, thinner than a voxel, were gone from the side"""
    lip = trimesh.creation.box((0.04, 0.008, 0.0005)); lip.apply_translation((0, 1.50, 0.10))
    far = trimesh.creation.box((0.02, 0.01, 0.01)); far.apply_translation((0.09, 1.50, 0.10))
    px = np.zeros((468, 2)); px[168, 1] = 1.56; px[152, 1] = 1.44
    lo = np.array([-0.12, 1.40, -0.05]); n = np.array([100, 80, 80])
    out = headfuse.face_solid(trimesh.util.concatenate([lip, far]), px, lo, n)
    at = lambda p: tuple(np.round((np.array(p) - lo) / headfuse.VS).astype(int))
    assert out[at((0, 1.50, 0.10))] and out[at((0, 1.50, 0.09))] and not out[at((0, 1.50, 0.11))]
    assert not out[at((0.09, 1.50, 0.10))] and not out[at((0, 1.53, 0.09))]
