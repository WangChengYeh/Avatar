import os, sys
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body3d')
sys.path[:0] = [ROOT, os.path.join(ROOT, 'steps')]
import headfuse


def test_a_slit_between_the_bun_and_the_head_is_filled_and_the_front_is_left():
    """Gemini avatar_001 Release 0.10: one could see through between the bun and the nape"""
    a = np.zeros((20, 30, 60), bool); a[:, 5:25, 5:20] = True; a[:, 5:25, 24:40] = True; a[:, 5:25, 44:55] = True
    where = (np.arange(60) < 30)[None, None, :]
    out = headfuse.bridged(a, where)
    # the slit but for its outermost rim, where a closing rounds off
    assert out[4:-4, 8:22, 20:24].all() and not out[:, :, 40:44].any() and not out[:, :, :5].any()
