import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(__file__), '..', 'body3d', d) for d in ('steps', '')]
import cv2, head_data as H, model_build as M


def test_the_head_page_counts_every_figure(tmp_path):
    face = {a: dict(points=[['鼻尖', 1.0], ['嘴角', 4.0], ['眉尾', 5.1], ['下巴', None]], outline={'嘴': 2.0}, turn=None if not a else -3.7) for a in (0, 45)}
    assert H.tally(face) == (dict(PASS=4, WARN=2, FAIL=2), 2)
    f = str(tmp_path / 'p.jpg'); H.page(face, {a: (1.5 + a / 90, 8.0) for a in H.NAMES}, '頭', f); assert cv2.imread(f).shape[1] == H.W
    H.page({}, {0: (1.0, 2.0)}, '頭', f)


def test_the_same_volume_is_a_letter_less_a_band_up():
    assert [M.cup_of(640, u) for u in (64, 70, 79)] == ['65F', '70E', '80C'] and M.cup_of(100, 80) == '80AA'
