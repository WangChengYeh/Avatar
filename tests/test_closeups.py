import json, os, sys
DEMO = os.path.join(os.path.dirname(__file__), '..', 'demo'); sys.path.insert(0, DEMO)
import closeup_sheet as C


def test_every_demo_has_close_ups_that_stand_in_the_film():
    d = json.load(open(os.path.join(DEMO, 'closeups.json')))
    assert set(d) == set(C.PAGE) and all(len(v) >= 3 for v in d.values())
    assert [x for k, v in d.items() for x in C.faults(k, v)] == []
    assert all(c.get('slow', 1) == 1 for k in ('ice', 'ktv', 'house') for c in d[k])      # a singing or speaking mouth keeps its time


def test_faults_are_said():
    assert C.faults('yoga', [dict(at=[3, 4])]) and C.faults('yoga', [dict(at=[6, 7], slow=.3, until=7.1)]) and C.faults('yoga', [dict(at=[6, 7.5]), dict(at=[7, 8])])
