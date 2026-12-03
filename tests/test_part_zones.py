"""the part check read with the garment outline (body3d/part_compare.py; the person, 2026-12-03: 「使用剛剛的輪廓圖處理分區」)"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d'))
import part_compare as pc  # noqa: E402

NAMES = ['皮膚', '頭髮', '上身的衣物', '下身的衣物']      # labels 1, 2, 3, 4


def test_inside_a_garments_outline_a_pixel_is_that_garment_unless_it_is_skin():
    L = np.zeros((40, 40), np.uint8); Z = np.zeros((40, 40), np.uint8)
    Z[10:20, 10:30] = 1; Z[25:38, 10:30] = 2             # the top's zone, the trousers' zone
    L[5:38, 10:30] = 1                                   # skin everywhere ...
    L[10:20, 10:30] = 3; L[12:16, 12:18] = 2             # ... the top, with a shaded patch that fell into the hair's colours
    L[25:38, 10:30] = 4; L[30:33, 20:25] = 3             # ... the trousers, with a patch of the top's colour
    L[17:20, 25:30] = 1                                  # her skin showing inside the top's outline
    out = pc._by_zone(L, Z, NAMES)
    assert (out[12:16, 12:18] == 3).all() and (out[30:33, 20:25] == 4).all()      # shades of a garment are the garment
    assert (out[17:20, 25:30] == 1).all()                                          # skin stays skin: that is a difference
    assert (out[5:10, 10:30] == 1).all() and (out[Z == 0] == L[Z == 0]).all()      # outside the outlines nothing changes


def test_the_hairs_colour_away_from_her_head_is_what_lies_around_it():
    L = np.zeros((60, 40), np.uint8); L[5:55, 10:30] = 1
    L[5:15, 10:30] = 2                                   # her hair, on her head
    L[30:40, 10:30] = 3; L[33:36, 14:20] = 2             # a top, a patch of it in the hair's colours
    head = np.zeros((60, 40), bool); head[0:20] = True
    out = pc._hair_on_the_head(L, 2, head)
    assert (out[5:15, 10:30] == 2).all() and (out[33:36, 14:20] == 3).all() and (out[L != 2] == L[L != 2]).all()
