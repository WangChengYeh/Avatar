"""the register of checks and comparison pictures (docs/Acceptance.md) and the two pictures of the face"""
import os, sys
import numpy as np
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'body3d'))
import acceptance, face_sheet, run_all


def test_the_page_is_the_register():
    doc = open(os.path.join(ROOT, 'docs', 'Acceptance.md'), encoding='utf-8').read(); assert doc == acceptance.page()
    for f in ('face_sheet.py', 'photo_angle.py', 'acceptance.py'): assert f in run_all.CONTROL_FILES
    for p in acceptance.PICTURES: assert os.path.exists(os.path.join(ROOT, 'body3d', p[1].split('.py')[0] + '.py'))


def test_a_run_is_held_against_it():
    log = '\n$ a\n[PASS] 光線跟著相機轉: x\n[WARN] 新的檢查: y\n總結: 0 個 FAIL'; wrong, bad = acceptance.audit(log)
    assert any('跑了 1 關' in w for w in wrong) and any('沒有登記的檢查「新的檢查」' in w for w in wrong)
    assert any('17 張照片齊不齊' in w for w in wrong) and not any('光線固定' in w for w in wrong) and bad == [(acceptance.GATES[0], 'WARN', '新的檢查: y')]


def test_a_drifted_point_and_a_line_that_stands_out():
    a = np.tile([100., 100.], (468, 1)); a[face_sheet.LEFT_OVAL] = np.c_[np.linspace(160, 110, 13), np.linspace(80, 180, 13)]; a[face_sheet.RIGHT_OVAL] = np.c_[np.linspace(40, 110, 13), np.linspace(80, 180, 13)]
    b = a.copy(); b[face_sheet.LEFT_OVAL[:-1]] += [4, 0]
    v = dict(angle=0, turn=None, side=False, d=1, s=2000., lm=(a, b), edge=[None, None], named=[{}, {}])
    left, right = face_sheet.outlines(v); assert 1 < left[2][:100].mean() < 2.1 and np.abs(right[2][:100]).max() < .1
    assert face_sheet.shade(6) == face_sheet.RED and face_sheet.shade(-6) == face_sheet.RED and face_sheet.shade(1) == face_sheet.GREEN


def test_the_edge_is_on_the_side_the_face_points_to():
    m = np.zeros((300, 300), bool); m[20:280, 80:200] = True
    for d, x in ((1, 199), (-1, 80)):
        P = face_sheet.edge(m, d, 140, (50, 250), 1000.); assert np.abs(P[10:-10, 0] - x).max() < 1.5 and P[0, 1] < P[-1, 1]


def test_the_side_eye_is_framed_without_its_lashes():
    import cv2
    im = np.full((300, 300, 3), (170, 195, 230), np.uint8); mask = np.zeros((300, 300), bool); mask[:, 100:] = True; im[:, :100] = 255      # she looks to the left, 2 px a mm
    cv2.fillPoly(im, [np.array([[118, 138], [120, 158], [148, 152]])], (45, 45, 50)); cv2.line(im, (108, 139), (118, 139), (45, 45, 50), 1)
    P = face_sheet.side_eye(im, mask, -1, (101, 143), 2000.); assert P is not None
    assert 114 < P[:, 0].min() < 122 and 140 < P[:, 0].max() < 151 and 134 < P[:, 1].min() and P[:, 1].max() < 161
    assert face_sheet.side_eye(np.full((300, 300, 3), (170, 195, 230), np.uint8), mask, -1, (101, 143), 2000.) is None


def test_a_point_is_looked_for_in_the_picture():
    import cv2
    r = np.random.default_rng(0); im = cv2.GaussianBlur(r.integers(0, 255, (300, 300, 3), np.uint8), (0, 0), 4); im = cv2.normalize(im, None, 0, 255, cv2.NORM_MINMAX); moved = np.roll(im, 12, 1)
    a = np.tile([150., 150.], (468, 1)); v = dict(angle=0, turn=None, side=False, d=1, s=2000., lm=(a, a), edge=[None, None], named=[{}, {}], photo=im, model=moved)
    got = [x[3] for x in face_sheet.key_points(v)]; assert len(got) == len(face_sheet.MARKS) and all(abs(x - 6) < .6 for x in got)
    v['model'] = np.full_like(im, 200); assert all(np.isnan(x[3]) for x in face_sheet.key_points(v)) and face_sheet.shade(np.nan) == face_sheet.GREY      # nothing alike: not counted


def test_every_row_says_what_it_accepts():
    rows = {c[3] for c in acceptance.CHECKS}; assert set(acceptance.RANGES) <= rows                        # no range is left without its row
    for w in rows: assert not any('{' in t for t in acceptance.accepted(w))
    assert acceptance.accepted('衣服的邊：水平 8 個角度') == ['≤ 8 mm', '> 12 mm']


def test_the_face_is_held_to_5_mm_point_by_point():
    assert (acceptance.NEAR, acceptance.OFF) == (face_sheet.NEAR, face_sheet.OFF)
    got = acceptance.face({45: dict(points=[['左嘴角', 9.2], ['鼻尖', None], ['左眼尾', 1.5], ['下巴', 4.4]], outline={'額頭': 7.1, '嘴': 1.0}), 90: dict(points=[], outline={})})
    assert [lv for lv, t in got if '相機' not in t] == ['FAIL', 'WARN', 'PASS', 'WARN', 'FAIL', 'PASS', 'FAIL'] and got[0][1] == '045° 左嘴角：9.2 mm' and '沒有量' in got[-1][1]
    assert acceptance.FACE_POINTS == len(face_sheet.MARKS) * 3 + len(face_sheet.EDGE) * 2 + len(face_sheet.PROFILE) * 2


def test_where_the_camera_stood_is_said_but_fails_nothing():
    v = dict(points=[['鼻尖', 1.0]], outline={})
    got = [acceptance.face({45: dict(v, turn=t)})[-1] for t in (1., -4.6, None, 0.)]
    assert [lv for lv, _ in got] == ['PASS', 'WARN', 'WARN', 'PASS'] and '-4.6°' in got[1][1]; assert len(acceptance.face({0: v})) == 1


def test_the_angle_of_a_photo_is_written_down_once(tmp_path, monkeypatch):
    import cv2, photo_angle as pa
    monkeypatch.setattr(pa, 'HERE', str(tmp_path / 'repo' / 'body3d')); photos = tmp_path / 'v012' / 'photos'; photos.mkdir(parents=True)
    for i, n in enumerate(('head_000deg', 'head_045deg')): cv2.imwrite(str(photos / f'{n}.jpg'), np.full((8, 8, 3), 60 * i, np.uint8))
    asked = []
    class P:
        folder = str(photos)
        def has(self, n): return (photos / f'{n}.jpg').exists()
    monkeypatch.setattr(pa, 'drawn', lambda P, a: asked.append(a) or dict(turn=-3.74, spread=.1, points=200, before=3., after=2., outline=[4., 2.]))
    assert pa.check(P(), 45)['turn'] == -3.7 and pa.check(P(), 45)['turn'] == -3.7 and asked == [45]       # once
    assert (tmp_path / pa.FILE).exists()                                                                    # beside the versions: the next one has it too
    assert pa.check(P(), 135) is None and pa.check(P(), 315) is None
    cv2.imwrite(str(photos / 'head_000deg.jpg'), np.full((8, 8, 3), 200, np.uint8)); assert pa.recorded(P.folder, 'head_045deg') is None    # the front drawn again
    monkeypatch.setattr(pa, 'drawn', lambda P, a: dict(turn=-3.74, spread=9., points=200, before=3., after=2., outline=[4., 2.]))
    assert pa.check(P(), 45)['turn'] is None                                                                # not sure: said as that


def test_a_close_up_from_too_far_off_is_drawn_again(monkeypatch):
    import guides, photo_angle as pa
    monkeypatch.setattr(guides, 'model_only', lambda: True)
    class P:
        def image(self, n): return None
        def mask(self, n): return None
        def has(self, n): return n == 'head_090deg'
    for t, want in ((-3.7, 'PASS'), (12., 'FAIL'), (None, None)):
        monkeypatch.setattr(pa, 'check', lambda P, a: dict(turn=t)); got = [r for r in guides.head_items(P(), 90) if r['item'] == '相機角度']
        assert [r['level'] for r in got] == ([want] if want else [])
    assert '相機角度' in guides.FRESH_ITEMS


def test_the_camera_of_a_turned_head_is_found():
    import camera, photo_angle as pa
    V = np.array([[x, 1.5 + y, z] for x in (-.07, .07) for y in (-.1, .1) for z in (-.16, .09)]); F = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    c = dict(phi=45., th=0., s=1000., cu=200., cv=1700.); d = pa.silhouette([(V, F)], c, 400, 400); assert d[200, 200] > 50 and d[5, 5] < -50
