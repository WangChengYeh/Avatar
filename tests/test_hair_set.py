"""next_step.hair_from_order (2.66.107, decision 51): an order's hair_set puts the order's hair on the model once per
word, over the hair the program tuned to the photos."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import next_step  # noqa: E402

ORDER = {'hair_set': 'bun-1', 'model': {'hair_fit': {'bun_mm': [0, 0, 30], 'bun_scale': 1.2}}}


def test_order_hair_replaces_the_tuned_hair_once_per_word():
    state = {'hair_fit': {'bun_mm': [0, 0, 17.5], 'bun_scale': 1.02}}
    next_step.hair_from_order(state, ORDER)
    assert state['hair_fit'] == ORDER['model']['hair_fit'] and state['hair_set'] == 'bun-1'
    state['hair_fit'] = {'bun_scale': 0.9}            # tuned again later: the same word does not undo it
    next_step.hair_from_order(state, ORDER)
    assert state['hair_fit'] == {'bun_scale': 0.9}


def test_no_word_no_change():
    state = {'hair_fit': {'bun_scale': 1.02}}
    next_step.hair_from_order(state, {'model': ORDER['model']})
    next_step.hair_from_order(None, ORDER)
    assert state == {'hair_fit': {'bun_scale': 1.02}}


def test_figure_model_uses_the_order_hair():
    state = {'hair_fit': {'bun_scale': 1.02}}
    m = next_step.figure_model(ORDER, state)
    assert m['hair_fit'] == ORDER['model']['hair_fit']


def test_locked_hair_stays_at_the_head_closeups(monkeypatch):
    import hair_tune
    monkeypatch.setattr(hair_tune, 'fit', lambda *a, **k: (_ for _ in ()).throw(AssertionError('tuned')))
    state = {'hair_set': 'bun-1', 'hair_fit': {'bun_scale': 1.2}}
    assert next_step.tune_hair('', 1, '', state, None, 'heads', 'd1') == ''
    assert state['hair_fit'] == {'bun_scale': 1.2} and state['hair_tuned'] == {'heads': 'd1'}
