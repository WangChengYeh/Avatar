"""the sliders that tune the model's head, by a short name: (the target of +, the target of -, one for each side?). A target is a
MakeHuman shape, 0 to 1. Used by model_face.py (the whole face) and model_profile.py (the profile); how to tune: docs/Model-Tuning.md"""
P2 = lambda a,b: (a,b,False); L2 = lambda a,b: (a,b,True)
S = {  # signed sliders: +1 first target, -1 second
 'head-fat':P2('head/head-fat-incr','head/head-fat-decr'), 'head-depth':P2('head/head-scale-depth-incr','head/head-scale-depth-decr'),
 'head-back':P2('head/head-back-scale-depth-incr','head/head-back-scale-depth-decr'), 'head-h':P2('head/head-scale-horiz-incr','head/head-scale-horiz-decr'),
 'head-v':P2('head/head-scale-vert-incr','head/head-scale-vert-decr'), 'head-angle':P2('head/head-angle-in','head/head-angle-out'),
 'chin-width':P2('chin/chin-width-incr','chin/chin-width-decr'), 'chin-jaw':P2('chin/chin-jaw-drop-incr','chin/chin-jaw-drop-decr'),
 'chin-bones':P2('chin/chin-bones-incr','chin/chin-bones-decr'), 'chin-prom':P2('chin/chin-prominent-incr','chin/chin-prominent-decr'),
 'chin-prog':P2('chin/chin-prognathism-incr','chin/chin-prognathism-decr'), 'chin-h':P2('chin/chin-height-incr','chin/chin-height-decr'),
 'cheek-bones':L2('cheek/{s}-cheek-bones-incr','cheek/{s}-cheek-bones-decr'), 'cheek-vol':L2('cheek/{s}-cheek-volume-incr','cheek/{s}-cheek-volume-decr'),
 'cheek-inner':L2('cheek/{s}-cheek-inner-incr','cheek/{s}-cheek-inner-decr'), 'cheek-y':L2('cheek/{s}-cheek-trans-up','cheek/{s}-cheek-trans-down'),
 'fore-z':P2('forehead/forehead-trans-forward','forehead/forehead-trans-backward'), 'fore-nub':P2('forehead/forehead-nubian-incr','forehead/forehead-nubian-decr'),
 'fore-v':P2('forehead/forehead-scale-vert-incr','forehead/forehead-scale-vert-decr'), 'fore-temple':P2('forehead/forehead-temple-incr','forehead/forehead-temple-decr'),
 'nose-depth':P2('nose/nose-scale-depth-incr','nose/nose-scale-depth-decr'), 'nose-z':P2('nose/nose-trans-forward','nose/nose-trans-backward'),
 'nose-point':P2('nose/nose-point-up','nose/nose-point-down'), 'nose-base':P2('nose/nose-base-up','nose/nose-base-down'),
 'nose-hump':P2('nose/nose-hump-incr','nose/nose-hump-decr'), 'nose-curve':P2('nose/nose-curve-convex','nose/nose-curve-concave'),
 'nose-greek':P2('nose/nose-greek-incr','nose/nose-greek-decr'), 'nose-h':P2('nose/nose-scale-horiz-incr','nose/nose-scale-horiz-decr'),
 'nose-v':P2('nose/nose-scale-vert-incr','nose/nose-scale-vert-decr'), 'nose-y':P2('nose/nose-trans-up','nose/nose-trans-down'),
 'nose-vol':P2('nose/nose-volume-incr','nose/nose-volume-decr'), 'nose-w1':P2('nose/nose-width1-incr','nose/nose-width1-decr'),
 'nose-w2':P2('nose/nose-width2-incr','nose/nose-width2-decr'), 'nose-w3':P2('nose/nose-width3-incr','nose/nose-width3-decr'),
 'mouth-depth':P2('mouth/mouth-scale-depth-incr','mouth/mouth-scale-depth-decr'), 'mouth-z':P2('mouth/mouth-trans-forward','mouth/mouth-trans-backward'),
 'mouth-h':P2('mouth/mouth-scale-horiz-incr','mouth/mouth-scale-horiz-decr'), 'mouth-v':P2('mouth/mouth-scale-vert-incr','mouth/mouth-scale-vert-decr'),
 'mouth-y':P2('mouth/mouth-trans-up','mouth/mouth-trans-down'), 'lip-up-vol':P2('mouth/mouth-upperlip-volume-incr','mouth/mouth-upperlip-volume-decr'),
 'lip-lo-vol':P2('mouth/mouth-lowerlip-volume-incr','mouth/mouth-lowerlip-volume-decr'),
 'eye-y':L2('eyes/{s}-eye-trans-up','eyes/{s}-eye-trans-down'), 'eye-x':L2('eyes/{s}-eye-trans-out','eyes/{s}-eye-trans-in'), 'eye-scale':L2('eyes/{s}-eye-scale-incr','eyes/{s}-eye-scale-decr'),
 'brow-y':P2('eyebrows/eyebrows-trans-up','eyebrows/eyebrows-trans-down'),
 # one-sided shapes: only 0..1 (second target is the same: the solver is bounded at 0)
 'oval':P2('head/head-oval','head/head-oval'), 'round':P2('head/head-round','head/head-round'), 'square':P2('head/head-square','head/head-square'),
 'triangular':P2('head/head-triangular','head/head-triangular'), 'inv-tri':P2('head/head-invertedtriangular','head/head-invertedtriangular'),
 'diamond':P2('head/head-diamond','head/head-diamond'), 'rect':P2('head/head-rectangular','head/head-rectangular'), 'chin-tri':P2('chin/chin-triangle','chin/chin-triangle')}
ONE = {'oval','round','square','triangular','inv-tri','diamond','rect','chin-tri'}
S.update({'philtrum':P2('mouth/mouth-philtrum-volume-incr','mouth/mouth-philtrum-volume-decr'), 'lip-up-h':P2('mouth/mouth-upperlip-height-incr','mouth/mouth-upperlip-height-decr'),
 'lip-lo-h':P2('mouth/mouth-lowerlip-height-incr','mouth/mouth-lowerlip-height-decr'), 'lip-up-mid':P2('mouth/mouth-upperlip-middle-up','mouth/mouth-upperlip-middle-down'),
 'lip-lo-mid':P2('mouth/mouth-lowerlip-middle-up','mouth/mouth-lowerlip-middle-down'), 'mouth-angles':P2('mouth/mouth-angles-up','mouth/mouth-angles-down'),
 'laugh-lines':P2('mouth/mouth-laugh-lines-out','mouth/mouth-laugh-lines-in'),
 'smile':P2('expression/units/asian/mouth-corner-puller','expression/units/asian/mouth-corner-puller'), 'retract':P2('expression/units/asian/mouth-retraction','expression/units/asian/mouth-retraction')})
S.update({'neck-z':P2('neck/neck-trans-forward','neck/neck-trans-backward'), 'neck-depth':P2('neck/neck-scale-depth-incr','neck/neck-scale-depth-decr'),
 'neck-back':P2('neck/neck-back-scale-depth-incr','neck/neck-back-scale-depth-decr'), 'neck-w':P2('neck/neck-scale-horiz-incr','neck/neck-scale-horiz-decr'),
 'neck-len':P2('neck/neck-scale-vert-incr','neck/neck-scale-vert-decr'), 'neck-y':P2('neck/neck-trans-up','neck/neck-trans-down'),
 'neck-double':P2('neck/neck-double-incr','neck/neck-double-decr'), 'head-z':P2('head/head-trans-forward','head/head-trans-backward')})
ONE = ONE | {'smile','retract'}
S.update({'eye-push1':L2('eyes/{s}-eye-push1-out','eyes/{s}-eye-push1-in'), 'eye-push2':L2('eyes/{s}-eye-push2-out','eyes/{s}-eye-push2-in'),
 'eye-bag':L2('eyes/{s}-eye-bag-out','eyes/{s}-eye-bag-in'), 'brow-z':P2('eyebrows/eyebrows-trans-forward','eyebrows/eyebrows-trans-backward'),
 'brow-angle':P2('eyebrows/eyebrows-angle-up','eyebrows/eyebrows-angle-down')})       # the depth of the eye socket, the brow ridge
# her ears (the person, 2026-12-05: 「模型的耳朵沒有調整？」): seen against the background in the front close-up only
S.update({'ear-scale':L2('ears/{s}-ear-scale-incr','ears/{s}-ear-scale-decr'), 'ear-v':L2('ears/{s}-ear-scale-vert-incr','ears/{s}-ear-scale-vert-decr'),
 'ear-y':L2('ears/{s}-ear-trans-up','ears/{s}-ear-trans-down'), 'ear-z':L2('ears/{s}-ear-trans-forward','ears/{s}-ear-trans-backward'),
 'ear-rot':L2('ears/{s}-ear-rot-forward','ears/{s}-ear-rot-backward'), 'ear-wing':L2('ears/{s}-ear-wing-incr','ears/{s}-ear-wing-decr'),
 'ear-lobe':L2('ears/{s}-ear-lobe-incr','ears/{s}-ear-lobe-decr')})

# the shape of the eye, moved only by model_eyes.py: model_face.py's fit is left as it is
_eye = lambda a, b: L2('eyes/{s}-eye-' + a, 'eyes/{s}-eye-' + b)
EYE_SHAPE = {'eye-corner-out': _eye('corner1-up', 'corner1-down'), 'eye-corner-in': _eye('corner2-up', 'corner2-down'), 'eye-open-in': _eye('height1-incr', 'height1-decr'),
 'eye-open-mid': _eye('height2-incr', 'height2-decr'), 'eye-open-out': _eye('height3-incr', 'height3-decr'), 'eye-fold': _eye('eyefold-up', 'eyefold-down'),
 'eye-fold-angle': _eye('eyefold-angle-up', 'eyefold-angle-down'), 'eye-fold-full': _eye('eyefold-convex', 'eyefold-concave'), 'eye-epicanthus': _eye('epicanthus-out', 'epicanthus-in')}
S.update(EYE_SHAPE)


def put_on(lock, face, name=None):
    """the model `lock` with the sliders `face` ({'targets': …}, as model_face.py and model_profile.py write them) moved on it"""
    import model_build
    lock = lock.get('model_lock', lock)
    return dict(lock, targets=model_build.add_targets(lock.get('targets'), face['targets']), face=name or face.get('id') or lock.get('face'))


if __name__ == '__main__':
    import json, sys
    if len(sys.argv) not in (4, 5):
        sys.exit('usage: python body3d/face_sliders.py MODEL_LOCK.json FACE.json OUT.json [NAME]     the model with a tuned face on it, for run_all.py --model')
    a, b = (json.load(open(p, encoding='utf-8')) for p in sys.argv[1:3])
    json.dump(put_on(a, b, *sys.argv[4:5]), open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
