"""the tools that tune the model's head (docs/Model-Tuning.md): the sliders, the profile fit's limits, what it writes, the outline sheet's figures"""
import os, re, sys
import numpy as np
import pytest
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'body3d'))
import face_sliders, head_sheet, model_profile as mp, run_all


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
    for f in ('model_face.py', 'model_profile.py', 'face_sliders.py', 'head_sheet.py'):
        assert f in run_all.CONTROL_FILES and f in doc and os.path.exists(os.path.join(ROOT, 'body3d', f))
    face = open(os.path.join(ROOT, 'body3d', 'model_face.py'), encoding='utf-8').read()
    for k in set(re.findall(r'FACE_[A-Z0-9_]+', doc)): assert f"'{k}'" in face, k        # every setting the document names exists
    have = {o for o in re.findall(r"'(--[a-z]+)'", open(mp.__file__, encoding='utf-8').read())}
    for o in ('--front', '--hold', '--cap', '--trust', '--rounds', '--lock', '--id'): assert o in have and o in doc
