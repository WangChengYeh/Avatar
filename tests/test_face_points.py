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


def test_the_models_face_edge_is_where_mediapipe_sees_it_not_its_fixed_points():
    """the person, 2026-12-05: 「成品臉寬4%，眼睛的比例就會比較小」. The fit compared the photo's oval (MediaPipe, on the edge
    where her face turns away) with fixed points on the model's mesh. They were found on the template, where they lie on
    its edge; after the face was fitted (r1: fuller cheeks) the visible edge lay 2.7 mm a side outside them, and the
    model came out 2.2 mm a side wider than her while the fit read it 0.7 mm narrower. The front drawing sees the width
    the fixed points miss: a face made 4 % wider with its fixed points left where they were is found that much wider"""
    import pytest
    pytest.importorskip('mediapipe')
    here = os.path.join(os.path.dirname(__file__), '..', 'body3d', 'data')
    T = np.load(os.path.join(here, 'mh_template.npz')); fd = np.load(os.path.join(here, 'mh_face.npz'))
    V = T['posed']; W = np.c_[V[:, 0], V[:, 2], -V[:, 1]]                   # x across, y up, z toward the camera
    Lm = (W[fd['tri']] * fd['w'][..., None]).sum(1); OV = np.unique(fd['oval'])
    mid = (Lm[33, 0] + Lm[263, 0]) / 2; sd = OV[np.abs(Lm[OV, 0] - mid) > 0.035]
    side = np.sign(Lm[sd, 0] - mid)
    d0 = fpt.seen_oval(W, T['faces'], T['body'], Lm, OV)
    wide = W.copy(); wide[:, 0] = mid + 1.04 * (W[:, 0] - mid)
    d1 = fpt.seen_oval(wide, T['faces'], T['body'], Lm, OV)                  # the same fixed points: they did not follow
    grew = 1000 * (d1[sd, 0] - d0[sd, 0]) * side
    assert d0.any() and np.median(grew[side < 0]) > 1.5 and np.median(grew[side > 0]) > 1.5      # about 2.8 mm a side
    rest = np.setdiff1d(np.arange(len(Lm)), sd)
    assert not d1[rest].any() and not d1[:, 1].any()                         # nothing else moves, and never up or down
    src = open(os.path.join(os.path.dirname(__file__), '..', 'body3d', 'model_face.py'), encoding='utf-8').read()
    assert 'Lm[:,:2] + OVB - px' in src and 'OVB[:] = seen_oval(' in src       # the fit's front term uses it, every round
    fuse = open(os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps', 'headfuse.py'), encoding='utf-8').read()
    assert 'EDGE_SEEN = True' in fuse and 'face_points.seen_oval(V, faces, body, Tl' in fuse    # and the rebuild's warp of the head
    left = d1[sd][side < 0, 0]; right = d1[sd][side > 0, 0]
    assert np.ptp(left) == 0 and np.ptp(right) == 0 and abs(left[0] + right[0]) < 1e-9   # one value, out on both sides alike: the face does not slide


def test_the_face_fit_has_her_ears():
    """the person, 2026-12-05: 「模型的耳朵沒有調整？」. The fit has the ears' sliders (size, height, place, turn, how far
    they stand out, the lobe), with a term that sees them: their outline against the background in the front close-up,
    from the eyes down to under the nose. The cap stays (decision 24 A: lifted, the face aged)"""
    src = open(os.path.join(os.path.dirname(__file__), '..', 'body3d', 'model_face.py'), encoding='utf-8').read()
    import face_sliders
    for k in ('ear-scale', 'ear-v', 'ear-y', 'ear-z', 'ear-rot', 'ear-wing', 'ear-lobe'):
        assert face_sliders.S[k][0].startswith('ears/')
    assert 'def ears(W)' in src and '[EW*np.clip(ears(W), -20, 20)]' in src and "ears front" in src
    assert "CAP = float(os.environ.get('FACE_CAP', 0.8))" in src


def _side_picture(d):
    """a drawn side close-up (2250 px per metre, 1 mm = 2.25 px), the face looking toward d: skin, the eye's dark, the lips'
    red, the brow, with the back ends of each at known places"""
    import cv2
    H = W = 600; img = np.full((H, W, 3), 255, np.uint8); mask = np.zeros((H, W), bool)
    x0 = 400 if d > 0 else 200; back = -int(d)                                 # the profile line, and the way to the back of the head
    xs = sorted((x0, x0 + back*300)); mask[100:560, xs[0]:xs[1]] = True; img[mask] = (170, 190, 225)   # skin (BGR)
    def bar(y, a_mm, b_mm, h, colour):
        xa, xb = sorted((int(x0 + back*a_mm*2.25), int(x0 + back*b_mm*2.25))); img[y - h:y + h, xa:xb] = colour
    bar(210, 6, 30, 3, (40, 40, 60))        # the brow, 18 mm over the hollow: tail 30 mm back
    bar(262, 12, 34, 4, (20, 20, 30))       # the eye: tail 34 mm back
    bar(400, 2, 24, 5, (80, 60, 200))       # the lips: corner 24 mm back
    pts = {'forehead': (x0, 180.0), 'eye-hollow': (x0, 250.0), 'under-nose': (x0, 350.0), 'mouth': (x0, 400.0), 'upper-lip': (x0, 390.0)}
    return img, mask, pts


def test_inner_side_finds_the_eye_tail_the_mouth_corner_and_the_brow_tail():
    for d in (1.0, -1.0):
        img, mask, pts = _side_picture(d); got = fpt.inner_side(img, mask, d, pts, 2250.0)
        x0 = 400 if d > 0 else 200
        for name, mm, y in (('eye-tail', 34, 262), ('mouth-corner', 24, 400), ('brow-tail', 30, 210)):
            assert name in got, (d, name, got)
            assert abs((x0 - got[name][0])*d/2.25 - mm) < 3, (d, name, got[name])
            assert abs(got[name][1] - y) < 8, (d, name, got[name])
