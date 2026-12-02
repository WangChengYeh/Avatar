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


def _legs(hem, inner=60):
    """two round legs in dark cloth down to `hem(direction)` metres from the floor, skin below; the inside of the thighs
    at the brightness `inner`. Returns what part_compare.load_glb returns"""
    V, F, shade = [], [], []
    for sg in (1, -1):
        for a0 in np.arange(0, 360, 10.0):
            for y0 in np.arange(0.0, 0.76, 0.01):
                ring = [(sg * 0.09 + 0.05 * np.cos(np.radians(a)), y, 0.05 * np.sin(np.radians(a))) for a, y in ((a0, y0), (a0 + 10, y0), (a0 + 10, y0 + 0.01), (a0, y0 + 0.01))]
                out = (np.cos(np.radians(a0 + 5)), 0, np.sin(np.radians(a0 + 5)))
                if np.dot(np.cross(np.subtract(ring[1], ring[0]), np.subtract(ring[2], ring[0])), out) < 0:
                    ring = ring[::-1]
                k = len(V); V.extend(ring); F.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)])
                cloth = y0 >= hem(a0); faces_other = -sg * out[0] > 0.75 and y0 > 0.48
                col = (inner,) * 3 if cloth and faces_other else (60, 60, 60) if cloth else (150, 170, 200)
                shade.extend([col, col])
    k = len(V); V.extend([(-0.1, 0, 0), (0.1, 0, 0), (0.1, 1.65, 0), (-0.1, 1.65, 0)]); F.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)]); shade.extend([(60, 60, 60)] * 2)
    V, F = np.array(V, float), np.array(F)
    tex = np.array(shade, np.uint8)[None]
    UV = np.zeros((len(F), 3, 2)); UV[:, :, 0] = ((np.arange(len(F)) + 0.5) / len(F))[:, None]; UV[:, :, 1] = 0.5
    return V, F, None, (UV, np.zeros(len(F), int), [tex])


def test_a_hem_in_steps_and_a_stripe_between_the_legs_fail_gate_4(monkeypatch):
    """the user, 2026-12-02, with the result in an app: "衣服不對，幫忙檢查". The hem of her leggings was a staircase and
    the inside of one thigh had a light stripe; the garments' edges against the photos (a mean) had passed"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d'))
    import clothes_check
    import part_compare

    def measured(**kw):
        monkeypatch.setattr(part_compare, 'load_glb', lambda path, textured=True: _legs(**kw))
        return {r['leg']: r for r in clothes_check.hems('any.glb')}, clothes_check.between_legs('any.glb')
    hem, inner = measured(hem=lambda a: 0.12)
    assert set(hem) == {'左腿', '右腿'} and all(r['level'] == 'PASS' and r['step'] < 1.0 for r in hem.values())
    assert inner['level'] == 'PASS' and inner['off'] < 5
    hem, inner = measured(hem=lambda a: 0.12 if a < 180 else 0.15)             # a step of 3 cm half way round
    assert all(r['level'] == 'FAIL' and 2.5 < r['step'] < 3.5 and '差 3.' in r['line'] for r in hem.values())
    hem, inner = measured(hem=lambda a: 0.12, inner=100)                       # 40 of 255 lighter between the thighs
    assert inner['level'] == 'FAIL' and 35 < inner['off'] < 45 and all(r['level'] == 'PASS' for r in hem.values())
    hem, inner = measured(hem=lambda a: -1.0)                                  # cloth to the floor: no hem to read
    assert hem == {}


def test_the_bake_evens_a_hem_the_photos_place_differently():
    """a hem that rises and falls by a few centimetres round a leg is one level hem (the photos are drawn and do not
    agree on where it is); one cut on a slant keeps its slant and loses its jumps; a leg of one colour is left alone"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d', 'steps'))
    import hems
    rng = np.random.default_rng(1); n = 120000

    def leg(hem):
        ang = rng.uniform(0, 2 * np.pi, n); y = rng.uniform(0, 1.65, n); sg = np.where(rng.random(n) < 0.5, 1, -1)
        P = np.c_[sg * 0.09 + 0.05 * np.cos(ang), y, 0.05 * np.sin(ang)]
        col = np.where((y >= hem(np.degrees(ang)))[:, None], (60.0, 60.0, 60.0), (150.0, 170.0, 200.0)).astype(np.float32)
        return P, col
    P, col = leg(lambda a: np.where(a < 180, 0.12, 0.15)); before = hems.edges(P, col)
    assert all(2.5 < 100 * np.ptp(d['h'][np.isfinite(d['h'])]) < 3.5 for d in before.values())
    changed = hems.even(P, col, log=lambda *a: None); after = hems.edges(P, col)
    assert all(v > 500 for v in changed.values())
    assert all(100 * np.ptp(d['h'][np.isfinite(d['h'])]) < 1.0 for d in after.values())                     # level now
    heights = [np.nanmedian(d['h']) for d in after.values()]; assert abs(heights[0] - heights[1]) < 0.005       # and the pair at one height
    P, col = leg(lambda a: 0.10 + 0.08 * (1 - np.cos(np.radians(a))) / 2); keep = col.copy()                # cut on a slant, 8 cm
    hems.even(P, col, log=lambda *a: None)
    assert all(100 * np.ptp(d['h'][np.isfinite(d['h'])]) > 5 for d in hems.edges(P, col).values())             # still a slant
    P, col = leg(lambda a: np.full_like(a, -1.0)); keep = col.copy()
    assert hems.even(P, col, log=lambda *a: None) == {'左腿': 0, '右腿': 0} and (col == keep).all()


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
    assert rs.bar_of('0.2.1') == 70 and rs.bar_of('0.3') == 80 and rs.bar_of('1.0') is None          # 0.2.1 is a 0.2


def test_a_release_of_80_points_may_not_tear(tmp_path):
    """the person, 2026-12-02: "60分70分就是可能會破圖，80分就不允許". Nothing torn in the nine yoga poses is a
    condition of 80 points, whatever the points; a run that was never posed is not known to be whole"""
    import json
    import release_score as rs
    row = lambda *levels: [dict(level=l) for l in levels]
    gates = {'1 照片檢查': dict(FAIL=0), '2 烘焙前檢查': dict(FAIL=0), '3 GLB 驗證（unlit）': dict(FAIL=0), '4 最終驗收': dict(FAIL=0)}
    fit = dict(mean=0.05, parts=dict(views=row('PASS'), garments=row('PASS')), features=dict(views=row('PASS')),
               brightness=dict(factors=dict(level='PASS'), rings=row('PASS')))
    best = dict(hair=6, face=6, neck=5, ears=4, arms=4, seams=5, by='the person')

    def result(poses):
        json.dump(dict(gates=gates, ease=1.0), open(tmp_path / 'gates.json', 'w'))
        json.dump(dict(fit, **({} if poses is None else dict(poses=poses))), open(tmp_path / 'fit_report.json', 'w'))
        return rs.score(str(tmp_path), best)
    whole = result([dict(pose='前彎', level='PASS', grew=4.4), dict(pose='戰士二', level='PASS', grew=7.2)])
    assert round(whole['total']) == 100 and whole['tear'][0] == 'none' and rs.reaches(whole, 80) and rs.reaches(whole, 60)
    assert '破圖（擺九個瑜伽姿勢）：沒有' in rs.page(whole, release='0.3') and '門檻是 80 分：達到' in rs.page(whole, release='0.3')
    torn = result([dict(pose='前彎', level='WARN', grew=75.2), dict(pose='戰士二', level='PASS', grew=7.2)])     # under a looser coefficient: torn all the same
    assert round(torn['total']) == 100 and torn['tear'][0] == 'torn' and '前彎' in torn['tear'][1]
    assert not rs.reaches(torn, 80) and rs.reaches(torn, 70) and rs.reaches(torn, 60)          # 60 and 70 may tear
    text = rs.page(torn, release='0.3'); assert '沒有達到' in text and '分數夠也不算達到' in text
    assert '門檻是 70 分：達到' in rs.page(torn, release='0.2')
    never = result(None); assert never['tear'][0] == 'unknown' and not rs.reaches(never, 80) and rs.reaches(never, 70)


def test_a_release_is_put_together_with_its_number_in_every_name(tmp_path):
    """the person, 2026-12-02: "Release 內的file name 要有release 0.1 0.2 version name"; "demo mp4 影片是release 的一部分，
    整個code 製作mp4 放進release script". release.py puts the folder together; what it could not make is listed, not
    silently left out; a release below its bar ends with code 2 unless someone says to release it anyway"""
    import json
    import cv2
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d'))
    import release
    out = tmp_path / 'run'; out.mkdir()
    row = lambda *levels: [dict(level=l) for l in levels]
    gates = {'1 照片檢查': dict(FAIL=0), '2 烘焙前檢查': dict(FAIL=0), '3 GLB 驗證（unlit）': dict(FAIL=0), '4 最終驗收': dict(FAIL=0)}
    fit = dict(mean=0.05, parts=dict(views=row('PASS'), garments=row('PASS')), features=dict(views=row('PASS')),
               brightness=dict(factors=dict(level='PASS'), rings=row('PASS')), poses=[dict(pose='前彎', level='PASS', grew=4.4)])
    json.dump(dict(gates=gates, ease=1.0, deliverable=True, code=dict(body3d='2.54.0', commit='abcdef123')), open(out / 'gates.json', 'w'))
    json.dump(fit, open(out / 'fit_report.json', 'w'))
    for f in ('x_avatar_001_rigged.glb', 'x_avatar_001_rigged_lit.glb'):
        (out / f).write_bytes(b'glTF' + f.encode())
    for f in ('v2_front_FLAT.png', 'v2_back_FLAT.png', 'arms_down.jpg'):
        cv2.imwrite(str(out / f), np.full((40, 30, 3), 200, np.uint8))
    seen = tmp_path / 'seen.json'; json.dump(dict(hair=6, face=6, neck=5, ears=4, arms=4, seams=5, by='the person'), open(seen, 'w'))
    dest, files, missing, reached = release.build(str(out), 'gemini', 'avatar_001', '0.3', str(seen), str(tmp_path / 'to'), demos=False, say=lambda *a: None)
    assert os.path.basename(dest) == 'Release 0.3' and reached
    names = sorted(os.listdir(dest)); assert all(n.startswith('gemini_avatar_001_release_0.3_') for n in names), names
    assert {n.split('release_0.3_')[1] for n in names} == {'rigged.glb', 'rigged_lit.glb', 'preview.jpg', 'arms_down.jpg', 'QUALITY.md', 'README.md'}
    assert open(os.path.join(dest, 'gemini_avatar_001_release_0.3_rigged.glb'), 'rb').read() == b'glTFx_avatar_001_rigged.glb'      # the unlit one, not the lit
    assert {f for f, _ in missing} == {'poses.jpg', 'yoga_coach_demo.mp4', 'athlete_demo.mp4'}
    text = open(os.path.join(dest, 'gemini_avatar_001_release_0.3_README.md'), encoding='utf-8').read()
    assert '門檻 80 分：達到' in text and '破圖（九個瑜伽姿勢）：沒有' in text and 'yoga_coach_demo.mp4`：沒有做（--no-demos）' in text and 'body3d 2.54.0' in text
    # torn in a pose: 100 points and still not a 0.3; the same result is a 0.2
    fit['poses'] = [dict(pose='前彎', level='FAIL', grew=75.2)]; json.dump(fit, open(out / 'fit_report.json', 'w'))
    args = [str(out), '--agent', 'gemini', '--release', '0.3', '--seen', str(seen), '--to', str(tmp_path / 'torn'), '--no-demos']
    assert release.main(args) == 2 and release.main(args + ['--below-bar']) == 0
    assert '沒有達到' in open(os.path.join(tmp_path, 'torn', 'Release 0.3', 'gemini_avatar_001_release_0.3_README.md'), encoding='utf-8').read()
    assert release.main([str(out), '--agent', 'chatgpt', '--release', '0.2', '--seen', str(seen), '--to', str(tmp_path / 'two'), '--no-demos']) == 0
    assert os.path.exists(os.path.join(tmp_path, 'two', 'Release 0.2', 'chatgpt_avatar_001_release_0.2_QUALITY.md'))


def test_the_photos_are_read_in_one_place_as_drawn_and_with_their_light_undone(tmp_path):
    """the person, 2026-12-03: 「使用33照片也要模組化，AI 畫出圖是一張原圖，修正後的是另一張正確圖」 and 「重畫之後，光不對就要
    check」. figure_photos: the photo as drawn is never changed; the corrected one is another file, made after the bake
    measured the light; asking for a corrected photo that was not made is an error, not the original in its place;
    and the light is judged photo by photo"""
    import json
    import cv2
    import numpy as np
    import pytest
    import trimesh
    import figure_photos as fp
    photos, work = tmp_path / 'photos', tmp_path / 'work'; photos.mkdir(); work.mkdir()
    # a box seen from the front, its right half brighter (a light beside the camera)
    box = trimesh.creation.box((0.4, 1.6, 0.3)); box.apply_translation((0, 0.8, 0)); box.export(str(work / 'body33s.ply'))
    cams = {'01_000deg_front': dict(phi=0.0, th=0.0, s=128.0, cu=128.0, cv=230.0, kind='main')}
    (work / 'cams33.json').write_text(json.dumps(cams))
    im = np.full((256, 256, 3), 255, np.uint8); im[25:231, 102:154] = 120; mk = np.zeros((256, 256), np.uint8); mk[25:231, 102:154] = 255
    cv2.imwrite(str(photos / '01_000deg_front.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 100]); cv2.imwrite(str(work / 'mask_01_000deg_front.png'), mk)
    P = fp.Photos(str(photos), str(work))
    assert P.light('01_000deg_front') is None and not P.has_corrected('01_000deg_front') and fp.write(str(photos), str(work), say=lambda *_: None) == []
    with pytest.raises(FileNotFoundError):
        P.corrected('01_000deg_front')
    (work / 'colour_gain.json').write_text(json.dumps({'01_000deg_front': 1.25})); (work / 'colour_side.json').write_text(json.dumps({'01_000deg_front': 0.0}))
    before = (photos / '01_000deg_front.jpg').read_bytes()
    assert fp.write(str(photos), str(work), say=lambda *_: None) == ['01_000deg_front']
    assert (photos / '01_000deg_front.jpg').read_bytes() == before                                   # the original is not touched
    P = fp.Photos(str(photos), str(work)); c = P.corrected('01_000deg_front'); o = P.original('01_000deg_front')
    assert abs(float(c[120, 128].mean()) - 150) < 4 and abs(float(o[120, 128].mean()) - 120) < 2 and c[5, 5].min() > 250      # the figure x 1.25, the background as drawn
    assert P.light('01_000deg_front') == dict(gain=1.25, side=0.0, left=None)
    # the check of the light: none, undone by the program, more than the program undoes, still there afterwards
    def level(side, left=None):
        (work / 'colour_side.json').write_text(json.dumps({'01_000deg_front': side}))
        (work / 'colour_left.json').write_text(json.dumps({} if left is None else {'01_000deg_front': left}))
        r = fp.rows(str(work)); assert len(r) == 1 and r[0]['ring'] == '水平全身' and r[0]['worst'] == '01_000deg_front'
        return r[0]['level'], r[0]['line']
    assert level(0.02, 0.0)[0] == 'PASS'
    lv, line = level(0.21, 0.004); assert lv == 'WARN' and '程式修正了' in line and '23%' in line
    assert level(-0.21, 0.004)[0] == 'WARN' and '左邊' in level(-0.21, 0.004)[1]
    lv, line = level(0.40, 0.0); assert lv == 'FAIL' and '重畫' in line
    assert level(0.21, 0.09)[0] == 'FAIL'
