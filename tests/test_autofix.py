"""autofix (docs/SOP.md): fix a FAIL only when it is measurable and the fix is verified; otherwise stop"""
import cv2
import numpy as np

import shutil

import pytest

import autofix


@pytest.fixture
def broken(synth_set, tmp_path):
    d = tmp_path / 'set'
    shutil.copytree(synth_set, d)
    return d


def test_classify(monkeypatch):
    assert autofix.classify('head 45° 臉部位置: 放大圖的臉 8.9 mm')[0] is None        # not proven downstream: regenerate
    monkeypatch.setattr(autofix, 'PROVEN', {'facepos'})
    assert autofix.classify('head 45° 臉部位置: 放大圖的臉 8.9 mm') == ('facepos', 45)
    assert autofix.classify('head 315° 臉部位置: 7.8 mm') == ('facepos', 315)
    assert autofix.classify('head 45° 頭部朝向: 臉的轉向約 28°')[0] is None
    assert autofix.classify(' 45°: 推算約 41.8°')[0] is None


def test_needs_regeneration_stops(tmp_path):
    p = autofix.plan(str(tmp_path), ['head 45° 頭部朝向: 臉的轉向約 28°'])
    assert not p['ok'] and not p['items'] and '要重新生成' in p['reasons'][0]


def test_shifted_closeup_is_fixed_back(broken, tmp_path, monkeypatch):
    """(fixer kept, not enabled) the perfect 45° close-up drawn 40 px lower fails 11c; the fix moves it back up"""
    monkeypatch.setattr(autofix, 'PROVEN', {'facepos'})
    f = broken / 'head_045deg.jpg'
    im = cv2.imread(str(f)); h, w = im.shape[:2]
    cv2.imwrite(str(f), cv2.warpAffine(im, np.float32([[1, 0, 0], [0, 1, 40]]), (w, h), borderValue=(255, 255, 255)),
                [cv2.IMWRITE_JPEG_QUALITY, 95])
    p = autofix.plan(str(broken), ['head 45° 臉部位置: 放大圖的臉放回全身圖'])
    assert p['ok'], p['reasons']
    it = p['items'][0]
    assert it['photo'] == 'head_045deg.jpg' and it['dy_px'] < -25 and it['after_mm'] <= 3.0
    rec = autofix.apply(str(broken), str(tmp_path / 'fixed'), p, 1)
    assert rec[0]['round'] == 1 and 'image' not in rec[0] and len(list((tmp_path / 'fixed').glob('*.jpg'))) == 33


def test_diagnosis_rules():
    import diagnose
    d = diagnose.diagnose_photo_fails(['head 45° 頭部朝向: 臉的轉向約 28°', 'head 315° 臉部位置: 7.8 mm', '新項目: x'])
    assert [x['owner'] for x in d] == ['照片', '照片', '照片']
    assert d[0]['confidence'] == '高' and '正前方' in d[0]['action']
    assert d[2]['confidence'] == '低'


def test_head_ring_aim_check():
    """stage 2 item: the close-up ring aimed 21 mm in front of the axis FAILs, on the axis PASSes"""
    import numpy as np
    import check_turnaround as ct

    def cams(qx, qz, s=4200.0, U=1024.0):
        out = {}
        for a in range(0, 360, 45):
            p = np.radians(a)
            out[f'head_{a:03d}deg'] = dict(phi=float(a), th=0.0, s=s, cu=U - s * (qx * np.cos(p) - qz * np.sin(p)), cv=7200.0)
        return out
    qx, qz = ct.head_ring_aim(cams(-0.0008, 0.0214))
    assert abs(qz - 0.0214) < 1e-6 and abs(qx + 0.0008) < 1e-6
    assert ct.report_head_ring_aim(cams(0.0, 0.0214)) is True        # failed
    assert ct.report_head_ring_aim(cams(0.0006, 0.0003)) is False
    # headfuse moves the side close-ups onto the head afterwards and keeps the ring's place: the aim is the ring's
    # (Gemini avatar_001 v151: 5.6 mm FAIL read after the moves, 0.0 mm from the ring)
    moved = cams(0.0, 0.0)
    for n, mm in (('head_090deg', -8.3), ('head_270deg', 14.0)):
        c = moved[n]; c['ring'] = dict(cu=c['cu'], cv=c['cv']); c['cu'] += mm / 1000 * c['s']
    assert max(abs(v) for v in ct.head_ring_aim(moved)) < 1e-6
    assert ct.report_head_ring_aim(moved) is False


def test_ai_request(tmp_path):
    import ai_request
    import diagnose
    leaves = [dict(item='全身／頭部一致性 45° 上下', owner='照片', confidence='高', cause='上下位置不同',
                   action='重畫 head_045deg', evidence=dict(dy_relative_mm=-13.8)),
              dict(item='全身／頭部一致性 45° / 315° 左右', owner='程式', confidence='高', cause='x', action='y', evidence={})]
    photos = tmp_path / 'p'; photos.mkdir()
    (photos / 'head_045deg.jpg').write_bytes(b'x')
    r = ai_request.make(str(photos), str(tmp_path / 'out'), leaves)
    text = (tmp_path / 'out' / 'ai_fix_request' / 'AI修圖單.md').read_text(encoding='utf-8')
    assert r and '## 1. head_045deg.jpg' in text and '-13.8' in text and '程式' not in text.split('## ')[1]
    assert (tmp_path / 'out' / 'ai_fix_request' / 'photos' / 'head_045deg.jpg').exists()
    assert ai_request.make(str(photos), str(tmp_path / 'o2'), leaves[1:]) is None      # program only: no request


def test_fix_order_earlier_stage_then_confidence():
    import diagnose as dz
    L = [dz.leaf('程式高', ['p'], 'c', '程式', 'a', '高', {}), dz.leaf('照片中', ['p'], 'c', '照片', 'a', '中', {}),
         dz.leaf('照片高', ['p'], 'c', '照片', 'a', '高', {}), dz.leaf('程式低', ['p'], 'c', '程式', 'a', '低', {})]
    order = dz.fix_order(L)
    assert [d['item'] for d in order] == ['照片高', '照片中', '程式高', '程式低']
    assert [d['order'] for d in order] == [1, 2, 3, 4] and order[0]['stage_name'] == '階段 1 照片'


def test_ai_code_request_waits_for_photos_and_takes_the_earliest_stage(tmp_path):
    import ai_request
    import diagnose
    import diagnose as dz
    prog = dz.leaf('全身／頭部一致性 45° / 315° 左右', ['關卡 2', '2a'], '放大圖環對準點偏離旋轉軸', '程式', 'AI 改程式：headreg', '高',
                   dict(head_ring_aim_z_mm=21.4))
    photo = dz.leaf('head 45° 臉部位置', ['關卡 1'], '臉的位置不同', '照片', 'AI 修圖', '高', {})
    assert ai_request.make_code(str(tmp_path / 'a'), dz.fix_order([prog, photo])) is None     # photos come first
    late = dz.leaf('GLB', ['關卡 3'], '材質', '程式', 'AI 改程式：glb_unlit', '高', {}, stage=3)
    r = ai_request.make_code(str(tmp_path / 'b'), dz.fix_order([late, prog]), 'photos')
    text = (tmp_path / 'b' / 'ai_code_request' / 'AI改code單.md').read_text(encoding='utf-8')
    assert r and '階段 2' in text and 'headreg' in text and 'GLB' not in text and '21.4' in text and '開 PR' in text


def test_mesh_floor_check(tmp_path):
    """pre-bake item: a mesh whose feet go 5.2 cm under the floor FAILs, one standing on it PASSes"""
    import numpy as np
    import check_turnaround as ct
    for y0, failed in ((-0.052, True), (0.009, False), (0.0, False)):
        np.savez(tmp_path / 'uvmesh.npz', pos=np.array([[0, y0, 0], [0, 1.65, 0]], float), grp=np.zeros(1, int))
        assert ct.report_mesh_floor(tmp_path) is failed


def test_photo_items_have_rules_and_name_their_photo():
    """R33: the silhouette item (10) had no rule, so its leaves were 'unclassified', confidence low, no photo to
    redraw. Every photo-check item that can FAIL gets a rule, and items about one photo name it."""
    import ai_request
    import diagnose
    cases = {
        'el30 45° 剪影: 藍色 2.7%': ['el30_045deg'],
        '主環 90° 剪影: 藍色 4.8%': ['03_090deg_left'],
        'el30 0° 對準高度: +37 mm': ['el30_000deg'],
        '45°: 推算約 38°': ['02_045deg_front_left'],
        'el30 45° 角度: 推算約 37°': ['el30_045deg'],
        '45° vs 225°: 鏡像重合度 0.80': ['06_225deg_back_right'],        # a pair names the photo drawn later (2026-12-02; it named none)
        '左側 vs 右側 厚度: 6%': ['07_270deg_right'],     # the right side, drawn on the flip of the left (2.66.19)
        'el30 大小一致: 5.9%': [],
        '人物高度: 差異 3.2%': [],
        '頭頂 / 腳底位置: 2.1%': [],
        '輪廓清晰度: head_225deg.jpg 9.1、08_315deg_front_right.jpg 8.4': ['08_315deg_front_right', 'head_225deg'],
        'top top.jpg 灰白雜點: 2.6%': ['top'],
        'top top.jpg 與主環一致性: 95%': ['top'],
        '0° 明暗方向: 15%': [],
        '主環 135° / 315° 置中: 旋轉軸偏離畫面中央 -45 mm': ['04_135deg_back_left', '08_315deg_front_right'],
        '仰角環 90° / 270° 置中: 旋轉軸偏離畫面中央 +26 mm': ['low20_090deg', 'low20_270deg'],
    }
    for line, photos in cases.items():
        (d,) = diagnose.diagnose_photo_fails([line])
        assert d['confidence'] == '高' and d['cause'] != '未分類', line
        assert ai_request.photos_of(d) == photos, (line, ai_request.photos_of(d))
    assert '亮度' in diagnose.diagnose_photo_fails(['0° 明暗方向: 15%'])[0]['cause']   # not the angle rule


def test_coverage_short_at_the_feet_goes_to_the_feet():
    """the cause of a short hull coverage is in what the line measured: the feet (R63-R72), the arms' edges, or the
    tilted views' framing. Each sends the AI somewhere else, with only the photos the line names"""
    import diagnose
    feet = ('45° 全視角外殼覆蓋: 外殼蓋住照片人物的 93.9%。少掉的部分（佔人物面積的 %）：手臂的高度 2.1、腳 1.9 → 少掉的主要是腳：'
            '各張全身照的腳畫得不一樣。腳和參考位置差最多的照片：low20_270deg（超出 9%）、el30_315deg（超出 6%）。只修這幾張的腳')
    feet2 = feet.replace('45°', '90°').replace('93.9', '93.8')
    arms = '135° 全視角外殼覆蓋: 外殼蓋住照片人物的 94.4% → 少掉的主要在手臂的上下緣：各張水平照的手臂高度或粗細差了 1–2 cm。'
    tilt = '0° 全視角外殼覆蓋: 外殼蓋住照片人物的 90% → 俯角／仰角的照片和水平環對不上。切最多的：el30_090deg（切掉 9.0%）。'
    d = diagnose.diagnose_photo_fails([feet, feet2, arms, tilt])
    assert len(d) == 3                                                   # the two feet lines are one finding
    assert '腳' in d[0]['cause'] and '「腳的位置」參考圖' in d[0]['action'] and d[0]['evidence']['count'] == 2
    assert d[0]['action'].endswith('low20_270deg、el30_315deg') and '相機距離與構圖都不要動' in d[0]['action']
    assert '手臂' in d[1]['cause'] and 'el30' not in d[1]['action']
    assert '俯角／仰角的照片和水平環對不上' in d[2]['cause'] and d[2]['action'].endswith('el30_090deg')


def test_the_retouch_sheet_mends_the_photos_furthest_upstream_first(tmp_path):
    """the user, 2026-11-29: when the first photo is wrong the ones after it are not looked at; it is mended until
    it is right, then the next two. One makes two, two make four, four make eight: a photo is drawn from the ones
    before it"""
    import ai_request
    leaf = lambda item, photo: dict(item=item, owner='照片', confidence='中', cause='c', action=f'重畫 {photo}', evidence={})
    photos = tmp_path / 'p'; photos.mkdir()
    names = ['01_000deg_front', '03_090deg_left', '07_270deg_right', '02_045deg_front_left', 'head_045deg', 'el30_090deg']
    for n in names:
        (photos / f'{n}.jpg').write_bytes(b'x')
    assert [ai_request.upstream_rank(n) for n in names] == [0.0, 2.0, 2.5, 3.0, 4.0, 6.0]
    leaves = [leaf('俯角環 90° 剪影', 'el30_090deg'), leaf('全身／頭部一致性 45° 上下', 'head_045deg'),
              leaf('主環 270° 剪影', '07_270deg_right'), leaf('主環 90° 剪影', '03_090deg_left'), leaf('主環 0° 構圖佔比', '01_000deg_front')]
    def sheet(ls, tag):
        dst = ai_request.make(str(photos), str(tmp_path / tag), ls)
        import os
        return open(os.path.join(dst, 'AI修圖單.md'), encoding='utf-8').read(), sorted(os.listdir(os.path.join(dst, 'photos')))
    text, redo = sheet(leaves, 'a')
    assert redo == ['01_000deg_front.jpg'] and '## 1. 01_000deg_front.jpg' in text and '## 2.' not in text
    assert '先不要動的照片' in text and all(n in text.split('先不要動的照片')[1].split('\n')[0] for n in names[1:] if n != '02_045deg_front_left')
    text, redo = sheet(leaves[:4], 'b')                       # the front photo is right now: the left side, not yet the right
    assert redo == ['03_090deg_left.jpg'] and '07_270deg_right' in text.split('先不要動的照片')[1]
    text, redo = sheet(leaves[:3], 'c')
    assert redo == ['07_270deg_right.jpg']
    # a pair off the middle of the frame is on the sheet together, though its two photos are a rank apart
    pair = dict(leaf('主環 45° / 225° 置中', ''), action='重畫這張：身體中心在畫面正中央')
    for n in ('06_225deg_back_right',):
        (photos / f'{n}.jpg').write_bytes(b'x')
    text, redo = sheet([pair, leaves[1]], 'e')                # the 45 deg close-up is drawn again from its new full-body photo
    assert redo == ['02_045deg_front_left.jpg', '06_225deg_back_right.jpg', 'head_045deg.jpg'] and '先不要動的照片' not in text
    assert '## 跟著重畫的放大圖' in text and '`head_045deg.jpg`（跟著 `02_045deg_front_left.jpg`）' in text and '--closeup' in text
    text, redo = sheet(leaves[:1], 'd')                       # nothing upstream is wrong: no list of photos to leave
    assert redo == ['el30_090deg.jpg'] and '先不要動的照片' not in text


def test_a_close_up_drawn_the_wrong_way_round_gets_the_spec_head_as_its_base(tmp_path, monkeypatch):
    """ChatGPT avatar_001 v124-v125: head_270deg was drawn facing left like the 90 deg one (and 135, 315 like the
    opposite diagonals). The checks failed it on the ears and the mirror, the sheet handed the drawn photo back as the
    base, and five rounds redrew it the same wrong way. The sheet now says so and hands the spec head instead"""
    import ai_request

    def side(flip=False):
        im = np.full((512, 512, 3), 255, np.uint8)
        cv2.ellipse(im, (256, 200), (70, 90), 0, 0, 360, (60, 50, 40), -1)          # the head
        cv2.circle(im, (345, 140), 42, (60, 50, 40), -1)                             # the bun, behind
        cv2.ellipse(im, (186, 215), (22, 12), 0, 0, 360, (150, 170, 200), -1)       # the nose, in front
        cv2.rectangle(im, (225, 280), (285, 380), (150, 170, 200), -1)               # the neck
        cv2.rectangle(im, (60, 380), (452, 511), (120, 110, 160), -1)                # the shoulders
        return im[:, ::-1].copy() if flip else im
    front = np.full((512, 512, 3), 255, np.uint8)
    cv2.ellipse(front, (256, 200), (70, 90), 0, 0, 360, (60, 50, 40), -1); cv2.rectangle(front, (60, 380), (452, 511), (120, 110, 160), -1)
    ref = side()
    assert not ai_request.facing_reversed(side(), ref)
    assert ai_request.facing_reversed(side(True), ref)
    assert not ai_request.facing_reversed(front[:, ::-1].copy(), front)              # a front is its own mirror
    photos = tmp_path / 'p'; photos.mkdir(); cv2.imwrite(str(photos / 'head_270deg.jpg'), side(True))
    monkeypatch.setattr(ai_request, 'closeup_reference', lambda photos, angle: ref)
    leaves = [dict(item='head 270° 耳朵位置', owner='照片', confidence='高', cause='耳朵的位置不同', action='重畫 head_270deg', evidence={})]
    ai_request.make(str(photos), str(tmp_path / 'out'), leaves)
    req = tmp_path / 'out' / 'ai_fix_request'
    assert '臉朝錯邊' in (req / 'AI修圖單.md').read_text(encoding='utf-8')
    base = cv2.imread(str(req / 'photos' / 'head_270deg.jpg'))
    assert np.abs(base.astype(int) - ref.astype(int)).mean() < 3                      # the spec head, not the drawn one
    cv2.imwrite(str(photos / 'head_270deg.jpg'), side())                              # drawn the right way: as it was
    ai_request.make(str(photos), str(tmp_path / 'o2'), leaves)
    assert '臉朝錯邊' not in (tmp_path / 'o2' / 'ai_fix_request' / 'AI修圖單.md').read_text(encoding='utf-8')


def test_the_build_of_two_views_names_the_one_drawn_later():
    """ChatGPT avatar_001 v123-v133: "左側 vs 右側 厚度" (the side views' chests 6 % apart) named no photo, was never on
    the sheet and stayed for ten rounds. The right side is drawn on the flip of the left, the back on the flip of the
    front: the later one is mended"""
    import ai_request
    leaf = lambda item: dict(item=item, action='重畫差最多的那一張：同一身形、同一姿勢')
    assert ai_request.photos_of(leaf('左側 vs 右側 厚度')) == ['07_270deg_right']
    assert ai_request.photos_of(leaf('正面 vs 背面 寬度')) == ['05_180deg_back']


def test_a_view_drawn_on_the_flip_of_another_is_told_which_way_to_mend(tmp_path):
    """ChatGPT avatar_001 v136-v138: told only to redraw the side view that differs most, the right side came out 14 %
    thinner at the chest and the gap to the left grew from 6 % to 19 %. The sheet says which part, thicker or thinner,
    by how much, and gives the left side flipped as the body to follow"""
    import ai_request

    def side(chest):
        im = np.full((1024, 1024, 3), 255, np.uint8)
        cv2.circle(im, (512, 120), 60, (60, 50, 40), -1)                                  # the head
        cv2.rectangle(im, (512 - chest // 2, 180), (512 + chest // 2, 520), (150, 170, 200), -1)   # the trunk
        cv2.rectangle(im, (470, 520), (555, 980), (70, 70, 70), -1)                       # the legs
        return im
    photos = tmp_path / 'p'; photos.mkdir()
    cv2.imwrite(str(photos / '03_090deg_left.jpg'), side(160)); cv2.imwrite(str(photos / '07_270deg_right.jpg'), side(130))
    leaves = [dict(item='左側 vs 右側 厚度', owner='照片', confidence='高', cause='身形不一致', action='重畫差最多的那一張', evidence={})]
    ai_request.make(str(photos), str(tmp_path / 'out'), leaves)
    req = tmp_path / 'out' / 'ai_fix_request'; text = (req / 'AI修圖單.md').read_text(encoding='utf-8')
    assert '## 1. 07_270deg_right.jpg' in text and '把胸畫厚' in text and '薄 19%' in text, text
    flipped = cv2.imread(str(req / 'reference' / '07_270deg_right_應該的身形.jpg'))
    assert flipped is not None and np.abs(flipped.astype(int) - side(160)[:, ::-1].astype(int)).mean() < 3


def test_the_sheet_says_which_arm_which_way_and_how_much(tmp_path, monkeypatch):
    """ChatGPT avatar_001 v141-v145: the sheet showed where the arm should be (orange) and five drawings in a row put
    the far arm flat (-3, -9, +2 deg) where it rises 22 deg. The sheet names the arm, the way and the degrees"""
    import ai_request as ar
    size = 1000; im = np.full((size, size, 3), 255, np.uint8)
    cv2.rectangle(im, (470, 300), (530, 900), (90, 90, 90), -1)                       # a body
    sh = (np.array([475, 330]), np.array([525, 330]))                                # joined to the body: one figure
    def arm(pic, s_, deg, length, value):
        end = s_ + length * np.array([np.cos(np.radians(deg)) * (1 if s_[0] > 500 else -1), -np.sin(np.radians(deg))])
        cv2.line(pic, tuple(int(v) for v in s_), tuple(int(v) for v in end), value, 24)
    arm(im, sh[0], -23, 360, (90, 90, 90)); arm(im, sh[1], 0, 360, (90, 90, 90))      # drawn: left down 23, right flat
    should = np.zeros((size, size), np.uint8)
    arm(should, sh[0], -23, 360, 1); arm(should, sh[1], 22, 360, 1)                   # the rebuilt arms: right up 22
    cv2.imwrite(str(tmp_path / 'el30_135deg.jpg'), im)
    monkeypatch.setattr(ar, 'arm_mask', lambda photos, name, step=0.004: should > 0)
    got = ar.arm_angles(str(tmp_path), 'el30_135deg')
    assert abs(got['右'][0] - 22) <= 3 and abs(got['右'][1]) <= 3 and abs(got['左'][0] - got['左'][1]) <= 3
    src = open(ar.__file__, encoding='utf-8').read()
    assert "arm_angles(photos, p)" in src and '往上抬' in src and '畫面{word}邊的手臂' in src
