import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'body3d'))
import hair_tune as h


def test_the_parameters_are_read_and_written_where_model_wear_keeps_them():
    f = {'scale': 1.05, 'shift_mm': [0, -9, 4.5], 'bun_mm': [0, -7.5, 0], 'bun_scale': 0.8}
    assert h.get(f, 'shift_y') == -9 and h.get(f, 'bun_z') == 0 and h.get({}, 'scale') == 1.0
    g = h.put(h.put(f, 'bun_y', -20), 'scale', 1.1)
    assert g['bun_mm'] == [0, -20, 0] and g['scale'] == 1.1 and f['bun_mm'] == [0, -7.5, 0]


def test_the_hair_is_moved_onto_the_photos_head(monkeypatch):
    """decision 33 A (2026-12-06): the hair's height is found from the photos (a fake model: a disc whose top moves
    with shift_y)"""
    import guides
    H = 400
    def disc(cy):
        yy, xx = np.mgrid[:H, :H]; m = (yy - cy) ** 2 + (xx - 200) ** 2 < 40 ** 2
        m[cy:350, 170:230] = True                       # a neck and a body below
        return m
    class P:
        def mask(self, n): return disc(100)
        def has(self, n): return True
    monkeypatch.setattr(guides, 'front_lines', lambda m: dict(top=60, floor=380, cx=200, s=320))
    render = lambda a, fit, shape: disc(int(110 + h.get(fit, 'shift_y')))
    fit, after, before = h.fit(P(), (0, 180), ('shift_y',), {'shift_mm': [0, 0, 0]}, render=render, rounds=6)
    assert after > before and abs(h.get(fit, 'shift_y') + 10) <= 2


def test_tuned_hair_does_not_make_the_photos_it_was_tuned_to_stale():
    """ChatGPT avatar_001 v160, 2026-12-06: right after the hair was tuned to the back photo, the released back photo was
    sent back as 「前面的照片改了」. The fingerprint is the model with the order's hair; a record with the tuned one counts"""
    import guides
    class P:
        def has(self, n): return n == guides.FULL[180]
        def digest(self, n): return 'b'
    deps = {guides.FULL[180]: {'self': 'b', 'refs': {}, 'model': 'k_tuned'}}
    assert guides.FULL[180] not in guides.stale_photos(P(), deps, 'k_base', True, None, also={'k_base', 'k_tuned'})
    assert guides.FULL[180] in guides.stale_photos(P(), deps, 'k_other', True, None, also={'k_other'})


def test_the_width_is_tuned_apart_from_the_height():
    """ChatGPT avatar_001 v173, 2026-12-07 「頭髮有對嗎？」: scaled as one, the hair grown to her height stood out over the
    temples and the ears. scale_x is the width; scale the height and depth"""
    f = h.put({'scale': 1.0875}, 'scale_x', 1.0)
    assert f['scale'] == [1.0, 1.0875, 1.0875] and h.get(f, 'scale') == 1.0875 and h.get(f, 'scale_x') == 1.0
    f = h.put(f, 'scale', 1.05)
    assert f['scale'] == [1.0, 1.05, 1.05]
    assert h.put({'scale': 1.1}, 'scale', 1.0) == {'scale': 1.0}
    assert 'bun_y' not in h.STAGES['heads'][1] and 'bun_scale' not in h.STAGES['heads'][1]


def test_a_moved_bun_takes_the_hair_under_it_along():
    """ChatGPT avatar_001 v173: the bun (hair farther than 25 mm off the skin) was moved 13.5 mm down while the hair
    nearer the skin stayed, and its edge hung below it as a tail. With bun_soft_mm the move fades in with the distance"""
    import model_wear as mw
    V = np.c_[np.zeros(50), np.linspace(1.4, 1.7, 50), np.zeros(50)]               # a line of skin
    v = np.array([[0, 1.6, 0.040], [0, 1.6, 0.030], [0, 1.6, 0.020], [0, 1.6, 0.012]])  # a bun and the hair under it
    fit = {'bun_mm': [0, -10, 0]}
    hard = mw.adjust(v, V, fit); soft = mw.adjust(v, V, dict(fit, bun_soft_mm=[0, 25], bun_near_mm=60))
    assert np.allclose(hard[2:, 1], 1.6) and np.allclose(hard[:2, 1], 1.59)          # cut at 25 mm: the hair under it stays
    assert np.allclose(soft[:2, 1], 1.59) and 1.59 < soft[2, 1] < 1.6 and soft[3, 1] < 1.6 and soft[3, 1] > soft[2, 1]
