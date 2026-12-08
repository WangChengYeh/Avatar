"""the tools that tune the model's head (docs/Model-Tuning.md): the sliders, the profile fit's limits, what it writes, the outline sheet's figures"""
import os, re, sys
import numpy as np
import pytest
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'body3d'))
import face_marks, face_sliders, head_sheet, model_eyes, model_profile as mp, run_all


def test_a_slider_moves_from_where_the_model_has_it():
    t = {'nose/nose-hump-incr': 0.2, 'chin/chin-prominent-decr': 0.5, 'torso/measure-bust-circ-incr': 0.4}
    assert mp.current(t, 'nose-hump') == 0.2 and mp.current(t, 'chin-prom') == -0.5
    got = mp.moved(t, {'nose-hump': -0.5, 'chin-prom': 0.1, 'nose-z': 0.005})
    assert got == {'nose/nose-hump-decr': 0.3, 'chin/chin-prominent-decr': 0.4, 'torso/measure-bust-circ-incr': 0.4}      # under 0.01: left alone
    assert t['nose/nose-hump-incr'] == 0.2


def test_the_profile_fit_keeps_its_limits():
    t = {'nose/nose-base-up': 0.9}; lo, hi = mp.limits(t, hold=('philtrum',), cap=0.7); at = mp.NAMES.index
    assert abs(hi[at('nose-base')] - 0.1) < 1e-9 and lo[at('nose-base')] == -0.7      # never past the slider's end, nor further than the cap
    for k in ('philtrum', 'head-z'): assert lo[at(k)] == 0 and hi[at(k)] < 1e-5         # held; the skull carries the hair
    assert hi[at('neck-double')] < 1e-5                                                # never towards a double chin
    assert (lo < hi).all() and set(mp.NAMES) <= set(face_sliders.S)
    with pytest.raises(SystemExit): mp.limits(t, hold=('no-such-slider',))


def test_a_rebuild_without_what_is_needed_is_named(tmp_path):
    with pytest.raises(SystemExit, match='mask_head_090deg.png'): mp.Profile(str(tmp_path))


def test_a_tuned_face_is_put_on_the_model():
    lock = {'sliders': {'age': 0.5}, 'targets': {'nose/nose-hump-incr': 0.2, 'torso/measure-bust-circ-incr': 0.4}, 'face': 'old'}
    got = face_sliders.put_on({'model_lock': lock, 'version': 1}, {'targets': {'nose/nose-hump-decr': 0.5}}, 'new')      # (as avatars/ keeps it)
    assert got == {'sliders': {'age': 0.5}, 'targets': {'nose/nose-hump-decr': 0.3, 'torso/measure-bust-circ-incr': 0.4}, 'face': 'new'}


def test_the_sheet_says_how_far_apart_the_outlines_are():
    line = np.c_[np.arange(100.), np.zeros(100)]; assert head_sheet.apart(line, line + [0, 3]) == (3.0, 3.0)


def test_the_tools_force_no_rerun_and_the_document_names_them():
    doc = open(os.path.join(ROOT, 'docs', 'Model-Tuning.md'), encoding='utf-8').read()
    for f in ('model_face.py', 'model_profile.py', 'model_eyes.py', 'face_sliders.py', 'head_sheet.py'):
        assert f in run_all.CONTROL_FILES and f in doc and os.path.exists(os.path.join(ROOT, 'body3d', f))
    face = open(os.path.join(ROOT, 'body3d', 'model_face.py'), encoding='utf-8').read()
    for k in set(re.findall(r'FACE_[A-Z0-9_]+', doc)): assert f"'{k}'" in face, k        # every setting the document names exists
    have = {o for o in re.findall(r"'(--[a-z]+)'", open(mp.__file__, encoding='utf-8').read())}
    for o in ('--front', '--hold', '--cap', '--trust', '--rounds', '--lock', '--id'): assert o in have and o in doc


def test_the_face_marks_are_symmetric_and_on_the_skin():
    import shape_guide
    d = np.load(os.path.join(ROOT, 'body3d', 'data', 'mh_template.npz')); p = d['posed'].astype(float); V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]
    L = face_marks.at(V, np.load(os.path.join(ROOT, 'body3d', 'data', 'mh_face.npz'))); M = face_marks.mirrors()
    assert (M[M] == np.arange(468)).all() and np.abs(L[M] * [-1, 1, 1] - L).max() < 0.003
    for k in (np.ravel(face_marks.EYES), [13, 14, 82, 312]): assert L[k, 2].min() > L[1, 2] - 0.06      # not the back of the socket, nor the throat


def test_the_eye_sliders_are_the_eye_fits_alone():
    assert set(face_sliders.EYE_SHAPE) <= set(model_eyes.NAMES) <= set(face_sliders.S)
    lo, hi = mp.limits({}, model_eyes.NAMES, ('eye-fold',), 0.6, stop={}); assert hi[model_eyes.NAMES.index('eye-fold')] < 1e-5 and hi.max() == 0.6


def test_the_eyes_move_forward_and_the_nose_does_not(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, 'body3d', 'steps'))
    import json, trimesh, headfuse as hf
    x, y = np.meshgrid(np.linspace(-.07, .07, 141), np.linspace(-.06, .06, 121), indexing='ij'); g = np.arange(x.size).reshape(x.shape)
    F = np.vstack([np.c_[g[:-1, :-1].ravel(), g[1:, :-1].ravel(), g[1:, 1:].ravel()], np.c_[g[:-1, :-1].ravel(), g[1:, 1:].ravel(), g[:-1, 1:].ravel()]])
    M = trimesh.Trimesh(np.c_[x.ravel(), y.ravel(), np.full(x.size, .1)], F, process=False); px = np.zeros((468, 2))
    for i, q in {33: (-.045, 0), 133: (-.017, 0), 159: (-.031, .005), 145: (-.031, -.005), 263: (.045, 0), 362: (.017, 0), 386: (.031, .005), 374: (.031, -.005)}.items(): px[i] = q
    assert hf.eyes_out(M, px, .002) == 2.0
    z = lambda a, b: M.vertices[g[np.abs(x[:, 0] - a).argmin(), np.abs(y[0] - b).argmin()], 2] - .1
    assert abs(z(.031, 0) - .002) < 1e-6 and abs(z(-.031, 0) - .002) < 1e-6 and z(0, 0) == z(.008, 0) == z(.031, .025) == z(.031, -.025) == 0
    f = tmp_path / 'mh_model.json'; assert hf.model_eyes_out(str(tmp_path)) == 0
    f.write_text(json.dumps({'eyes_out': .02})); assert hf.model_eyes_out(str(tmp_path)) == hf.EYE_MOST
