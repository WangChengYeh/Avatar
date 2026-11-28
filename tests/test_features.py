"""第 4 關的五官逐項比（feature_compare.py）：不需要照片與 mediapipe 的部分"""
import numpy as np

import feature_compare as fc


def test_a_feature_in_the_wrong_place_and_a_feature_of_the_wrong_shape_are_told_apart():
    """moved as a whole: the place differs, the shape does not; stretched about its centre: the other way round"""
    rng = np.random.default_rng(1); photo = rng.uniform(100, 900, (40, 2)); groups = {'鼻': list(range(10)), '嘴': list(range(10, 20))}
    moved = photo.copy(); moved[:10] += (16, 12)                               # 20 px = 10 mm at 2 px per mm
    r = fc.place_and_shape(photo, moved, 2.0, groups)
    assert abs(r['鼻'][0] - 10) < 1e-6 and r['鼻'][1] < 1e-6 and r['嘴'] == (0.0, 0.0)
    wide = photo.copy(); c = photo[10:20].mean(0); wide[10:20] = c + (photo[10:20] - c) * (1.5, 1.0)
    r = fc.place_and_shape(photo, wide, 2.0, groups)
    assert r['嘴'][0] < 1e-6 and r['嘴'][1] > 3 and r['鼻'] == (0.0, 0.0)


def test_the_side_line_says_which_band_stands_out_and_by_how_much():
    """a face pointing right: the model's nose 8 px in front of the photo's in the middle third of the rows"""
    photo = np.zeros((300, 300), bool); photo[50:250, 60:200] = True
    model = photo.copy(); model[117:183, 200:208] = True
    bands = fc.side_line(photo, model, True, (50, 250), 2.0)
    assert abs(bands[0]) < 0.3 and abs(bands[2]) < 0.3 and 3.5 < bands[1] <= 4.0
    left = fc.side_line(photo[:, ::-1], model[:, ::-1], False, (50, 250), 2.0)       # the other side close-up
    assert np.allclose(left, bands)
    assert fc.side_line(photo, np.zeros_like(photo), True, (50, 250), 2.0) is None


def test_the_report_names_the_feature_and_what_to_look_at():
    res = dict(views=[
        dict(view='head_315deg', kind='face', level='FAIL', worst='右眉',
             features={'右眼': [13.7, 2.1], '右眉': [14.7, 2.7], '鼻': [6.3, 2.5]}),
        dict(view='head_090deg', kind='side', level='FAIL', worst='嘴與下巴', bands={'眉': -0.3, '鼻': 12.4, '嘴與下巴': 15.7}),
        dict(view='head_000deg', kind='face', level='PASS', worst='鼻', features={'鼻': [1.2, 0.4]}),
        dict(view='head_045deg', kind='face', level='WARN', worst='', features={}, note='找不到臉：成品')], level='FAIL')
    a, b, c, d = fc.lines(res)
    assert a.startswith('[FAIL] head_315deg 五官: 右眼 位置差 13.7 mm／形狀差 2.1 mm') and '「右眉」' in a and '正面／斜面一致性' in a
    assert b.startswith('[FAIL] head_090deg 五官: 眉 -0.3 mm、鼻 +12.4 mm、嘴與下巴 +15.7 mm') and '深度' in b
    assert c.startswith('[PASS] head_000deg 五官') and '→' not in c
    assert d == '[WARN] head_045deg 五官: 找不到臉：成品，這一張沒有比'


def test_limits_sit_above_the_perfect_photos():
    assert fc.PERFECT['place'] < fc.PLACE_PASS < fc.PLACE_FAIL and fc.PERFECT['shape'] < fc.SHAPE_PASS < fc.SHAPE_FAIL
    assert fc.PERFECT['line'] < fc.LINE_PASS < fc.LINE_FAIL
