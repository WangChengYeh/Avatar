"""The dark dashes above the straps go, the strap stays; the hem leaves no line where it was (2.66.131)."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'body3d'), os.path.join(HERE, '..', 'body3d', 'steps')]
import garment_edges  # noqa: E402
import hems  # noqa: E402


def test_specks_go_and_the_strap_stays(monkeypatch):
    x, y = np.meshgrid(np.arange(-0.06, 0.06, 0.0007), np.arange(1.30, 1.40, 0.0007))
    X = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
    strap = X[:, 1] < 1.36
    C = np.where(strap[:, None], [130.0, 110, 160], [130.0, 160, 200])
    speck = (np.abs(X[:, 1] - 1.375) < 0.0012) & (np.abs(X[:, 0]) < 0.01)
    C[speck] = [60, 80, 110]
    monkeypatch.setattr(garment_edges, 'parts', lambda work, P: (P[:, 1] < 1.36).astype(np.uint8))
    out = C.copy()
    garment_edges.strap_specks('', X, out, np.zeros(len(X), np.int8), log=lambda *a: None)
    assert np.abs(out[speck] - [130, 160, 200]).max() < 3
    assert np.abs(out[strap & (X[:, 1] < 1.357)] - [130, 110, 160]).max() < 3


def test_the_moved_hem_leaves_no_line_and_takes_the_colour_beside_it():
    a, y = np.meshgrid(np.linspace(-np.pi, np.pi, 500, endpoint=False), np.arange(0.0, 0.45, 0.0008))
    a, y = a.ravel(), y.ravel()
    legs = [np.c_[sg * 0.1 + 0.04 * np.cos(a), y, 0.04 * np.sin(a)] for sg in (1, -1)]
    X = np.r_[np.concatenate(legs), [[0, 1.65, 0]]]
    a = np.r_[a, a, 0]
    edge = 0.133 + 0.008 * np.sign(np.sin(a))
    skin = np.array([130.0, 160, 200]) + 12 * np.cos(a)[:, None]         # one side of the leg lighter than the other
    cloth = np.array([60.0, 58, 57])
    t = np.clip((X[:, 1] - edge) / 0.004 + 0.5, 0, 1)[:, None]           # mixed where they meet
    C = t * cloth + (1 - t) * skin
    hems.even(X, C, log=lambda *q: None)
    k = (X[:, 1] < 0.4)
    above, below = k & (X[:, 1] > 0.138) & (X[:, 1] < 0.2), k & (X[:, 1] < 0.128) & (X[:, 1] > 0.06)
    assert np.abs(C[above] - cloth).max() < 8
    assert np.abs(C[below] - skin[below]).max() < 8
