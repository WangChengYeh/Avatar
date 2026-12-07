"""The skin of the hands (2.66.119). A hand is some 40 pixels long in a full-body photo, the photos disagree on every finger
and none looks at the palm: grey and white patches on both avatars (the skin-tone step lightens what it takes for skin
and leaves the grey). From the wrist out the colour is the wrist's own skin; of the photos' light and dark a soft part
stays, more on the back of the hand, which they see, than on the palm."""
import numpy as np
import skin_tone

BACK, PALM = 0.45, 0.15    # share of the lightness difference that stays
MOST = 8.0                 # L*: and no more than this
WRIST = 0.03               # m: over which the arm's colour goes over into the hand's
FROM = 0.10                # m before the hands begin: the skin that gives the colour


def even(final, X, N, hand_x, smooth, log=print):
    """final (n, 3) BGR 0-255, changed in place; X, N; hand_x: |x| where the hands begin (bake33.HAND_X); smooth(X, V):
    V averaged over its neighbours in space"""
    ax = np.abs(X[:, 0]); done = 0
    for sg in (1, -1):
        side = X[:, 0] * sg > 0
        src = np.flatnonzero(side & (ax > hand_x - FROM) & (ax < hand_x - 0.02))
        src = src[skin_tone.skin_weight(final[src]) > 0.5]
        k = np.flatnonzero(side & (ax > hand_x - WRIST))
        if len(src) < 500 or not len(k):
            continue
        L0, a0, b0 = np.median(skin_tone.lab_of(final[src]), 0)
        lab = skin_tone.lab_of(np.clip(smooth(X[k], final[k].astype(np.float32)), 0, 255)); up = skin_tone.smoothstep(-0.3, 0.4, N[k, 1])
        keep = PALM + (BACK - PALM) * up
        L = L0 + np.clip(keep * (lab[:, 0] - L0), -MOST, MOST)
        new = skin_tone.bgr_of(np.c_[L, np.full(len(k), a0), np.full(len(k), b0)])
        w = skin_tone.smoothstep(hand_x - WRIST, hand_x, ax[k])[:, None]
        final[k] = (1 - w) * final[k] + w * new; done += len(k)
    log('手：照手腕的膚色，%d 個貼圖點' % done)
    return done
