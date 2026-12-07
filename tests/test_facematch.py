import sys
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / 'body3d'), str(Path(__file__).resolve().parents[1] / 'body3d/steps')]
import facematch, skin_tone


def test_field_is_the_shared_difference_and_fades_out_past_it():
    col, row = (v.ravel().astype(float) for v in np.meshgrid(np.arange(100, 200, 2), np.arange(100, 200, 2)))
    f = facematch.field((400, 400), col, row, np.tile([6.0, 1.0, -2.0], (len(col), 1)), 1000)
    assert np.allclose(f[150, 150], [6, 1, -2], atol=0.3)
    assert np.abs(f[350, 350]).max() < 0.01


def test_apply_moves_the_skin_by_the_difference_and_no_further_than_most():
    image = np.full((8, 8, 3), (150, 175, 205), np.uint8)
    lab = lambda x: skin_tone.lab_of(x.astype(np.float32))[4, 4]
    one = np.ones((8, 8))
    assert abs(lab(image)[0] - lab(facematch.apply(image, np.full((8, 8, 3), [5.0, 0, 0]), one))[0] - 5) < 0.5
    assert abs(lab(image)[0] - lab(facematch.apply(image, np.full((8, 8, 3), [40.0, 0, 0]), one))[0] - facematch.MOST[0]) < 0.5
    assert (facematch.apply(image, np.full((8, 8, 3), [5.0, 2, 2]), 0 * one) == image).all()
