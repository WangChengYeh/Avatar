"""Grey and white specks in the hair (2.66.127). At the edge of the hair a photo shows its white background through the
strands, and the bake puts that on the surface: white specks on the crown, a grey patch on the bun behind the ear (Gemini
avatar_001 v200). Hair keeps its colour where the light makes it bright; a speck is brighter than the hair round it and has
no colour. Such texels take the colour of the hair round them. Skin, the eyes and the teeth have no hair round them."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skin_tone

CELL = 0.004           # m: one sample of the hair's colour
REACH = 0.040          # m: "round them"
DARK = 34.0            # L*: the middle of what lies round a place, when that is hair
MORE = (3.0, 7.0)      # L* above the hair round it
PALE = (0.22, 0.34)    # chroma / L*: hair 0.4-0.9, the grey patch 0.2, the specks 0.07
GREY = (6.5, 9.0)      # chroma: the patch and the specks 4-6, the rim of an ear with hair round it 15


def even(final, X, low, log=print):
    """final (n, 3) BGR 0-255, changed in place; X (m, y up); low: the height the head begins at. How many were changed"""
    from scipy.spatial import cKDTree
    sel = np.flatnonzero(X[:, 1] > low)
    if len(sel) < 1000:
        return 0
    P, c = X[sel], skin_tone.lab_of(final[sel])
    key = np.floor(P / CELL).astype(np.int64); key = (key[:, 0] + 4096) * 10**8 + (key[:, 1] + 4096) * 10**4 + key[:, 2] + 4096
    u, inv = np.unique(key, return_inverse=True); n = np.bincount(inv)
    mean = lambda a: np.stack([np.bincount(inv, a[:, j]) / n for j in range(3)], 1)
    Pc, Cc = mean(P), mean(c)
    d, i = cKDTree(Pc).query(Pc, k=min(400, len(Pc)), distance_upper_bound=REACH)
    table = np.vstack([Cc, np.full(3, np.nan)])
    med = np.nanmedian(table[i], axis=1)                 # of the cells round each cell, itself among them
    m = med[inv]
    chroma = np.hypot(c[:, 1], c[:, 2])
    w = (skin_tone.smoothstep(*MORE, c[:, 0] - m[:, 0]) * (1 - skin_tone.smoothstep(*PALE, chroma / np.maximum(c[:, 0], 1.0)))
         * (1 - skin_tone.smoothstep(*GREY, chroma)) * (1 - skin_tone.smoothstep(DARK - 4, DARK, m[:, 0])))
    k = np.flatnonzero(w > 0.01)
    if len(k):
        final[sel[k]] = skin_tone.bgr_of(c[k] + w[k, None] * (m[k] - c[k]))
    log('頭髮：白點和灰塊改成旁邊頭髮的顏色，%d 個貼圖點' % (w > 0.5).sum())
    return int((w > 0.5).sum())
