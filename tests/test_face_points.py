"""the named points of a face's outline, and the review that gates the model's lock"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import face_points as fpt


def _profile(s=4000.0, d=1.0):
    """a drawn profile, top -> bottom, in pixels at s px per metre: forehead, the hollow at the eye, nose, lips, chin, under
    the chin, the neck. protrusion in mm at heights in mm"""
    y = np.array([0, 20, 45, 75, 85, 92, 98, 104, 112, 124, 132, 133, 134, 150]); p = np.array([70, 78, 68, 100, 78, 84, 80, 83, 76, 80, 70, 40, 38, 36])
    s_ = s/1000.0; yy = np.arange(0, 150*s_)/s_; pp = np.interp(yy, y, p)             # a point every pixel down the line, as contour() gives
    k = np.ones(3)/3; pp = np.convolve(np.pad(pp, 1, mode='edge'), k, mode='valid')
    return np.c_[d*pp*s/1000.0, yy*s/1000.0]


def test_named_points_of_a_profile_are_found_in_order():
    for d in (1.0, -1.0):
        P = _profile(d=d); got = fpt.named(P, 4000.0, d, True)
        for name in ('forehead', 'eye-hollow', 'nose-tip', 'under-nose', 'upper-lip', 'lip-chin-hollow', 'chin-tip', 'chin-under', 'neck-turn'):
            assert name in got, (name, sorted(got))
        ys = [got[n][1] for n in ('forehead', 'eye-hollow', 'nose-tip', 'under-nose', 'upper-lip', 'lip-chin-hollow', 'chin-tip', 'chin-under', 'neck-turn')]
        assert ys == sorted(ys)
        assert abs(got['nose-tip'][1]/4 - 75) < 3 and abs(got['eye-hollow'][1]/4 - 45) < 4      # where they were drawn (mm)
        assert abs(got['nose-tip'][0]*d/4 - 100) < 3


def test_the_same_rule_gives_the_same_points_on_a_shifted_profile():
    a = fpt.named(_profile(), 4000.0, 1.0, True); P = _profile(); P[:, 0] += 7; P[:, 1] += 11; b = fpt.named(P, 4000.0, 1.0, True)
    assert set(a) == set(b)
    for n in a: assert abs(b[n][0] - a[n][0] - 7) < 1e-6 and abs(b[n][1] - a[n][1] - 11) < 1e-6


def test_three_quarter_view_has_brow_hollow_and_cheek():
    got = fpt.named(_profile(), 4000.0, 1.0, False)
    assert {'brow', 'eye-hollow', 'cheek', 'chin-under', 'neck-turn'} <= set(got)


def test_review_gates_the_lock(tmp_path):
    f = tmp_path / 'face_review.md'
    assert fpt.review_gaps(str(f)) == ['沒有 review 的檔']
    f.write_text('000：過，下顎貼著\n045：過\n090：過\n270：過\n315：過\n\n結論：過\n', encoding='utf-8')
    assert fpt.review_gaps(str(f)) == []
    f.write_text('000：不過，眉毛低 6 mm\n045：過\n090：過\n270：過\n315：過\n\n結論：不過\n', encoding='utf-8')
    assert fpt.review_gaps(str(f)) == ['000° 不過', '結論不是「過」']
    f.write_text('000：過\n045：過\n090：過\n\n結論：過\n', encoding='utf-8')
    assert fpt.review_gaps(str(f)) == ['270° 沒有寫過或不過', '315° 沒有寫過或不過']


def test_targets_laid_over_each_other_cancel_and_stay_within_one():
    import model_build as mb
    got = mb.add_targets({'chin/chin-height-incr': 0.5, 'nose/nose-trans-up': 0.3, 'head/head-oval': 0.2},
                         {'chin/chin-height-decr': 0.7, 'nose/nose-trans-up': 0.9, 'head/head-oval': 0.01, 'mouth/mouth-trans-forward': 0.01})
    assert got == {'chin/chin-height-decr': 0.2, 'nose/nose-trans-up': 1.0, 'head/head-oval': 0.21}
    assert mb.add_targets({'cheek/l-cheek-trans-up': 0.4}, {'cheek/l-cheek-trans-down': 0.4}) == {}


def test_an_order_with_a_face_hands_it_to_the_model():
    import next_step
    face = {'id': 'r1', 'targets': {'chin/chin-height-decr': 0.4}}
    m = next_step.figure_model({'model': {'cm': 165, 'hair': 'x'}, 'follow': True, 'face': face}, {'front_loop': {'model': 'abc'}})
    assert m['face'] == face and m['fitted'] == 'abc' and m['follow'] is True
    assert 'face' not in next_step.figure_model({'model': {'cm': 165}}, {})


def test_the_drawing_step_hands_the_orders_face_to_the_guides(tmp_path, monkeypatch):
    """2.66.0 handed an order's face only to the pasted sheet: Gemini avatar_001 v126 drew 8 photos on the old face"""
    import next_step, guides
    face = {'id': 'r1', 'targets': {'chin/chin-height-decr': 0.4}}
    monkeypatch.setattr(next_step, 'orders', lambda: {'gemini/avatar_001': {'model': {'cm': 165}, 'face': face}})
    seen = {}

    def make(photos, gdir, **kw):
        seen['model'] = kw.get('model')
        raise RuntimeError('stop here: only the model handed over is under test')
    monkeypatch.setattr(guides, 'make', make)
    ws = tmp_path / 'gemini' / 'avatar_001'; photos = ws / 'v001' / 'photos'; photos.mkdir(parents=True)
    next_step.draw_step(str(ws), 1, str(photos), 'next_step', stance=True, model={'cm': 165}, state={}, agent='Gemini', avatar='avatar_001')
    assert seen['model']['face'] == face and seen['model']['cm'] == 165
    seen.clear()
    monkeypatch.setattr(next_step, 'orders', lambda: {'gemini/avatar_001': {'model': {'cm': 165}}})
    next_step.draw_step(str(ws), 1, str(photos), 'next_step', stance=True, model={'cm': 165}, state={}, agent='Gemini', avatar='avatar_001')
    assert 'face' not in seen['model']


def test_a_tuned_face_is_kept_by_what_it_is_not_only_its_name():
    import model_build as mb
    a = {'id': 'r1', 'targets': {'chin/chin-height-decr': 0.4}}
    assert mb.face_key(a) == mb.face_key({'id': 'r1', 'targets': {'chin/chin-height-decr': 0.4}})
    assert mb.face_key(a) != mb.face_key({'id': 'r1', 'targets': {'chin/chin-height-decr': 0.5}})
    assert mb.face_key(a).startswith('r1_')
