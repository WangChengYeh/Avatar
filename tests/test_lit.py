"""the lit GLB takes lamps on a smooth head; the body keeps its own normals (2.67.7)"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps'))
import glb_lit


def test_bumps_of_the_head_take_no_light():
    s = trimesh.creation.icosphere(subdivisions=5, radius=0.1); P = np.array(s.vertices); true = P / 0.1
    P = P + true * np.random.default_rng(0).normal(0, 3e-4, (len(P), 1))
    head = true[:, 1] > 0
    N, w = glb_lit.smooth_normals(P, np.array(s.faces), head)
    off = np.degrees(np.arccos(np.clip((N * true).sum(1), -1, 1)))
    assert off[true[:, 1] > .6].max() < 5 < off[true[:, 1] < -.6].max()
    assert w[true[:, 1] < -.6].max() < 1e-3
