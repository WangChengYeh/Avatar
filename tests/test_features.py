"""第 4 關的五官逐項比（feature_compare.py）：不需要照片與 mediapipe 的部分"""
import os
import sys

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


def test_a_brightness_factor_at_the_end_of_its_range_fails_gate_4(tmp_path):
    """the user, 2026-12-02: "手臂黑", "Check 沒看到？". The top of the arms of Gemini avatar_001 was painted by the view
    from above at 0.80, the floor of the range the bake holds a factor in, for weeks, and no check read the factors"""
    import json
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d'))
    import brightness_compare as bc
    assert bc.factors(str(tmp_path)) is None                                    # a run without the bake: nothing to say
    ok = {'01_000deg_front': 1.0, 'el30_090deg': 0.90, 'top': 0.97, 'head_000deg': 1.08}
    json.dump(ok, open(tmp_path / 'colour_gain.json', 'w'))
    r = bc.factors(str(tmp_path)); assert r['level'] == 'PASS' and not r['at_end'] and 'el30_090deg 0.90' in r['line']
    json.dump(dict(ok, top=0.8), open(tmp_path / 'colour_gain.json', 'w'))
    r = bc.factors(str(tmp_path)); assert r['level'] == 'FAIL' and r['at_end'] == [('top', 0.8)] and 'top 0.80' in r['line']
    json.dump(dict(ok, head_000deg=1.25), open(tmp_path / 'colour_gain.json', 'w'))
    assert bc.factors(str(tmp_path))['at_end'] == [('head_000deg', 1.25)]


def test_the_result_is_measured_against_its_photo_for_brightness():
    """the same figure a third darker over a part of it: the whole is a little darker, and that part is counted"""
    import brightness_compare as bc
    photo = np.full((400, 400, 3), 255, np.uint8); mask = np.zeros((400, 400), bool); mask[50:350, 100:300] = True
    photo[mask] = (150, 170, 200)
    same = bc.view(photo, mask, photo.copy(), mask)
    assert abs(same[0]) < 0.5 and same[1] == 0 and same[2] == 0
    dark = photo.copy(); dark[50:150, 100:300] = (100, 113, 133)                # the top third, a third darker
    off, darker, brighter = bc.view(photo, mask, dark, mask)
    assert off < 0.5 and 0.25 < darker < 0.40 and brighter == 0
    assert bc.view(photo, np.zeros((400, 400), bool), dark, mask) is None        # nothing shared: not measured


def test_the_outside_of_a_lowered_arm_is_measured_against_its_front_and_back(monkeypatch):
    """the user, 2026-12-02: "需要加測：手放下來的樣子我沒有看過". The top of an arm in the T-pose is the outside of the arm
    once it is lowered; a band along it that is darker than the front and the back of the same piece fails gate 4, and
    a darker underside (against the body with the arms down) is a note"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d'))
    import pose_view
    import part_compare

    def figure(top_right, under=170):
        V, F, shade = [], [], []
        def quad(a, b, c, d, value, out):
            if np.dot(np.cross(np.subtract(b, a), np.subtract(c, a)), out) < 0:
                a, b, c, d = d, c, b, a
            k = len(V); V.extend([a, b, c, d]); F.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)]); shade.extend([value, value])
        for sg in (1, -1):                                   # an arm: a square bar from the shoulder to the wrist, cut in 5 cm steps
            for x0 in np.arange(0.10, 0.65, 0.05):
                a, b = sg * x0, sg * (x0 + 0.05); y0, y1, z0, z1 = 1.27, 1.33, -0.03, 0.03
                quad((a, y1, z0), (b, y1, z0), (b, y1, z1), (a, y1, z1), top_right if sg < 0 else 170, (0, 1, 0))
                quad((a, y0, z0), (b, y0, z0), (b, y0, z1), (a, y0, z1), under, (0, -1, 0))
                quad((a, y0, z1), (b, y0, z1), (b, y1, z1), (a, y1, z1), 170, (0, 0, 1))
                quad((a, y0, z0), (b, y0, z0), (b, y1, z0), (a, y1, z0), 170, (0, 0, -1))
        quad((-0.1, 0, 0), (0.1, 0, 0), (0.1, 1.65, 0), (-0.1, 1.65, 0), 0, (0, 0, 1))                         # as tall as a person
        V, F = np.array(V, float), np.array(F)
        tex = np.zeros((1, len(F), 3), np.uint8); tex[0, :, :] = np.array(shade)[:, None]
        UV = np.zeros((len(F), 3, 2)); UV[:, :, 0] = ((np.arange(len(F)) + 0.5) / len(F))[:, None]; UV[:, :, 1] = 0.5
        return V, F, None, (UV, np.zeros(len(F), int), [tex])

    def measured(**kw):
        monkeypatch.setattr(part_compare, 'load_glb', lambda path, textured=True: figure(**kw))
        return {r['arm'] + r['piece']: r for r in pose_view.arms('any.glb')}

    even = measured(top_right=170)
    assert set(even) == {a + p for a in ('左臂', '右臂') for p in ('肩膀', '上臂', '前臂')}
    assert all(r['level'] == 'PASS' and abs(r['off']) < 1 for r in even.values())
    dark = measured(top_right=130)                           # 40 of 255 darker along the top of the right arm alone
    assert all(dark['右臂' + p]['level'] == 'FAIL' and -41 < dark['右臂' + p]['off'] < -39 for p in ('肩膀', '上臂', '前臂'))
    assert all(dark['左臂' + p]['level'] == 'PASS' for p in ('肩膀', '上臂', '前臂')) and '暗 40／255' in dark['右臂上臂']['line']
    assert measured(top_right=150)['右臂上臂']['level'] == 'WARN'
    below = measured(top_right=170, under=120)               # the underside is a note, never a failure
    assert all(r['level'] == 'WARN' and '下面比前後暗 50／255' in r['line'] for r in below.values()), [r['line'] for r in below.values()]


def test_a_release_has_a_quality_out_of_100(tmp_path):
    """the person, 2026-12-02: "每一個release 都要有release quality, 滿分100分，0.1 至少60分，0.2 70分, 0.3 80分".
    70 points are measured from what a run leaves, 30 are what is seen; a run under a looser coefficient earns less"""
    import json
    import release_score as rs
    row = lambda *levels: [dict(level=l) for l in levels]
    gates = {'1 照片檢查': dict(FAIL=0), '2 烘焙前檢查': dict(FAIL=0), '3 GLB 驗證（unlit）': dict(FAIL=0), '3 GLB 驗證（lit）': dict(FAIL=0), '4 最終驗收': dict(FAIL=0)}
    fit = dict(mean=0.05, parts=dict(views=row('PASS', 'PASS'), garments=row('PASS')), features=dict(views=row('PASS')),
               brightness=dict(factors=dict(level='PASS'), rings=row('PASS', 'PASS')))
    json.dump(dict(gates=gates, ease=1.0), open(tmp_path / 'gates.json', 'w')); json.dump(fit, open(tmp_path / 'fit_report.json', 'w'))
    best = dict(hair=6, face=6, neck=5, ears=4, arms=4, seams=5, by='the person')
    r = rs.score(str(tmp_path), best); assert round(r['total']) == 100 and round(r['of_measured']) == 70 and r['of_seen'] == 30
    assert rs.score(str(tmp_path))['of_seen'] == 0                              # nobody has looked: nothing for it
    json.dump(dict(gates=gates, ease=2.0), open(tmp_path / 'gates.json', 'w'))
    loose = rs.score(str(tmp_path), best); assert 85 < loose['total'] < 92      # photos, parts, garments, features at three quarters
    fit['brightness']['factors']['level'] = 'FAIL'; fit['parts']['views'] = row('PASS', 'FAIL'); fit['mean'] = 0.12
    json.dump(dict(gates=dict(gates, **{'2 烘焙前檢查': dict(FAIL=1)}), ease=1.0), open(tmp_path / 'gates.json', 'w')); json.dump(fit, open(tmp_path / 'fit_report.json', 'w'))
    worse = rs.score(str(tmp_path), best); assert round(worse['of_measured']) == 70 - 5 - 10 - 10 - 3
    text = rs.page(worse, release='0.3', who='x'); assert '門檻是 80 分' in text and '沒有達到' in text
    assert rs.BAR == {'0.1': 60, '0.2': 70, '0.3': 80}
