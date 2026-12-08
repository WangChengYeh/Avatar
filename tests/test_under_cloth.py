"""the model's chest is smooth, as under clothes (2.67.2)"""
import ast
import os

import numpy as np

SRC = os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps', 'mh_fit.py')


def steps():
    src = open(SRC, encoding='utf-8').read(); ns = {'np': np}                # mh_fit runs a whole fit when imported
    for n in ast.parse(src).body:
        if isinstance(n, ast.FunctionDef) and n.name in ('soft', 'under_cloth'):
            exec(ast.get_source_segment(src, n), ns)
    return ns['under_cloth']


def test_a_bump_goes_and_the_roundness_stays():
    g = np.arange(-0.06, 0.0601, 0.003); a, b = (q.ravel() for q in np.meshgrid(g, g))
    round_ = 0.1 - 4 * (a * a + b * b); r = np.hypot(a, b); X = np.c_[a, 1.2 + b, round_ + 0.006 * (r < 0.007)]
    Y = steps()(X, [np.flatnonzero(r < 0.007)])
    assert np.abs(Y[:, 2] - round_).max() < 0.002 and (Y[r > 0.035] == X[r > 0.035]).all()


def test_a_body_without_those_vertices_is_left_alone():
    X = np.random.default_rng(0).normal(size=(50, 3))
    assert (steps()(X, [np.array([-1, 3, 4])]) == X).all()
