"""MediaPipe face mesh (468 landmarks) on the frontal head close-up -> face_lm33.npy (col, row, z in pixels).
The bake uses the landmark outline so the frontal close-up owns the face. Required: without mediapipe the script
exits 1; when no face is found it exits 2 (the photo check has failed it already: run_all goes on only with
--force, results marked _FAIL).
usage: python face_landmarks.py head_000deg.jpg out.npy"""
import sys
import cv2
import numpy as np

import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import facemesh

src, out = sys.argv[1], sys.argv[2]
if facemesh.available():
    sys.exit('face_landmarks: ' + facemesh.available())
im = cv2.imread(src)
if im is None:
    sys.exit(f'face_landmarks: cannot read {src}')
h, w = im.shape[:2]
L = facemesh.find(im)
if L is None:
    print(f'face_landmarks: no face found in {src}', file=sys.stderr)
    sys.exit(2)
pts = L * [w, h, w]
np.save(out, pts)
print(f'face_landmarks: {len(pts)} points -> {out}')
