"""every limit of every check of the flow, in one file: body3d/checks.json (the user, 2026-12-01: "每個check rule 都有一個
變數名，系統有一個file 可以查，要4x 2x 1x 改file，某個測項要放寬也是改這個file").

    the limit a check uses = the rule's "limit" x the rule's "factor" x the flow's coefficient ("ease")

"ease": 1 is the limits as they are written; 2 lets everything be twice as far off; 0.5 half as far. One number, or
the rungs to take one after the other, each when the one before is passed ([4, 2, 1]; next_step.py). A rung in force
is handed on in the environment (AVATAR_EASE), so that the checkers run_all starts and the stage checks of
next_step share one value; with nothing there, the file's first rung holds.
"factor": the same for one rule alone.
"kind": 最多 = "at most this" (mm, %, degrees off): multiplied. 至少 = "at least this of the whole" (an overlap of
0.95, a cover of 97 %): what may be missing, 1 - limit, is multiplied, never below nothing."""
import json
import os

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'checks.json')
_doc = None


def doc():
    global _doc
    if _doc is None:
        try:
            _doc = json.load(open(FILE, encoding='utf-8'))
        except (OSError, ValueError):
            _doc = {}
    return _doc


def rungs():
    """the coefficients to take one after the other, as the file has them"""
    e = doc().get('ease', 1)
    try:
        r = [float(x) for x in (e if isinstance(e, (list, tuple)) else [e])]
    except (TypeError, ValueError):
        r = [1.0]
    return [x for x in r if x > 0] or [1.0]


def value():
    """the flow's coefficient now: the rung handed on in the environment, else the file's first"""
    try:
        k = float(os.environ.get('AVATAR_EASE') or 0)
    except ValueError:
        k = 0.0
    return k if k > 0 else rungs()[0]


def le(x):
    return x * value()


def ge(x, full=1.0):
    return max(0.0, full - (full - x) * value())


def rule(name, default, kind='le', scale=True):
    """the limit of the rule `name` as the file has it (the number in the code is what it was when the file was made,
    and holds for a rule the file does not have). scale=False: without the flow's coefficient, for a checker that
    applies it when it measures (guides._r), so that one process can measure under another rung"""
    r = (doc().get('rules') or {}).get(name) or {}
    try:
        v, f = float(r.get('limit', default)), float(r.get('factor', 1) or 1)
    except (TypeError, ValueError):
        v, f = float(default), 1.0
    k = f * (value() if scale else 1.0)
    return v * k if kind == 'le' else max(0.0, 1.0 - (1.0 - v) * k)
