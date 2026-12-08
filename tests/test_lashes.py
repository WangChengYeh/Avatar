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
