#!/usr/bin/env python3
"""figure_model.py — the one place that says which body model a figure is drawn on and built from.

The person, 2026-12-03: 「程式要模組化，定版後，所有的模型呼叫都要是使用調過的模型」. Before this, each program chose the
model for itself: the stage guides passed it along, the retouch sheet's base picture did not (it was drawn on the default
body: ChatGPT avatar_001 v114), a local rebuild without --model took the default body without a word, and a wrong
argument fell back to the default body the same way.

The rule:
  - A figure whose front photo is released has its model locked: `model_lock.json` in its workspace (written by
    next_step). From then on every program uses that model and no other. A locked model that cannot be loaded is an
    error (ModelError), never the default body instead.
  - Before the lock (stage 1.1, or photos run by hand outside a workspace) the model is the one asked for: the newest
    fitted one, the figure's own build, or the one in the repository. A fitted model that is asked for and is not
    there is an error too.
  - Which model is in use, and why, can always be read: active().

    use(model=None, cache=None, ws=None, photos=None)   choose it; returns its record with 'source'
    workspace(path)                                     the figure's folder a photos or output folder belongs to
    lock(ws)                                            the locked model's record, or None
    active()                                            what is in use now

Only this file calls shape_guide.use_model (tests/test_guides.py keeps it so)."""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LOCK = 'model_lock.json'
_ACTIVE = None


class ModelError(RuntimeError):
    """the model this figure must be drawn on cannot be had"""


def workspace(path, up=4):
    """the folder that holds a figure's model_lock.json, found from a folder inside it (…/vNNN/photos, …/vNNN/output, the
    folder itself), or None"""
    d = os.path.abspath(path) if path else None
    for _ in range(up + 1):
        if not d or d == os.path.dirname(d):
            break
        if os.path.isfile(os.path.join(d, LOCK)):
            return d
        d = os.path.dirname(d)
    return None


def lock(ws):
    """the locked model of a figure: {'sliders', 'targets', 'build', 'fitted_to'} with its 'digest', or None"""
    f = os.path.join(ws, LOCK) if ws else None
    if not f or not os.path.isfile(f):
        return None
    raw = open(f, 'rb').read()
    return dict(json.loads(raw.decode('utf-8')), digest=hashlib.sha1(raw).hexdigest()[:12], path=f)


def _fitted(cache, digest):
    d = os.path.join(cache or '', 'fitted_' + str(digest))
    npz, rec = os.path.join(d, 'mh_template.npz'), os.path.join(d, 'model.json')
    if not (cache and os.path.exists(npz) and os.path.exists(rec)):
        raise ModelError(f'照正面照 {digest} 調過的模型不在 {d}（要有 mh_template.npz 和 model.json）：不可以改用預設的身體')
    return npz, json.load(open(rec, encoding='utf-8'))


def use(model=None, cache=None, ws=None, photos=None):
    """choose the model everything after this is drawn on, and return its record ({'build', 'measured', ..., 'source':
    'locked' | 'fitted' | 'build' | 'default', 'lock': digest when locked}).
    ws, or photos inside a workspace: a figure with a lock gets its locked model, whatever `model` says"""
    global _ACTIVE
    import model_build
    import shape_guide
    ws = ws or workspace(photos)
    locked = lock(ws)
    if locked:
        cache = os.path.join(ws, 'model')
        if locked.get('fitted_to'):
            npz, record = _fitted(cache, locked['fitted_to'])
        else:
            npz, record = model_build.ensure(locked.get('build') or None, cache)
        source = 'locked'
    else:
        build = dict(model or {}); follow = bool(build.pop('follow', False)); fitted = build.pop('fitted', None)
        if follow and fitted:
            npz, record = _fitted(cache, fitted); source = 'fitted'
        else:
            npz, record = model_build.ensure(build or None, cache)
            source = 'default' if os.path.abspath(npz) == os.path.join(HERE, 'data', 'mh_template.npz') else 'build'
    place = record.get('place')
    if os.path.abspath(npz) != os.path.abspath(shape_guide.TEMPLATE) or place != shape_guide.PLACE:
        shape_guide.use_model(npz, place=place)
    _ACTIVE = dict(source=source, template=os.path.abspath(npz), ws=ws, lock=(locked or {}).get('digest'))
    return dict(record, source=source, **({'lock': locked['digest']} if locked else {}))


def active():
    """what use() chose last: {'source', 'template', 'ws', 'lock'}, or None when nothing was chosen in this process"""
    return dict(_ACTIVE) if _ACTIVE else None


def said(record):
    """one line for a log: which model, and why"""
    if not record:
        return '模型：沒有選（預設的身體）'
    how = {'locked': '鎖住的那一個', 'fitted': '照正面照調過、還沒鎖住的', 'build': '這個人物的身材做的', 'default': '預設的身體（這個人物沒有鎖住的模型）'}[record['source']]
    return f'模型：{how}' + (f"（{record['lock']}）" if record.get('lock') else '')
