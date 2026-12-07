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
    assert '模型有頭髮（頭上有顏色的那一塊）：頭髮照它畫' in said and '身上有顏色的兩塊是上衣和褲子' in said and '光頭' not in said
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


def test_a_skin_tight_garment_is_the_models_own_skin_between_two_heights(tmp_path, monkeypatch):
    """the person, 2026-12-03: 「瑜伽緊身褲」. The nearest trouser among MakeHuman's was straight-legged; leggings are the
    shape of the legs, so they are made from the model: its skin from the ankle to the waist, lifted 3 mm"""
    monkeypatch.setattr(model_wear, 'FOLDER', str(tmp_path)); model_wear._ASSETS.clear()
    rec = model_wear.tight('bottom', 'leggings', 0.058, 0.645)
    assert rec['license'] == 'CC0' and 'tight bottom leggings' in rec['source']
    V0, d = base(); body = d['body']; floor = V0[body, 1].min(); tall = np.ptp(V0[body, 1])
    h = model_wear.load('bottom', 'leggings'); X, F = model_wear.on('bottom', 'leggings', V0)
    y = (X[:, 1] - floor) / tall
    assert abs(y.min() - 0.058) < 0.004 and abs(y.max() - 0.645) < 0.004      # ankle to waist, her feet bare
    # the two ends are level all the way round: cut through the triangles, not along the mesh's own edges (the
    # waistband had a step of 2 cm at the middle of her back, and the guides drew it)
    lifted = lambda level: np.abs(y - level) < 0.004
    for level in (0.058, 0.645):
        ring = X[lifted(level)]
        assert len(ring) > 30 and np.ptp(ring[:, 1]) / tall < 0.006
    skin = (h['w'][:, :, None] * V0[h['ref']]).sum(1)                         # a vertex of her skin, or a point on an edge of it where an end was cut
    lift = np.linalg.norm(X - skin, axis=1)
    assert np.allclose(lift, 0.003, atol=2e-4)                                 # on her skin: tight
    assert len(h['delete']) > 0.8 * len(X) and np.isin(h['delete'], h['ref'][:, 0]).all()      # the skin under it is hidden, not the skin beside it
    big = model_wear.on('bottom', 'leggings', 2 * V0)[0]                       # it follows the size of the model
    assert np.abs(big - 2 * X).max() < 1e-6
    with pytest.raises(ValueError):
        model_wear.tight('bottom', 'nothing', 1.5, 1.6)
    model_wear._ASSETS.clear()


def test_the_leggings_in_the_repository_are_tight_and_reach_the_ankle():
    g.the_model(dict(cup='F', kg=45, cm=165, hair=WEAR['hair'], top=WEAR['top'], bottom='yoga_leggings'))
    try:
        lab = sg.model_picture(1024, g.FRONT_HEIGHT[0], 0.0, labels=True); bare = sg.WEAR; sg.WEAR = {}
        body = sg.model_picture(1024, g.FRONT_HEIGHT[0], 0.0, parts=True)[1]; sg.WEAR = bare
        legs = lab == 4; rows = np.flatnonzero(legs.any(1)); top, floor = np.flatnonzero(body.any(1))[[0, -1]]
        assert (floor - rows[-1]) / (floor - top) < 0.10 and 0.58 < (floor - rows[0]) / (floor - top) < 0.64
        r = int(floor - 0.25 * (floor - top))                                  # at the calf: as wide as her legs, within a few px
        assert abs(int((lab[r] > 0).sum()) - int(body[r].sum())) <= 4
        assert {1, 2, 3, 4} <= set(np.unique(lab))
    finally:
        g.the_model(None)


def test_the_model_wears_her_own_colours_when_the_build_gives_them(tmp_path):
    """Gemini avatar_001 v118, 2026-12-03: the model's hair was a dark grey tint and the front photo made from that
    picture came out with greyer, darker hair than hers. The build can say her colours; the picture shows them"""
    assert model_wear.colours(dict(colours={'hair': '#50392b', 'top': '9e7377', 'shoes': '#000000', 'bottom': 'nope'})) == {'hair': (0x2b, 0x39, 0x50), 'top': (0x77, 0x73, 0x9e)}
    rec = g.the_model(dict(BUILD, colours={'hair': '#50392b', 'bottom': '#403f44'}))
    try:
        assert rec['build']['colours'] == {'hair': '#50392b', 'bottom': '#403f44'} and sg.TINT['hair'] == (0x2b, 0x39, 0x50)
        im = sg.model_picture(512, g.FRONT_HEIGHT[0], 180.0); lab = sg.model_picture(512, g.FRONT_HEIGHT[0], 180.0, labels=True)
        hair = im[lab == 2].astype(float).mean(0)
        assert hair[2] > hair[1] > hair[0] and hair[2] - hair[0] > 15           # brown: more red than blue, no longer a grey
        top = im[lab == 3].astype(float).mean(0)
        assert np.abs(top - np.array(sg.WORN['top']) * 0.87).max() < 25         # the kind it does not name keeps the model's tint
    finally:
        g.the_model(None)
    assert sg.TINT == {} and sg.WEAR == {}


def test_a_dressed_model_is_fitted_whole_and_with_its_clothes_on():
    """the person, 2026-12-03: 「讓模型跟圖更吻合，不只臉」「先有漂亮的正面照、模型去配合、正面照再去配合、最後兩個都鎖住」.
    For one afternoon (guides 1.12.0) a dressed model followed the face of its photo alone, because fitted whole to a
    photo drawn on it the head and its hair grew away from that photo. The answer is the loop, not a smaller fit: the
    model follows the whole photo, and the next front photo is drawn on the fitted model"""
    import model_build
    g.the_model(dict(BUILD))
    try:
        fr = model_build._Frame(sg.TEMPLATE, 512); place = dict(top=0.077, floor=0.923, cx=0.5)
        dressed_ = fr.mask(fr.mesh({}, {}), place)
        keep = sg.WEAR; sg.WEAR = {}
        bare = fr.mask(fr.mesh({}, {}), place); sg.WEAR = keep
        assert (bare & ~dressed_).sum() == 0 and (dressed_ & ~bare).sum() > 200   # the model it is fitted with wears its hair and clothes
    finally:
        g.the_model(None)
    src = open(model_build.__file__, encoding='utf-8').read()
    assert 'face_only' not in src and "fitted='all'" in src and model_build.FIT >= 2      # a model of an older way of fitting is fitted again
    # her head's size is held to the outline of her head with its hair on (the head top stood 18.5 mm above the photo's)
    assert "shape_guide.WEAR.get('hair')" in src and 'HEAD_OUTLINE' in src
    import next_step
    loop = open(next_step.__file__, encoding='utf-8').read()
    assert "on is None and loop['model'] != fd" in loop and "on is None and guides.wears()" in loop


def test_the_models_hair_is_an_outline_of_its_own(dressed, tmp_path):
    """the person, 2026-12-03: 「頭髮是不是另一個輪廓？」. Her hair was part of the body's teal outline and a mass of colour;
    nothing drew where it ends on her forehead and her neck. It has its own row of points now, all the way round it"""
    for angle in (0, 90, 180):
        lab = sg.model_picture(1024, g.FRONT_HEIGHT[0], float(angle), labels=True)
        im = np.full((1024, 1024, 3), 255, np.uint8); n = g.hair_dots(im, lab)
        dots = np.abs(im.astype(int) - np.array(g.HAIR_DOT)[None, None]).sum(2) < 120
        hair = lab == 2; edge = hair & (cv2.erode(hair.astype(np.uint8), np.ones((3, 3), np.uint8)) == 0)
        near = cv2.dilate(edge.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        assert n > 60 and dots.sum() > 60 and (dots & ~near).sum() < 0.05 * dots.sum()      # on the edge of her hair
        skin_side = edge & (cv2.dilate((lab == 1).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0)
        reach = cv2.dilate(dots.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0
        assert skin_side.sum() > 20 and reach[skin_side].mean() > 0.9                       # the hairline against her skin too, not only the silhouette
    sg_wear = sg.WEAR; sg.WEAR = {}
    bald = sg.model_picture(512, g.FRONT_HEIGHT[0], 0.0, labels=True); sg.WEAR = sg_wear
    assert g.hair_dots(np.full((512, 512, 3), 255, np.uint8), bald) == 0                    # a bald model has none
    # and a guide carries it, with the sentence that says what it is
    photos = tmp_path / 'photos'; os.makedirs(photos)
    cv2.imwrite(str(photos / (g.FULL[0] + '.jpg')), sg.model_picture(1024, g.FRONT_HEIGHT[0]), [cv2.IMWRITE_JPEG_QUALITY, 95])
    st = g.make(str(photos), str(tmp_path / 'guides'), stance=True, model=dict(BUILD), released=(g.FULL[0],))
    assert st['stage'] == 2
    guide = cv2.imread(os.path.join(str(tmp_path / 'guides'), st['files'][g.FULL[180]]))
    assert (np.abs(guide.astype(int) - np.array(g.HAIR_DOT)[None, None]).sum(2) < 120).sum() > 60
    assert '紫色的一排小點是模型頭髮的輪廓' in open(st['guides'], encoding='utf-8').read()


def test_an_enlarged_head_carries_the_models_hair_outline(dressed, tmp_path):
    """the person, 2026-12-05: 「把頭髮的輪廓圖點出來」. The guide of an enlarged head is the full-body photo's head
    enlarged 4x, with no point on it: the bun the image tool drew there was its own. The model's hair is drawn on it
    with the same enlargement, so the points lie on the edge of the hair of a photo drawn exactly on the model"""
    photos = tmp_path / 'photos'; os.makedirs(photos)
    for a in (0, 45, 90):
        cv2.imwrite(str(photos / (g.FULL[a] + '.jpg')), as_photo(sg.model_picture(1024, g.FRONT_HEIGHT[0], float(a))), [cv2.IMWRITE_JPEG_QUALITY, 96])
    P = g.Photos(str(photos))
    for a in (45, 90):
        im, _ = g.head_reference(P, a); M = g.head_warp(P, a)
        lab = sg.model_picture(1024, g.FRONT_HEIGHT[0], float(a), labels=True)
        hair = cv2.warpAffine((lab == sg.LABEL['hair']).astype(np.float32), M, (1024, 1024), flags=cv2.INTER_LINEAR) > 0.5
        n = g.head_hair_dots(im, P, a)
        dots = np.abs(im.astype(int) - np.array(g.HAIR_DOT)[None, None]).sum(2) < 120
        edge = hair & (cv2.erode(hair.astype(np.uint8), np.ones((3, 3), np.uint8)) == 0)
        near = cv2.dilate(edge.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
        assert n > 100 and dots.sum() > 100 and (dots & ~near).sum() < 0.05 * dots.sum()      # on the edge of the hair, enlarged
    assert "head_hair_dots(im, P, int(n[5:8])" in open(g.__file__, encoding='utf-8').read()     # every enlarged head's guide


def as_photo(picture):
    """a model picture as a photo drawn exactly on it: her skin in a skin colour (the model's is a light grey)"""
    im = picture.copy()
    grey = (im.max(2).astype(int) - im.min(2) < 12) & (im.min(2) < 250) & (im.min(2) > 110)
    im[grey] = (im[grey].astype(float) * np.array([0.62, 0.74, 0.92])).astype(np.uint8)
    return im


def test_a_guide_of_a_model_that_wears_everything_has_no_photo_on_it(dressed, tmp_path, monkeypatch):
    """The person, 2026-12-03, looking at a 45 deg guide (the level photos laid on the model: seams down her top, white
    specks between her legs, a grey head on a photographed neck): 「引導圖為什麼還要照片？」「輪廓圖不要照片了」.
    The guide of a diagonal, of the top view and of a tilted photo is the model's own picture with its points"""
    monkeypatch.setenv('AVATAR_EASE', '1')
    assert g.model_only()
    photos = tmp_path / 'photos'; os.makedirs(photos); size = 1024
    level = [g.FULL[a] for a in (0, 90, 180, 270)]
    for a in (0, 90, 180, 270):
        cv2.imwrite(str(photos / (g.FULL[a] + '.jpg')), as_photo(sg.model_picture(size, g.FRONT_HEIGHT[0], float(a))), [cv2.IMWRITE_JPEG_QUALITY, 96])
    st = g.make(str(photos), str(tmp_path / 'guides'), stance=True, model=dict(BUILD), released=tuple(level))
    assert st['key'] == 'diagonals' and len(st['draw']) == 4
    said = open(st['guides'], encoding='utf-8').read()
    assert '底圖上沒有照片' in said and '貼到模型上' not in said and '貼出來的' not in said and '綠線' not in said
    assert 'This base image is not a photo: it is a body model' in said and '交給生圖工具的話（一字不改，英文' in said   # the words for the image tool itself
    assert '這張底圖不是照片，是一個人體模型' in said and '中文翻譯（給人 review' in said
    assert not os.path.exists(tmp_path / 'guides' / 'shape_cache')               # no shape is fitted to her photos for it
    for n in st['draw']:
        handed = cv2.imread(os.path.join(str(tmp_path / 'guides'), n + '_tool.png'))
        with g.plain():                                                           # the image tool: the model's picture, no point
            assert np.array_equal(handed, g.model_guide(n, size))                 # (2026-12-05: 「不需要再給它點點的這些圖」)
        assert f'{n}_tool.png' in said and '不要交出去' in said
        guide = cv2.imread(os.path.join(str(tmp_path / 'guides'), st['files'][n]))
        assert np.array_equal(guide, g.model_guide(n, size))                     # for review: the model's picture and its points
        im, mask = sg.model_picture(size, g.FRONT_HEIGHT[0], *g.model_camera(n), parts=True)[:2]
        inside = cv2.erode(mask.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        dots = (np.abs(guide.astype(int) - im).sum(2) > 0) & inside              # inside her outline only the points differ
        assert dots.mean() < 0.02
        assert (guide[~cv2.dilate(mask.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)] == 255).all()
    pic, share = g.pasted_guide(str(photos), st['draw'][0], True)                # the retouch sheet's base is the same picture
    assert share == 1.0 and np.array_equal(pic, g.model_guide(st['draw'][0], size))
    keep = dict(sg.WEAR); sg.WEAR = dict(keep, bottom=None)                      # a model without trousers: her photos still say where they end
    assert not g.model_only()
    sg.WEAR = keep


def test_a_tilted_photo_and_the_top_view_are_held_to_the_model_they_are_drawn_on(dressed, tmp_path, monkeypatch):
    """a guide that is the model's picture has no green line (the hull carved from the level photos) and no orange
    arms: a photo drawn on it is measured against the model from that camera. Measured on Gemini avatar_001 before
    this: its own guide, taken as the photo, stood at 2.47 % of the 3 % a tilted side view may be wider than the hull
    (the model's bun stands 7 mm further out than the bun of her side photo)"""
    monkeypatch.setenv('AVATAR_EASE', '1')
    photos = tmp_path / 'photos'; os.makedirs(photos); size = 1024
    names = [g.FULL[0], 'top', 'el30_090deg', 'low20_315deg']
    for n in names:
        cv2.imwrite(str(photos / (n + '.jpg')), as_photo(sg.model_picture(size, g.FRONT_HEIGHT[0], *g.model_camera(n))), [cv2.IMWRITE_JPEG_QUALITY, 96])
    P = g.Photos(str(photos)); L = g.front_lines(P.mask(g.FULL[0]))
    for n in names[2:]:
        got = {r['item']: r for r in g.check_tilted(P, n, L, None, True)}
        assert set(got) == {'在模型的輪廓裡面', '頭頂的高度', '最低點的高度', '寬度', '左右置中'}
        assert all(r['level'] == 'PASS' for r in got.values()), got
        assert got['在模型的輪廓裡面']['value'] < 0.2 and abs(got['寬度']['value']) < 0.7 and abs(got['頭頂的高度']['value']) < 6
        assert all('綠線' not in r['msg'] and '橘色' not in r['msg'] for r in got.values())
    top = {r['item']: r for r in g.check_top(P, L, None, True)}
    assert top['在模型的輪廓裡面']['level'] == 'PASS' and top['在模型的輪廓裡面']['value'] < 0.2 and '在綠線裡面' not in top
    # the same photo 4 cm to the side, and 6 % larger: both are seen
    im = cv2.imread(str(photos / 'el30_090deg.jpg')); s = L['s']
    cv2.imwrite(str(photos / 'el30_090deg.jpg'), np.roll(im, int(0.04 * s), 1), [cv2.IMWRITE_JPEG_QUALITY, 96])
    moved = {r['item']: r for r in g.check_tilted(g.Photos(str(photos)), 'el30_090deg', L, None, True)}
    assert moved['左右置中']['level'] == 'FAIL' and 30 < moved['左右置中']['value'] < 50
    big = cv2.warpAffine(im, cv2.getRotationMatrix2D((size / 2, size / 2), 0, 1.06), (size, size), borderValue=(255, 255, 255))
    cv2.imwrite(str(photos / 'el30_090deg.jpg'), big, [cv2.IMWRITE_JPEG_QUALITY, 96])
    grown = {r['item']: r for r in g.check_tilted(g.Photos(str(photos)), 'el30_090deg', L, None, True)}
    assert grown['寬度']['level'] == 'FAIL' and grown['在模型的輪廓裡面']['level'] == 'FAIL'
    # the head top and the lowest point fail only where the photo cuts the model (the user, 2026-12-05: "頭頂不能被切掉，
    # 最重要的是跟輪廓圖比、跟模型比"): drawn larger, they stand outside it and pass; drawn lower, the head is cut
    assert grown['頭頂的高度']['level'] == 'PASS' and grown['最低點的高度']['level'] == 'PASS' and '沒有切到模型' in grown['頭頂的高度']['msg']
    cv2.imwrite(str(photos / 'el30_090deg.jpg'), np.roll(im, int(0.04 * s), 0), [cv2.IMWRITE_JPEG_QUALITY, 96])
    low = {r['item']: r for r in g.check_tilted(g.Photos(str(photos)), 'el30_090deg', L, None, True)}
    assert low['頭頂的高度']['level'] == 'FAIL' and 30 < low['頭頂的高度']['value'] < 50 and '頭頂被切掉' in low['頭頂的高度']['msg']
    assert low['最低點的高度']['level'] == 'PASS'
    small = cv2.warpAffine(im, cv2.getRotationMatrix2D((size / 2, size / 2), 0, 0.94), (size, size), borderValue=(255, 255, 255))
    cv2.imwrite(str(photos / 'el30_090deg.jpg'), small, [cv2.IMWRITE_JPEG_QUALITY, 96])
    cut = {r['item']: r for r in g.check_tilted(g.Photos(str(photos)), 'el30_090deg', L, None, True)}
    assert cut['頭頂的高度']['level'] == 'FAIL' and cut['最低點的高度']['level'] == 'FAIL' and '腳被切掉' in cut['最低點的高度']['msg']


def test_a_guide_says_only_what_is_on_it(dressed, tmp_path, monkeypatch):
    """The person, 2026-12-03: 「整個把理論文件程式再順一次」. Read as an executor reads them, the guides of Gemini's
    figure still spoke of things a dressed model's guide does not have: the left side "the pink ring is the top, the
    dark grey ring the trousers, their edges are the heights measured in the front and back photo" (nothing of it is
    drawn: the red points are the model's own garments) and "the lines of the arms and the hand tips" (a side guide
    has two heights and the axis); every reference photo "hairstyle and the cut of the clothes exactly as here" (they
    are the model's)"""
    monkeypatch.setenv('AVATAR_EASE', '1')
    photos = tmp_path / 'photos'; os.makedirs(photos); size = 1024
    level = [g.FULL[0], g.FULL[180]]
    for a in (0, 180):
        cv2.imwrite(str(photos / (g.FULL[a] + '.jpg')), as_photo(sg.model_picture(size, g.FRONT_HEIGHT[0], float(a))), [cv2.IMWRITE_JPEG_QUALITY, 96])
    st = g.make(str(photos), str(tmp_path / 'guides'), stance=True, model=dict(BUILD), released=tuple(level))
    assert st['key'] == 'sides' and st['draw'] == [g.FULL[90]]
    said = open(st['guides'], encoding='utf-8').read()
    assert '衣服的邊照紅色的小點' in said and '粉紅色那一圈' not in said and '衣服照輪廓' not in said
    assert '頭頂（head top）和腳底（floor）' in said and 'hand tip' not in said and '手臂上緣' not in said
    assert '從已經畫好的照片算出來的準確位置（衣服的邊、輪廓）' not in said
    assert '（髮型和衣服的邊照底圖）' in said and '臉、髮型、膚色、衣服的款式和顏色要和它一模一樣' not in said
    guide = cv2.imread(os.path.join(str(tmp_path / 'guides'), st['files'][g.FULL[90]]))
    pink = (np.abs(guide.astype(int) - np.array(g.PINK)[None, None]).sum(2) < 30).sum()
    assert pink < 50                                           # and no pink ring is drawn on it
    # a bare model's guides say what they said: its garments are lines found in the photos
    old = '已經畫好的照片：**這是同一個人**，臉、髮型、膚色、衣服的款式和顏色要和它一模一樣'
    keep = dict(sg.WEAR); sg.WEAR = {}
    assert g.worn_words(old) == old and g.hair_words(old) == old
    sg.WEAR = keep
    assert '髮型和衣服的邊照底圖' in g.worn_words(old)


def test_the_back_is_held_to_the_fronts_width_while_it_is_drawn(dressed, tmp_path, monkeypatch):
    """Gemini avatar_001 v118, 2026-12-03: the back passed stage 1.2 on its flipped outline (5.5 % non-overlap, limit
    10 %) and failed gate 1 after all 33 were drawn: 11 % narrower at the chest than the front (seen from behind, the
    bust does not stand out at the sides). ChatGPT's v116 back: 6 %. Stage 1.2 now asks what gate 1 asks"""
    monkeypatch.setenv('AVATAR_EASE', '1')
    photos = tmp_path / 'photos'; os.makedirs(photos); size = 1024
    front = as_photo(sg.model_picture(size, g.FRONT_HEIGHT[0], 0.0)); back = as_photo(sg.model_picture(size, g.FRONT_HEIGHT[0], 180.0))
    cv2.imwrite(str(photos / (g.FULL[0] + '.jpg')), front, [cv2.IMWRITE_JPEG_QUALITY, 96])
    cv2.imwrite(str(photos / (g.FULL[180] + '.jpg')), back, [cv2.IMWRITE_JPEG_QUALITY, 96])
    P = g.Photos(str(photos)); L = g.front_lines(P.mask(g.FULL[0]))
    got = {r['item']: r for r in g.check_level(P, 180, L, True)}
    assert got['正面背面的寬度']['level'] == 'PASS' and got['正面背面的寬度']['value'] < 2
    # the same back with the bust taken off its sides: the flipped outline still passes, the widths do not
    m = P.mask(g.FULL[180]); rows = np.flatnonzero(m.any(1)); t, b = rows[0], rows[-1]
    y0, y1 = int(t + 0.27 * (b - t)), int(t + 0.33 * (b - t))
    narrow = back.copy()
    for y in range(y0, y1):
        cx = int(L['cx']); c = np.flatnonzero(m[y]); runs = np.split(c, np.flatnonzero(np.diff(c) > 1) + 1)
        r = [x for x in runs if x[0] <= cx <= x[-1]][0]; cut = max(1, int(0.07 * (r[-1] - r[0])))
        narrow[y, r[0]:r[0] + cut] = 255; narrow[y, r[-1] - cut + 1:r[-1] + 1] = 255
    cv2.imwrite(str(photos / (g.FULL[180] + '.jpg')), narrow, [cv2.IMWRITE_JPEG_QUALITY, 96])
    got = {r['item']: r for r in g.check_level(g.Photos(str(photos)), 180, L, True)}
    assert got['翻轉的輪廓']['level'] == 'PASS'
    assert got['正面背面的寬度']['level'] == 'FAIL' and '胸' in got['正面背面的寬度']['msg'] and '窄' in got['正面背面的寬度']['msg']


def test_a_side_photo_is_held_to_the_models_thickness_while_it_is_drawn(dressed, tmp_path, monkeypatch):
    """Gemini avatar_001 v122, 2026-12-04: both side photos passed stage 1.3 (the outline 6.0 mm from the model's on
    average) and were 12-13 % thicker than the model at the waist; the tilted side photos, drawn on the model's own
    picture and 0-4 mm from it, then cut 5.4 % of the shape carved from the level photos and failed gate 1 after all 33
    were drawn. ChatGPT's v116 sides: 9-14 % at the thigh and calf. Stage 1.3 now measures the thickness"""
    monkeypatch.setenv('AVATAR_EASE', '1')
    photos = tmp_path / 'photos'; os.makedirs(photos); size = 1024
    for a in (0, 90, 270):
        cv2.imwrite(str(photos / (g.FULL[a] + '.jpg')), as_photo(sg.model_picture(size, g.FRONT_HEIGHT[0], float(a))), [cv2.IMWRITE_JPEG_QUALITY, 96])
    P = g.Photos(str(photos)); L = g.front_lines(P.mask(g.FULL[0]))
    for a in (90, 270):
        got = {r['item']: r for r in g.check_level(P, a, L, True)}
        assert got['側面的厚度（對模型）']['level'] == 'PASS' and abs(got['側面的厚度（對模型）']['value']) < 4
    # the left side with 10 mm more before and behind the waist: the outline's average distance still passes
    side = cv2.imread(str(photos / (g.FULL[90] + '.jpg'))); m = P.mask(g.FULL[90]); rows = np.flatnonzero(m.any(1)); t, b = rows[0], rows[-1]
    add = int(round(0.010 * L['s'])); thick = side.copy()
    for y in range(int(t + 0.35 * (b - t)), int(t + 0.41 * (b - t))):
        c = np.flatnonzero(m[y]); runs = np.split(c, np.flatnonzero(np.diff(c) > 1) + 1); r = max(runs, key=len)
        thick[y, r[0] - add:r[0] + 2] = side[y, r[0] + 3]; thick[y, r[-1] - 1:r[-1] + add + 1] = side[y, r[-1] - 3]
    cv2.imwrite(str(photos / (g.FULL[90] + '.jpg')), thick, [cv2.IMWRITE_JPEG_QUALITY, 96])
    got = {r['item']: r for r in g.check_level(g.Photos(str(photos)), 90, L, True)}
    assert got['模板的側面外形']['level'] == 'PASS'
    assert got['側面的厚度（對模型）']['level'] == 'FAIL' and '腰' in got['側面的厚度（對模型）']['msg'] and '厚' in got['側面的厚度（對模型）']['msg']
    # a bare model has no such item: its clothes are not the model's
    keep = dict(sg.WEAR); sg.WEAR = {}
    try:
        assert '側面的厚度（對模型）' not in {r['item'] for r in g.check_level(P, 270, L, True)}
    finally:
        sg.WEAR = keep


def test_the_hair_is_made_to_lie_on_her_photos():
    """decision 20 (2026-12-05): Gemini avatar_001 v144's photos showed her hair 7 % wider than the model's and her bun low
    against the back of her head. model_wear.adjust scales and moves the whole hair about the middle of the head under it
    (scale, shift_mm) and the part that stands off the body, the bun, about its own middle (bun_scale, bun_mm); with no
    fit the hair is as laid"""
    import model_wear
    head = np.random.default_rng(1).normal(size=(4000, 3)); head = head / np.linalg.norm(head, axis=1, keepdims=True) * 0.09
    head += [0, 1.55, 0]
    cap = head[head[:, 1] > 1.55] * 1.05 - [0, 1.55 * 0.05, 0]                        # hair 4.5 mm off the scalp, upper half
    bun = np.array([[0, 1.60, -0.13]]) + np.random.default_rng(2).normal(scale=0.01, size=(200, 3))
    v = np.vstack([cap, bun])
    assert model_wear.adjust(v, head, None) is v
    out = model_wear.adjust(v, head, dict(scale=1.1, shift_mm=[0, -10, 0], bun_mm=[0, 0, 30], bun_scale=1.2))
    c = head[head[:, 1] >= v[:, 1].min()].mean(0)
    capo = out[:len(cap)]
    assert np.allclose(capo, (cap - c) * 1.1 + c + [0, -0.010, 0], atol=1e-9)     # the cap: scaled about the head, moved
    b0 = ((bun - c) * 1.1 + c + [0, -0.010, 0]); bo = out[len(cap):]
    assert np.allclose(bo.mean(0), b0.mean(0) + [0, 0, 0.030], atol=1e-6)        # the bun: moved 30 mm toward the face
    assert np.isclose(bo.std(0).mean(), b0.std(0).mean() * 1.2, rtol=1e-6)       # and 1.2 times its size
    assert model_wear.fitted(dict(hair='x')) is None and model_wear.fitted(dict(hair_fit=dict(scale=1.1)))['scale'] == 1.1
    # hold_mm: the hair low on the head stays where it was, the scale fades in above it
    held = model_wear.adjust(v, head, dict(scale=1.1, hold_mm=[20, 60]))
    low = v[:, 1] <= v[:, 1].min() + 0.020; high = v[:, 1] >= v[:, 1].min() + 0.060
    assert np.allclose(held[low], v[low]) and np.allclose(held[high], ((v - c) * 1.1 + c)[high])


def test_the_models_record_keeps_how_its_hair_is_made_to_lie(monkeypatch):
    """decision 21 (2026-12-05): the hair_fit of the order's build is in the record the_model returns, so the lock
    next_step writes from that record keeps it and the reconstruction (headfuse) lays the hair the same way"""
    import guides
    import model_build
    import shape_guide
    monkeypatch.setattr(model_build, 'ensure', lambda build, cache: (shape_guide.TEMPLATE, dict(build=dict(build or {}))))
    used = {}
    monkeypatch.setattr(shape_guide, 'use_model', lambda *a, **k: used.update(k))
    fit = dict(scale=1.085, shift_mm=[0, -6, 3], hold_mm=[40, 90])
    rec = guides.the_model(dict(cup='F', hair='rehmanpolanski_hair_bun_brown', top='punkduck_sport_bra',
                                bottom='yoga_leggings', hair_fit=fit), None)
    assert rec['build']['hair_fit'] == fit and used.get('hair_fit') == fit
    rec = guides.the_model(dict(cup='F', hair='rehmanpolanski_hair_bun_brown', top='punkduck_sport_bra', bottom='yoga_leggings'), None)
    assert 'hair_fit' not in rec['build']


def test_a_bun_turns_down_the_back_of_the_head_and_is_made_deeper():
    """Gemini avatar_001, decision 22 B: the bun moved 50 mm straight down left its root on the scalp and was drawn out
    into a hanging tail, and this hair's bun is a flat ring (a flap from the side) where her photos have a ball.
    bun_turn_deg carries the bun down the back of the head about the head's middle, root and all, the hair on the
    scalp staying; bun_depth makes the bun deeper away from the head"""
    import model_wear as mw
    rng = np.random.default_rng(0)
    head = rng.normal(size=(4000, 3)); head = 0.09 * head / np.linalg.norm(head, axis=1)[:, None] + [0, 1.55, 0]   # a ball of a head
    scalp = head[head[:, 1] > 1.52] * 1.0; scalp = (scalp - [0, 1.55, 0]) * 1.03 + [0, 1.55, 0]                  # hair 3 mm on it
    bun = rng.normal(size=(800, 3)) * [0.03, 0.03, 0.012] + [0, 1.60, -0.13]                                         # a flat bun behind, high
    v = np.r_[scalp, bun]; n_s = len(scalp)
    turned = mw.adjust(v, head, dict(bun_turn_deg=30.0))
    c = head[head[:, 1] >= v[:, 1].min()].mean(0)
    r0, r1 = np.linalg.norm(v[n_s:] - c, axis=1), np.linalg.norm(turned[n_s:] - c, axis=1)
    assert np.allclose(r0, r1, atol=1e-6)                                         # slid round the head, not pulled off it
    assert turned[n_s:, 1].mean() < v[n_s:, 1].mean() - 0.03                      # and down
    assert np.allclose(turned[:n_s], v[:n_s])                                     # the hair on the scalp stays
    deep = mw.adjust(v, head, dict(bun_depth=2.0))
    b = v[n_s:]; ax = (b.mean(0) - c) / np.linalg.norm(b.mean(0) - c)
    assert np.ptp(deep[n_s:] @ ax) > 1.8 * np.ptp(b @ ax)                         # twice as deep away from the head
    assert np.allclose(mw.adjust(v, head, dict(scale=1.0)), v)                     # neither given: nothing changes


def test_a_close_up_whose_face_is_off_the_models_outline_is_drawn_again(dressed, tmp_path):
    """the person, 2026-12-05: 「脸部轮廓图需要做 check，就是我们刚刚看到的那一条曲线，那个曲线有没有 match？如果不 match 的话，
    照片要重画」. Photos drawn exactly on the model read near 0 mm; a close-up whose chin and jaw stand 10 mm out of
    the model's line fails, and the guide of a close-up carries the line as teal points"""
    photos = tmp_path / 'photos'; os.makedirs(photos)
    for a in (0, 90):
        cv2.imwrite(str(photos / (g.FULL[a] + '.jpg')), as_photo(sg.model_picture(1024, g.FRONT_HEIGHT[0], float(a))), [cv2.IMWRITE_JPEG_QUALITY, 96])
    P = g.Photos(str(photos))
    for a in (0, 90):
        ref = g.head_reference(P, a)[1]
        v, gone, _ = g.face_outline(P, a, ref)
        assert v < 2.5 and gone == 0, (a, v)                       # the photo is the model: its face is on the line
        assert g.face_item(g.FULL[a], P, a, ref)['level'] == 'PASS'
        sides, px = g.face_curve(P, a)
        lo = int(sides[0][1][len(sides[0][1]) // 2])                # the lower half of the face: the jaw and the chin
        out = ref.copy(); k = int(round(0.010 * px))
        out[lo:] = cv2.dilate(ref[lo:].astype(np.uint8), np.ones((1, 2 * k + 1), np.uint8)) > 0
        r = g.face_item(f'head_{a:03d}deg', P, a, out)
        assert r['level'] == 'FAIL' and r['value'] > 5, (a, r)
        im = g.head_reference(P, a)[0].copy()
        assert g.face_dots(im, P, a) > 40
        teal = np.abs(im.astype(int) - np.array(g.TEAL)[None, None]).sum(2) < 90
        assert teal.sum() > 40
    assert g.face_curve(P, 180) is None                            # the back of the head has no face outline
    # a close-up is compared where its full-body photo has the face (Gemini avatar_001 v170 head_315deg: eight
    # drawings that followed the full-body photo, 6.2 mm, could not also lie within 4 mm of the model's line)
    sides, px = g.face_curve(P, 90); k = int(round(0.008 * px))
    ref = g.head_reference(P, 90)[1]; moved = np.zeros_like(ref); moved[:, :-k] = ref[:, k:]      # the face 8 mm to the left
    far = g.face_outline(P, 90, moved)[0]; near = g.face_outline(P, 90, moved, around=(-8.0, 0.0))[0]
    assert far > 3.5 and near < 1.5, (far, near)
    # and where its base (the model's head fitted onto that photo's) has it (v200 head_315deg: the base 9.5 mm off)
    keep = g.model_head; pic = keep(P, 90); d = int(round(0.0095 * px)); base = np.full_like(pic, 255); base[:, :-d] = pic[:, d:]
    moved = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY) < 245
    before = g.face_item('head_090deg', P, 90, moved)['value']
    g.model_head = lambda *_: base
    try:
        assert g.face_item('head_090deg', P, 90, moved)['value'] < 1.5 < before
    finally:
        g.model_head = keep
    assert "face_dots(im, P, int(n[5:8])" in open(g.__file__, encoding='utf-8').read()     # every close-up's guide
    cv2.imwrite(str(photos / 'head_090deg.jpg'), g.head_reference(P, 90)[0], [cv2.IMWRITE_JPEG_QUALITY, 96]); P = g.Photos(str(photos))
    assert not [r for r in g.check_head(P, 90) if r['item'] == '臉的輪廓（對模型）']      # only a figure drawn on the model (stance)
    assert [r['level'] for r in g.check_head(P, 90, stance=True) if r['item'] == '臉的輪廓（對模型）'] == ['PASS']
