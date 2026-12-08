"""the comparison pictures (body3d/compare.py, docs/Compare-Pictures.md)"""
import json, os, re, struct, sys
import cv2
import numpy as np
import pytest
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'body3d'))
import compare, run_all, verify_glb as vg


def folder(p, names, value=200, size=64):
    p.mkdir()
    for n in names: cv2.imwrite(str(p / n), np.full((size, size, 3), value, np.uint8))
    return str(p)


def test_two_sets_of_photos_one_photo_a_row(tmp_path):
    a, b = folder(tmp_path / 'a', ['x.jpg', 'y.jpg']), folder(tmp_path / 'b', ['x.jpg'], 90); out = str(tmp_path / 'deep' / 'o.jpg')
    assert compare.main(['photos', out, f'舊={a}', f'新={b}', '--names', 'x,y']) == 0
    im = cv2.imread(out); h = im.shape[0] // 2; w = im.shape[1] // 2
    assert im.shape[0] > im.shape[1] and abs(int(im[h // 2, w // 2, 0]) - 200) < 4 and abs(int(im[h // 2, w + w // 2, 0]) - 90) < 4
    assert abs(int(im[h + h // 2, w + w // 2, 0]) - 235) < 4                                    # the one that is missing: a grey cell, no crash


def test_a_wrong_word_is_named(tmp_path):
    a = folder(tmp_path / 'a', ['x.jpg'])
    for args, word in ((['photos', 'o.jpg', a, '--names', 'x'], '名字=路徑'), (['photos', 'o.jpg', '舊=/nowhere', '--names', 'x'], '/nowhere'),
                       (['result', 'o.jpg', f'a={a}', '--area', 'tail'], 'tail'), (['video', 'o.jpg', f'a={a}', '--at', 'x'], '秒數')):
        with pytest.raises(SystemExit, match=re.escape(word)): compare.main(args)


def test_an_angle_gives_its_photo():
    assert compare.photo_name('90', True) == 'head_090deg' and compare.photo_name('90', False) == '03_090deg_left'
    assert compare.photo_name('20', True) is None and compare.photo_name('el30_045deg', False) == 'el30_045deg'


def test_a_piece_past_the_edge_is_white():
    im = np.zeros((100, 100, 3), np.uint8); got = compare.cut(im, 0, 50, 20)
    assert got.shape == (40, 40, 3) and (got[:, :20] == 255).all() and (got[:, 20:] == 0).all()


def test_failed_drawings(tmp_path):
    d = tmp_path / 'low20_090deg'; folder(d, ['input_1_low20_090deg_tool.png', 'output_low20_090deg.jpg'])
    (d / 'README.md').write_text('| 項目 | 量到 | 門檻 |\n| --- | --- | --- |\n| 碰到畫面邊緣 | 1 % | 0 |\n| 腳超出 | 72.7 % | 4 |\n', encoding='utf-8')
    assert compare.failed((d / 'README.md').read_text(encoding='utf-8')) == ['碰到畫面邊緣 1 %（門檻 0）', '腳超出 72.7 %（門檻 4）']
    out = str(tmp_path / 'o.jpg'); compare.main(['fails', out, str(d)]); im = cv2.imread(out); assert im.shape[0] > im.shape[1] * .8


def test_the_model_picture_lies_under_the_drawing():
    big = np.zeros((300, 300, 3), np.uint8); big[100:200, 100:200] = 255; photo = np.zeros((100, 100, 3), np.uint8)
    assert (compare.base_under(big, photo, 'input_1_x_base.png') == 255).all()          # on a larger canvas: its middle
    assert (compare.base_under(big, photo, 'input_1_x_tool.png') == 0).any()            # scaled whole


def test_a_pose_is_written_into_the_file(tmp_path):
    gl = {'asset': {'version': '2.0'}, 'nodes': [{'name': 'A', 'children': [1]}, {'name': 'B', 'translation': [1, 0, 0], 'children': [2]}, {'name': 'C', 'translation': [1, 0, 0]}], 'skins': [{'joints': [0, 1, 2]}]}
    j = json.dumps(gl).encode(); j += b' ' * (-len(j) % 4); src, dst = str(tmp_path / 'a.glb'), str(tmp_path / 'b.glb')
    open(src, 'wb').write(struct.pack('<4sII', b'glTF', 2, 32 + len(j)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', 4, b'BIN\0') + b'\0' * 4)
    compare.posed_file(src, dst, {'B': [((0, 0, 1), 90)]}); W, _ = vg.world_matrices(vg.load_glb(dst)[0])
    assert np.allclose(W[1][:3, 3], [1, 0, 0]) and np.allclose(W[2][:3, 3], [1, 1, 0])  # turned about its own joint, what hangs on it goes along


def test_the_document_names_everything():
    doc = open(os.path.join(ROOT, 'docs', 'Compare-Pictures.md'), encoding='utf-8').read()
    src = open(compare.__file__, encoding='utf-8').read()
    for c in re.findall(r"add_parser\('(\w+)'\)", src): assert f'compare.py {c} ' in doc, c
    for o in set(re.findall(r"'(--[a-z]+)'", src)) & {'--photos', '--area', '--angles', '--pose', '--lit', '--names', '--at', '--page'}: assert o in doc
    for a in compare.AREAS: assert f'`{a}`' in doc, a
    for f in ('compare.py', 'bl_compare.py'): assert f in run_all.CONTROL_FILES      # a picture forces no rerun
