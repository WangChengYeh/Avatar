"""guides.py（先給輪廓再畫，docs/papers/11-guides-first.md）: the outlines a stage is drawn on come from the photos
already drawn, perfect photos follow every one of them, and a photo that does not is named"""
import json
import os
import pytest
import shutil

import cv2
import numpy as np

import guides as g
import next_step as ns


def setup_module():
    ns.UPLOAD_GATE = False                         # the upload gate has its own test (test_next_step)
    ns.FRONT_REVIEW = False                        # the person's look at the front photo has its own test (test_next_step)
    os.environ['NEXT_STEP_OFFLINE'] = '1'
    ns.code_changed_since = lambda commit: False
    ns.orders = lambda: {}                         # Claude's live orders (avatars/<agent>/<avatar>/orders.json) are not part of these tests


def some(src, dst, names=None):
    os.makedirs(dst, exist_ok=True)
    for n in names or g.ALL:
        shutil.copyfile(os.path.join(str(src), n + '.jpg'), os.path.join(dst, n + '.jpg'))
    return str(dst)


def moved(path, dx=0, dy=0):
    """the same picture with the figure moved (white comes in at the edge): a photo drawn off its outline"""
    im = cv2.imread(path)
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    cv2.imwrite(path, cv2.warpAffine(im, M, im.shape[1::-1], borderValue=(255, 255, 255)), [cv2.IMWRITE_JPEG_QUALITY, 95])


def stretched(path, k=1.25):
    """the same picture with the figure drawn wider (stretched sideways about the middle): no shift puts it right"""
    im = cv2.imread(path); H, W = im.shape[:2]
    M = np.float32([[k, 0, (1 - k) * W / 2], [0, 1, 0]])
    cv2.imwrite(path, cv2.warpAffine(im, M, (W, H), borderValue=(255, 255, 255)), [cv2.IMWRITE_JPEG_QUALITY, 95])


def test_perfect_photos_follow_every_line(synth_set):
    P = g.Photos(str(synth_set))
    for key, _, _ in g.STAGES:
        bad = [r for r in g.check_stage(P, key) if r['level'] != 'PASS']
        assert not bad, bad
    flips = [r['value'] for key in ('sides', 'diagonals') for r in g.check_stage(P, key) if r['item'] == '翻轉的輪廓']
    heads = [r['value'] for r in g.check_stage(P, 'heads') if r['item'] == '和全身照的頭同一個輪廓']
    assert len(flips) == 1 and max(flips) < 1.0 and len(heads) == 8 and max(heads) < 2.0   # the outlines are exact
    assert g.status(str(synth_set))['stage'] is None


def test_the_very_first_photo_has_an_outline_too(synth_set, tmp_path):
    """no photo yet: the model picture, the template's T-pose where the spec wants the figure (2026-11-29: the picture
    of the model itself, not a line drawing of it). A perfect front photo stands where it is"""
    photos = str(tmp_path / 'photos'); os.makedirs(photos)
    st = g.make(photos, str(tmp_path / 'guides'))
    assert st['stage'] == 1 and st['draw'] == [g.FULL[0]] and st['files'] == {g.FULL[0]: g.FULL[0] + '_guide.png'}
    im = cv2.imread(str(tmp_path / 'guides' / st['files'][g.FULL[0]]))
    assert not (np.abs(im.astype(int) - g.TEAL).sum(2) == 0).any()                 # no outline drawn over it
    teal = im.max(2) < 240                                                          # the figure: everything that is not white
    rows = np.flatnonzero(teal.any(1)); cols = np.flatnonzero(teal.any(0)); H = im.shape[0]
    assert abs(np.ptp(rows) / H - g.FRONT_HEIGHT[0]) < 0.01 and abs((rows[0] + rows[-1]) / 2 - H / 2) < 0.01 * H
    assert abs((cols[0] + cols[-1]) / 2 - H / 2) < 0.01 * H and np.ptp(cols) > 0.7 * np.ptp(rows)        # arms out
    L = g.front_lines(g.Photos(str(synth_set)).mask(g.FULL[0])); k = H / L['shape'][0]    # the photo is 2048, the picture 1024
    assert abs(L['top'] * k - rows[0]) < 0.02 * H and abs(L['floor'] * k - rows[-1]) < 0.02 * H          # the perfect photo's figure
    said = open(st['guides'], encoding='utf-8').read()
    assert '模型圖' in said and '會量' in said and '頭髮畫在模型的頭外面' in said
    # beside it, the model from six sides on one sheet: a reference for how deep the body is, not a picture to draw on
    import shape_guide as sg
    sheet = cv2.imread(st['sheet'])
    assert os.path.basename(st['sheet']) == g.SHEET_FILE and sheet.shape[0] == sheet.shape[1] and g.SHEET_FILE in said and '只是參考' in said
    assert {x[0] for x in sg.SHEET} == {'front', 'her left side', 'her right side', 'from above', 'from below'}       # no back view
    # one 1024 picture (the person, 2026-12-06: 「3072 × 3072 這張，要改成1024x1024」): five views cut to the model, at one
    # scale, filling the sheet; the front is the widest (arms out), the side views as tall and narrow beside it
    assert sheet.shape[0] == im.shape[0]
    ink = sheet.max(2) < 215
    cols = np.flatnonzero(ink.any(0)); rows = np.flatnonzero(ink.any(1))
    assert np.ptp(cols) > 0.8 * sheet.shape[1] and np.ptp(rows) > 0.8 * sheet.shape[0]      # together they fill it
    mid = ink[:, sheet.shape[1] // 3: 2 * sheet.shape[1] // 3]
    assert mid.mean() > ink[:, :sheet.shape[1] // 6].mean()                                # the front in the middle


def test_one_makes_two_two_make_four_four_make_eight(synth_set, tmp_path):
    """front -> back (its flipped outline); front + back -> the sides (heights only; the left one first, the right one
    on its flip); the four -> the diagonals (the left two first, with the fitted template's shape and the garments)"""
    photos = some(synth_set, tmp_path / 'photos', [g.FULL[0]]); out = str(tmp_path / 'guides')
    st = g.make(photos, out)
    assert st['stage'] == 2 and st['draw'] == [g.FULL[180]] and not st['redo']
    P = g.Photos(photos); L = g.front_lines(P.mask(g.FULL[0]))
    # the back view: the front outline flipped, as a filled shape
    back = cv2.imread(os.path.join(out, st['files'][g.FULL[180]]))
    # a row of small blue points on the flipped front outline (the person, 2026-12-03: 「輪廓圖應該一個一個點」; the back
    # and the right side too: 「要」), not a line
    blue = np.abs(back.astype(int) - g.BLUE).sum(2) < 110
    flipped = (P.mask(g.FULL[0]) > 0)[:, ::-1]
    edge = flipped & (cv2.erode(flipped.astype(np.uint8), np.ones((3, 3), np.uint8)) == 0)
    near = cv2.dilate(edge.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    assert blue.sum() > 300 and (blue & ~near).sum() < 0.05 * blue.sum()            # the points lie on that outline
    reach = cv2.dilate(blue.astype(np.uint8), np.ones((41, 41), np.uint8)) > 0
    assert reach[edge].mean() > 0.97                                              # all the way round it
    n_, _ = cv2.connectedComponents(blue.astype(np.uint8))
    assert n_ > 150                                                               # many separate points
    # two make four: the left side first. No arm lines, a box for the hand seen end-on, and the template's side
    # outline below the shoulders: a front and a back photo do not say how deep the body is or how it stands, so
    # the figure is drawn in the template's stance
    some(synth_set, photos, [g.FULL[180]])
    st = g.make(photos, out)
    assert st['stage'] == 3 and st['draw'] == [g.FULL[90]]
    d90 = cv2.imread(os.path.join(out, st['files'][g.FULL[90]]))
    # the side guide is the model picture, faintly, with the outlines of the garments (2026-11-29): no box for the arm
    # (the model's hand end is in the picture), no flipped outline
    assert not (np.abs(d90.astype(int) - g.ORANGE).sum(2) < 40).any() and (np.abs(d90.astype(int) - g.BLUE).sum(2) < 40).sum() < 200
    washed = (np.ptp(d90.astype(int), axis=2) < 6) & (d90[..., 0] > 170) & (d90[..., 0] < 250)
    rows = np.flatnonzero(washed.sum(1) > 40); cols = np.flatnonzero(washed.sum(0) > 40)        # not the grey dashes and labels
    assert washed.sum() > 0.03 * washed.size and abs(rows[0] - L['top']) < 0.04 * L['s'] and abs(rows[-1] - L['floor']) < 0.03 * L['s']
    said = open(st['guides'], encoding='utf-8').read()
    assert 0.10 * L['s'] < np.ptp(cols) < 0.45 * L['s'] and '身體照模型' in said and '淡灰色的人像是模型圖' in said
    some(synth_set, photos, [g.FULL[90]])
    st = g.make(photos, out)                                                      # then the right side, on the left one's flip
    assert st['stage'] == 3 and st['draw'] == [g.FULL[270]]
    d270 = cv2.imread(os.path.join(out, st['files'][g.FULL[270]]))
    assert (np.abs(d270.astype(int) - g.BLUE).sum(2) < 110).sum() > 300 and '身體照模型' not in open(st['guides'], encoding='utf-8').read()
    # four make eight: the four diagonals together, the right ones like the left ones (the user, 2026-12-01: "改！";
    # the image tool does not follow a diagonal's flipped outline)
    some(synth_set, photos, [g.FULL[270]])
    st = g.make(photos, out)
    assert st['stage'] == 4 and set(st['draw']) == {g.FULL[a] for a in (45, 135, 225, 315)}
    d315 = cv2.imread(os.path.join(out, st['files'][g.FULL[315]]))
    assert (np.abs(d315.astype(int) - g.BLUE).sum(2) < 40).sum() < 200            # no flipped outline on it
    assert (d315.min(2) < 235).sum() > 0.03 * d315[..., 0].size                    # a picture of her
    # the 45 degree view (guides 1.4.1): the front, the back and the two side photos laid on the model and seen from
    # there. A picture of her, not lines to stay between: no dashed lines, no borders of her garments drawn over it
    # (they are in the picture). Over it, the model's outline as a row of small points (guides 1.9.0; the person,
    # 2026-12-03: 「畫最新的畫模型圖的輪廓線」「青色也改成是點」), never as a line
    d45 = cv2.imread(os.path.join(out, st['files'][g.FULL[45]]))
    grey = np.abs(d45.astype(int) - g.GREY).sum(2) < 40
    col = int(round(L['cx'] + np.cos(np.radians(45)) * (L['tip_r'] - L['cx'])))
    teal = (np.abs(d45.astype(int) - g.TEAL).sum(2) < 60).astype(np.uint8)
    n_, _, stats, _ = cv2.connectedComponentsWithStats(teal)
    assert grey[:, col].sum() < 0.1 * grey.shape[0] and n_ > 200 and stats[1:, cv2.CC_STAT_AREA].max() < 40      # many points, no line
    figure = d45.min(2) < 235; cols_ = np.flatnonzero(figure.any(0))
    # her hand tip is near where cos 45 puts it. Near: the arms of the picture are the model's, as long as the model's
    # (here 72 px, 68 mm, from the synthetic figure's, which is no body of the model's kind)
    assert figure.sum() > 0.03 * figure.size and abs(cols_[-1] - col) < 0.05 * figure.shape[1]
    text = open(st['guides'], encoding='utf-8').read()
    assert '4 張水平全身照貼出來的' in text and '照它畫' in text and '灰色不可以留在照片上' in text
    some(synth_set, photos, [g.FULL[45], g.FULL[135]])
    st = g.make(photos, out)                                                      # the two that are left: the same kind of guide
    assert st['stage'] == 4 and set(st['draw']) == {g.FULL[225], g.FULL[315]}
    text = open(st['guides'], encoding='utf-8').read()
    assert '張水平全身照貼出來的' in text and '照它畫' in text and '左右翻轉的輪廓' not in text


def test_a_level_photo_off_its_flipped_outline_is_named(synth_set, tmp_path):
    photos = some(synth_set, tmp_path / 'photos')
    moved(os.path.join(photos, g.FULL[270] + '.jpg'), dx=45)                       # 4 cm to the side
    st = g.make(photos, str(tmp_path / 'guides'))
    assert st['stage'] == 3 and st['redo'] == [g.FULL[270]] and st['draw'] == [g.FULL[270]]
    items = {r['item'] for r in st['results'] if r['level'] == 'FAIL'}
    assert items == {'翻轉的輪廓'}
    guide = cv2.imread(os.path.join(str(tmp_path / 'guides'), st['files'][g.FULL[270]]))
    assert (np.abs(guide.astype(int) - g.BLUE).sum(2) < 110).sum() > 300          # the outline to redraw it on, as points
    assert '沒有照著線' in open(st['guides'], encoding='utf-8').read()


def test_a_diagonal_with_its_arms_at_another_height_is_named(synth_set, tmp_path):
    """ChatGPT avatar_001 R63-R83 (#130): the level diagonals' arms 1-1.4 cm higher than the front photo's"""
    photos = some(synth_set, tmp_path / 'photos', [g.FULL[a] for a in (0, 180, 90, 270, 45, 135, 225, 315)])
    P = g.Photos(photos); L = g.front_lines(P.mask(g.FULL[0]))
    p = os.path.join(photos, g.FULL[45] + '.jpg'); im = cv2.imread(p)
    up = int(round(0.014 * L['s'])); a, b = int(L['arm_top']) - 3 * up, int(L['arm_bot']) + 3 * up
    arms = im[a:b].copy(); cx = int(L['cx']); half = int(0.22 * L['s'])
    for sl in (slice(0, cx - half), slice(cx + half, im.shape[1])):                 # the arms only, not the torso
        im[a:b, sl] = 255; im[a - up:b - up, sl] = arms[:, sl]
    cv2.imwrite(p, im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    st = g.status(photos)
    bad = {r['item'] for r in st['results'] if r['level'] == 'FAIL'}
    assert st['stage'] == 4 and st['redo'] == [g.FULL[45]] and st['draw'] == [g.FULL[45]] and bad == {'手臂上緣的高度', '手臂下緣的高度'}


def test_a_closeup_framed_elsewhere_or_of_another_head_is_named(synth_set, tmp_path):
    photos = some(synth_set, tmp_path / 'photos')
    moved(os.path.join(photos, 'head_090deg.jpg'), dy=-200)                       # ChatGPT R83: the head 5 cm too high
    shutil.copyfile(os.path.join(photos, 'head_000deg.jpg'), os.path.join(photos, 'head_135deg.jpg'))   # another outline
    st = g.make(photos, str(tmp_path / 'guides'))
    assert st['stage'] == 5 and st['redo'] == ['head_090deg', 'head_135deg']
    by = {}
    for r in st['results']:
        if r['level'] == 'FAIL':
            by.setdefault(r['photo'], set()).add(r['item'])
    assert by['head_090deg'] == {'頭在畫面裡的高度'}                               # its shape is right once aligned
    assert '和全身照的頭同一個輪廓' in by['head_135deg']
    # the base picture: the full-body photo's head enlarged, framed as the close-up should be
    base = cv2.imread(os.path.join(str(tmp_path / 'guides'), st['files']['head_090deg']))
    good = g.Photos(str(synth_set)).mask('head_090deg')
    r = g.head_rows(good)
    assert g.differ((g.ct.segment(base)[0] > 0)[r], good[r]) < 3.0


def test_the_front_photo_is_measured_as_written_on_any_rung(synth_set, tmp_path, monkeypatch):
    """the flow's coefficient (checks.json "ease") makes every check easier, but not the front photo's: once released
    it is locked with its model, and a front photo let through four times as loosely would be locked for good"""
    photos = some(synth_set, tmp_path / 'photos', [g.FULL[0], g.FULL[180]])
    monkeypatch.setenv('AVATAR_EASE', '4')
    st = g.status(photos)
    rows = {(r['photo'], r['item']): r['limit'] for part in st['before'] for r in part['results']}
    rows.update({(r['photo'], r['item']): r['limit'] for r in st['results']})
    assert rows[(g.FULL[0], '左右置中')] == g.FRONT_CENTRE_FAIL                       # the front photo: as written
    assert rows[(g.FULL[180], '頭頂的高度')] == 4 * g.ROW_FAIL                        # the back photo: on the rung
    assert os.environ['AVATAR_EASE'] == '4'                                           # and the rung is left as it was


def test_after_three_tries_the_item_grows_easier_and_no_photo_goes_through_unmet(synth_set, tmp_path, monkeypatch):
    """the user, 2026-12-01: "放行是3次之後這項規格 每多一次就new factor = factor * 1.2". A photo that missed an item
    three times used to be let through as it was, and the photos after it were drawn from it. Now it is asked for
    again, and from the fourth try on that item is 1.2 times easier each try, for this photo, until it is met"""
    monkeypatch.setattr(g, 'shift_offset', lambda *a: None)   # the photo drawn too low stays too low (no shift: its own test)
    photos = some(synth_set, tmp_path / 'photos'); out = str(tmp_path / 'guides')
    p = os.path.join(photos, g.FULL[225] + '.jpg')
    def drawn(dy):                                                                  # the 225 deg photo drawn `dy` px too low
        shutil.copyfile(os.path.join(str(synth_set), g.FULL[225] + '.jpg'), p); moved(p, dy=dy)
        st = g.make(photos, out)
        res = st['results'] if st['stage'] == 4 else st['before'][3]['results']    # met: the part is behind it
        return st, {r['item']: r for r in res if r['photo'] == g.FULL[225]}
    # each try 15 px from the last: 5 px apart they are the same picture to `unchanged` (grey difference 0.6 < 1.5),
    # handed back undrawn and not a try
    for dy in (45, 60, 75):
        st, rows = drawn(dy)
        assert st['stage'] == 4 and st['redo'] == [g.FULL[225]] and not st['waived'] and rows['頭頂的高度']['limit'] == g.ROW_FAIL
        assert g.make(photos, out)['stage'] == 4                                    # asking again is not another try
    st, rows = drawn(90)                                                            # the fourth try: 1.2 times, still far off
    assert st['stage'] == 4 and rows['頭頂的高度']['limit'] == round(g.ROW_FAIL * 1.2, 2) and rows['頭頂的高度']['grown'] == 1.2
    assert '放寬到 1.2 倍' in rows['頭頂的高度']['msg']
    px = g.front_lines(g.Photos(photos).mask(g.FULL[0]))['s'] / 1000                # px in a mm of these photos
    st, rows = drawn(int(13.5 * px))                # the fifth: 1.44 times. 13.5 mm low: over every limit as written (12, 10), inside 1.44 times
    assert rows['頭頂的高度']['level'] == 'PASS' and rows['頭頂的高度']['grown'] == 1.44 and rows['手臂上緣的高度']['level'] == 'PASS'
    assert st['stage'] != 4 and not st['waived']                                    # met: the next part
    log = json.load(open(os.path.join(out, 'stage_log.json')))
    assert len(log[g.ITEMS][g.FULL[225]]['頭頂的高度']) == 4                          # the four versions that missed it


def test_a_new_avatar_is_drawn_stage_by_stage(synth_set, tmp_path):
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_009'; ws.mkdir(parents=True)
    state = dict(staged=dict(order=None, version=1, stance=False))     # these photos were not drawn on the template
    go = lambda: ns.decide(str(ws), 'avatar_009', 'Gemini', 'avatar_009', None, state)
    r = go()
    assert r['state'] == 'DRAW' and '階段 1.1' in r['why']
    photos = str(ws / 'v001' / 'photos')
    seen = []
    for key, title, names in g.STAGES:
        some(synth_set, photos, names)
        r = go(); seen.append(r['state'])
        if key != g.STAGES[-1][0]:
            nxt = g.STAGES[[k for k, _, _ in g.STAGES].index(key) + 1]
            first = [n for n in nxt[2] if g.LEFT_OF.get(n, True)] if nxt[0] == 'sides' else nxt[2]
            if nxt[0] == 'tilted':     # in rings as the level photos (2026-12-06: 「順序跟平視的邏輯一樣」): 0° first
                first = [n for n in first if int(n.split('_')[1][:3]) in g.TILTED_WAVES[0]]
            assert r['state'] == 'DRAW' and nxt[1] in r['why'] and all(n in r['steps'][0] for n in first), r
            assert all(os.path.exists(ws / 'v001' / 'guides' / f'{n}_guide.png') for n in first)
    assert seen[-1] == 'RUN' and 'v001/output' in r['steps'][0]                   # all seven parts drawn: the four gates


def test_claudes_order_moves_an_avatar_to_stages(synth_set, tmp_path, monkeypatch):
    import json
    ws = tmp_path / 'avatar' / 'chatgpt' / 'avatar_001'; v1 = ws / 'v001'
    some(synth_set, str(v1 / 'photos')); (v1 / 'output').mkdir()
    moved(str(v1 / 'photos' / 'head_090deg.jpg'), dy=-200)
    json.dump(dict(gates={'1 照片檢查': dict(FAIL=4, WARN=0, PASS=9)}, deliverable=False, code=dict(commit='abc1234')),
              open(v1 / 'output' / 'gates.json', 'w'))
    (v1 / 'output' / 'run_all.log').write_text('  [FAIL] 45° 全視角外殼覆蓋: x\n', encoding='utf-8')
    state = dict(waiting=dict(kind='issue', number=130, code='x'))
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(do='staged', id='t1', issue=130, why='理由。')})
    go = lambda: ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', None, state)
    r = go()
    assert r['state'] == 'DRAW' and 'v002' in r['steps'][0] and 'cp ' in r['steps'][0] and '理由' in r['why']
    # a new order is Claude's answer: nothing is waited for; and no GitHub issue is reported on (2026-12-03: the
    # issues are closed, the talk is on the Drive), whatever an old state or an old order still names
    assert state['waiting'] is None and 'report_to' not in state
    assert go()['steps'][0] == r['steps'][0]                                      # not copied yet: asked again
    some(v1 / 'photos', str(ws / 'v002' / 'photos'))
    r = go()
    assert r['state'] == 'DRAW' and '階段 1.5' in r['why'] and 'head_090deg（頭在畫面裡的高度）' in r['why']
    assert 'head_090deg' in r['steps'][0] and 'head_045deg' not in r['steps'][0]  # the photos that follow are kept
    shutil.copyfile(os.path.join(str(synth_set), 'head_090deg.jpg'), ws / 'v002' / 'photos' / 'head_090deg.jpg')
    r = go()
    assert r['state'] == 'RUN' and 'v002/output' in r['steps'][0]


def test_an_empty_newest_version_is_filled_from_the_last_one_never_started_over(synth_set, tmp_path):
    """the copy into the new version did not happen (v002/photos is empty): asking for "the front photo" again would
    make a new person; the photos are copied from v001"""
    import json
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_001'; v1 = ws / 'v001'
    some(synth_set, str(v1 / 'photos')); (v1 / 'output').mkdir()
    json.dump(dict(gates={'4 最終驗收': dict(FAIL=7, WARN=0, PASS=9)}, deliverable=False, code=dict(commit='abc1234')),
              open(v1 / 'output' / 'gates.json', 'w'))
    (ws / 'v002' / 'photos').mkdir(parents=True)
    state = dict(staged=dict(order='t1', version=2))
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, state)
    assert r['state'] == 'DRAW' and 'cp ' in r['steps'][0] and 'v001/photos' in r['steps'][0] and 'v002/photos' in r['steps'][0]
    assert '階段 1.1' not in r['why'] and '01_000deg_front' not in r['steps'][0]


def test_what_was_tried_on_a_photo_carries_into_the_next_version(synth_set, tmp_path, monkeypatch):
    """a retouch round opens a new version with the photos copied: the tries do not start again. The fourth try of
    an item is the fourth in the next version too, and is measured 1.2 times easier"""
    monkeypatch.setattr(g, 'shift_offset', lambda *a: None)   # no shift: the tries are what is tested
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_009'
    p1 = some(synth_set, str(ws / 'v001' / 'photos')); bad = os.path.join(p1, g.FULL[225] + '.jpg')
    for dy in (45, 60, 75):                     # 15 px apart: closer, `unchanged` takes it for the same picture
        shutil.copyfile(os.path.join(str(synth_set), g.FULL[225] + '.jpg'), bad); moved(bad, dy=dy)
        ns.draw_step(str(ws), 1, p1, 'me')
    p2 = some(p1, str(ws / 'v002' / 'photos')); again = os.path.join(p2, g.FULL[225] + '.jpg')
    shutil.copyfile(os.path.join(str(synth_set), g.FULL[225] + '.jpg'), again); moved(again, dy=90)
    r = ns.draw_step(str(ws), 2, p2, 'me')
    st = json.load(open(ws / 'v002' / 'guides' / 'stage.json'))
    row = [x for x in st['results'] if x['photo'] == g.FULL[225] and x['item'] == '頭頂的高度'][0]
    assert r['state'] == 'DRAW' and row['grown'] == 1.2 and row['level'] == 'FAIL'
    assert os.path.exists(ws / 'stage_log.json') and not os.path.exists(ws / 'v002' / 'guides' / 'stage_log.json')


def test_the_arm_is_the_first_run_from_the_top_of_a_column(synth_set):
    """a hip or thigh that reaches under the arm in a diagonal view is not the arm's lower edge"""
    P = g.Photos(str(synth_set)); L = g.front_lines(P.mask(g.FULL[0]))
    m = P.mask(g.FULL[45]).copy(); c = np.cos(np.radians(45))
    clean = g.arm_band(m, L, c)
    a, b = int(L['cx'] + 0.22 * L['s'] * c), int(L['cx'] + 0.60 * L['s'] * c)
    m[int(clean[1] + 0.05 * L['s']):L['floor'], a:b] = True                       # a block under one arm, 5 cm below it
    assert np.allclose(g.arm_band(m, L, c), clean, atol=1.0)


def test_the_33_are_counted_by_name(synth_set, tmp_path):
    assert set(ns.ALL33) == set(g.ALL) and len(ns.ALL33) == 33
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_009'
    photos = some(synth_set, str(ws / 'v001' / 'photos'), [n for n in g.ALL if n != 'top'])
    shutil.copyfile(os.path.join(photos, g.FULL[0] + '.jpg'), os.path.join(photos, 'extra.jpg'))   # 33 files, 32 of the spec
    r = ns.decide(str(ws), 'avatar_009', 'Gemini', 'avatar_009', None, {})
    assert r['state'] == 'DRAW' and '階段 1.6' in r['why'] and 'top' in r['steps'][0]


def test_a_photo_of_another_size_is_named_not_a_crash(synth_set, tmp_path):
    """the lines and the flipped outlines are in the front photo's pixels"""
    photos = some(synth_set, tmp_path / 'photos')
    p = os.path.join(photos, g.FULL[45] + '.jpg'); im = cv2.imread(p)
    cv2.imwrite(p, cv2.resize(im, (im.shape[1] // 2, im.shape[0] // 2)))
    st = g.make(photos, str(tmp_path / 'guides'))
    bad = [r for r in st['results'] if r['level'] == 'FAIL']
    assert st['stage'] == 4 and st['redo'] == [g.FULL[45]] and [r['item'] for r in bad] == ['大小'] and '一樣大' in bad[0]['msg']


def test_only_the_guides_of_the_stage_to_draw_are_in_the_folder(synth_set, tmp_path):
    photos = some(synth_set, tmp_path / 'photos', [g.FULL[0]]); out = str(tmp_path / 'guides')
    g.make(photos, out)
    assert sum(f.endswith('_guide.png') for f in os.listdir(out)) == 1
    some(synth_set, photos, [g.FULL[a] for a in (180, 90, 270)])
    st = g.make(photos, out)
    left = sorted(f for f in os.listdir(out) if f.endswith('_guide.png'))
    assert st['stage'] == 4 and left == sorted(st['files'].values()) and len(left) == 4     # stage 2's is gone; the four diagonals together


def test_a_photo_saved_under_another_name_is_not_asked_for_again(synth_set, tmp_path):
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_009'
    photos = some(synth_set, str(ws / 'v001' / 'photos'), [g.FULL[a] for a in (0, 45, 90, 135)])
    cv2.imwrite(os.path.join(photos, g.FULL[180] + '.png'), cv2.imread(os.path.join(str(synth_set), g.FULL[180] + '.jpg')))
    r = ns.decide(str(ws), 'avatar_009', 'Gemini', 'avatar_009', None, {})
    assert r['state'] == 'DRAW' and f'{g.FULL[180]}.png → {g.FULL[180]}.jpg' in r['why'] and '不用重畫' in r['why']
    assert '改檔名' in open(ws / 'v001' / 'guides' / 'guides.md', encoding='utf-8').read()


def test_when_the_measuring_breaks_the_executor_is_told_to_ask_claude(synth_set, tmp_path, monkeypatch):
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_009'
    photos = some(synth_set, str(ws / 'v001' / 'photos'), [g.FULL[0]])
    monkeypatch.setattr(g, 'make', lambda *a, **k: (_ for _ in ()).throw(ValueError('operands could not be broadcast')))
    r = ns.decide(str(ws), 'avatar_009', 'Gemini', 'avatar_009', None, {})
    body = open(ws / 'issue.md', encoding='utf-8').read()
    assert r['state'] == 'ESCALATE' and '不要重畫' in r['why'] and '/message/' in r['steps'][0] and 'NNNN_gemini' in r['steps'][0] and '--waiting-message' in r['steps'][-1]
    assert 'operands could not be broadcast' in body and '由 **Gemini** 發' in body and g.FULL[0] in body


# ---- 1.1.0: the garments of the front and the back photo, carried to the other angles on the fitted template

def test_garment_lines_come_from_the_front_and_back_photo_on_a_fitted_body(synth_set, tmp_path):
    """front + back + left side: the template is fitted to their outlines, the front and the back photo are put on
    it, and seen from 45 deg the garments' edges are where the photo of that angle has them"""
    import shape_guide as sg
    P = g.Photos(str(synth_set)); L = g.front_lines(P.mask(g.FULL[0]))
    use = (0, 180, 90)
    S = sg.Shape({a: P.image(g.FULL[a]) for a in use}, {a: P.mask(g.FULL[a]) for a in use}, L, cache=str(tmp_path))
    assert S.garments and S.skin and S.skin not in S.garments.values()
    for a in (45, 135, 225, 315):
        d = S.measure(P.image(g.FULL[a]), P.mask(g.FULL[a]), a)
        assert d and max(d.values()) < 12.0, (a, d)                        # mm; a perfect photo follows the line
        X, _ = sg.surface(S.V, S.F, S.cam(a), (sg.SIZE, sg.SIZE))
        m = cv2.resize(P.mask(g.FULL[a]).astype(np.uint8), (sg.SIZE, sg.SIZE), interpolation=cv2.INTER_NEAREST) > 0
        assert g.differ(~np.isnan(X[..., 0]), m) < 16.0                     # the body's outline: near, not exact
    # a photo whose garments sit 4 cm lower does not follow the line
    d = int(0.04 * L['s']); M = np.float32([[1, 0, 0], [0, 1, d]]); size = P.image(g.FULL[45]).shape[1::-1]
    low = cv2.warpAffine(P.image(g.FULL[45]), M, size, borderValue=(255, 255, 255))
    low_mask = cv2.warpAffine(P.mask(g.FULL[45]).astype(np.uint8), M, size) > 0
    was, now = S.measure(P.image(g.FULL[45]), P.mask(g.FULL[45]), 45), S.measure(low, low_mask, 45)
    assert max(now.values()) > max(was.values()) + 15.0, (was, now)
    # the same outlines are fitted once
    assert [f for f in os.listdir(tmp_path) if f.startswith('shape_')]


def test_garment_lines_go_all_the_way_round(synth_set, tmp_path):
    """the user, 2026-11-29, looking at the 45 deg guide: the lines stopped at the axis (only the half the front photo
    sees) and the trousers had a short stroke of waistband. The side photos fill in her flanks, a hem is a level line
    round each leg at the height the front photo gives, and the mixed-colour rim of a photo is not read"""
    import shape_guide as sg
    from part_compare import edge_distance as pc_edge
    P = g.Photos(str(synth_set)); L = g.front_lines(P.mask(g.FULL[0]))
    use = (0, 180, 90, 270)
    S = sg.Shape({a: P.image(g.FULL[a]) for a in use}, {a: P.mask(g.FULL[a]) for a in use}, L, cache=str(tmp_path))
    assert set(S.fill) == {90, 270} and set(S.sources) == {0, 180}
    for a in (45, 225):
        both, figure = S.seen(a)
        alone, _ = sg.carry(S.V, S.F, S.sources, {b: S.cam(b) for b in S.sources}, S.cam(a), shape=(S.size, S.size))
        k = both > 0; only = alone > 0
        assert k.sum() > only.sum() and (both[only] == alone[only]).all()     # the side photos add, and change nothing
        # every column of the trunk at the waist has a label: the waistband can be drawn across the whole figure
        X, _ = sg.surface(S.V, S.F, S.cam(a), (S.size, S.size)); h = np.nan_to_num(X[..., 1], nan=-1) - S.low
        band = figure & (h > 0.56 * S.tall) & (h < 0.66 * S.tall)
        cols = np.flatnonzero(band.any(0)); got = np.flatnonzero((band & k).any(0))
        assert len(got) > 0.9 * len(cols), (a, len(got), len(cols))
        d = S.measure(P.image(g.FULL[a]), P.mask(g.FULL[a]), a)
        assert d and max(d.values()) < 12.0, (a, d)
    if '下身的衣物' in S.garments:
        legs = S.hems                                   # long trousers: a hem on each leg, near the ankle, the same height
        assert set(legs) == {-1, 1} and abs(legs[-1] - legs[1]) < 0.03 and all(v - S.low < 0.2 * S.tall for v in legs.values())
        im = np.full(L['shape'] + (3,), 255, np.uint8)
        S.draw(im, 45, colours={'下身的衣物': (1, 2, 3)})
        rows = np.flatnonzero((im == (1, 2, 3)).all(2).any(1)); floor = L['floor']
        assert (rows > floor - 0.2 * (floor - L['top'])).any() and (rows < floor - 0.3 * (floor - L['top'])).any()   # hems and waistband
    # the outline of the body goes round the head too: rows of ellipses, the front photo's width by the side photo's depth
    for a in (45, 315):
        ring = sg.head_ring(P.mask(g.FULL[0]), P.mask(g.FULL[90]), L, a)
        neck = int(L['floor'] - sg.NECK * (L['floor'] - L['top'])) - 20
        d = 1000 * pc_edge(ring[:neck], P.mask(g.FULL[a])[:neck]) / L['s']
        assert d < 8.0, (a, d)                                                # mm; the hull of four photos is 22-25
    assert (sg.head_ring(P.mask(g.FULL[0]), P.mask(g.FULL[90]), L, 45)
            == sg.head_ring(P.mask(g.FULL[0]), P.mask(g.FULL[270]), L, 45, side_angle=270)).mean() > 0.995   # either side photo
    im = np.full(L['shape'] + (3,), 255, np.uint8)
    S.draw(im, 45, body=(9, 8, 7))
    rows = np.flatnonzero((np.abs(im.astype(int) - (9, 8, 7)).sum(2) < 30).any(1))
    assert rows[0] > L['top'] + 0.10 * (L['floor'] - L['top'])                # the outline has no head: the model picture shows it
    # the rim of a source photo is not read
    rim = P.mask(g.FULL[0]) & ~(cv2.erode(P.mask(g.FULL[0]).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    assert S.size == P.mask(g.FULL[0]).shape[0] and not (S.sources[0][rim] > 0).any()          # and at the photos' own size


def test_without_a_side_photo_there_is_no_shape_and_the_old_guides_stand(synth_set, tmp_path):
    photos = some(synth_set, tmp_path / 'p', [g.FULL[a] for a in (0, 180)])
    P = g.Photos(photos); L = g.front_lines(P.mask(g.FULL[0]))
    shape, why = g.body_shape(P, L)
    assert shape is None and '側面照' in why
    st = g.make(photos, str(tmp_path / 'out'))                               # the left side: no garments' lines yet
    assert st['stage'] == 3 and '衣服的邊線' not in open(st['guides'], encoding='utf-8').read()


def test_drawn_on_the_template_the_left_side_must_follow_its_outline(synth_set, tmp_path, monkeypatch):
    """everything is drawn by an AI: nobody stands any way before the photos say so. The template's stance is the
    definition, and the left side photo is measured against it (the user, 2026-11-29). Photos drawn before that are
    not (stance=False): their stance is their own"""
    photos = some(synth_set, tmp_path / 'p', [g.FULL[a] for a in (0, 180, 90)])
    assert g.status(photos)['stage'] == 3 and g.status(photos)['draw'] == [g.FULL[270]]          # as before
    # this set's front photo was not drawn on the template: with the stance binding it is the first to be mended
    first = g.status(photos, stance=True)
    assert first['stage'] == 1 and '模板的正面外形' in [r['item'] for r in first['results'] if r['level'] == 'FAIL']
    for k in ('FRONT_SHAPE_FAIL', 'POSE_FAIL', 'FACE_FAIL', 'BAND_FAIL', 'WIDTH_FAIL', 'DIAG_CENTRE_FAIL', 'FACE_OUTLINE_FAIL'):
        monkeypatch.setattr(g, k, 999.0)    # here: the side photo (this figure's face is not the model's)
    st = g.status(photos, stance=True)
    bad = [r for r in st['results'] if r['level'] == 'FAIL']
    assert st['stage'] == 3 and st['redo'] == [g.FULL[90]] and [r['item'] for r in bad] == ['模板的側面外形']    # the part-by-part limit is off here
    assert bad[0]['value'] > g.STANCE_FAIL and '模型圖' in bad[0]['msg']
    # a figure that stands as the template does follows it
    import shape_guide as sg
    P = g.Photos(photos); L = g.front_lines(P.mask(g.FULL[0]))
    _, side, _, _ = sg.model_picture(P.mask(g.FULL[0]).shape[0], g.FRONT_HEIGHT[0], 90.0, parts=True)      # the model of the guide
    im = np.full(P.image(g.FULL[0]).shape, 255, np.uint8); im[side] = (90, 90, 90)
    cv2.imwrite(os.path.join(photos, g.FULL[90] + '.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    res = [r for r in g.check_stage(g.Photos(photos), 'sides', stance=True) if r['item'] == '模板的側面外形']
    assert len(res) == 1 and res[0]['level'] == 'PASS' and res[0]['value'] < 2.0


def test_a_new_avatar_is_drawn_on_the_template_and_an_order_can_keep_only_the_defining_photos(synth_set, tmp_path, monkeypatch):
    import json
    # a new avatar: the stance of the template is binding from the start
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_009'; ws.mkdir(parents=True); state = {}
    r = ns.decide(str(ws), 'avatar_009', 'Gemini', 'avatar_009', None, state)
    assert r['state'] == 'DRAW' and state['staged']['stance'] is True
    assert os.path.exists(ws / 'v001' / 'guides' / (g.FULL[0] + '_guide.png'))                   # the first photo has an outline
    # Claude's order for an avatar that has 33 photos: keep the front and the back photo, draw the rest again
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_001'; v1 = ws / 'v001'
    some(synth_set, str(v1 / 'photos')); (v1 / 'output').mkdir()
    json.dump(dict(gates={'4 最終驗收': dict(FAIL=17, WARN=0, PASS=9)}, deliverable=False, code=dict(commit='abc1234')),
              open(v1 / 'output' / 'gates.json', 'w'))
    monkeypatch.setattr(ns, 'orders', lambda: {'gemini/avatar_001': dict(do='staged', id='t2', issue=84, why='理由。', stance=True,
                                                                         keep=[g.FULL[0], g.FULL[180]])})
    for k in ('FRONT_SHAPE_FAIL', 'POSE_FAIL', 'FACE_FAIL', 'BAND_FAIL', 'WIDTH_FAIL', 'DIAG_CENTRE_FAIL'):
        monkeypatch.setattr(g, k, 999.0)    # a front photo that is on the template
    state = {}
    # what was tried on the photos: the kept ones keep theirs (they are the same photos), the others start again
    json.dump({g.FULL[180]: ['a', 'b', 'c'], g.FULL[225]: ['d', 'e', 'f']}, open(ws / 'stage_log.json', 'w'))
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, state)
    step = r['steps'][0]
    assert json.load(open(ws / 'stage_log.json')) == {g.FULL[180]: ['a', 'b', 'c']}
    assert g.FULL[225] in json.load(open(ws / 'stage_log_before_v002.json'))
    assert r['state'] == 'DRAW' and g.FULL[0] + '.jpg' in step and g.FULL[180] + '.jpg' in step and '*.jpg' not in step
    assert g.FULL[90] not in step and state['staged'] == dict(order='t2', version=2, stance=True, follow=False)
    some(v1 / 'photos', str(ws / 'v002' / 'photos'), [g.FULL[0], g.FULL[180]])
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, state)
    assert r['state'] == 'DRAW' and '階段 1.3' in r['why'] and g.FULL[90] in r['steps'][0]
    # an order that keeps nothing: all 33 again, the front photo first, the old front photo kept for her look only
    monkeypatch.setattr(ns, 'orders', lambda: {'gemini/avatar_001': dict(do='staged', id='t3', issue=84, why='理由。', stance=True, keep=[])})
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, state)
    assert r['state'] == 'DRAW' and '整組重畫' in r['why'] and '/*.jpg' not in r['steps'][0] and ns.LOOK in r['steps'][0]
    assert ns.LOOK_HEADS in r['steps'][0] and 'head_*.jpg' in r['steps'][0]      # the old close-ups too, as the look; no photo is copied
    assert state['staged'] == dict(order='t3', version=3, stance=True, follow=False)
    (ws / 'v003' / 'photos').mkdir(parents=True); shutil.copy(v1 / 'photos' / (g.FULL[0] + '.jpg'), ws / 'v003' / ns.LOOK)
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, state)
    assert r['state'] == 'DRAW' and '階段 1.1' in r['why'] and g.FULL[0] in r['steps'][0]
    # the look goes as a sheet of pieces the program cuts (the whole old photo gets copied by the image AI), never whole
    assert g.LOOK_SHEET in r['steps'][0] and ns.LOOK not in r['steps'][0].replace('look_reference', ns.LOOK).split('這一張要交的是')[1].split('。')[0]
    assert '站姿' in r['steps'][0] and os.path.exists(ws / 'v003' / g.LOOK_SHEET) and os.path.exists(ws / 'v003' / 'guides' / (g.FULL[0] + '_guide.png'))


def test_the_front_photo_stands_as_the_template_in_its_guide(synth_set, tmp_path):
    """the user, 2026-11-29: the front photo has to match its guide too; where it does not, it is mended. Gemini's
    front photo (drawn before there was a guide) has the legs together, 56 mm closer than the template's: 28 mm off
    in the middle of each leg. What is measured is where the legs are, not how thick: her build is her own"""
    import shape_guide as sg
    size = 1024; t, (top, floor), _ = sg.first_outline(size, g.FRONT_HEIGHT[0]); s = (floor - top) / 1.65
    same = g.leg_centres(t, top, floor, size / 2, s)
    assert not np.isnan(same).any() and (same[:, 0] < 0).all() and (same[:, 1] > 0).all()          # a leg on each side
    thick = cv2.dilate(t.astype(np.uint8), np.ones((1, 15), np.uint8)) > 0                         # thicker legs, the same place
    assert np.nanmean(np.abs(g.leg_centres(thick, top, floor, size / 2, s) - same)) < 2.0
    joined = np.zeros_like(t); rows = np.arange(int(top + 0.55 * (floor - top)), int(floor))
    joined[rows, size // 2 - 60:size // 2 + 60] = True                                             # legs together: one run
    closer = g.leg_centres(joined, top, floor, size / 2, s)
    assert np.nanmean(np.abs(closer - same)) > g.POSE_FAIL and (closer[:, 0] < 0).all() and (closer[:, 1] > 0).all()
    # only an avatar drawn on the template is measured against it
    P = g.Photos(str(synth_set))
    assert not [r for r in g.check_front(P) if '站姿' in r['item']]
    r = [r for r in g.check_front(P, stance=True) if '站姿' in r['item']]
    assert len(r) == 1 and r[0]['unit'] == 'mm' and r[0]['limit'] == g.POSE_FAIL and ('併攏' in r[0]['msg'] or '張開' in r[0]['msg'])
    # her build is the template's too: the outline below the neck. A figure that is the template passes; this set's does not
    b = [r for r in g.check_front(P, stance=True) if r['item'] == '模板的正面外形']
    assert len(b) == 1 and b[0]['level'] == 'FAIL' and b[0]['limit'] == g.FRONT_SHAPE_FAIL
    full = P.mask(g.FULL[0]).shape[0]; t, _, _ = sg.first_outline(full, g.FRONT_HEIGHT[0])
    d = tmp_path / 'on_template'; d.mkdir()
    cv2.imwrite(str(d / (g.FULL[0] + '.jpg')), np.where(t[..., None], 90, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
    ok = {r['item']: r for r in g.check_front(g.Photos(str(d)), stance=True)}
    assert ok['模板的正面外形']['level'] == 'PASS' and ok['模板的正面外形']['value'] < 2.0 and ok['模板的站姿（腿）']['level'] == 'PASS'


def test_the_first_guide_shows_the_templates_face_and_the_front_photo_is_measured_against_it(synth_set):
    """the user, 2026-11-29: can the eyes, nose, mouth and chin be drawn from the template too? The template has a
    face; the landmark finder reads it, and each landmark is kept on the template's surface (data/mh_face.npz)"""
    import shape_guide as sg
    size = 2048; m, (top, floor), _ = sg.first_outline(size, g.FRONT_HEIGHT[0]); pts, parts = sg.first_outline.face
    assert pts.shape == (468, 2) and set(parts) == set(sg.FACE_PARTS)
    h = floor - top
    assert (pts[:, 1] > top).all() and (pts[:, 1] < top + 0.16 * h).all() and (np.abs(pts[:, 0] - size / 2) < 0.06 * h).all()
    assert m[np.round(pts[:, 1]).astype(int), np.round(pts[:, 0]).astype(int)].mean() > 0.97          # on the head
    centre = lambda k: pts[np.unique(parts[k])].mean(0)
    assert centre('brow_l')[1] < centre('eye_l')[1] < centre('nose')[1] < centre('lips')[1] < pts[np.unique(parts['oval'])][:, 1].max()
    assert abs(centre('eye_l')[1] - centre('eye_r')[1]) < 0.004 * h and centre('eye_r')[0] < size / 2 < centre('eye_l')[0] or centre('eye_l')[0] < size / 2 < centre('eye_r')[0]
    # what the front photo is made from is the model picture itself: the figure shaded, no line drawn over it
    im, kind = g.guide_first(size)
    grey = (np.ptp(im.astype(int), axis=2) < 6) & (im[..., 0] < 235)
    assert kind == 'first' and im.shape == (size, size, 3) and (im[0, 0] == 255).all()
    assert g.differ(grey, m) < 1.5 and len(np.unique(im[m][:, 0])) > 60            # the same figure, in many shades
    assert not grey[~cv2.dilate(m.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)].any()      # nothing beside it
    canvas = np.full((size, size, 3), 255, np.uint8); g.draw_face(canvas, pts, parts)
    for name, colour in g.FACE_COLOUR.items():                                     # the lines of a face, for the later guides
        assert (np.abs(canvas.astype(int) - colour).sum(2) < 40).any(), name
    # a face moved 3 cm down the photo is off the lines
    s_ = h / 1.65; moved = pts + [0, 0.03 * s_]
    worst = max(1000 * float(np.linalg.norm(moved[np.unique(i)].mean(0) - pts[np.unique(i)].mean(0))) / s_ for k, i in parts.items() if k in g.FACE_WORD)
    assert worst > g.FACE_FAIL
    # the finder reads a full-body front photo (its head enlarged); a picture without a face gives nothing
    P = g.Photos(str(synth_set)); L = g.front_lines(P.mask(g.FULL[0]))
    found = g.face_in_photo(P.image(g.FULL[0]), L['top'], L['floor'], L['cx'])
    assert found is None or found.shape == (468, 2)
    assert g.face_in_photo(np.full((512, 512, 3), 255, np.uint8), 40, 470, 256) is None


def test_a_part_of_the_body_that_is_off_is_not_hidden_by_the_rest(tmp_path):
    """the user, 2026-11-29: the model picture is a C cup and the front photo is drawn an F cup: what then? The mean
    over the whole outline hides it (Gemini's front photo passed at 7.3 mm with her waist 16 mm off). Each part of
    the body is measured on its own rows; the worst one is the item"""
    import shape_guide as sg
    size = 1024; t, (top, floor), _ = sg.first_outline(size, g.FRONT_HEIGHT[0]); s_ = (floor - top) / 1.65; h = floor - top
    assert g.worst_band(t, t, top, floor, s_)[0] == 0
    wide = t.copy(); r0, r1 = int(floor - 0.74 * h), int(floor - 0.68 * h)                 # the chest, 6 cm of height
    grow = int(round(0.022 * s_))                                                           # 22 mm wider on each side
    wide[r0:r1] = cv2.dilate(t[r0:r1].astype(np.uint8), np.ones((1, 2 * grow + 1), np.uint8)) > 0
    half = 0.16 * h; cols = (int(size / 2 - half), int(size / 2 + half))
    import part_compare
    neck = int(floor - sg.NECK * h)
    whole = 1000 * part_compare.edge_distance(t[neck:], wide[neck:]) / s_
    mm, name = g.worst_band(t, wide, top, floor, s_, cols)
    assert whole < g.FRONT_SHAPE_FAIL and name == '胸' and mm > 2 * whole, (whole, mm, name)       # the mean passes; the chest does not hide
    # as a photo: drawn on the model but for the chest
    d = tmp_path / 'p'; d.mkdir(); full = 2048
    T, (t0, t1), _ = sg.first_outline(full, g.FRONT_HEIGHT[0]); hh = t1 - t0; W = T.copy()
    a, b = int(t1 - 0.75 * hh), int(t1 - 0.67 * hh); k = int(round(0.03 * hh / 1.65))
    W[a:b] = cv2.dilate(T[a:b].astype(np.uint8), np.ones((1, 2 * k + 1), np.uint8)) > 0
    cv2.imwrite(str(d / (g.FULL[0] + '.jpg')), np.where(W[..., None], 90, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
    res = {r['item']: r for r in g.check_front(g.Photos(str(d)), stance=True)}
    assert res['模板的正面外形']['level'] == 'PASS' and res['模板的正面外形（最差的部位）']['level'] == 'FAIL'
    assert '胸' in res['模板的正面外形（最差的部位）']['msg']


def test_a_figure_picks_the_build_of_its_model_and_whoever_draws_is_told(tmp_path):
    """the user, 2026-11-29: every figure first picks the build of its model (cup size, weight, height), then the
    model picture is made; default F cup, 45 kg, 165 cm; whoever draws has to know these numbers too"""
    import model_build as mb
    assert mb.DEFAULT == dict(cup='F', kg=45.0, cm=165.0)
    rec = mb.shipped(); m = rec['measured']
    assert rec['build'] == dict(cup='F', kg=45.0, cm=165.0) and abs(m['kg'] - 45.0) < 0.5 and m['cup'] == 'F'
    assert abs(m['breast_ml'] - mb.CUPS['F']) < 40 and list(mb.CUPS) == sorted(mb.CUPS) and sorted(mb.CUPS.values()) == list(mb.CUPS.values())
    # the model in the repository is that body: weighed again from its file
    again = mb.measure(os.path.join(os.path.dirname(mb.__file__), 'data', 'mh_template.npz'))
    assert abs(again['kg'] - m['kg']) < 0.2 and abs(again['bust_cm'] - m['bust_cm']) < 0.5 and again['bust_cm'] - again['underbust_cm'] > 20
    # the default build is the one in the repository, whatever the spelling; another one needs a folder to be made in
    npz, same = mb.ensure(dict(cup='f', kg=45, cm=165))
    assert npz.endswith(os.path.join('data', 'mh_template.npz')) and same == rec and mb.ensure()[1] == rec
    with pytest.raises(RuntimeError):
        mb.ensure(dict(cup='C', kg=52, cm=165))
    # whoever draws is told: in guides.md of every stage and in the step next_step prints
    said = mb.words(rec)
    assert 'F 罩杯' in said and '45 公斤' in said and '165 公分' in said and '胸圍' in said and '腰圍' in said
    photos = tmp_path / 'p'; photos.mkdir()
    st = g.make(str(photos), str(tmp_path / 'guides'), stance=True)
    assert st['model'] == rec and said in open(st['guides'], encoding='utf-8').read()
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_007'; ws.mkdir(parents=True)
    r = ns.decide(str(ws), 'avatar_007', 'Gemini', 'avatar_007', None, {})
    assert r['state'] == 'DRAW' and said in r['steps'][0] and g.SHEET_FILE in r['steps'][0]


def test_every_photo_is_handed_over_with_the_photos_it_is_drawn_from(synth_set, tmp_path):
    """the user, 2026-11-29: do the later pictures stress that the earlier ones are the reference? Only the front
    photo was named, once, at the end of guides.md (and before there was a front photo). Each photo now names the
    photos it comes from; the step next_step prints lists their paths"""
    P = g.Photos(str(synth_set)); F = g.FULL
    assert g.references(F[0], P) == [] and g.references(F[180], P) == [F[0]]
    assert g.references(F[90], P) == [F[0], F[180]] and g.references(F[270], P)[0] == F[90]         # the flip's source first
    assert g.references(F[45], P) == [F[0], F[90], F[180]] and g.references(F[315], P)[0] == F[45]
    assert g.references('head_045deg', P)[0] == F[45] and 'head_000deg' in g.references('head_045deg', P)
    assert g.references('head_000deg', P) == [F[0]]
    # a tilted photo's third image is its ring's photo of the level photo's main reference (decision 41, PR 420)
    assert g.references('el30_135deg', P) == [F[135], 'el30_180deg'] and set(g.references('top', P)) == {F[0], F[180], F[90], F[270]}
    # only photos that are there: with the front photo alone the back photo has one reference
    photos = some(synth_set, tmp_path / 'p', [F[0]])
    assert g.references(F[90], g.Photos(photos)) == [F[0]]
    st = g.make(photos, str(tmp_path / 'guides'))
    said = open(st['guides'], encoding='utf-8').read()
    assert st['references'] == {F[180]: [F[0]]} and '同一個人' in said and '會畫出另一個人' in said
    assert st['hand'][F[180]][1].endswith(g.SHEET_FILE) and st['hand'][F[180]][2].endswith(F[0] + '.jpg')   # the back: the model from five sides, then the front photo
    assert st['hand'][F[180]][2] in said                                                          # the list names it
    # every image says its size, and so does the photo to draw (the person, 2026-12-06: 「每一個ref 都要寫他是1024x1024，
    # 要他輸出的也要寫1024x1024」)
    w_ = g.size_of(st['hand'][F[180]][2])[0]                                                     # the synthetic set is 2048
    assert f'`{st["hand"][F[180]][2]}`　（{w_} × {w_} 像素）' in said and f'{w_} x {w_} pixels) ' in said
    assert f'Draw at {w_} x {w_} pixels' in said and f'畫出來的圖也是 {w_} × {w_} 像素' in said and f'{w_} x {w_} pixels).' in said
    assert all(f'`{h}`　（' in said for h in st['hand'][F[180]])                               # the model's five sides too
    assert '不可以一個像素對一個像素地照它' in said and 'do not match it pixel for pixel' in said    # the person: the five sides are scaled
    # nothing to refer to before the front photo, and the step says so by naming none
    empty = tmp_path / 'e'; empty.mkdir()
    st = g.make(str(empty), str(tmp_path / 'g0'))
    assert st['references'] == {F[0]: []} and len(st['hand'][F[0]]) == 2      # the guide and the model's five sides, no look yet
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_005'; (ws / 'v001' / 'photos').mkdir(parents=True)
    r = ns.decide(str(ws), 'avatar_005', 'Gemini', 'avatar_005', None, {})
    assert r['state'] == 'DRAW' and F[0] + '.jpg' not in r['steps'][0].split('畫這')[0]
    some(synth_set, str(ws / 'v001' / 'photos'), [F[0]])
    for k in ('FRONT_SHAPE_FAIL', 'POSE_FAIL', 'FACE_FAIL', 'BAND_FAIL', 'WIDTH_FAIL', 'DIAG_CENTRE_FAIL'):
        setattr(g, k, 999.0)
    try:
        r = ns.decide(str(ws), 'avatar_005', 'Gemini', 'avatar_005', None, {})
    finally:
        g.FRONT_SHAPE_FAIL, g.POSE_FAIL, g.FACE_FAIL, g.BAND_FAIL, g.WIDTH_FAIL, g.DIAG_CENTRE_FAIL = 8.0, 10.0, 9.0, 12.0, 5.0, 15.0
    assert '階段 1.2' in r['why'] and '這一張要交的是' in r['steps'][0] and os.path.join('photos', F[0] + '.jpg') in r['steps'][0]


def test_three_images_for_a_photo_and_the_front_photo_is_never_let_through(synth_set, tmp_path):
    """Gemini, 2026-11-30: its image tool takes three images, four were asked for; and handed the whole old front photo
    it copies it. Every photo lists three at most: its guide, the model from five sides, one for the look (the look
    sheet for the front photo of a figure drawn again). The front photo is not waived after MAX_TRIES"""
    ph = tmp_path / 'photos'; ph.mkdir(); out = tmp_path / 'guides'
    sheet = g.look_sheet(os.path.join(synth_set, g.FULL[0] + '.jpg'), str(tmp_path / g.LOOK_SHEET))
    assert sheet and cv2.imread(sheet).shape[:2] == (1024, 1024)             # the size the SOP asks for
    st = g.make(str(ph), str(out), look=dict(sheet=sheet, heads=None))
    hand = st['hand'][g.FULL[0]]
    assert len(hand) == g.MAX_IMAGES and hand[0].endswith('_tool.png') and hand[1].endswith(g.SHEET_FILE) and hand[2] == sheet   # the guide without points
    text = (out / 'guides.md').read_text(encoding='utf-8')
    assert '不多不少' in text and '長相表' in text
    assert '固定不動的柔光' in text and '光不跟著相機轉' in text and 'the light does not follow the camera' in text    # every photo is told the scene
    assert '這一張：相機在人的' in text and '{camera' not in text                                   # and where its own camera stands (2026-12-02)
    assert text.count('不要加任何配件') >= 1 and 'no earbuds' in text       # every photo, not only the pasted guides (2026-12-01)
    # the back: the model, the model from five sides as with the front photo, then the front photo (the person,
    # 2026-12-05: 「背面也要跟正面一樣，2nd 也是 模型的五個方向」「只改第二個，第三不動」)
    some(synth_set, str(ph), [g.FULL[0]])
    st = g.make(str(ph), str(out), look=dict(original=os.path.join(synth_set, g.FULL[0] + '.jpg')))
    back = st['hand'][g.FULL[180]]
    assert back[0].endswith('_tool.png') and back[1].endswith(g.SHEET_FILE)          # the model picture with no points or lines and os.path.isfile(back[1]) and os.path.basename(back[2]) == g.FULL[0] + '.jpg' and len(back) == 3
    assert 'the model from five sides' in (out / 'guides.md').read_text(encoding='utf-8')
    some(synth_set, str(ph), [g.FULL[0], g.FULL[180]])
    st = g.make(str(ph), str(out))
    left = st['hand'][g.FULL[90]]                  # after the front photo: the guide and the photos it comes from, no model sheet
    assert left[0].endswith('_tool.png')                                               # a side: the model picture, no points or lines
    assert all(len(v) <= g.MAX_IMAGES for v in st['hand'].values()) and [os.path.basename(x) for x in left[1:]] == [g.FULL[0] + '.jpg', g.FULL[180] + '.jpg']   # a side: the front photo, then the one drawn before it (「側面的23對調」)
    assert not any(x.endswith(g.SHEET_FILE) for x in left)
    # a front photo that does not follow the model, tried MAX_TRIES times: still to be redrawn
    moved(str(ph / (g.FULL[0] + '.jpg')), dy=-200)
    log = {g.FULL[0]: ['a', 'b', 'c']}
    st = g.status(str(ph), log, stance=True)
    assert st['stage'] == 1 and g.FULL[0] in st['redo'] and not st['waived']


def test_a_go_after_the_front_photo_stopped_gives_more_tries(synth_set, tmp_path, monkeypatch):
    """ChatGPT, v095: the front photo was drawn five times, STOP; the person said go, it was registered with --said, and
    the answer stayed STOP (the go was read only at the round limit). A go gives FRONT_TRIES more, the old tries kept
    aside in the log"""
    import json
    ws = tmp_path / 'avatar' / 'chatgpt' / 'avatar_001'; ph = ws / 'v001' / 'photos'
    some(synth_set, str(ph), [g.FULL[0]]); moved(str(ph / (g.FULL[0] + '.jpg')), dy=-200)
    json.dump({g.FULL[0]: ['a', 'b', 'c', 'd', 'e']}, open(ws / 'stage_log.json', 'w'))
    state = dict(staged=dict(order=None, version=1, stance=True))
    # through the whole of next_step (ChatGPT, 0004: decide cleared the stop before draw_step could read the go)
    go = lambda: ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', None, state)
    r = go()
    assert r['state'] == 'STOP' and '正面照畫了' in r['why'] and state['stopped_at']
    at = state['stopped_at']
    r2 = go()
    assert r2['state'] == 'STOP' and state['stopped_at'] == at and '--posted' in r2['steps'][1]      # asked again: the same stop; its message until it is registered
    state['stop_posted'] = '0009_chatgpt_停下來等Claude看'
    assert '/message/' not in go()['steps'][0]
    state['said'] = dict(text='go', at='2099-01-01T00:00:00+00:00')
    r = go()
    assert r['state'] == 'DRAW' and 'stopped' not in state and state['go'].startswith('said:')
    log = json.load(open(ws / 'stage_log.json'))
    assert g.FULL[0] not in log and log['_before_go']                     # the old tries are set aside, not thrown away
    assert go()['state'] == 'DRAW'                                         # the same go is not needed again
    assert len(json.load(open(ws / 'stage_log.json'))[g.FULL[0]]) == 1     # the photo that is there is the first of the new five


def test_a_front_photo_is_1024_or_2048_as_it_was_drawn(synth_set, tmp_path):
    """the user, 2026-11-30: the scripts take 1024 or 2048 and a photo is never rescaled (Gemini's tool gives 1024 and
    nothing else). Another size is sent back on the first photo, not after 33 (ChatGPT drew them all at 1254)"""
    full = cv2.imread(os.path.join(synth_set, g.FULL[0] + '.jpg'))
    for side, ok in ((900, False), (1024, True)):       # 1254 is reduced by the program (photo_size); 900 cannot be
        ws = tmp_path / str(side) / 'avatar' / 'chatgpt' / 'avatar_001'; ph = ws / 'v001' / 'photos'; ph.mkdir(parents=True)
        cv2.imwrite(str(ph / (g.FULL[0] + '.jpg')), cv2.resize(full, (side, side), interpolation=cv2.INTER_AREA))
        state = dict(staged=dict(order=None, version=1, stance=False), front_ok=ns.front_digest(str(ph)))
        r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', None, state)
        assert r['state'] == 'DRAW'
        if ok:
            assert '階段 1.2' in r['why']                 # 1024 is a size of the spec: on to the back photo
        else:
            assert '階段 1.1' in r['why'] and '大小' in r['why']
            text = (ws / 'v001' / 'guides' / 'guides.md').read_text(encoding='utf-8')
            assert '900 × 900' in text and '規格是 1024 × 1024' in text and '不可以放大或縮小' in text


def test_every_part_that_is_done_is_told_and_its_files_go_to_the_drive(synth_set, tmp_path):
    """the user, 2026-11-30: nobody knew where an avatar was until a whole round was over. When a part of stage 1 is
    drawn and measured its photos go to the Drive and a message says so, once"""
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_001'; ph = ws / 'v001' / 'photos'
    some(synth_set, str(ph), [g.FULL[0], g.FULL[180]])
    # the back photo released too (2.66.56: it waits for a review before the sides)
    state = dict(staged=dict(order=None, version=1, stance=False), front_ok=ns.front_digest(str(ph)),
                 back_ok=ns.front_digest(str(ph), g.FULL[180]))
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, state)
    assert r['state'] == 'DRAW' and '階段 1.3' in r['why']
    assert 'avatar/gemini/avatar_001/v001/' in r['steps'][2] and g.FULL[180] + '.jpg' in r['steps'][2] and 'state_machine.html' in r['steps'][2]
    assert '進度_階段1.2完成' in r['steps'][3] and '/message/' in r['steps'][3]
    note = (ws / 'progress.md').read_text(encoding='utf-8')
    assert note.startswith('球在：gemini（接著畫 階段 1.3）') and '階段 1.2' in note and '翻轉的輪廓' in note
    again = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, state)
    assert again['state'] == 'DRAW' and '/message/' not in ' '.join(again['steps'])   # told once


def test_a_released_front_photo_is_not_sent_back_when_its_numbers_move(synth_set, tmp_path):
    """Gemini, v040: the front photo the person had said ok to was enlarged from 1024 to 2048 by photo_size.py; measured
    again it was 8.2 mm from the model where it had been 7.7 (limit 8), was sent back, and with the four tries before
    it made five: STOP. A released photo was measured and looked at as it was drawn; it is not measured out again"""
    import json
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_001'; ph = ws / 'v001' / 'photos'
    some(synth_set, str(ph), [g.FULL[0]]); moved(str(ph / (g.FULL[0] + '.jpg')), dy=-200)     # does not follow the model
    json.dump({g.FULL[0]: ['a', 'b', 'c', 'd']}, open(ws / 'stage_log.json', 'w'))
    state = dict(staged=dict(order=None, version=1, stance=True))
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, dict(state))
    assert r['state'] == 'STOP'                                              # not released: the fifth try stops it
    json.dump({g.FULL[0]: ['a', 'b', 'c', 'd']}, open(ws / 'stage_log.json', 'w'))
    state.update(front_ok=ns.front_digest(str(ph)), stopped='正面照畫了 5 次', stopped_kind='front', stopped_at='2026-11-30T00:00:00+00:00')
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, state)
    assert r['state'] == 'DRAW' and '階段 1.2' in r['why'] and 'stopped' not in state


def test_what_the_flow_makes_is_1024(tmp_path):
    """the user, 2026-11-30: the whole flow is 1024 x 1024 by default and the SOP asks for nothing else. The model
    picture the front photo is made from, and each view of the model sheet, are that size"""
    import check_turnaround as ct
    assert ct.FRAME_SPEC == 1024 and ct.FRAME_SPEC in ct.FRAME_SIZES
    st = g.make(str(tmp_path / 'none'), str(tmp_path / 'guides')) if (tmp_path / 'none').mkdir() is None else None
    first = cv2.imread(str(tmp_path / 'guides' / (g.FULL[0] + '_guide.png')))
    assert first.shape[:2] == (1024, 1024)
    assert cv2.imread(str(tmp_path / 'guides' / g.SHEET_FILE)).shape[:2] == (1024, 1024)     # the person, 2026-12-06
    assert '1024 × 1024' in ' '.join(ns.MUST) and '2048' not in ' '.join(ns.MUST)


def test_a_tool_that_cannot_give_1024_draws_on_a_margin_that_is_cut_off(synth_set, tmp_path):
    """the user, 2026-11-30: ChatGPT's image tool gives 1254 x 1254 and nothing else, and its photos are not rescaled:
    "應該是把多的 230 pixel 直接卡掉". Its guides lie in the middle of a 1254 canvas with a white margin; the photo is
    drawn on that; the program cuts the margin off, pixel for pixel, and keeps the photo as drawn"""
    import photo_size
    # the guide of the first photo, on the tool's canvas: the 1024 picture in the middle, white around it
    g.make(str(tmp_path / 'none0'), str(tmp_path / 'plain'))
    st = g.make(str(tmp_path / 'none1'), str(tmp_path / 'wide'), canvas=1254)
    plain = cv2.imread(str(tmp_path / 'plain' / (g.FULL[0] + '_guide.png'))); wide = cv2.imread(str(tmp_path / 'wide' / (g.FULL[0] + '_guide.png')))
    assert plain.shape[:2] == (1024, 1024) and wide.shape[:2] == (1254, 1254)
    assert (wide[115:1139, 115:1139] == plain).all() and (wide[:115] == 255).all() and (wide[:, 1139:] == 255).all()
    said = open(st['guides'], encoding='utf-8').read()
    assert '1254 × 1254' in said and '115 px' in said and '不縮放' in said
    # a photo drawn on it: the margin is cut off, nothing is resampled
    full = cv2.resize(cv2.imread(os.path.join(synth_set, g.FULL[0] + '.jpg')), (1024, 1024), interpolation=cv2.INTER_AREA)
    drawn = np.full((1254, 1254, 3), 255, np.uint8); drawn[115:1139, 115:1139] = full
    ws = tmp_path / 'avatar' / 'chatgpt' / 'avatar_001'; ph = ws / 'v001' / 'photos'; ph.mkdir(parents=True)
    cv2.imwrite(str(ph / (g.FULL[0] + '.jpg')), drawn, [cv2.IMWRITE_JPEG_QUALITY, 100])
    state = dict(staged=dict(order=None, version=1, stance=False))
    state['front_ok'] = ns.front_digest(str(ph))                                   # released as it was drawn
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', None, state)
    assert r['state'] == 'DRAW' and 'photo_size.py' in r['steps'][0] and '裁掉' in r['why'] and '不縮放' in r['why']
    assert photo_size.main(['--photos', str(ph)]) == 0
    cut = cv2.imread(str(ph / (g.FULL[0] + '.jpg')))
    assert cut.shape[:2] == (1024, 1024) and np.abs(cut.astype(int) - full.astype(int)).mean() < 2.0      # the same pixels (JPEG twice)
    assert cv2.imread(str(ws / 'v001' / 'photos_as_drawn' / (g.FULL[0] + '.jpg'))).shape[:2] == (1254, 1254)
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', None, state)
    assert r['state'] != 'REVIEW' and '階段 1.1' not in r['why']                  # measured as a 1024 photo, on to the next part
    for side in (1024, 2048):
        d = tmp_path / str(side); d.mkdir(); cv2.imwrite(str(d / 'a.jpg'), cv2.resize(full, (side, side)))
        assert photo_size.wrong(str(d)) == ({}, {})                                 # read as they are
    d = tmp_path / '800'; d.mkdir(); cv2.imwrite(str(d / 'a.jpg'), cv2.resize(full, (800, 800)))
    assert photo_size.wrong(str(d)) == ({}, {'a.jpg': (800, 800)})                  # cannot be cut to 1024: drawn again


def test_a_tilted_photo_off_the_green_line_is_sent_back(synth_set, tmp_path):
    """the user, 2026-11-30: "1.7 要補檢查". The 16 photos of the tilted rings were drawn in one go with an upper bound
    and no measurement; Gemini avatar_001 had about 55 of its 77 items at gate 1 in them. Each is measured against the
    level ring's hull seen from its camera: drawn lower, drawn larger, drawn to one side, it is drawn again"""
    d = some(synth_set, str(tmp_path / 'p'))
    assert g.status(d)['stage'] is None                                   # perfect photos: nothing to draw again
    moved(os.path.join(d, 'el30_090deg.jpg'), dy=60)                      # the camera aimed 60 px higher
    moved(os.path.join(d, 'low20_225deg.jpg'), dx=80)                     # the figure off the middle: off the hull's and off the arms'
    f = os.path.join(d, 'el30_315deg.jpg'); im = cv2.imread(f); h, w = im.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), 0, 1.12)                  # the camera nearer: the figure 12 % larger
    cv2.imwrite(f, cv2.warpAffine(im, M, (w, h), borderValue=(255, 255, 255)), [cv2.IMWRITE_JPEG_QUALITY, 95])
    st = g.status(d)
    # a ring is drawn in the level photos' waves (2.66.86): the 90° wave first, 315° and 225° when theirs comes
    assert st['stage'] == 7 and st['redo'] == ['el30_090deg']
    why = {r['photo']: [x['item'] for x in st['results'] if x['photo'] == r['photo'] and x['level'] == 'FAIL'] for r in st['results']}
    assert '頭頂的高度' in why['el30_090deg'] and '左右置中' in why['low20_225deg'] and '寬度' in why['el30_315deg']
    assert not why['el30_000deg'] and not why['low20_090deg']             # the others stand


def test_the_front_photo_comes_first_and_the_model_follows_it(synth_set, tmp_path, monkeypatch):
    """the user, 2026-11-30: "改 flow：有一張漂亮的正面圖，要調模型配合，配合之後就正面跟模型都不能改"; "生正面照，之後改模型，
    再生正面照，之後改模型，每一個動作都要看有沒有 match，ok 就把正面照跟模型 freeze。所以生正面照要用最新的模型". Stage
    1.1 of a figure begun now: the 1st front photo without a model picture; the model fitted to it; the 2nd front
    photo on the new model picture; a photo that matches the newest model goes to Claude and is locked with it"""
    monkeypatch.setattr(ns, "ROUND_REVIEW", False)   # the front reviewed on its own (before one review a round)
    import json
    import model_build
    import shape_guide
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_009'; ws.mkdir(parents=True); state = {}
    monkeypatch.setattr(ns, 'FRONT_REVIEW', True)
    go = lambda: ns.decide(str(ws), 'avatar_009', 'Gemini', 'avatar_009', None, state)
    calls = []
    def fake_fit(photo, build=None, cache=None, say=print):               # the fit itself: test_the_model_is_fitted_to_a_front_photo
        dg = ns.front_digest(os.path.dirname(photo)); calls.append(dg); d = os.path.join(cache, 'fitted_' + dg); os.makedirs(d, exist_ok=True)
        base, have = model_build.ensure(build, cache)
        shutil.copyfile(base, os.path.join(d, 'mh_template.npz')); shutil.copyfile(os.path.join(os.path.dirname(base), 'mh_face.npz'), os.path.join(d, 'mh_face.npz'))
        rec = dict(have, fitted_to=dg, place=dict(top=0.077, floor=0.923, cx=0.5), targets={}, weights=dict(body={'waist': 0.2}, face={'eye-x': 0.5}))
        json.dump(rec, open(os.path.join(d, 'model.json'), 'w'))
        return os.path.join(d, 'mh_template.npz'), rec
    monkeypatch.setattr(model_build, 'fit', fake_fit)
    try:
        # 1. the 1st front photo: the frame of the spec, no model
        r = go()
        assert r['state'] == 'DRAW' and state['staged']['follow'] is True
        said = (ws / 'v001' / 'guides' / 'guides.md').read_text(encoding='utf-8')
        assert '規格的框' in said and '沒有模型' in said and g.SHEET_FILE not in said.split('交給生圖 AI 的圖')[1].split('\n\n')[0]
        assert (cv2.imread(str(ws / 'v001' / 'guides' / (g.FULL[0] + '_guide.png'))) < 250).mean() < 0.02      # lines, no figure
        ph = ws / 'v001' / 'photos'; front = ph / (g.FULL[0] + '.jpg'); some(synth_set, str(ph), [g.FULL[0]]); d1 = ns.front_digest(str(ph))
        # 2. the model is fitted to it; 3. the 2nd front photo is asked for, on the new model picture
        r = go()
        assert r['state'] == 'DRAW' and '階段 1.1' in r['why'] and calls == [d1] and '進度_階段1.1' in r['steps'][0]
        assert not front.exists() and (ws / 'v001' / 'front_tries' / f'01_{d1}.jpg').exists()            # set aside, not deleted
        assert (ws / 'v001' / ns.LOOK).exists()                                                           # and how she looks from now on
        said = (ws / 'v001' / 'guides' / 'guides.md').read_text(encoding='utf-8')
        assert '模型圖：直接拿它生成正面照' in said and '規格的框' not in said
        assert 'model_fit' not in state and state['front_loop']['model'] == d1
        # the 2nd photo does not match the newest model: the model is fitted to it, and when that is not enough the 3rd is drawn on it
        im = cv2.imread(str(ws / 'v001' / 'front_tries' / f'01_{d1}.jpg')); cv2.imwrite(str(front), im, [cv2.IMWRITE_JPEG_QUALITY, 90]); d2 = ns.front_digest(str(ph))
        r = go()
        assert r['state'] == 'DRAW' and calls == [d1, d2] and '還是差' in r['why'] and state['front_loop']['model'] == d2 and not front.exists()
        # the 3rd matches (the stand-in fits nothing: the limits are lifted): Claude looks, releases; photo and model are locked
        limits = {k: getattr(g, k) for k in ('FRONT_SHAPE_FAIL', 'POSE_FAIL', 'FACE_FAIL', 'BAND_FAIL', 'WIDTH_FAIL', 'DIAG_CENTRE_FAIL')}
        for k in limits:
            monkeypatch.setattr(g, k, 999.0)
        cv2.imwrite(str(front), im, [cv2.IMWRITE_JPEG_QUALITY, 85]); d3 = ns.front_digest(str(ph))
        r = go()
        assert r['state'] == 'REVIEW' and calls == [d1, d2] and 'model_fit' not in state and front.exists()
        d3 = ns.front_digest(str(ph))                    # Claude reviews the photo as the program calibrated it (2.66.91)
        monkeypatch.setattr(ns, 'orders', lambda: {'gemini/avatar_009': dict(front_ok=d3)})
        r = go()
        assert r['state'] == 'DRAW' and '階段 1.2' in r['why'] and state['model_fit'] == d2 and state['front_ok'] == d3
        assert '都不可以再改' in (ws / 'model_fit.md').read_text(encoding='utf-8') and calls == [d1, d2]
        go(); assert calls == [d1, d2]                                    # locked: nothing is fitted again
        # and the reconstruction is given the locked model (run_all reads model_lock.json beside the versions)
        lock = json.load(open(ws / 'model_lock.json'))
        assert lock['fitted_to'] == d2 and lock['sliders'] and 'targets' in lock
        # the person, 2026-12-04: 「這時候要開正面照，但是模型要freeze」: the front photo drawn again on the frozen model.
        # One that does not match is set aside and drawn again on the same model; the model is never fitted to it
        for k, v in limits.items():
            monkeypatch.setattr(g, k, v)
        monkeypatch.setattr(ns, 'orders', lambda: {'gemini/avatar_009': dict(front_ok=d3, freeze_model=True)})
        cv2.imwrite(str(front), im, [cv2.IMWRITE_JPEG_QUALITY, 80]); d4 = ns.front_digest(str(ph))
        r = go()
        assert r['state'] == 'DRAW' and '模型凍結' in r['why'] and calls == [d1, d2], r['why']
        assert state['front_loop']['model'] == d2 and state['model_fit'] == d2 and not front.exists()
        assert (ws / 'v001' / 'front_tries' / f'03_{d4}.jpg').exists() or any(d4 in f for f in os.listdir(ws / 'v001' / 'front_tries'))
        for k in limits:                                                  # the next one matches the frozen model: Claude looks
            monkeypatch.setattr(g, k, 999.0)
        cv2.imwrite(str(front), im, [cv2.IMWRITE_JPEG_QUALITY, 75])
        r = go()
        assert r['state'] == 'REVIEW' and calls == [d1, d2] and state['model_fit'] == d2 and state['front_loop']['model'] == d2
    finally:
        shape_guide.use_model(os.path.join(os.path.dirname(shape_guide.__file__), 'data', 'mh_template.npz'))   # the default model for the tests after


def test_the_model_is_fitted_to_a_front_photo(synth_set, tmp_path):
    """model_build.fit: where the model stands, the widths of its body and the places of its face's features are
    moved onto the photo, and the model is built with them. Needs Blender with the template library"""
    import pytest
    import model_build
    import shape_guide
    try:
        model_build.targets_dir(); assert os.path.exists(model_build.blender())
    except Exception:
        pytest.skip('no Blender with the template library here')
    photo = os.path.join(str(synth_set), g.FULL[0] + '.jpg')
    shape_guide.use_model(os.path.join(os.path.dirname(shape_guide.__file__), 'data', 'mh_template.npz'))
    try:
        npz, rec = model_build.fit(photo, None, str(tmp_path / 'model'), say=lambda *_: None)
        assert rec['fitted_to'] == ns.front_digest(str(synth_set)) and set(rec['place']) == {'top', 'floor', 'cx'} and rec['targets']
        assert all(-1 <= v <= 1 for v in list(rec['weights']['body'].values()) + list(rec['weights']['face'].values()))
        # the record says what the fitted model measures, not what it started from, and the executor is told that
        assert rec['started_from']['kg'] and rec['measured']['kg'] and rec['measured']['cup'] is None and '調過的模型' in model_build.words(rec)
        P = g.Photos(str(synth_set)); before = {x['item']: abs(x['value']) for x in g.check_front(P, True)}
        shape_guide.use_model(npz, place=rec['place']); after = {x['item']: abs(x['value']) for x in g.check_front(P, True)}
        # the synthetic figure is no body of the template's kind: the model comes nearer (19 mm -> 14 mm), it does not reach it.
        # That is what the 2nd front photo is for: it is drawn on the model that came nearest
        assert after['模板的正面外形'] < before['模板的正面外形'] - 2
        assert model_build.fit(photo, None, str(tmp_path / 'model'))[1] == rec          # the same photo: the same model, not made again
        # the reconstruction's own template step builds the same body from the locked model (the user, 2026-12-01:
        # "重建成品時要改用鎖住的模型"): steps/mh_prep.py with mh_model.json in its work folder
        import json, subprocess
        made = os.path.join(os.path.dirname(npz), 'try'); work = str(tmp_path / 'work'); os.makedirs(work)
        shutil.copyfile(os.path.join(made, 'mh_targets.json'), os.path.join(work, 'mh_targets.json'))
        assert all(rec['sliders'][k] == v for k, v in model_build.FIXED.items())          # the record says what it was built with
        json.dump(dict(sliders=rec['sliders'], targets=rec['targets']), open(os.path.join(work, 'mh_model.json'), 'w'))
        steps = os.path.join(os.path.dirname(model_build.__file__), 'steps')
        r = subprocess.run([model_build.blender(), '-b', '--python-exit-code', '1', '--python', os.path.join(steps, 'mh_prep.py'), '--', work],
                           capture_output=True, text=True)
        assert r.returncode == 0, (r.stdout + r.stderr)[-800:]
        a_, b_ = np.load(os.path.join(work, 'mh_prep.npz')), np.load(os.path.join(made, 'mh_prep.npz'))
        assert np.abs(a_['rest'] - b_['rest']).max() < 1e-4 and np.abs(a_['posed'] - b_['posed']).max() < 1e-3
        os.remove(os.path.join(work, 'mh_model.json'))                    # without it: the sliders the step has of its own, another body
        subprocess.run([model_build.blender(), '-b', '--python-exit-code', '1', '--python', os.path.join(steps, 'mh_prep.py'), '--', work], capture_output=True)
        assert np.abs(np.load(os.path.join(work, 'mh_prep.npz'))['rest'] - b_['rest']).max() > 1e-3
    finally:
        shape_guide.use_model(os.path.join(os.path.dirname(shape_guide.__file__), 'data', 'mh_template.npz'))


def test_the_front_photo_is_as_wide_as_the_model_part_by_part(synth_set, tmp_path):
    """the user, 2026-11-30: the same limit in stage 1.1 as at gate 1 (5 %). ChatGPT avatar_001's 2nd front photo matched
    its model inside every limit (worst part 8.6 mm of 12) with hips and thighs 2 cm wider; every later photo is
    drawn on the model. Each part's mean width against the model's"""
    import shape_guide
    t, (t0, t1), _ = shape_guide.first_outline(1024, g.FRONT_HEIGHT[0])
    def photo(mask, name):
        d = tmp_path / name; d.mkdir(); im = np.full((1024, 1024, 3), 255, np.uint8); im[mask] = (90, 110, 150)
        cv2.imwrite(str(d / (g.FULL[0] + '.jpg')), im, [cv2.IMWRITE_JPEG_QUALITY, 95]); return g.Photos(str(d))
    width = lambda P: next(x for x in g.check_front(P, True) if x['item'] == '模板的寬度')
    same = width(photo(t, 'same'))
    assert same['level'] == 'PASS' and abs(same['value']) < 1
    wide = t.copy(); r0, r1 = int(t1 - 0.56 * (t1 - t0)), int(t1 - 0.28 * (t1 - t0))      # hips and thighs 7 % wider about the axis
    M = np.float32([[1.07, 0, 512 * (1 - 1.07)], [0, 1, 0]])
    wide[r0:r1] = cv2.warpAffine(t.astype(np.uint8), M, (1024, 1024))[r0:r1] > 0
    w = width(photo(wide, 'wide'))
    assert w['level'] == 'FAIL' and 5 < w['value'] < 9 and ('大腿' in w['msg'] or '臀' in w['msg'])


def test_a_diagonal_photo_stands_where_the_model_does_seen_from_its_angle(tmp_path):
    """the user, 2026-11-30: one diagonal photo at a time, not only the pair. A perfect T-pose is off the middle of a
    diagonal view by where its arms lie before or behind the axis (the model: +16 mm at 45 and 135 deg, -16 mm at 225
    and 315), so the photo is held against the model seen from its angle, not against the middle of the frame.
    Gemini avatar_001 v059: 45 deg at +48 mm, 135 deg at +10 mm; the pairs passed gate 1 and the hull lost a hand"""
    import shape_guide
    d = tmp_path / 'p'; d.mkdir()
    def put(name, angle, dx=0):
        im, mask = shape_guide.model_picture(1024, g.FRONT_HEIGHT[0], float(angle), parts=True)[:2]
        out = np.full((1024, 1024, 3), 255, np.uint8); out[mask] = (90, 110, 150)
        M = np.float32([[1, 0, dx], [0, 1, 0]])
        cv2.imwrite(str(d / (name + '.jpg')), cv2.warpAffine(out, M, (1024, 1024), borderValue=(255, 255, 255)), [cv2.IMWRITE_JPEG_QUALITY, 95])
    put(g.FULL[0], 0); put(g.FULL[45], 45); put(g.FULL[135], 135, dx=20)                 # 135 deg drawn 20 px (37 mm) to one side
    P = g.Photos(str(d)); L = g.front_lines(P.mask(g.FULL[0]))
    item = lambda a: next(x for x in g.check_level(P, a, L, True) if x['item'] == '左右的位置（對模型）')
    assert item(45)['level'] == 'PASS' and abs(item(45)['value']) < 4
    assert item(135)['level'] == 'FAIL' and 30 < item(135)['value'] < 45
    assert not [x for x in g.check_level(P, 45, L, False) if x['item'] == '左右的位置（對模型）']      # only for a figure drawn on a model


def test_a_tilted_photo_is_handed_its_guide_and_the_enlarged_head_not_the_level_photo(synth_set, tmp_path):
    """Gemini avatar_001 v069: handed the pasted guide and the level full-body photo of the same angle, the image tool
    gave the level photo back, 8 times of 9. Her body is in the guide already; what it lacks is the head"""
    photos = some(synth_set, tmp_path / 'photos', [n for n in g.ALL if not n.startswith(('el30', 'low20'))])
    st = g.make(photos, str(tmp_path / 'guides'))
    assert st['stage'] == 7
    said = open(st['guides'], encoding='utf-8').read()
    if '貼出來的' in said:                                 # the pasted guide could be made here
        assert 'el30_045deg' not in st['hand']                     # a ring is drawn in the level waves (2.66.86): 0° first
        hand = st['hand']['el30_000deg']
        assert [os.path.basename(h) for h in hand] == ['el30_000deg_tool.png', 'head_000deg.jpg'], hand   # the guide without points
        assert '只用它補底圖上灰色的頭' in said and g.FULL[45] + '.jpg`　已經畫好的照片' not in said
    else:
        pytest.skip('no pasted guide here')


def _model_photo(folder, name, angle, dy=0):
    """a 1024 px 'photo' of the model itself seen from `angle`, in flat colours (a shade apart for every angle: a
    drawing from behind is never the front one flipped, which the stage sends back)"""
    import shape_guide
    os.makedirs(folder, exist_ok=True)
    mask = shape_guide.model_picture(1024, g.FRONT_HEIGHT[0], float(angle), parts=True)[1]
    im = np.full((1024, 1024, 3), 255, np.uint8); im[mask] = (90, 110, 150 - int(angle) % 360 // 45 * 3)
    if dy:
        im = cv2.warpAffine(im, np.float32([[1, 0, 0], [0, 1, dy]]), (1024, 1024), borderValue=(255, 255, 255))
    cv2.imwrite(os.path.join(folder, name + '.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 95])


def test_on_a_wider_canvas_the_photos_handed_over_lie_on_that_canvas_too(tmp_path):
    """ChatGPT avatar_001 v098: its guides lie in the middle of a 1254 canvas, and the photo handed over with a guide
    was the one cut to 1024, the figure filling more of it. The image tool followed the photo's framing: every photo
    after the front one came out too large (the back's head at the top edge). The photo is handed over on the canvas"""
    ph = str(tmp_path / 'photos'); _model_photo(ph, g.FULL[0], 0)
    st = g.make(ph, str(tmp_path / 'guides'), canvas=1254)
    assert st['stage'] == 2
    guide, ref = st['hand'][g.FULL[180]][0], st['hand'][g.FULL[180]][2]        # the back: the model, its five sides, the front photo
    assert os.path.basename(ref) == f'ref_{g.FULL[0]}.jpg' and '放在和底圖一樣大的畫布上' in open(st['guides'], encoding='utf-8').read()
    a, b, photo = cv2.imread(guide), cv2.imread(ref), cv2.imread(os.path.join(ph, g.FULL[0] + '.jpg'))
    assert a.shape[:2] == b.shape[:2] == (1254, 1254) and (b[:115] > 250).all() and (b[:, 1139:] > 250).all()
    assert np.abs(b[115:1139, 115:1139].astype(int) - photo.astype(int)).mean() < 2          # the same picture, in the middle
    st = g.make(ph, str(tmp_path / 'plain'))                                                 # no canvas: the photo as it is
    assert st['hand'][g.FULL[180]][2] == os.path.join(os.path.abspath(ph), g.FULL[0] + '.jpg')


def test_no_part_is_let_through_unmet(tmp_path):
    """ChatGPT avatar_001 v098: the back, both sides, the four diagonals, the top view and the 16 tilted photos each
    failed their part three times and were let through; the run that followed had 104 items at gate 1. Then a whole
    part let through was told to Claude. Since 2026-12-01 nothing is let through: a photo is asked for again, its
    item growing easier from the fourth try"""
    import json
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_007'; ph = str(ws / 'v001' / 'photos')
    _model_photo(ph, g.FULL[0], 0); _model_photo(ph, g.FULL[180], 180, dy=-60)           # the back drawn 60 px too high
    json.dump({g.FULL[180]: ['an earlier try', 'another']}, open(ws / 'stage_log.json', 'w'))
    state = dict(staged=dict(order=None, version=1, stance=False, follow=False), front_ok=ns.front_digest(ph))
    r = ns.decide(str(ws), 'avatar_007', 'Gemini', 'avatar_007', None, state)
    assert r['state'] == 'DRAW' and '階段 1.2' in r['why'] and g.FULL[180] in r['steps'][0]
    assert json.load(open(ws / 'v001' / 'guides' / 'stage.json'))['waived'] == []


def test_a_diagonal_photo_drawn_to_the_side_does_not_shorten_the_arms_of_the_shape(tmp_path):
    """Gemini avatar_001 v067: its 45 and 225 deg photos stood 25-30 px to the side (the image tool draws the near arm
    longer). The shape was carved from all eight, the arms came out 21 % short, and the tilted photos drawn on that
    guide were too narrow. The shape is the front, the back and the two sides; a diagonal gives colours only"""
    ph = str(tmp_path / 'photos')
    for a in g.ANGLES:
        _model_photo(ph, g.FULL[a], a)
    P = g.Photos(ph); L = g.front_lines(P.mask(g.FULL[0]))
    right, why = g.body_shape(P, L, str(tmp_path / 'cache')); assert right is not None, why
    for a in (45, 225):
        moved(os.path.join(ph, g.FULL[a] + '.jpg'), dx=30 if a == 45 else -30)
    P = g.Photos(ph)
    shape, why = g.body_shape(P, L, str(tmp_path / 'cache2')); assert shape is not None, why
    span = lambda s: np.ptp(s.V[np.unique(s.F), 0])
    assert abs(span(shape) - span(right)) < 0.01 and len(shape.photos) == 8        # the same arms; all eight still give colour


def test_the_arms_of_the_top_view_lie_where_the_models_do(tmp_path):
    """the user, 2026-12-01: "都ok". ChatGPT avatar_001 v100: a top view with the arms 3 cm behind the model's passed
    (only its width and the green line were measured), and every guide made from it stood to the side"""
    import shape_guide
    ph = str(tmp_path / 'photos'); _model_photo(ph, g.FULL[0], 0)
    fig = shape_guide.model_picture(1024, g.FRONT_HEIGHT[0], 0.0, 90.0, parts=True)[1]
    def top(shift):
        im = np.full((1024, 1024, 3), 255, np.uint8); m = fig.copy()
        if shift:                                          # the arms (past 0.25 m from the axis) drawn further back
            cols = np.flatnonzero(m.any(0)); cx = int((cols[0] + cols[-1]) / 2); s_ = (cols[-1] - cols[0]) / 1.56
            far = np.abs(np.arange(1024) - cx) > 0.25 * s_
            arms = np.where(far[None, :], m, False); m = np.where(far[None, :], False, m) | np.roll(arms, -shift, 0)
        im[m] = (150, 110, 90); cv2.imwrite(os.path.join(ph, 'top.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
        P = g.Photos(ph); L = g.front_lines(P.mask(g.FULL[0]))
        return {r['item']: r for r in g.check_top(P, L, None, stance=True)}, {r['item'] for r in g.check_top(P, L, None)}
    met, plain = top(0)
    assert met['手臂的前後（對模型）']['level'] == 'PASS' and abs(met['手臂的前後（對模型）']['value']) < 5
    assert '手臂的前後（對模型）' not in plain                 # a figure not drawn on the model: nothing to hold it against
    off, _ = top(16)                                        # 16 px, 3 cm
    assert off['手臂的前後（對模型）']['level'] == 'FAIL' and '靠後' in off['手臂的前後（對模型）']['msg']


def test_a_kept_top_view_does_not_place_the_arms_of_the_diagonals(tmp_path):
    """ChatGPT avatar_001 v103: an order kept the top view, whose arms lay 3 cm behind the model's. The guides of the
    diagonals took the arms' depth from it, stood 21 px to the side, and the photos drawn on them to the pixel were
    sent back three times. The diagonals are drawn before the top view: their arms are the level outlines'"""
    ph = str(tmp_path / 'photos')
    for a in (0, 90, 180, 270):
        _model_photo(ph, g.FULL[a], a)
    P = g.Photos(ph); L = g.front_lines(P.mask(g.FULL[0]))
    plain, why = g.body_shape(P, L, str(tmp_path / 'c1')); assert plain is not None, why
    top = cv2.imread(os.path.join(ph, g.FULL[0] + '.jpg')); h = top.shape[0]            # a 'top view' with the arms well off the axis
    cv2.imwrite(os.path.join(ph, 'top.jpg'), cv2.warpAffine(top, np.float32([[1, 0, 0], [0, 0.25, 0.30 * h]]), top.shape[1::-1], borderValue=(255, 255, 255)))
    P = g.Photos(ph)
    moved_, _ = g.body_shape(P, L, str(tmp_path / 'c2')); kept, _ = g.body_shape(P, L, str(tmp_path / 'c3'), top=False)
    assert np.abs(kept.V - plain.V).max() < 1e-6 and np.abs(moved_.V - plain.V).max() > 0.01


def test_the_level_photos_are_laid_on_the_model_for_the_photos_after_them(tmp_path):
    """the user, 2026-12-01: "當我有 8 張圖的時候，是不是圖應該直接貼上模型，再輸出其他圖的輪廓？" and "一定要做". The
    guide of the top view and of a tilted photo is the level photos laid on the model, seen from that photo's
    camera: her body in her colours where a level photo sees it, the model's grey above the neck and where none does"""
    ph = str(tmp_path / 'photos')
    for a in g.ANGLES:
        _model_photo(ph, g.FULL[a], a)
    P = g.Photos(ph); L = g.front_lines(P.mask(g.FULL[0]))
    shape, why = g.body_shape(P, L, str(tmp_path / 'cache'))
    assert shape is not None, why
    import shape_guide
    base = shape_guide.model_picture(1024, g.FRONT_HEIGHT[0], 45.0, 30.0)
    pic, fig, seen = shape.pasted(45.0, 30.0, base=base)
    assert pic.shape == base.shape and seen > 0.85                        # nearly all of her below the neck is seen by a level photo
    # one figure in the picture: what is drawn is the shape, nothing of the model picture beside it (ChatGPT avatar_001
    # v099: a grey hand and her hand at each end of the top view)
    assert g.differ(pic.min(2) < 250, fig) < 1.0
    hers = (np.abs(pic.astype(int) - (90, 110, 150)).sum(2) < 40) & fig   # the colour the 'photos' were painted in
    assert hers.sum() > 0.8 * fig.sum()
    # the head stays the model's: seen level (from a tilted camera the far arm stands above the head in the picture)
    pic, fig, _ = shape.pasted(90.0, 0.0, base=shape_guide.model_picture(1024, g.FRONT_HEIGHT[0], 90.0, 0.0))
    hers = (np.abs(pic.astype(int) - (90, 110, 150)).sum(2) < 40) & fig
    rows = np.flatnonzero(fig.any(1)); neck = int(rows[0] + 0.12 * (rows[-1] - rows[0]))
    assert hers[:neck - 20].sum() < 0.05 * max(1, fig[:neck - 20].sum()) and hers[neck + 60:].sum() > 0.8 * fig[neck + 60:].sum()


def test_from_four_photos_on_the_diagonals_are_drawn_on_the_photos_laid_on_the_model(tmp_path):
    """the user, 2026-12-01: "當我有 4 張圖的時候，是不是圖應該直接貼上模型，再輸出其他圖的輪廓？" From the front, the back
    and the two sides on, every point of her surface is seen by one of them within 45 degrees: the left diagonals'
    guide is those four laid on the model (the right ones stay the flips of the left ones)"""
    ph = str(tmp_path / 'photos')
    for a in (0, 90, 180, 270):
        _model_photo(ph, g.FULL[a], a)
    st = g.make(ph, str(tmp_path / 'guides'))
    assert st['stage'] == 4 and st['draw'] == [g.FULL[a] for a in (45, 135, 225, 315)]
    said = open(st['guides'], encoding='utf-8').read()
    assert '4 張水平全身照貼出來的' in said and '照它畫' in said
    # told to the image tool in words (the user: "要用描述的：生圖工具不要把接縫和灰色"): what the grey and the seams are, and that none may stay
    assert '交給生圖工具的話（一字不改' in said and '成品上不可以留下任何灰色、接縫或模型的表面' in said and '怎麼照底圖畫：' in said
    # the tool drew the tilted photos darker than the level ones and put an earbud on her (2026-12-01)
    assert '不要畫暗' in said and 'do not darken' in said and '不要加任何配件' in said and 'Do not add any accessory' in said
    guide = cv2.imread(os.path.join(str(tmp_path / 'guides'), g.FULL[45] + '_guide.png'))
    hers = np.abs(guide.astype(int) - (90, 110, 150)).sum(2) < 40          # the colour the four 'photos' were painted in
    assert hers.sum() > 20000                                             # a figure in her colours, not lines on white


def test_the_model_picture_is_lit_from_all_round_the_same_from_every_camera():
    """the user, 2026-12-02: "重新看一下理論，光線跟著相機轉？", "是不是應該多光源？", "上方來的柔光，會不會下面變暗了？".
    The model picture every guide carries was lit from the camera's upper right: its right half 5-22% brighter in every
    view, front and back alike, and an image tool that draws on it took that light (Gemini avatar_001: the right of all
    eight level photos 9-14% brighter). The light comes from everywhere now and is fixed to the room: no side is the
    brighter, what faces down is as light as what faces up, and the figure is the same grey from every camera"""
    import shape_guide
    mean = {}
    for a in (0, 90, 180, 270):
        im = shape_guide.model_picture(512, g.FRONT_HEIGHT[0], float(a), 0.0)
        grey = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(float); m = grey < 250
        xs = np.flatnonzero(m.any(0)); cx = (xs[0] + xs[-1]) / 2
        X = np.arange(512)[None, :].repeat(512, 0)
        left, right = grey[m & (X < cx)].mean(), grey[m & (X >= cx)].mean()
        assert abs(right - left) / ((right + left) / 2) < (0.01 if a in (0, 180) else 0.04), (a, left, right)
        assert grey[m].max() - grey[m].min() > 40                  # still shaded: the shape can be read
        assert 130 < grey[m].mean() < 185, grey[m].mean()         # middle grey: clear against the white ground
        mean[a] = grey[m].mean()
    assert max(mean.values()) - min(mean.values()) < 4, mean      # the same grey whichever camera looks
    # what faces down is not darker than what faces up: the top of the arm and its underside, seen from above and below
    up = shape_guide.model_picture(512, g.FRONT_HEIGHT[0], 0.0, 30.0); down = shape_guide.model_picture(512, g.FRONT_HEIGHT[0], 0.0, -30.0)
    gu, gd = (cv2.cvtColor(i, cv2.COLOR_BGR2GRAY).astype(float) for i in (up, down))
    assert abs(gu[gu < 250].mean() - gd[gd < 250].mean()) < 8, (gu[gu < 250].mean(), gd[gd < 250].mean())


def test_every_photo_is_told_where_its_camera_stands_in_the_one_studio():
    """the user, 2026-12-02: "所以要把人，光，相機，位置都交代清楚". The image tool sees one photo's instructions at a time:
    each says the person and the lights stay and only the camera moves, and where this photo's camera is"""
    seen = set()
    for n in g.ALL:
        w = g.scene_words(n); seen.add(w)
        assert '棚裡的東西都不動，只有相機換位置' in w and 'T 字站姿' in w and '正交投影' in w and '純白（255）' in w and '畫面裡看不到燈' in w and '耳朵上什麼都沒有' in w
        assert '{' not in w and '特寫' not in w and 'close-up' not in w.lower()
    assert len(seen) == len(g.ALL)                                  # no two photos have the same camera
    assert '240 以下' in g.scene_words(g.FULL[0]) and '以正面照為準' not in g.scene_words(g.FULL[0])   # the front photo: the scale itself
    assert all('以正面照為準' in g.scene_words(n) and '0–255 的刻度上 25' in g.scene_words(n) for n in g.ALL[1:])
    assert '正後方 180°' in g.scene_words('05_180deg_back') and '平視' in g.scene_words('05_180deg_back')
    assert '往下 30°' in g.scene_words('el30_045deg') and '往上 20°' in g.scene_words('low20_270deg')
    assert '和頭同高' in g.scene_words('head_090deg') and '正上方' in g.scene_words('top')


def test_a_right_diagonal_with_another_head_is_named_when_it_is_drawn(synth_set, tmp_path, monkeypatch):
    """Gemini avatar_001 v114, 2026-12-03: her bun at the back of her head in the 45 and 135 deg photos, at her nape in
    the 225 and 315 deg ones. The stage passed; the four close-ups and sixteen tilted photos were drawn from those
    heads, and gate 1 then failed the close-ups, which are those heads enlarged. Seen from straight opposite one head
    has one outline, flipped: a right diagonal's head is held against the flipped head of the photo opposite"""
    monkeypatch.setenv('AVATAR_EASE', '1')
    photos = some(synth_set, tmp_path / 'photos', [g.FULL[a] for a in (0, 180, 90, 270, 45, 135, 225, 315)])
    P = g.Photos(photos); L = g.front_lines(P.mask(g.FULL[0]))
    assert not [r for r in g.check_stage(P, 'diagonals') if r['level'] == 'FAIL']            # as drawn, one head
    assert {r['photo'] for r in g.check_stage(P, 'diagonals') if r['item'] == '頭的輪廓（對正對面那一張）'} == {g.FULL[225], g.FULL[315]}
    p = os.path.join(photos, g.FULL[225] + '.jpg'); im = cv2.imread(p)
    s = L['s']; cv2.circle(im, (int(L["cx"] - 0.13 * s), int(L["top"] + 0.15 * s)), int(0.06 * s), (40, 60, 90), -1)      # a bun where the photo opposite has none
    cv2.imwrite(p, im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    st = g.make(photos, str(tmp_path / 'guides'))
    bad = {(r['photo'], r['item']) for r in st['results'] if r['level'] == 'FAIL'}
    assert st['stage'] == 4 and st['redo'] == [g.FULL[225]] and bad == {(g.FULL[225], '頭的輪廓（對正對面那一張）')}
    said = open(st['guides'], encoding='utf-8').read()
    # the guide it is redrawn on carries the head it is to have: the photo opposite, flipped, above the neck
    assert '頭部那一圈青色的點' in said and f'`{g.FULL[45]}.jpg` 的頭左右翻轉後的輪廓' in said and '髮髻的高度和大小' in said
    # and the tool is told to redraw in place (Gemini, 2026-12-03: the front diagonals came out as wide as the front photo)
    assert '在底圖上原地重畫' in said and 'Redraw in place on the base image' in said
    P = g.Photos(photos); figure = np.zeros(P.mask(g.FULL[0]).shape, bool); figure[int(L['top']) + 5:int(L['floor']), int(L['cx']) - 20:int(L['cx']) + 20] = True
    head = g.opposite_head(P, g.FULL[225], L, figure)
    import shape_guide
    neck = int(round(L['floor'] - shape_guide.NECK * (L['floor'] - L['top'])))
    assert (head[neck:] == figure[neck:]).all()                                              # the model below the neck
    flipped = (P.mask(g.FULL[45]) > 0)[:, ::-1]
    near = slice(int(L['cx'] - 0.12 * s), int(L['cx'] + 0.12 * s))
    assert g.differ(head[:neck, near], flipped[:neck, near]) < 3                           # her head opposite, flipped
    assert g.opposite_head(P, g.FULL[45], L, figure) is None                                 # the left ones are drawn first
    os.remove(os.path.join(photos, g.FULL[45] + '.jpg'))
    assert g.opposite_head(g.Photos(photos), g.FULL[225], L, figure) is None                 # nothing opposite yet


def test_the_look_sheet_centres_the_head_on_itself(tmp_path):
    """her original look (the person's input, 2026-12-04) stands with the arms slanting down: a hand in the trunk's band
    pulled the centre the pieces were cut on off the head, and half the face was cut away. The head is cut on its own centre"""
    im = np.full((1000, 800, 3), 255, np.uint8)
    cv2.rectangle(im, (370, 100), (430, 180), (60, 60, 60), -1)          # the head, centred at x 400
    cv2.rectangle(im, (340, 180), (460, 950), (90, 90, 90), -1)          # the body
    cv2.rectangle(im, (460, 520), (780, 560), (90, 90, 90), -1)          # one hand slanting down into the trunk's band
    p = str(tmp_path / 'look.jpg'); cv2.imwrite(p, im)
    out = g.look_sheet(p, str(tmp_path / 'sheet.jpg'))
    sheet = cv2.imread(out); head = sheet[:, :sheet.shape[1] // 2 - 6]
    dark = np.flatnonzero((head.min(2) < 120).any(0))
    centre = (dark[0] + dark[-1]) / 2
    assert abs(centre - head.shape[1] / 2) < head.shape[1] * 0.05, (centre, head.shape[1])


def test_a_front_photo_on_a_dressed_model_is_as_tall_as_the_model(synth_set, tmp_path, monkeypatch):
    """Gemini avatar_001 v134, 2026-12-04: the frozen model stands 87.6 % of the frame with its bun, the spec's bare
    figure 84.6 %. Five front photos drawn on it, the last 87.8 % (0.2 % off the model), all stopped at 84.6 % +- 3 %.
    On a model that wears a hair the photo is measured against the model in its guide"""
    import shape_guide
    ph = some(synth_set, str(tmp_path / 'p'), [g.FULL[0]]); P = g.Photos(ph)
    L = g.front_lines(P.mask(g.FULL[0])); H = P.mask(g.FULL[0]).shape[0]
    share = (L['floor'] - L['top']) / H
    height = lambda: next(r for r in g.check_front(P, True) if r['item'] == '人物高度')
    real = shape_guide.model_picture

    def model_as_tall_as(k):
        def picture(h, frac, a, *rest, **kw):
            out = real(h, frac, a, *rest, **kw)
            if kw.get('parts'):
                t = np.zeros_like(out[1]); top = int((1 - k) / 2 * h); t[top:top + int(k * h), h // 2 - 40:h // 2 + 40] = 1
                return (out[0], t) + tuple(out[2:])
            return out
        return picture
    monkeypatch.setattr(g, 'dressed', lambda: True)
    monkeypatch.setattr(shape_guide, 'model_picture', model_as_tall_as(share))
    r = height()
    assert r['level'] == 'PASS' and '底圖的模型' in r['msg'], r
    monkeypatch.setattr(shape_guide, 'model_picture', model_as_tall_as(share + 0.05))      # the model 5 % taller than the photo
    assert height()['level'] == 'FAIL'
    monkeypatch.setattr(g, 'dressed', lambda: False)                                        # a bare model: the spec, as before
    assert '規格' in height()['msg']


def test_relink_keeps_the_photos_of_a_small_model_tweak(synth_set, tmp_path):
    """the person, 2026-12-07: 「微整型的時候，不重畫照片，只修正照片的依賴」: the model changed a little (the mouth made a
    smile) and the photos are kept: with relink their records are re-linked to the model of now, nothing is sent back,
    and the next look without relink finds nothing either; a photo drawn again still sends its dependents back"""
    photos = some(synth_set, tmp_path / 'p')
    log = {}
    assert g.status(photos, log, depend=True)['stage'] is None
    P = g.Photos(photos); deps = log[g.DEPENDS]
    assert g.FULL[90] in g.stale_photos(P, g.json.loads(g.json.dumps(deps)), 'smile model')     # without relink: sent back
    assert g.stale_photos(P, deps, 'smile model', relink=True) == {}
    assert all(r['model'] == 'smile model' for n, r in deps.items() if 'model' in r and n != g.FULL[0])
    assert g.stale_photos(P, deps, 'smile model') == {}                        # re-linked: stays put afterwards
    # the frozen photos are re-linked too (「之後可能凍結會改變」): unfrozen later, they are not sent back for the tweak
    held = (g.FULL[90], g.FULL[180])
    assert g.stale_photos(P, deps, 'smile 2', frozen=held, relink=True) == {}
    assert deps[g.FULL[90]]['model'] == 'smile 2' and g.stale_photos(P, deps, 'smile 2') == {}
    p = os.path.join(photos, g.FULL[90] + '.jpg')
    cv2.imwrite(p, cv2.imread(p), [cv2.IMWRITE_JPEG_QUALITY, 90])           # a source drawn again
    assert g.FULL[270] in g.stale_photos(P, deps, 'smile model', relink=True)


def test_depend_draws_again_what_was_drawn_from_a_photo_drawn_again(synth_set, tmp_path):
    """the person, 2026-12-05: 「再加一個 depend，就是前面的有改就要更新」: once every stage passed, the left side photo is
    drawn again (here: the same picture saved again, other bytes); the photos drawn from it are drawn again too"""
    photos = some(synth_set, tmp_path / 'p')
    log = {}
    assert g.status(photos, log, depend=True)['stage'] is None and g.DEPENDS in log
    assert log[g.DEPENDS]['head_090deg']['refs'].keys() >= {g.FULL[90]}
    p = os.path.join(photos, g.FULL[90] + '.jpg')
    cv2.imwrite(p, cv2.imread(p), [cv2.IMWRITE_JPEG_QUALITY, 90])           # drawn again
    st = g.status(photos, log, depend=True)
    assert st['key'] == 'sides' and st['redo'] == [g.FULL[270]], st['redo']  # the right side is drawn from the left one
    assert any(r['item'] == '前面的照片改了（依賴）' for r in st['results'])
    # and what was drawn from those, all the way down (「depend 的 depend 也要自動加入」): the right side's close-up and
    # its tilted photos come from the right side, which comes from the left one
    P = g.Photos(photos); key = g.hashlib.sha1(g.json.dumps({}, sort_keys=True, default=str).encode()).hexdigest()[:12]
    down = g.stale_photos(P, log[g.DEPENDS], key)
    assert {g.FULL[270], 'head_270deg', 'el30_270deg', 'low20_270deg', 'head_090deg'} <= set(down), sorted(down)
    assert down['head_270deg'] == [g.FULL[270]] and g.FULL[0] not in down and g.FULL[180] not in down
    # a photo released with the model (frozen) sends nothing down (ChatGPT avatar_001 v160, 2026-12-06: its back
    # diagonals redrawn every round: the model tuned after the round marked the released back and sides stale, and
    # a photo drawn again since was sent back through them)
    p2 = os.path.join(photos, g.FULL[270] + '.jpg')
    cv2.imwrite(p2, cv2.imread(p2), [cv2.IMWRITE_JPEG_QUALITY, 85])         # the right side drawn again since
    held = (g.FULL[90], g.FULL[180])
    assert g.FULL[270] in g.stale_photos(P, log[g.DEPENDS], 'another model')
    down2 = g.stale_photos(P, log[g.DEPENDS], 'another model', frozen=held)
    assert not set(held) & set(down2) and g.FULL[270] not in down2, sorted(down2)
    # a list (「depend 填45度放大圖，它會把用到的 check，其它不加」): only that photo, watching all it uses up the chain
    shutil.rmtree(photos); photos = some(synth_set, tmp_path / 'p')
    log = {}; one = ['head_045deg']
    # 「一路檢查有沒有需要更新到源頭」: it and everything it is drawn from, up to the source, as make does
    assert g.status(photos, log, depend=one)['stage'] is None
    assert set(log[g.DEPENDS]) == {'head_045deg', g.FULL[45], g.FULL[0], g.FULL[90], g.FULL[180], 'head_000deg'}
    cv2.imwrite(p, cv2.imread(p), [cv2.IMWRITE_JPEG_QUALITY, 90])           # the left side drawn again
    down = g.stale_photos(g.Photos(photos), log[g.DEPENDS], key, one)
    assert set(down) == {g.FULL[45], 'head_045deg'}, sorted(down)             # the path from it down to the target
    st = g.status(photos, log, depend=one)
    assert st['key'] == 'diagonals' and st['redo'] == [g.FULL[45]], (st['key'], st['redo'])     # the 45 deg photo first
    assert g.status(photos, {}, depend=False)['stage'] is None                # without depend: as before
    # the guides too, code changes included (「另外輪廓圖的生成也要考慮進去，包含 code change」): a guide drawn again the
    # same changes nothing; another guide sends its photo back
    P = g.Photos(photos)
    d1 = g.guide_digest(P, 'head_090deg'); assert d1 and d1 == g.guide_digest(P, 'head_090deg')     # the same, twice
    log = {}
    assert g.status(photos, log, depend=True)['stage'] is None and log[g.DEPENDS]['head_090deg']['guide'] == d1
    real = g.code_key
    g.code_key = lambda: 'code-changed'
    try:
        assert g.status(photos, log, depend=True)['stage'] is None                       # the guides came out the same
        assert log[g.DEPENDS]['head_090deg']['code'] == 'code-changed'
        g.code_key = lambda: 'code-changed-again'
        was = g.guide_digest
        g.guide_digest = lambda P_, n, *a, **k: 'other' if n == 'head_090deg' else was(P_, n, *a, **k)
        try:
            st = g.status(photos, log, depend=True)
            assert st['key'] == 'heads' and st['redo'] == ['head_090deg'], (st['key'], st['redo'])
            assert any('輪廓圖' in r['msg'] for r in st['results'] if r['item'] == '前面的照片改了（依賴）')
        finally:
            g.guide_digest = was
    finally:
        g.code_key = real
    # the model too (「要把模型也加進 depend」): another model sends every photo but the front one back
    log = {}
    assert g.status(photos, log, depend=True)['stage'] is None
    st = g.status(photos, log, model={'face': 'other'}, depend=True)
    assert st['key'] == 'back' and st['redo'] == [g.FULL[180]] and g.FULL[0] not in st['redo']
    assert any('模型' in r['msg'] for r in st['results'] if r['item'] == '前面的照片改了（依賴）')


def test_every_drawing_sent_back_is_kept_with_what_it_was_drawn_from(synth_set, tmp_path):
    """the person, 2026-12-05: 「每個一次無法 check 過…都要把 fail input 圖，文字描述，輸出圖，fail 的原因，都保存在
    Google drive 那版的新目錄」: <version>/fails/<photo>_<digest>/ holds the drawing, the pictures it was drawn from, the
    words and the reasons; next_step has it put on the Drive once"""
    import next_step as ns_
    v = tmp_path / 'v001'; photos = some(synth_set, v / 'photos', [g.FULL[a] for a in (0, 180, 90)]); out = str(v / 'guides')
    st = g.make(photos, out)                                   # the right side is asked for, on the left one's flip
    assert st['draw'] == [g.FULL[270]] and g.FULL[270] in st['hand']
    shutil.copyfile(os.path.join(str(synth_set), g.FULL[270] + '.jpg'), os.path.join(photos, g.FULL[270] + '.jpg'))
    stretched(os.path.join(photos, g.FULL[270] + '.jpg'))       # drawn too deep: no shift mends it
    st = g.make(photos, out)
    assert st['redo'] == [g.FULL[270]]
    kept = os.listdir(os.path.join(str(v), g.FAILS)); assert len(kept) == 1 and kept[0].startswith(g.FULL[270] + '_')
    d = os.path.join(str(v), g.FAILS, kept[0]); files = sorted(os.listdir(d))
    assert f'output_{g.FULL[270]}.jpg' in files and 'README.md' in files
    assert any(f.startswith('input_1_') and f.endswith('_tool.png') for f in files)        # the model picture it was drawn on (no points)
    text = open(os.path.join(d, 'README.md'), encoding='utf-8').read()
    assert '翻轉的輪廓' in text and f'## `{g.FULL[270]}.jpg`' in text                   # why, and the words it was given
    assert g.make(photos, out)['redo'] == [g.FULL[270]] and len(os.listdir(os.path.join(str(v), g.FAILS))) == 1   # once
    ws = str(tmp_path); up = ns_.fail_uploads(ws, 1)
    assert len(up) == 1 and '/fails/' + kept[0] in up[0] and '.uploaded' in up[0]
    open(os.path.join(d, '.uploaded'), 'w').close()
    assert ns_.fail_uploads(ws, 1) == []                                                   # put on the Drive once


def test_the_words_for_the_image_tool_ask_for_the_model_outline_itself():
    """the person, 2026-12-05, of low20_090deg (its chest drawn 2 cm flatter than the model and the side photo, the
    most of the 4.7 % it cut from the level ring's hull): 「給生圖的文字是什麼？沒要求要跟模型底圖輪廓完全一樣」, and chose to
    add it. The words handed to the image tool on a model's picture said "same place, same size" and called the
    teal points "only marks"; they now ask for the outline itself, in both languages"""
    t = g.SAY['whole_prompt']
    assert '人物的外輪廓要和底圖上的模型一模一樣' in t and '不可以畫在模型的裡面（畫扁、畫瘦）' in t and '胸和臀的形狀照底圖' in t
    assert 'The outline of the person must be exactly' in t and 'never inside them (flatter, thinner)' in t and 'teal points' not in t
    assert '只是標記' not in t and 'only marks' not in t and '青色' not in t


def test_a_full_body_head_off_the_model_head_goes_back(monkeypatch):
    """decision 30 B (the person, 2026-12-06): a full-body photo whose head, enlarged 4 times, is off the model's head
    by more than the close-ups' limit is drawn again (Gemini avatar_001 v181: the image tool's small bun, 7-10 %)"""
    import cv2
    H = 400
    def head(bun):
        im = np.full((H, H, 3), 255, np.uint8)
        cv2.circle(im, (200, 150), 80, (90, 60, 40), -1); cv2.rectangle(im, (150, 220), (250, 400), (90, 60, 40), -1)
        if bun:
            cv2.circle(im, (300, 140), bun, (90, 60, 40), -1)
        return im
    ref = lambda im: cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) < 245
    monkeypatch.setattr(g, 'model_head', lambda P, a, L=None: head(60))
    monkeypatch.setattr(g, 'head_reference', lambda P, a: (None, ref(head(25))))
    r = g.head_model_item('06_225deg_back_right', None, 225)
    assert r['item'] == '頭對模型的頭' and r['level'] == 'FAIL' and r['value'] > 5
    assert g.fix_words([r['item']]) == ['頭和頭髮的外形照底圖，髮髻的高度和大小照底圖。']
    assert g.fix_words([r['msg']]) == g.fix_words([r['item']])   # the stage hands its message, not its item
    look = g.use_en('長相表：這個人原本的樣子，裁成三塊（放大的頭、上衣、褲子）。臉、表情照它；髮型照模型圖（模型的頭髮和衣服是這個人物現在的樣子）')
    look = g.use_en('長相表：這個人原本的樣子。臉、表情照它；**髮型、衣服的款式、身材、姿勢、頭的大小、五官的位置不要照它，照模型圖**（模型的頭髮）')
    assert look.startswith('a look sheet') and 'grey model' not in look     # not 「模型的頭」 for 「模型的頭髮」
    assert 'not her hair style' in look and 'hair style and colour' not in look
    assert 'no fringe now' in look
    assert 'draw the front photo on it in place' in g.use_en('底圖：模型圖，直接拿它生成正面照：在它上面原地畫，人的外形都照它')
    assert 'no fringe, the forehead bare' in g.use_en('模型圖，直接拿它生成正面照：在它上面原地畫…；頭髮照它：沒有瀏海，額頭露出來')
    assert '頭對模型的頭' in g.FRESH_ITEMS          # tried afresh: not eased by the photo's tries for other items
    # and it sends back a locked photo too (the sides had passed gate 1 before), never the front one
    locked = dict(photo='03_090deg_left', item='頭對模型的頭', level='FAIL')
    assert g.sends_back(locked, released={'03_090deg_left'})
    assert not g.sends_back(dict(locked, item='頭髮的外形（對模型）'), released={'03_090deg_left'})
    assert not g.sends_back(dict(locked, photo=g.FULL[0]), released={g.FULL[0]})
    monkeypatch.setattr(g, 'head_reference', lambda P, a: (None, ref(head(60))))
    assert g.head_model_item('06_225deg_back_right', None, 225)['level'] == 'PASS'


def test_a_front_photo_set_aside_is_packed_as_a_fail(tmp_path):
    """the person, 2026-12-06, after ChatGPT avatar_001 v160's first front photo went to front_tries/ with nothing on
    the Drive: 「Where is the dir fails」"""
    import json
    v = tmp_path / 'v160'; gd = v / 'guides'; gd.mkdir(parents=True)
    tool = gd / '01_000deg_front_tool.png'; tool.write_bytes(b'png')
    (gd / 'stage.json').write_text(json.dumps({'hand': {g.FULL[0]: [str(tool)]}}), encoding='utf-8')
    (gd / 'guides.md').write_text('# x\n\n## `01_000deg_front.jpg`　輪廓圖\n\nLines: only image 1\n\n## `05_180deg_back.jpg`\n', encoding='utf-8')
    front = tmp_path / 'f.jpg'; front.write_bytes(b'jpg')
    rows = [dict(item='模板的五官', value=49.6, limit=9, unit='mm', level='FAIL'), dict(item='模板的站姿（腿）', value=2.4, limit=10, unit='mm', level='PASS')]
    d = g.record_front_fail(str(gd), str(front), 'abc123', rows)
    assert d and d.endswith('fails/01_000deg_front_abc123')
    names = sorted(os.listdir(d)); readme = open(os.path.join(d, 'README.md'), encoding='utf-8').read()
    assert names == ['README.md', 'input_1_01_000deg_front_tool.png', 'output_01_000deg_front.jpg']
    assert '模板的五官 | 49.6 mm | 9' in readme and '站姿' not in readme and 'Lines: only image 1' in readme and '05_180' not in readme
    assert g.record_front_fail(str(gd), str(front), 'abc123', rows) is None          # once


def test_every_photo_is_told_who_the_person_is_in_the_words_of_the_models_settings(monkeypatch):
    """the person, 2026-12-07: 「所有的出圖input text 就要有一段人的描述，這個描述把它寫在模型的setting，下一個人可能沒有露牙齒，
    就改這個」. The words come from model.person alone, in all 33 texts, and other words are no other model"""
    monkeypatch.setattr(g, 'PERSON', g.PERSON_PLAIN)
    images = dict(images=[('Base a', 'the model'), ('b', 'c')])
    text = lambda n: g.tool_words(n, '畫。', [('底圖 a', '模型（戴著頭髮）'), ('b', 'c')], en=images)
    for who in (dict(zh='閉著嘴的短髮男人。', en='a short-haired man, mouth closed.'), dict(zh='露齒微笑的女人。', en='a woman, smiling.')):
        g.the_model(dict(person=who))
        for n in g.ALL:
            assert '\n1. 人：' + who['zh'] in text(n) and '\n1. The person: ' + who['en'] + ' The person stands' in text(n)
            assert 'teeth' not in text(n) and ('露齒' in text(n)) == ('露齒' in who['zh'])
    g.the_model(None)
    assert g.PERSON_PLAIN['zh'] in text(g.FULL[0])
    import glob
    found = glob.glob(os.path.join(os.path.dirname(g.__file__), '..', 'avatars', '*', '*', 'orders.json')); assert found
    orders = {f: json.load(open(f, encoding='utf-8')) for f in found}
    assert all(o['model']['person'][k] for o in orders.values() if isinstance(o, dict) and o.get('model') for k in ('zh', 'en'))


def test_the_words_hold_the_lines_to_the_model_picture_alone():
    """the person, 2026-12-06: 「Text input 要嚴格要求 模型圖 線條要100%match, input 2 / input 3 並沒有這樣的要求」. Gemini
    avatar_001 v181 06_225deg_back_right was told to take the hair of the photo before (its small bun) and, for an ankle
    fail whose cause reads 「鏡像的兩張」, to draw the head like the photo opposite"""
    w = g.tool_words('06_225deg_back_right', '重畫。', [('底圖 a', '模型（戴著頭髮）'), ('b', 'c')],
                     en=dict(images=[('Base a', 'the model'), ('b', 'c')]))
    # in each image's own description, not a line of its own (2026-12-06: 「直接寫在image 描述, 不要寫成獨立一行」)
    assert g.LINES_FIRST[1] in w and g.LINES_OTHER[1] in w and g.LINES_FIRST[0] in w and g.LINES_OTHER[0] in w
    assert '100 %' in g.LINES_FIRST[1] and '100%' in g.LINES_FIRST[0] and g.LINES_EN not in w and g.LINES_ZH not in w
    first = next(l for l in w.split('\n') if l.startswith('1. The first image'))
    assert g.LINES_FIRST[1] in first and g.LINES_OTHER[1] not in first
    frame = g.tool_words('06_225deg_back_right', '畫。', [('底圖 a', '只有規格的線（頭頂、腳底、中線）'), ('b', 'c')])
    assert g.LINES_FIRST[0] not in frame and g.LINES_OTHER[0] not in frame
    ankle = ['不同角度看到的身體形狀不一致（鏡像的兩張、左右厚度或腳踝對不上）（腳踝 45° vs 225°）']
    assert g.fix_words(ankle) == [next(z for k, z, e in g.FIX_WORDS if '腳踝' in k)]
    assert all('opposite' not in e and '對稱' not in z for k, z, e in g.FIX_WORDS if '頭部放大圖鏡像' in k)


def test_the_words_of_a_side_drawn_again_name_the_face_the_last_problem_and_the_other_side(synth_set, tmp_path):
    """Gemini avatar_001 v179, the right side drawn again at 20:54: the check found the side face 30 mm off the model, the
    words for the image tool said only "the outline on the model's edges"; the English task did not say what the last
    drawing got wrong (only the Chinese did); the left side handed with it was not said to be the other side, and the
    drawing came back with the head tilted up. The person, 2026-12-05: 「可以」 to the three"""
    face = '臉的外形（側臉：額頭、鼻子、嘴、下巴）離模型的那條線 30 mm：臉的形狀和位置照模型'
    assert any('Side of the face' in w or 'side of the face' in w for w in g.fix_words([face], True))
    assert any('頭不要往上仰' in w for w in g.fix_words([face]))
    assert any('do not copy the other photo flipped' in w for w in g.fix_words(['輪廓和 03_090deg_left 左右翻轉後不重疊的部分佔 19.6%'], True))
    ph = tmp_path / 'p'; out = tmp_path / 'guides'
    some(synth_set, str(ph), [g.FULL[0], g.FULL[180], g.FULL[90]])
    st = g.make(str(ph), str(out))
    assert st['draw'] == [g.FULL[270]]
    said = (out / 'guides.md').read_text(encoding='utf-8')
    assert 'the photo from the other side, already drawn, left and right reversed' in said and '不要把它翻過來照抄' in said
    shutil.copyfile(os.path.join(str(synth_set), g.FULL[270] + '.jpg'), os.path.join(str(ph), g.FULL[270] + '.jpg'))
    stretched(os.path.join(str(ph), g.FULL[270] + '.jpg'))
    st = g.make(str(ph), str(out))
    said = (out / 'guides.md').read_text(encoding='utf-8')
    assert st['redo'] == [g.FULL[270]] and g.AGAIN_EN in said                   # the English task says it was wrong


def test_a_photo_off_only_in_place_is_moved_onto_its_model_and_kept(synth_set, tmp_path):
    """the person, 2026-12-05: 「如果shift 就可以解決問題的，我們就shift 一下，就把它當AI 生成的」. Gemini avatar_001
    v179's right side failed as a side face 29 mm off: laid on its model picture, the whole figure was 20 mm forward and
    its depth within 1-4 mm. A photo that fails is moved onto the model picture it was drawn on; when every item then
    passes it is kept (the drawing as it was in shifted_from/), else it is put back as drawn"""
    v = tmp_path / 'v001'; photos = some(synth_set, v / 'photos', [g.FULL[a] for a in (0, 180, 90)]); out = str(v / 'guides')
    st = g.make(photos, out)
    assert st['draw'] == [g.FULL[270]] and os.path.isfile(os.path.join(out, g.FULL[270] + '_tool.png'))
    p = os.path.join(photos, g.FULL[270] + '.jpg')
    shutil.copyfile(os.path.join(str(synth_set), g.FULL[270] + '.jpg'), p); moved(p, dx=45)
    drawn = open(p, 'rb').read()
    st = g.make(photos, out)
    assert g.FULL[270] not in (st['redo'] or []) and g.FULL[270] in st['shifted']
    dx, dy = st['shifted'][g.FULL[270]]
    assert abs(dx + 45) < 4 and abs(dy) < 4                                    # moved back where the model is
    assert open(os.path.join(str(v), g.SHIFT_DIR, g.FULL[270] + '.jpg'), 'rb').read() == drawn   # the drawing as it was
    assert '程式移過位置' in (v / 'guides' / 'guides.md').read_text(encoding='utf-8')
    # drawn wrong, not only placed wrong: put back as drawn and sent back
    v2 = tmp_path / 'v002'; photos2 = some(synth_set, v2 / 'photos', [g.FULL[a] for a in (0, 180, 90)]); out2 = str(v2 / 'guides')
    g.make(photos2, out2)
    p2 = os.path.join(photos2, g.FULL[270] + '.jpg')
    shutil.copyfile(os.path.join(str(synth_set), g.FULL[270] + '.jpg'), p2); stretched(p2); moved(p2, dx=45)
    drawn2 = open(p2, 'rb').read()
    st = g.make(photos2, out2)
    assert st['redo'] == [g.FULL[270]] and not st['shifted'] and open(p2, 'rb').read() == drawn2
    assert not os.path.isfile(os.path.join(str(v2), g.SHIFT_DIR, g.FULL[270] + '.jpg'))


def test_the_model_head_base_is_laid_on_the_full_body_photos_head():
    """ChatGPT avatar_001 v156-v159: close-ups drawn on the model's head to 97 % failed four rounds as "8 % small, the
    face 7-14 mm off", measured against the full-body photo's head enlarged 4x, 8 % larger than the model's. The base
    keeps the model's shape and takes the photo's size and place (guides.fit_head)"""
    H = W = 512
    pic = np.full((H, W, 3), 255, np.uint8); cv2.circle(pic, (230, 200), 80, (90, 90, 90), -1)
    cv2.rectangle(pic, (200, 270), (260, 511), (90, 90, 90), -1)                       # a neck down to the edge
    ref = np.zeros((H, W), bool); cv2.circle(ref.view(np.uint8), (260, 196), 88, 1, -1)
    ref[262:, 227:293] = True
    out = g.fit_head(pic, ref)
    m = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY) < 245
    r = g.head_rows(ref)
    iou = lambda a: (a[r] & ref[r]).sum() / (a[r] | ref[r]).sum()
    before = cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY) < 245
    assert iou(m) > iou(before) + 0.05 and iou(m) > 0.9
    far = np.zeros((H, W), bool); cv2.circle(far.view(np.uint8), (260, 196), 160, 1, -1)   # twice the size: not trusted
    assert np.array_equal(g.fit_head(pic, far), pic)


def test_a_redraw_handed_back_unchanged_is_not_a_try(tmp_path):
    """Gemini avatar_001 v182: the side photos came back as the photo to improve (grey difference 0.2), counted as tries
    and the left side passed on an eased limit; such a photo is now named, not counted, and gets the first time's images"""
    import numpy as np, cv2
    ph = tmp_path / 'v001' / 'photos'; gd = tmp_path / 'v001' / 'guides'; ph.mkdir(parents=True); gd.mkdir()
    rng = np.random.default_rng(0); im = rng.integers(0, 255, (256, 256, 3), dtype=np.uint8)
    cv2.imwrite(str(ph / '03_090deg_left.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    cv2.imwrite(str(gd / '03_090deg_left_to_improve.jpg'), im, [cv2.IMWRITE_JPEG_QUALITY, 90])
    P = g.Photos(str(ph))
    assert g.unchanged(P, '03_090deg_left') is not None
    cv2.imwrite(str(ph / '03_090deg_left.jpg'), 255 - im)
    assert g.unchanged(P, '03_090deg_left') is None
    assert g.unchanged(P, '07_270deg_right') is None
    assert g.fix_words(['交回來的照片和要改善的那一張幾乎一樣：沒有重畫'], en=True) == \
        ['Draw a new picture from the base image; do not hand back the earlier one.']


def test_a_tool_that_draws_only_its_own_size_is_handed_enlarged_images_and_its_photo_is_reduced(tmp_path, monkeypatch):
    """the person, 2026-12-06: 「ChatGPT 這條路就是在生圖前 input scale up, 生的圖 output scale down, 所以核心處理都是
    1024x1024, input text 就不要寫1024 這些字」. ChatGPT's tool draws 1254 only; handed 1024 images it enlarged the person
    22 % (avatar_001 v160 low20_270deg). Every image handed is enlarged to 1254, no size is said, and the photo drawn is
    reduced to 1024 as a whole (photo_size.py --scale)"""
    import photo_size
    ph = str(tmp_path / 'photos'); _model_photo(ph, g.FULL[0], 0)
    st = g.make(ph, str(tmp_path / 'guides'), scale_to=1254)
    handed = st['hand'][g.FULL[180]]
    assert handed and all(os.path.dirname(p) == os.path.join(os.path.abspath(str(tmp_path / 'guides')), 'tool_1254') for p in handed)
    assert all(cv2.imread(p).shape[:2] == (1254, 1254) for p in handed)
    said = open(st['guides'], encoding='utf-8').read()
    part = said.split(f'`{g.FULL[180]}.jpg`', 1)[1]
    import re
    assert not re.search(r'\d+ [×x] \d+', part.split('\n## ', 1)[0]) and 'Draw at' not in part     # no size in the words
    # what it draws, 1254, goes back to 1024 as a whole
    photo = cv2.imread(os.path.join(ph, g.FULL[0] + '.jpg'))
    big = cv2.resize(photo, (1254, 1254), interpolation=cv2.INTER_CUBIC)
    ws = tmp_path / 'avatar' / 'chatgpt' / 'avatar_001'; d = ws / 'v001' / 'photos'; d.mkdir(parents=True)
    cv2.imwrite(str(d / (g.FULL[0] + '.jpg')), big, [cv2.IMWRITE_JPEG_QUALITY, 100])
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': {'id': 'x', 'tool_size': 1254}})
    state = dict(staged=dict(order=None, version=1, stance=False)); state['front_ok'] = ns.front_digest(str(d))
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', None, state)
    assert r['state'] == 'DRAW' and 'photo_size.py' in r['steps'][0] and '--scale' in r['steps'][0] and '縮回' in r['why']
    assert photo_size.main(['--photos', str(d), '--scale']) == 0
    back = cv2.imread(str(d / (g.FULL[0] + '.jpg')))
    assert back.shape[:2] == (1024, 1024) and np.abs(back.astype(int) - photo.astype(int)).mean() < 3.0


def test_a_tilted_photos_words_say_which_camera_is_right_and_which_is_wrong():
    """the person, 2026-12-06: 「第一張圖補寫：是正確的交代相機位置、角度，第二張圖補寫：錯誤的相機位置、角度」"""
    src = open(os.path.join(os.path.dirname(g.__file__), 'guides.py'), encoding='utf-8').read()
    assert '相機位置和角度是對的' in src and '相機位置和角度是錯的' in src
    assert 'right camera place and angle' in src and 'wrong camera place and angle' in src
    # ... and the older clause 「照它的樣子，畫成這一張相機看到的」 is not written beside "its camera is wrong" (2.66.84)
    assert 'i_ not in told_wrong' in src
    assert g.camera_of('low20_315deg') != g.camera_of('08_315deg_front_right')


def test_the_tilted_rings_are_drawn_in_the_level_order_and_take_the_level_photos_main_reference():
    """the person, 2026-12-06: 「應該要跟平視的8張順序一樣」. Gemini avatar_001 v183: low20_135deg was handed
    low20_090deg (the side) as its third image, the nearer of two as near by the smaller angle; the level 135° is
    drawn from the back first. Each ring is drawn 0, 180, 90, 270, 45, 135, 225, 315, and its third image is the
    nearest photo of the ring drawn before it, of two as near the one drawn first"""
    tilted = next(names for k, _, names in g.STAGES if k == 'tilted')
    order = [g.FULL[0], g.FULL[180]] + [g.FULL[a] for a in (90, 270)] + [g.FULL[a] for a in (45, 135, 225, 315)]
    assert [a for _, _, names in g.STAGES[:4] for a in names] == order
    assert tilted == [f'{r}_{a:03d}deg' for r in ('el30', 'low20') for a in g.LEVEL_ORDER]
    assert [int(n[-6:-3]) for n in tilted[:8]] == [next(a for a, f in g.FULL.items() if f == n) for n in order]
    # the third image: the ring's photo of the level photo's most important reference (the person, 2026-12-06:
    # 「只改第三張的做法，順序跟平視的邏輯一樣，都有最重要的一張參考」); the second stays the level photo of its angle
    main_ref = {180: 0, 90: 0, 270: 0, 45: 0, 315: 0, 135: 180, 225: 180}
    for r in ('el30', 'low20'):
        assert g.tilted_source(f'{r}_000deg') is None
        for a, b in main_ref.items():
            n = f'{r}_{a:03d}deg'
            assert g.tilted_source(n) == f'{r}_{b:03d}deg' == g.retouch_third(n), n
            second = f'head_{a:03d}deg' if n in g.LEVEL_COPIED else g.FULL[a]     # decision 46 A: low20_180deg
            assert g.retouch_second(n) == second and g.references(n, type('P', (), {'has': lambda s, x: True, 'image': lambda s, x: 1})())[:2] == [second, f'{r}_{b:03d}deg']
    assert g.TILTED_WAVES == ((0,), (180,), (90,), (270,), (45, 135, 225, 315))
    assert g.LEVEL_COPIED == ('low20_180deg',)
    assert g.PHOTO_LIMITS == {('low20_180deg', '在模型的輪廓裡面'): 6.0}      # decision 46: 「放寬這張圖的要求」
