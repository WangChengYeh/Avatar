"""The model wears a hair and clothes (model_wear): MakeHuman assets laid on it, shown in every guide, measured after.
The person, 2026-12-03: 「這整個 flow 改成 AI 生圖的時候、要 align 模型的頭髮」「改用模型的頭髮」「把衣服也找到」"""
import os

import cv2
import numpy as np
import pytest

import guides as g
import model_wear
import shape_guide as sg

WEAR = dict(hair='rehmanpolanski_hair_bun_brown', top='punkduck_sport_bra', bottom='elvs_disco_pants_skinny')
BUILD = dict(cup='F', kg=45, cm=165, **WEAR)


@pytest.fixture()
def dressed():
    assert g.the_model(dict(BUILD))['build']['hair'] == WEAR['hair'] and sg.WEAR == WEAR
    yield
    g.the_model(None)
    assert sg.WEAR == {}                                # the next figure's model is bare again


def base():
    d = np.load(sg.TEMPLATE); p = d['posed'].astype(float)
    return np.c_[p[:, 0], p[:, 2], -p[:, 1]], d


def test_an_asset_is_three_vertices_of_the_model_three_weights_and_an_offset():
    V0, d = base(); body = d['body']; top = V0[body, 1].max(); floor = V0[body, 1].min(); tall = top - floor
    for kind, name in WEAR.items():
        h = model_wear.load(kind, name); X, F = model_wear.on(kind, name, V0)
        assert len(X) == len(h['ref']) > 500 and F.max() < len(X) and np.isfinite(X).all()
        assert h['record']['author'] and h['record']['license']       # whose it is goes with it into the repository
    hair = model_wear.on('hair', WEAR['hair'], V0)[0]
    assert hair[:, 1].min() > floor + 0.80 * tall and hair[:, 1].max() < top + 0.06 * tall      # on her head, not at her feet
    assert hair[:, 2].min() < V0[body][V0[body, 1] > floor + 0.9 * tall][:, 2].min() - 0.03 * tall      # the bun stands out behind her head
    pants = model_wear.on('bottom', WEAR['bottom'], V0)[0]
    assert pants[:, 1].max() < floor + 0.68 * tall and pants[:, 1].min() < floor + 0.08 * tall      # waist to ankle
    # the same asset on a model twice as large is twice as large: the offsets are in units of the model
    big = model_wear.on('hair', WEAR['hair'], 2 * V0)[0]
    assert np.abs(big - 2 * hair).max() < 1e-9
    assert model_wear.worn(dict(BUILD, bottom=None)) == dict(hair=WEAR['hair'], top=WEAR['top'])
    with pytest.raises(Exception):
        model_wear.load('hair', 'no_such_hair')


def test_the_model_picture_shows_what_the_model_wears_from_any_camera(dressed):
    bare_before = sg.WEAR; sg.WEAR = {}
    bald = sg.model_picture(512, 0.846, 90.0, parts=True)[1]; sg.WEAR = bare_before
    for angle, tilt in ((0, 0), (90, 0), (135, 0), (45, 30)):
        lab = sg.model_picture(512, 0.846, float(angle), float(tilt), labels=True)
        assert {1, 2, 3, 4} <= set(np.unique(lab))                 # her skin, her hair, her top, her trousers
        im, mask, _, _ = sg.model_picture(512, 0.846, float(angle), float(tilt), parts=True)
        assert ((lab > 0) & ~mask).mean() < 0.002                   # the picture and its labels are one figure
    lab = sg.model_picture(512, 0.846, 90.0, labels=True)
    assert ((lab == 2) & ~bald).sum() > 150                         # the bun: hair where the bald model has nothing
    # no speck of skin inside a garment (the garment lies on the skin; a triangle showed through and was drawn as an edge)
    front = sg.model_picture(512, 0.846, 0.0, labels=True)
    for v in (3, 4):
        n, cc, stats, _ = cv2.connectedComponentsWithStats((front != v).astype(np.uint8), connectivity=4)
        inside = [stats[j, cv2.CC_STAT_AREA] for j in range(1, n) if (front[cc == j] > 0).all()]
        assert all(a >= (512 / 40.0) ** 2 for a in inside), inside


def test_the_first_guide_is_the_dressed_model_and_says_so(dressed, tmp_path):
    st = g.make(str(tmp_path / 'photos'), str(tmp_path / 'guides'), stance=True, model=dict(BUILD))
    assert st['stage'] == 1 and st['draw'] == [g.FULL[0]] and st['model']['build']['top'] == WEAR['top']
    said = open(st['guides'], encoding='utf-8').read()
    assert '模型有頭髮（深灰色那一塊）：頭髮照它畫' in said and '粉紅色是上衣、深灰色是褲子' in said and '光頭' not in said
    # her old look says who she is, not how her hair and clothes are cut: those are the model's
    old = '臉、表情、眉毛、髮型髮色、膚色、衣服的款式和顏色照它'
    assert g.hair_words('x ' + old + '；**身材、姿勢、頭的大小、五官的位置不要照它，照模型圖** y').count('髮型、衣服的款式、身材') == 1
    guide = cv2.imread(os.path.join(str(tmp_path / 'guides'), st['files'][g.FULL[0]]))
    pink = np.abs(guide.astype(int) - np.array(sg.WORN['top'])[None, None]).sum(2) < 90
    assert pink.sum() > 0.01 * guide.shape[0] * guide.shape[1]      # her top is on the picture the front photo is made from
    # a figure whose build names nothing to wear is drawn on the bare model, as before
    st = g.make(str(tmp_path / 'photos2'), str(tmp_path / 'guides2'), stance=True, model=dict(cup='F', kg=45, cm=165))
    assert sg.WEAR == {} and '光頭' in open(st['guides'], encoding='utf-8').read()
    g.the_model(dict(BUILD))


def test_a_photo_is_held_against_the_models_hair(dressed, monkeypatch):
    monkeypatch.setenv('AVATAR_EASE', '1')
    size = 1024; s = size * g.FRONT_HEIGHT[0] / 1.65
    for angle in (0, 90, 135):
        hers = sg.model_picture(size, g.FRONT_HEIGHT[0], float(angle), parts=True)[1]
        r = g.hair_item('photo', hers, angle, s)
        assert r['level'] == 'PASS' and r['value'] < 1                # drawn on the model: its own outline
    keep = sg.WEAR; sg.WEAR = {}
    bald = sg.model_picture(size, g.FRONT_HEIGHT[0], 90.0, parts=True)[1]; sg.WEAR = keep
    r = g.hair_item('photo', bald, 90, s)
    assert r['item'] == '頭髮的外形（對模型）' and r['unit'] == 'mm' and r['value'] > 1.5       # no bun: further from the model than a photo drawn on it
    other = np.roll(sg.model_picture(size, g.FRONT_HEIGHT[0], 90.0, parts=True)[1], int(0.04 * s), 0)
    assert g.hair_item('photo', other, 90, s)['level'] == 'FAIL'      # the whole head 4 cm lower
    sg.WEAR = {}
    assert g.hair_item('photo', bald, 90, s) is None                  # a bald model has no hair to hold a photo against
    sg.WEAR = keep


def test_the_garments_edges_on_a_guide_are_the_models_own(dressed):
    lab = sg.model_picture(1024, g.FRONT_HEIGHT[0], 180.0, labels=True)
    im = np.full((1024, 1024, 3), 255, np.uint8); n = g.worn_dots(im, lab)
    red = (im[..., 2] > 200) & (im[..., 0] < 120)
    assert n > 150 and red.sum() > 150
    ys, xs = np.nonzero(red)
    near_garment = cv2.dilate(((lab == 3) | (lab == 4)).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    near_skin = cv2.dilate((lab == 1).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    near_other = cv2.dilate(((lab == 3)).astype(np.uint8), np.ones((9, 9), np.uint8)) & cv2.dilate(((lab == 4)).astype(np.uint8), np.ones((9, 9), np.uint8))
    assert near_garment[ys, xs].all() and (near_skin[ys, xs] | (near_other[ys, xs] > 0)).mean() > 0.98      # garment against body: never garment against background alone
    # her trousers' outer seam against the white background carries no point
    cols = np.flatnonzero((lab == 4).any(0)); row = int(np.flatnonzero((lab == 4).any(1)).mean())
    assert not red[row - 3:row + 4, cols[0] - 4:cols[0] + 3].any()


def test_a_front_photo_is_as_wide_as_the_dressed_model_not_the_bare_one(dressed, tmp_path, monkeypatch):
    """Gemini avatar_001 v117, 2026-12-03: the first front photo drawn on the dressed model. Ten items passed and one
    did not: "hips 6.0 % wider than the model" (limit 5 %). The model it was held against was the bare body under the
    trousers; against the model as it is drawn, with its clothes on, the same photo is 2.4 % wider"""
    monkeypatch.setenv('AVATAR_EASE', '1')
    photos = tmp_path / 'photos'; os.makedirs(photos)
    cv2.imwrite(str(photos / (g.FULL[0] + '.jpg')), sg.model_picture(1024, g.FRONT_HEIGHT[0]), [cv2.IMWRITE_JPEG_QUALITY, 95])
    got = {r['item']: r for r in g.check_front(g.Photos(str(photos)), stance=True)}
    assert got['模板的寬度']['level'] == 'PASS' and abs(got['模板的寬度']['value']) < 1.5      # the model's own picture: as wide as itself
    assert got['模板的正面外形']['value'] < 2 and got['頭髮的外形（對模型）']['value'] < 1
    keep = sg.WEAR; sg.WEAR = {}                         # the same picture against the bare body: her trousers make her 'wider'
    bare = {r['item']: r for r in g.check_front(g.Photos(str(photos)), stance=True)}
    sg.WEAR = keep
    assert bare['模板的寬度']['value'] > got['模板的寬度']['value'] + 1.5
