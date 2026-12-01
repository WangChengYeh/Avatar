"""The one place the face's landmarks are found (MediaPipe face mesh: 468 points, the same numbering everywhere).

Two ways, the same answer shape:
- mediapipe 1.x (Python 3.13 and later; the person, 2026-12-02: "Python 使用uv and Python 3.14"): FaceLandmarker of the
  Tasks interface, with the model file data/face_landmarker.task. `mp.solutions` is gone from these versions.
- mediapipe 0.10.14 (Python 3.9-3.12): `mp.solutions.face_mesh`, as the eight callers each did until 2.47.0.
The two models are not the same network: a landmark may lie a little elsewhere (measured: see CHANGELOG 2.47.0).

find(image)  -> (468, 3) x, y, z as fractions of the image's width / height / width, or None without a face
available()  -> None when landmarks can be found, else the reason as words
EDGES[name]  -> the pairs of landmarks that outline a feature; POINTS[name] -> its landmarks, sorted"""
import atexit
import os

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, 'data', 'face_landmarker.task')
N = 468
INSTALL = 'uv sync（或 pip install mediapipe）'
_finders = {}


@atexit.register
def _close():
    """the finders are closed before the interpreter takes its modules apart: left to their own __del__, mediapipe 1.x
    prints a traceback at exit (TypeError: 'NoneType' object is not callable), and run_all counted that as a failed item"""
    for f in list(_finders.values()):
        try:
            f.close()
        except Exception:
            pass
    _finders.clear()

EDGES = {
    'LEFT_EYE': [(249, 390), (263, 249), (263, 466), (373, 374), (374, 380), (380, 381), (381, 382), (382, 362), (384, 398), (385, 384), (386, 385), (387, 386), (388, 387), (390, 373), (398, 362), (466, 388)],
    'RIGHT_EYE': [(7, 163), (33, 7), (33, 246), (144, 145), (145, 153), (153, 154), (154, 155), (155, 133), (157, 173), (158, 157), (159, 158), (160, 159), (161, 160), (163, 144), (173, 133), (246, 161)],
    'LEFT_EYEBROW': [(276, 283), (282, 295), (283, 282), (293, 334), (295, 285), (296, 336), (300, 293), (334, 296)],
    'RIGHT_EYEBROW': [(46, 53), (52, 65), (53, 52), (63, 105), (65, 55), (66, 107), (70, 63), (105, 66)],
    'NOSE': [(1, 19), (2, 326), (4, 1), (4, 45), (5, 4), (6, 197), (19, 94), (45, 220), (48, 64), (64, 98), (94, 2), (97, 2), (98, 97), (115, 48), (168, 6), (195, 5), (197, 195), (220, 115), (275, 4), (278, 344), (294, 278), (326, 327), (327, 294), (344, 440), (440, 275)],
    'LIPS': [(0, 267), (13, 312), (14, 317), (17, 314), (37, 0), (39, 37), (40, 39), (61, 146), (61, 185), (78, 95), (78, 191), (80, 81), (81, 82), (82, 13), (84, 17), (87, 14), (88, 178), (91, 181), (95, 88), (146, 91), (178, 87), (181, 84), (185, 40), (191, 80), (267, 269), (269, 270), (270, 409), (310, 415), (311, 310), (312, 311), (314, 405), (317, 402), (318, 324), (321, 375), (324, 308), (375, 291), (402, 318), (405, 321), (409, 291), (415, 308)],
    'FACE_OVAL': [(10, 338), (21, 54), (54, 103), (58, 132), (67, 109), (93, 234), (103, 67), (109, 10), (127, 162), (132, 93), (136, 172), (148, 176), (149, 150), (150, 136), (152, 148), (162, 21), (172, 58), (176, 149), (234, 127), (251, 389), (284, 251), (288, 397), (297, 332), (323, 361), (332, 284), (338, 297), (356, 454), (361, 288), (365, 379), (377, 152), (378, 400), (379, 378), (389, 356), (397, 365), (400, 377), (454, 323)],
}
POINTS = {k: sorted({i for e in v for i in e}) for k, v in EDGES.items()}


def backend():
    """'tasks', 'solutions', or None with the reason"""
    try:
        import mediapipe as mp
    except Exception as error:
        return None, f'沒有安裝 mediapipe（{INSTALL}）：{type(error).__name__}'
    if hasattr(mp, 'solutions') and hasattr(mp.solutions, 'face_mesh'):
        return 'solutions', None
    try:
        from mediapipe.tasks.python import vision          # noqa: F401
    except Exception as error:
        return None, f'這一版 mediapipe 沒有找臉的介面：{type(error).__name__}'
    if not os.path.isfile(MODEL):
        return None, f'少了找臉的模型檔 {MODEL}'
    return 'tasks', None


def available():
    return backend()[1]


def version():
    """which finder is in use, for the head of a report"""
    try:
        import mediapipe as mp
        return f'mediapipe {mp.__version__}（{backend()[0] or "不能用"}）'
    except Exception:
        return '沒有 mediapipe'


def find(image, confidence=0.3):
    """the landmarks of the one face in a BGR picture: (468, 3) fractions (x of the width, y of the height, z of the
    width, toward the camera negative), or None when no face is found. RuntimeError when the finder cannot be used"""
    import cv2
    import numpy as np
    import mediapipe as mp
    kind, why = backend()
    if kind is None:
        raise RuntimeError(why)
    rgb = np.ascontiguousarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    key = (kind, round(float(confidence), 3))
    if kind == 'solutions':
        if key not in _finders:
            _finders[key] = mp.solutions.face_mesh.FaceMesh(static_image_mode=True, refine_landmarks=False, min_detection_confidence=confidence)
        r = _finders[key].process(rgb)
        if not r.multi_face_landmarks:
            return None
        L = r.multi_face_landmarks[0].landmark
    else:
        if key not in _finders:
            from mediapipe.tasks import python as tasks
            from mediapipe.tasks.python import vision
            _finders[key] = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
                base_options=tasks.BaseOptions(model_asset_path=MODEL), running_mode=vision.RunningMode.IMAGE, num_faces=1,
                min_face_detection_confidence=confidence, min_face_presence_confidence=confidence))
        r = _finders[key].detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        if not r.face_landmarks:
            return None
        L = r.face_landmarks[0]
    return np.array([[q.x, q.y, q.z] for q in L[:N]], float)       # the newer model adds 10 points for the irises after the 468
