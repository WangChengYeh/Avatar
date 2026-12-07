import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body3d', 'steps'))
import neck_line


def test_the_step_at_the_cut_is_gone_and_the_throat_is_left():
    """Gemini avatar_001 Release 0.11: a small step on both sides of the neck"""
    H, A = np.meshgrid(np.arange(-0.03, 0.04, 0.002), np.linspace(-np.pi, np.pi, 72, endpoint=False), indexing='ij')
    smooth = 0.047 - 0.25 * H; r = smooth + 0.002 * np.exp(-(H / 0.004) ** 2)
    P = np.stack([r * np.cos(A), r * np.sin(A), H + 1.37], -1).reshape(-1, 3)
    R = np.hypot(*neck_line.even(P, 1.37, np.zeros(2))[:, :2].T).reshape(H.shape); off = np.abs(R - smooth)
    side = np.sin(A[0]) > 0.1; front = np.sin(A[0]) < -0.6; cut = np.abs(H[:, 0]) < 0.003
    assert off[cut][:, side].max() < 0.0011 < 0.0015 < off[cut][:, front].max()
    assert np.allclose(R[np.abs(H[:, 0]) > 0.028], r[np.abs(H[:, 0]) > 0.028])
