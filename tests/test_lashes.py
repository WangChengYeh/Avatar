import os, sys
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [os.path.join(ROOT, 'body3d', 'steps'), os.path.join(ROOT, 'body3d')]
import lashes, model_wear, verify_glb


def test_the_lashes_are_four_whole_grids():
    h = model_wear.load('lashes', lashes.NAME); strips = lashes.columns(h['faces'])
    assert len(strips) == 4 and all(np.unique(s).size == s.size for s in strips)
    assert sum(s.size for s in strips) == len(h['ref'])


def test_load_solid_leaves_out_the_see_through_parts(monkeypatch):
    gl = dict(materials=[dict(name='Body'), dict(name='Lashes', alphaMode='BLEND')], meshes=[dict(primitives=[dict(material=0), dict(material=1)])])
    monkeypatch.setattr(verify_glb, 'load_glb', lambda path: (gl, b''))
    assert [p['material'] for p in verify_glb.load_solid('x')[0]['meshes'][0]['primitives']] == [0]


def test_the_lashes_point_forward_and_curl_up():
    t = np.linspace(0, 1, 13); root = np.c_[0.017 + 0.028 * t, np.zeros(13), np.zeros(13)]; P = lashes.forward(root, t, 5, 1); d = P[-1] - P[0]
    assert (P[0] == root).all() and (d[:, 2] > np.abs(d[:, :2]).max(1)).all()                 # forward more than up or out
    assert (np.diff(P[:, 6, 1], 2) > 0).all() and d[-1, 0] > 0 and d[0, 2] < 0.2 * d[6, 2]    # the tip curls up; out at the corner; short by the nose
    assert np.allclose(lashes.forward(root * [-1, 1, 1], t, 5, -1), P * [-1, 1, 1])


def test_the_pictures_stay_within_what_yoga2_takes(monkeypatch):
    import cv2
    jpg = lambda n, q: cv2.imencode('.jpg', np.random.default_rng(0).integers(0, 255, (n, n, 3), np.uint8), [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()
    a, b = jpg(200, 92), jpg(64, 92); data = bytearray(a + b); monkeypatch.setattr(verify_glb, 'PIXELS', 200 * 200)
    gl = dict(images=[dict(bufferView=0, mimeType='image/jpeg'), dict(bufferView=1, mimeType='image/jpeg')], bufferViews=[dict(byteOffset=0, byteLength=len(a)), dict(byteOffset=len(a), byteLength=len(b))])
    assert sum(verify_glb.pixels(gl, data)) > verify_glb.PIXELS
    lashes.fit(gl, data); n = verify_glb.pixels(gl, data)
    assert sum(n) <= verify_glb.PIXELS and n[0] > 185 ** 2 and n[1] == 64 * 64 and bytes(data[len(a):]) == b
