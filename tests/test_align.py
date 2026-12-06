"""the program calibrates the small errors of a photo just handed in (guides.align_stage; the person, 2026-12-06:
「最後要用程式把細微的誤差校準回來」)"""
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import guides  # noqa: E402


def t_pose(shift):
    """a grey T-pose figure on white, 866 px tall, `shift` px below the middle"""
    im = np.full((1024, 1024, 3), 255, np.uint8)
    top = int(79 + shift)
    cv2.ellipse(im, (512, top + 60), (45, 60), 0, 0, 360, (90, 90, 90), -1)          # head
    cv2.rectangle(im, (452, top + 120), (572, top + 500), (90, 90, 90), -1)            # trunk
    cv2.rectangle(im, (150, top + 150), (874, top + 200), (90, 90, 90), -1)            # arms
    cv2.rectangle(im, (462, top + 500), (502, top + 866), (90, 90, 90), -1)            # legs
    cv2.rectangle(im, (522, top + 500), (562, top + 866), (90, 90, 90), -1)
    return im


def test_a_front_photo_drawn_high_is_moved_to_the_middle_and_kept(tmp_path):
    photos = tmp_path / 'v001' / 'photos'; photos.mkdir(parents=True)
    cv2.imwrite(str(photos / '01_000deg_front.jpg'), t_pose(-10), [cv2.IMWRITE_JPEG_QUALITY, 97])
    P = guides.Photos(str(photos)); log = {}
    assert guides.align_stage(P, 'front', ['01_000deg_front'], log) == ['01_000deg_front']
    rows = np.flatnonzero(guides.Photos(str(photos)).mask('01_000deg_front').any(1))
    assert abs((rows[0] + rows[-1]) / 2 - 512) <= 2
    assert (tmp_path / 'v001' / guides.BEFORE_ALIGN / '01_000deg_front.jpg').exists()
    # once only: the calibrated photo is not moved again
    assert guides.align_stage(guides.Photos(str(photos)), 'front', ['01_000deg_front'], log) == []


def test_a_photo_far_off_or_released_is_left_to_be_drawn_again(tmp_path):
    photos = tmp_path / 'v001' / 'photos'; photos.mkdir(parents=True)
    cv2.imwrite(str(photos / '01_000deg_front.jpg'), t_pose(-60), [cv2.IMWRITE_JPEG_QUALITY, 97])    # about 110 mm high
    assert guides.align_stage(guides.Photos(str(photos)), 'front', ['01_000deg_front'], {}) == []
    cv2.imwrite(str(photos / '01_000deg_front.jpg'), t_pose(-10), [cv2.IMWRITE_JPEG_QUALITY, 97])
    assert guides.align_stage(guides.Photos(str(photos)), 'front', ['01_000deg_front'], {}, released={'01_000deg_front'}) == []
