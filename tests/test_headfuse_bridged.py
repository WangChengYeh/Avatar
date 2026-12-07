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


def test_a_tunnel_from_side_to_side_is_filled_and_a_head_without_one_is_left():
    """Gemini avatar_001 v200: between the bun and the nape, wider than bridged closes"""
    a = np.zeros((30, 50, 80), bool); a[:, 5:45, 5:70] = True; b = a.copy(); a[:, 15:35, 12:34] = False
    where = (np.arange(80) < 45)[None, None, :]
    assert headfuse.tunnel_filled(a, where)[:, 15:35, 12:34].all()
    assert (headfuse.tunnel_filled(b, where) == b).all()
    assert not headfuse.tunnel_filled(a, (np.arange(80) < 5)[None, None, :])[:, 15:35, 12:34].any()
