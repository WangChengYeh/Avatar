#!/usr/bin/env python3
"""guides.py — 先給輪廓再畫：由已經畫好的照片，算出下一段每張照片的輪廓圖，並量畫好的照片有沒有照著線

    python body3d/guides.py PHOTOS OUT          # 看畫到第幾段、寫出這一段的輪廓圖與 OUT/guides.md
    python body3d/guides.py PHOTOS --check      # 只量，不寫圖

整個專案只有一套編號：階段 1 照片、階段 2 重建、階段 3 模型、階段 4 驗收（第 N 關收階段 N）。畫 33 張照片是階段 1，
分成 1.1–1.7 七次畫（docs/papers/11-guides-first.md）。水平那一圈是「一生二、二生四、四生八」：每一次都照前面已經
定下來的東西畫。

人物的模型有身體、頭髮、上衣、褲子（model_build、model_wear；人定的，2026-12-03）。形狀全部是模型的：每一張輪廓圖都是
這個模型從那張照片的相機看到的樣子，加上小點（青：身體的外形；紅：衣服貼著身體的邊；紫：頭髮的輪廓；藍：對面那張照片
左右翻轉的外形）。照片只定義長相：臉、膚色、髮色、布料。

    階段  畫什麼                    輪廓圖的底圖                                        畫完對什麼量
    1.1   正面全身照                模型圖本身，直接當底圖生成；模型再整個配合它，        模型（外形、寬度、腿、五官、頭髮）
                                    下一張畫在配合過的模型上，對上了兩個一起鎖住
    1.2   背面                      正面照左右翻轉的外形（藍點），底下墊淡淡的模型        正面照的翻轉、高度、手臂
    1.3   左側面，再右側面          左：淡淡的模型；右：左側面翻轉的外形（藍點）          左：模型的側面、頭髮；右：翻轉
    1.4   左前、左後、右後、右前    模型圖本身（上面沒有照片），四張一起畫                高度、手臂、對模型的左右位置、頭髮
    1.5   頭部放大圖 8 張           同角度全身照的頭放大 4 倍（當底圖，只補細節）         頭的位置、和全身照的頭同一個輪廓
    1.6   俯視                      模型圖本身，從正上方看                                指尖、模型的輪廓、手臂的前後
    1.7   俯角、仰角 16 張          模型圖本身，從那台相機看；附同角度的頭部放大圖        模型的輪廓、高度、寬度、置中

階段 1.3 分兩輪：先畫左側面，量過了才畫右側面（右邊照左邊翻轉，左邊沒量過就不能當來源）。

模型少了頭髮、上衣或褲子的人物（model_only 是 False）走的是舊的幾條路：衣服的邊從照片或衣服圖找、斜角以後把畫好的照片
貼到模型上當底圖、俯視和俯角仰角對外殼量。這些不再開發（人定的，2026-12-03），也不寫在文件裡；程式還在，只有測試用的
合成照片會走到。

每一段畫完就量那一段（check）：沒照著線的照片點名重畫，量過才往下。同一張的同一項，前 MAX_TRIES 次用原本的門檻；
之後每多畫一次，那一項對這一張放寬 GROW 倍（次數記在 stage_log.json）。正面照不放寬。
每一條門檻的名字和數字在 checks.json（ease.py）；整個流程的係數也在那裡。
最後仍由 run_all 的四道關卡判定：這裡的量是提早說，不是另一道關卡。
"""
import argparse
import hashlib
import contextlib
import json
import shutil
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_turnaround as ct          # noqa: E402
import ease                            # noqa: E402

__version__ = '1.16.0'

FULL = {0: '01_000deg_front', 45: '02_045deg_front_left', 90: '03_090deg_left', 135: '04_135deg_back_left',
        180: '05_180deg_back', 225: '06_225deg_back_right', 270: '07_270deg_right', 315: '08_315deg_front_right'}
ANGLES = tuple(range(0, 360, 45))
LEVEL_ORDER = (0, 180, 90, 270, 45, 135, 225, 315)   # the order the level photos are drawn in (1.1 front, 1.2 back,
# 1.3 sides, 1.4 diagonals); each tilted ring is drawn in it too (the person, 2026-12-06: 「應該要跟平視的8張順序一樣」)
STAGES = (
    ('front', '正面全身照', [FULL[0]]),
    # one makes two, two make four, four make eight (the user, 2026-11-29): every stage is drawn on what the stages
    # before it fix. Front -> back: its flipped outline, exact. Front + back -> the two sides: the heights only (how
    # deep the body is and how it stands is not in a front or a back photo: a template's guess of the side outline
    # is 32-46 % off the real one of a set drawn without it). The user's decision: the figure is drawn in the
    # template's stance, on the template's side outline; the right side is drawn on the left side's flip. The four -> the four diagonals: the template fitted to the four outlines and the garments of the front
    # and the back photo on it (shape_guide.py)
    ('back', '背面（正面的翻轉）', [FULL[180]]),
    ('sides', '左側面、右側面', [FULL[a] for a in (90, 270)]),
    ('diagonals', '左前、左後、右後、右前', [FULL[a] for a in (45, 135, 225, 315)]),
    ('heads', '頭部放大圖', [f'head_{a:03d}deg' for a in ANGLES]),
    ('top', '俯視', ['top']),
    ('tilted', '俯角與仰角', [f'{r}_{a:03d}deg' for r in ('el30', 'low20') for a in LEVEL_ORDER]),
)
ALL = [n for _, _, names in STAGES for n in names]
LEVEL_KEYS = ('back', 'sides', 'diagonals')


def stage_name(i):
    """how a drawing stage is called everywhere: 階段 1.i. The project has four stages (1 photos, 2 reconstruction,
    3 model, 4 acceptance; gate N closes stage N) and drawing the 33 photos is stage 1, in seven parts. They used to
    be 'the 6th 段' beside 'stage 3 of 4': one numbering now (the user, 2026-11-29)"""
    return f'階段 1.{i}'


LEFT_OF = {FULL[a]: a < 180 for a in ANGLES}          # the photos of her left side: drawn before their flips
TILTED_WAVES = ((0,), (180,), (90,), (270,), (45, 135, 225, 315))   # a ring is drawn as the level photos: 1.1-1.4


# the tilted photos whose level photo of the same angle the image tool hands back as it is: their second image is the
# close-up of that angle (decision 46 A, the person, 2026-12-06: 「Go」). Gemini avatar_001 v191-v192: low20_180deg,
# from behind looking 20° up, is only 5.8 % off the level back photo, and five fresh drawings were that photo (grey
# difference 0.2-0.5), not counted as tries ('沒有重畫') and never eased
LEVEL_COPIED = ('low20_180deg',)
# the limits the person eased for one photo: {(photo, item): limit}. Decision 46 (2026-12-06, on the console):
# 「放寬這張圖的要求」: low20_180deg, from behind looking 20° up, came back 5.8 % outside the model five times
PHOTO_LIMITS = {('low20_180deg', '在模型的輪廓裡面'): 6.0}


def tilted_source(n):
    """the photo of a tilted ring a photo of it is drawn from, its third image: the one of its own ring drawn before it
    in the level order, the nearest angle, of two as near the one drawn first, as the level photo of that angle takes
    its most important reference (90°, 270°, 45°, 315°: the front; 135°, 225°: the back; the back: the front). The
    person, 2026-12-06: 「只改第三張的做法，順序跟平視的邏輯一樣，都有最重要的一張參考」. None for a ring's 0°"""
    ring, a = n.split('_')[0], int(n.split('_')[1][:3])
    before = LEVEL_ORDER[:LEVEL_ORDER.index(a)]
    if not before:
        return None
    b = sorted(before, key=lambda b: (min(abs(b - a), 360 - abs(b - a)), LEVEL_ORDER.index(b)))[0]
    return f'{ring}_{b:03d}deg'
# the photos drawn on the flipped outline of the one opposite: the back and the right side. Not the right diagonals
# (the user, 2026-12-01: "改！"): the image tool does not follow a flipped diagonal outline (3.5-14 % measured
# against a limit of 3 %; ChatGPT avatar_001 v100: 7.4 % and 27.4 %, let through after three tries, and the 315 deg
# photo then spoilt a dozen items of gate 1). They are drawn like the left ones, on the level photos laid on the model
FLIPS = (180, 270)
# the diagonals whose head is held against the flipped head of the one opposite: the two of her right side, drawn after
# those of her left. Seen from straight opposite, one head has one outline, flipped. Gemini avatar_001 v114,
# 2026-12-03: the bun at the back of her head in the 45 and 135 deg photos, at her nape in the 225 and 315 deg ones;
# the stage passed, four close-ups and sixteen tilted photos were drawn from them, and gate 1 then failed the
# close-ups (0.892 and 0.835 against 0.92), which are those heads enlarged (0.888 and 0.837 in the full-body photos)
HEAD_MIRROR = (225, 315)
ITEMS = '#items'                  # in the tries log: per photo and item, the versions that missed the item
MAX_TRIES = 3                    # tries of a photo at an item as it is written; after them the item grows easier
# the user, 2026-12-01: "放行是3次之後這項規格 每多一次就new factor = factor * 1.2". Until then a photo that failed
# three times was let through as it was, and the photos after it were drawn from it (ChatGPT avatar_001 v100: a
# 315 deg photo 27 % off its outline went through, and a dozen items of gate 1 followed it). Now no photo goes
# through unmet: from the fourth try on, the item it keeps missing is 1.2 times easier with every try, for this
# photo only, until it is met; how far it had to grow is written with the result
GROW = 1.2
# a redraw handed back as the photo it was to improve: mean grey difference (0-255, both at 128 x 128) under this.
# Gemini avatar_001 v182 (2026-12-06): the side photos came back 0.2-0.3 apart from the last drawing, measured the same,
# and each counted as a try, so the left side passed on an eased limit without being drawn again
UNCHANGED = 1.5


def same_picture(a, b):
    """the grey difference of two pictures of one size (None when one is missing or the sizes differ)"""
    x, y = cv2.imread(a, 0) if os.path.isfile(a) else None, cv2.imread(b, 0) if os.path.isfile(b) else None
    if x is None or y is None or x.shape != y.shape:
        return None
    x, y = (cv2.resize(i, (128, 128), interpolation=cv2.INTER_AREA).astype(float) for i in (x, y))
    return float(np.abs(x - y).mean())


def unchanged(P, n):
    """photo n as it was handed to be improved (guides/<n>_to_improve.jpg): the grey difference when it is that picture
    again (under UNCHANGED), else None"""
    d = same_picture(P.path(n), os.path.join(os.path.dirname(os.path.abspath(P.folder)), 'guides', n + '_to_improve.jpg'))
    return d if d is not None and d < UNCHANGED else None
# items added after photos had been tried for others: their tries start with the item (decision 30 B, 2026-12-06: the
# full-body heads of Gemini avatar_001 v181 were eased 1.73 times on the first look, 45° passing at 8.1 % for 5)
FRESH_ITEMS = ('相機角度', '頭對模型的頭', '碰到畫面邊緣', '地面陰影', '輪廓清晰度', '翻轉複製', '腳踝（她的右腳）', '腳踝（她的左腳）', '腳踝（兩腳）',
               '耳朵位置', '放大圖鏡像')   # gate 1's, measured on each photo from 2.66.92
# items that send back a photo even when it is locked (released, kept, or passed gate 1 before: next_step.locked_photos),
# the front photo always excepted. Decision 30 B (the person, 2026-12-06: 「讓六張全身照照模型的髮髻重畫」): Gemini
# avatar_001's two side photos had passed gate 1 in an earlier version, 10.2 % off the model's head, and were locked:
# the new item measured them and sent them nowhere
UNLOCKS = ('頭對模型的頭',)


# one round, the model not changed in it (the person, 2026-12-06: 「中間也不要調模型」): the front photo is measured in
# the frame of the spec only; the model is fitted to it, with the hair to all four, when the round is drawn (next_step)
FRONT_SPEC = False
FROZEN_NOW = set()          # the reviewed photos of the status being made (status sets it): never sent back


def sends_back(r, released=(), stale=()):
    """whether a stage result sends its photo back to be drawn again"""
    if r['level'] != 'FAIL':
        return False
    n = r['photo']
    return n not in released or r['item'] == '大小' or n in stale or (r['item'] in UNLOCKS and n != FULL[0] and n not in FROZEN_NOW)

# what "followed the line" means. Calibrated on the two perfect sets (renders of known models with the spec cameras:
# luna-v1, synth) and on what the AI drew without guides (Gemini avatar_001 v015, ChatGPT avatar_001 R83):
#                         perfect      Gemini v015             ChatGPT R83
#   head top / floor      <= 1 mm      <= 1 mm                 <= 4 mm
#   arm edges             <= 2 mm      <= 5 mm                 6-14 mm at the diagonals (its "arm band" loss, #130)
#   hand tip to hand tip  <= 4.1 %     2.5-4.7 %               0.2-8.5 %
#   flipped outline       0.2-0.3 %    7.1-11.0 %              3.5-14.1 %
#   close-up vs 4x head   0.8-2.5 %    1.3-2.8 and 7.7-12.8 %  16-31 % (all eight)
#   top view outside      <= 0.1 %     1.0 %                   1.6 %
# FAIL = clearly not the same outline.
ROW_FAIL = ease.rule('stage.ROW_FAIL', 12.0, scale=False)                  # mm: head top / floor of a level photo against the front photo
ARM_ROW_FAIL = ease.rule('stage.ARM_ROW_FAIL', 10.0, scale=False)              # mm: upper / lower edge of the arms of a level photo against the front photo
SPAN_FAIL = ease.rule('stage.SPAN_FAIL', 8.0, scale=False)                  # %: hand tip to hand tip against the front photo's times |cos angle| (5 deg at 45 deg)
FACE_FAIL = ease.rule('stage.FACE_FAIL', 9.0, scale=False)                  # mm: a feature of the face in the front photo against the template's in its guide (gate 4's limit for a feature's place)
BAND_FAIL = ease.rule('stage.BAND_FAIL', 12.0, scale=False)                 # mm: the part of the body (calf, thigh, hip, waist, chest) furthest from the model's, front or side (an initial value)
WIDTH_FAIL = ease.rule('stage.WIDTH_FAIL', 5.0, scale=False)                 # %: the front photo's width at chest, waist, hip, thigh, calf against the model's (gate 1 fails two photos 5 % apart there)
FRONT_SHAPE_FAIL = ease.rule('stage.FRONT_SHAPE_FAIL', 8.0, scale=False)           # mm: the front photo's outline below the neck against the template's in its guide (an initial value)
POSE_FAIL = ease.rule('stage.POSE_FAIL', 10.0, scale=False)                 # mm: the middle of each leg in the front photo against the template's in its guide (an initial value)
DIAG_CENTRE_FAIL = ease.rule('stage.DIAG_CENTRE_FAIL', 15.0, scale=False)          # mm: the middle of a diagonal photo (hand tip to hand tip) against the model's seen from that angle
STANCE_FAIL = ease.rule('stage.STANCE_FAIL', 8.0, scale=False)                # mm: the left side photo's outline below the shoulders against the template's side outline
SIDE_THICK_FAIL = ease.rule('stage.SIDE_THICK_FAIL', 12.0, scale=False)           # mm: how thick a side photo's figure is at chest, waist, hip, thigh, calf against the model's side picture (a dressed model)
                                 # (photos not drawn on it: 13-40 mm; no photo was drawn on it yet, so the limit is a first guess)
# the user, 2026-12-01: "都ok" (from 3 to 6). The image tools reach 3.5-14 %; at 3 % the back and the right side were let
# through after three tries every time (Gemini avatar_001: 4.85 % and 5.23 %, photos that pass gate 1; ChatGPT: 8.5 %)
# ... and to 10 the same day (the user: "修很多次圖修不出來的規格，Claude 這邊要放寬"): ChatGPT avatar_001's right side stood at
# 8.5 % over three versions and more than six drawings; gate 1 holds the same pair by the body below the arms and passes it
FLIP_FAIL = ease.rule('stage.FLIP_FAIL', 10.0, scale=False)                 # %: outline against the opposite photo flipped (not shared / union)
HAIR_FAIL = ease.rule('stage.HAIR_FAIL', 10.0, scale=False)                  # mm: the outline of the head with its hair against the model's (its hair on), where the model stands
HEAD_MIRROR_FAIL = ease.rule('stage.HEAD_MIRROR_FAIL', 8.0, scale=False)          # %: the head of a right diagonal against the flipped head of the photo opposite (1 - overlap; gate 1 fails the close-ups under 0.92)
HEAD_FAIL = ease.rule('stage.HEAD_FAIL', 5.0, scale=False)                  # %: close-up outline above the shoulders against the full-body head enlarged 4x
HEAD_AIM_FAIL = ease.rule('stage.HEAD_AIM_FAIL', 10.0, scale=False)             # mm: where the head sits in a close-up against the full-body head enlarged 4x
FACE_OUTLINE_FAIL = ease.rule('stage.FACE_OUTLINE_FAIL', 5.0, scale=False)     # mm: the face's outline in a close-up against the model's (90 % of the rows), as a shape
# the person, 2026-12-05: 「脸部轮廓图需要做 check，就是我们刚刚看到的那一条曲线，那个曲线有没有 match？如果不 match 的话，照片要重画」.
# 5 mm is face_points.LIMIT_MM, the bound the face fitter holds the model's face points to
FACE_ANGLES = (0, 45, 90, 270, 315)        # the close-ups the model's face is tuned on (model_face): the ones that show its outline
FACE_SHIFT = 0.004                        # m: the outline may lie this far off the model's (framing) before it is compared
FACE_BASE = 0.012                         # m: how far off the model's line the base of a close-up is looked for
FACE_SAME = 2.0                           # mm: the base is the model's own head: closer than this as a shape, or it is not followed
TOP_SPAN_FAIL = ease.rule('stage.TOP_SPAN_FAIL', 3.0, scale=False)              # %: the top view's width against the front view's
# 3 until 2026-12-01: Gemini avatar_001's top view read 3.15 % after three tries, a photo gate 1 passes (same rule as above)
TOP_OUT_FAIL = ease.rule('stage.TOP_OUT_FAIL', 4.0, scale=False)               # %: of the top view's figure outside the level ring's hull seen from above
TOP_ARM_FAIL = ease.rule('stage.TOP_ARM_FAIL', 15.0, scale=False)              # mm: how far before or behind the trunk the arms lie in the top view, against the model's
TILT_OUT_FAIL = ease.rule('stage.TILT_OUT_FAIL', 3.0, scale=False)               # %: of a tilted photo's figure outside the level ring's hull seen from its camera
TILT_ROW_FAIL = ease.rule('stage.TILT_ROW_FAIL', 25.0, scale=False)              # mm: head top / lowest point of a tilted photo against the hull's (gate 1: the aim height)
TILT_SPAN_FAIL = ease.rule('stage.TILT_SPAN_FAIL', 3.0, scale=False)              # %: a tilted photo's width against the hull's (the camera's distance and its angle)
TILT_CENTRE_FAIL = ease.rule('stage.TILT_CENTRE_FAIL', 12.0, scale=False)           # mm: the middle of a tilted photo's width against the hull's (gate 1: the pair's centre)
FRONT_HEIGHT = (0.846, 0.03)     # the figure fills this share of the frame height, +- this much
FRONT_CENTRE_FAIL = ease.rule('stage.FRONT_CENTRE_FAIL', 25.0, scale=False)         # mm: the figure's axis off the image centre
# mm: the figure (hair and all) off the frame's middle, up or down, in the photos a review locks (front, back, sides).
# gate 1 asks 15 mm of the main ring (上下對準) and reads 5 mm more than this (its hull): ChatGPT avatar_001 v172, the
# front photo -15.7 mm here, -20.7 mm there. The person, 2026-12-06: 「我当初锁图之前没有检查到这个问题，把这个 check 加上去」:
# the four were released at 25 mm and the whole ring stood 20-25 mm high
ROUND_CENTRE_FAIL = ease.rule('stage.ROUND_CENTRE_FAIL', 10.0, scale=False)
FRONT_ARM_FAIL = ease.rule('stage.FRONT_ARM_FAIL', 25.0, scale=False)            # mm: an arm's height at 30 cm from the axis against 55 cm (arms level)

GREEN, ORANGE, BLUE, GREY = (0, 170, 0), (0, 140, 255), (200, 110, 30), (150, 150, 150)
PINK, DARK, TEAL = (150, 60, 220), (70, 70, 70), (160, 150, 0)      # the top's edge, the trousers' edge, the body shape


# ---------------------------------------------------------------------------------------------------------------
# reading

def load_json(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        return None


class Photos:
    """the photos of a folder and their outlines, read once"""

    def __init__(self, folder):
        self.folder = folder
        self._im, self._m = {}, {}

    def path(self, name):
        return os.path.join(self.folder, name + '.jpg')

    def has(self, name):
        return os.path.isfile(self.path(name))

    def image(self, name):
        if name not in self._im:
            self._im[name] = cv2.imread(self.path(name)) if self.has(name) else None
        return self._im[name]

    def mask(self, name):
        if name not in self._m:
            im = self.image(name)
            self._m[name] = None if im is None else (ct.segment(im)[0] > 0)
        return self._m[name]

    def digest(self, name):
        return hashlib.sha1(open(self.path(name), 'rb').read()).hexdigest()[:12]

    def drawn(self, name):
        """the path of the photo as the image tool drew it, before the program calibrated it (align_stage), when this
        photo is that calibration's result; else its own path. What the photo is compared with the model on, where the
        model stands in its guide: the model is never moved (the person, 2026-12-06: 「模型不要有位移，都是個別圖去位移，
        去縮放」), so the drawing is held to its guide as drawn, and its place in the frame as calibrated"""
        kept = os.path.join(os.path.dirname(os.path.abspath(self.folder)), BEFORE_ALIGN)
        rec = (load_json(os.path.join(kept, ALIGNED_FILE)) or {}).get(name) or {}
        if rec.get('digest') == self.digest(name) and os.path.isfile(os.path.join(kept, name + '.jpg')):
            return os.path.join(kept, name + '.jpg')
        return self.path(name)

    def drawn_image(self, name):
        p = self.drawn(name)
        return self.image(name) if p == self.path(name) else cv2.imread(p)

    def drawn_mask(self, name):
        p = self.drawn(name)
        if p == self.path(name):
            return self.mask(name)
        im = cv2.imread(p)
        return None if im is None else (ct.segment(im)[0] > 0)


def front_lines(m):
    """what the front photo fixes for every level photo: px per m, the rows of the head top, the floor and the arms'
    upper and lower edge, the columns of the axis and the two hand tips; None when it is not a T-pose figure"""
    rows = np.flatnonzero(m.any(1)); cols = np.flatnonzero(m.any(0))
    if len(rows) < 50 or len(cols) < 50:
        return None
    H, W = m.shape
    top, floor = int(rows[0]), int(rows[-1])
    s = (floor - top) / ct.SPEC_HEIGHT
    k = ct.SPEC_HEIGHT / 1.65
    L = dict(s=s, top=top, floor=floor, cx=W / 2, tip_l=int(cols[0]), tip_r=int(cols[-1]), shape=(H, W))
    band = arm_band(m, L, 1.0)
    if band is None:
        return None
    L['arm_top'], L['arm_bot'] = band
    # the legs' gap on the axis: the crotch (front and back views only)
    strip = m[:, int(W / 2) - 2:int(W / 2) + 3].any(1)
    below = np.flatnonzero(~strip[int(L['arm_bot'] + 0.25 * k * s):floor])
    L['crotch'] = int(L['arm_bot'] + 0.25 * k * s + below[0]) if len(below) else None
    return L


def first_run(column):
    """(first, last) row of the first run of figure from the top of a column of an outline, or None"""
    r = np.flatnonzero(column)
    if not len(r):
        return None
    gap = np.flatnonzero(np.diff(r) > 1)
    return int(r[0]), int(r[gap[0]] if len(gap) else r[-1])


def arm_band(m, L, c, near=0.30, far=0.55):
    """(upper row, lower row) of the arms of a level photo: the median over the columns between `near` and `far`
    metres from the axis (times c = |cos angle|: how much the arms are foreshortened), both sides; None when the
    figure has no arms there. In a column the arm is the first run of figure from the top: in a diagonal view a hip
    or a thigh can reach under the arm, and "down to the last figure row" would then be the leg"""
    k = ct.SPEC_HEIGHT / 1.65; s = L['s']; cx = L['cx']; H, W = m.shape
    tops, bots = [], []
    for side in (-1, 1):
        a, b = sorted((int(round(cx + side * near * k * s * c)), int(round(cx + side * far * k * s * c))))
        for col in range(max(0, a), min(W, b + 1)):
            r = first_run(m[:, col])
            if r:
                tops.append(r[0]); bots.append(r[1])
    if len(tops) < 20:
        return None
    return float(np.median(tops)), float(np.median(bots))


def level_hull(P):
    """the body the level photos present carve together (one may disagree): (points (N, 3) relative to the body
    centre, px per m), or None with fewer than four. An upper bound: the person is inside it and thinner"""
    masks = {a: P.mask(FULL[a]) for a in ANGLES if P.has(FULL[a])}
    if len(masks) < 4:
        return None
    vs = 0.01; k = ct.SPEC_HEIGHT / 1.65
    hs = [np.ptp(np.flatnonzero(m.any(1))) for m in masks.values()]
    s = float(np.median(hs)) / ct.SPEC_HEIGHT
    xs = np.arange(-0.95 * k, 0.95 * k, vs) + vs / 2; ys = np.arange(0, 1.72 * k, vs) + vs / 2
    zs = np.arange(-0.42 * k, 0.42 * k, vs) + vs / 2
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    Q = np.stack([X.ravel(), Y.ravel() - ct.SPEC_HEIGHT / 2, Z.ravel()], 1)
    votes = np.zeros(len(Q), np.uint8)
    for a, m in masks.items():
        H, W = m.shape; r, u = ct._spec_axes(a, 0.0)
        md = cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8))
        c = np.round(W / 2 + s * (Q @ r)).astype(int); w = np.round(H / 2 - s * (Q @ u)).astype(int)
        ok = (c >= 0) & (c < W) & (w >= 0) & (w < H)
        votes += ok & (md[np.clip(w, 0, H - 1), np.clip(c, 0, W - 1)] > 0)
    return Q[votes >= len(masks) - (1 if len(masks) >= 8 else 0)], s


def seen(pts, s, a, th, shape, vs=0.01):
    """the outline of the points from the spec camera (azimuth a, tilt th; the top view is tilt 90), as a mask"""
    return ct._splat(pts, a, th, s, shape, vs) > 0


def differ(a, b):
    """how far two outlines are apart: the area only one of them has, in % of the area either has"""
    u = (a | b).sum()
    return 100.0 * (a ^ b).sum() / max(1, u)


def head_warp(P, angle):
    """the warp that enlarges the full-body photo of `angle` 4x about its head, as the close-up frames it (2 x 3), or
    None when that photo is not there"""
    full, m = P.image(FULL[angle]), P.mask(FULL[angle])
    if full is None or m is None or not m.any():
        return None
    rows = np.flatnonzero(m.any(1))
    s = (rows[-1] - rows[0]) / ct.SPEC_HEIGHT
    W = full.shape[1]
    cx, cy = W / 2, rows[0] + 0.128 * ct.SPEC_HEIGHT / 1.65 * s
    half = W / ct.HEAD_ZOOM / 2
    return np.float32([[ct.HEAD_ZOOM, 0, -ct.HEAD_ZOOM * (cx - half)], [0, ct.HEAD_ZOOM, -ct.HEAD_ZOOM * (cy - half)]])


def head_reference(P, angle):
    """(the full-body photo's head enlarged 4x as the close-up should frame it, its outline) or (None, None)"""
    M = head_warp(P, angle)
    if M is None:
        return None, None
    full, m = P.image(FULL[angle]), P.mask(FULL[angle])
    H, W = full.shape[:2]
    im = cv2.warpAffine(full, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
    mm = cv2.warpAffine(m.astype(np.uint8), M, (W, H), flags=cv2.INTER_LINEAR) > 0
    return im, mm


@contextlib.contextmanager
def plain():
    """while it lasts, a guide is drawn without its points and lines (the model's outline, the garments' edges, the hair,
    the face, the spec lines head top / floor / axis): the picture handed to the image tool. The person, 2026-12-05: 「那些點點比較像是後面製作的時候給人 review 的
    一個工程，在給AI 生圖的時候，只要給它模型圖這些的圖相關的這些圖應該就夠了」. The guide with them is kept for review"""
    import figure_garments, shape_guide
    g = globals(); names = ('worn_dots', 'hair_dots', 'face_dots', 'head_hair_dots', '_hline', '_vline')   # and the spec lines
    kept = ({k: g[k] for k in names}, figure_garments.outline_dots, figure_garments.on_model, shape_guide.Shape.draw)
    nothing = lambda *a, **k: True
    try:
        for k in names:
            g[k] = nothing
        figure_garments.outline_dots = nothing; figure_garments.on_model = nothing
        shape_guide.Shape.draw = lambda self, *a, **k: 0.0      # the share it covers: nothing drawn
        yield
    finally:
        g.update(kept[0]); figure_garments.outline_dots, figure_garments.on_model, shape_guide.Shape.draw = kept[1:]


_MODEL_HEAD_PIC = {}


def model_head(P, angle, L=None):
    """the model's head as the close-up of `angle` frames it (head_warp), drawn at the close-up's own resolution: the
    model's face, ears and hair in their detail. The person, 2026-12-05, of the close-ups' words: 「一定要有模型圖。模型圖有
    更多的細節」 (a close-up was handed the full-body photo's head enlarged 4x, blurred, and the photo it came from; the
    model showed only as a row of teal points). None when the full-body photo is not there"""
    M = head_warp(P, angle)
    if M is None:
        return None
    import shape_guide
    H, W = P.image(FULL[angle]).shape[:2]
    key = (shape_guide.TEMPLATE, str(shape_guide.PLACE), shape_guide.ZERO, str(sorted(shape_guide.WEAR.items())), angle, H, W,
           None if L is None else str(sorted((k, v) for k, v in L.items() if not hasattr(v, 'shape'))), M.tobytes())
    if key not in _MODEL_HEAD_PIC:
        k = int(round(ct.HEAD_ZOOM))                 # drawn this much larger, so the crop is at full detail
        a_, th_ = model_camera(FULL[angle])
        big = shape_guide.model_picture(H * k, FRONT_HEIGHT[0], a_, th_,
                                        L=None if L is None else {**L, **{q: v * k for q, v in L.items() if q in ('top', 'floor', 'cx', 's')}})
        big = big[0] if isinstance(big, tuple) else big
        M2 = M.copy(); M2[:, :2] /= k
        pic = cv2.warpAffine(big, M2, (W, H), flags=cv2.INTER_AREA, borderValue=(255, 255, 255))
        _MODEL_HEAD_PIC[key] = fit_head(pic, head_reference(P, angle)[1])
    return _MODEL_HEAD_PIC[key]


def hair_seen(pic, angle):
    """the model's head as it is handed to the image tool from behind (135, 180, 225 deg): the hair's light and dark
    drawn further apart, so its bun shows. ChatGPT avatar_001 v180 head_180deg: a bun in hair of one dark brown could not be
    seen, it was drawn at half its size, and its ring was baked on the model's bun. Only the picture handed over: the
    guide's fingerprint (guide_digest) is not changed by it, so no photo is drawn again for it"""
    if angle not in (135, 180, 225):
        return pic
    p = pic.astype(np.float32); b, g, r = p[..., 0], p[..., 1], p[..., 2]; v = p.max(2)
    m = cv2.morphologyEx(((v < 150) & (r > 1.35 * b) & (g > 1.1 * b)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3))) > 0
    if m.sum() < 500:
        return pic
    lo, hi = np.percentile(v[m], [2, 98])
    t = (40 + np.clip((v - lo) / max(hi - lo, 1), 0, 1) * 110) / np.maximum(v, 1)
    return np.clip(np.where(m[..., None], p * t[..., None], p), 0, 255).astype(np.uint8)


HEAD_FIT = (0.82, 1.22)    # how much the model's head may be scaled onto the photo's: beyond, the photo is wrong


def fit_head(pic, ref):
    """the model's head (`pic`, the close-up's frame) scaled and moved onto the head of the full-body photo enlarged 4x
    (`ref`, its outline): its own shape, the photo's size and place. ChatGPT avatar_001 v156-v159: head_045deg and
    head_315deg drawn on the model's head to 97 % (489 against 492 px wide) failed four rounds as "drawn 8 % small,
    the face 7-14 mm off": the close-up is measured against the full-body photo, whose head was 8 % larger than the
    model's. A base and a check that disagree cannot both be met; the close-up has to lie on the full-body photo, where
    it is baked"""
    A = fit_head_affine(pic, ref)
    if A is None:
        return pic
    H, W = pic.shape[:2]
    return cv2.warpAffine(pic, A, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))


def fit_head_affine(pic, ref):
    """fit_head's warp (2 x 3), or None where it leaves the picture as it is"""
    if pic is None or ref is None or not ref.any():
        return None
    m = cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY) < 245
    r, rm = head_rows(ref), head_rows(m)
    if r.stop <= r.start or rm.stop <= rm.start:
        return None
    am, ar = m[rm].sum(), ref[r].sum()
    if am < 100 or ar < 100:
        return None
    k = float(np.sqrt(ar / am))
    if not HEAD_FIT[0] <= k <= HEAD_FIT[1]:
        return None
    xm, xr = float(np.nonzero(m[rm])[1].mean()), float(np.nonzero(ref[r])[1].mean())
    return np.float32([[k, 0, xr - k * xm], [0, k, r.start - k * rm.start]])     # top of the head and its middle onto the photo's


def model_face(P, angle):
    """the model's facial landmarks (468, 2) where they are on the close-up's base (model_head: same camera, same warp,
    same fit onto the full-body photo's head), and which of them face this camera; (None, None) when it cannot be had.
    Check 11c measures the close-up's face against these (the person, 2026-12-06, decision 42 A: 「放大圖照模型準就好：
    臉部位置改成對模型的頭量（不對全身照）」). The detector finds no face it can trust on the grey model: ChatGPT
    avatar_001 v168 head_045deg, 170 px off on a base whose face the overlay shows within a few"""
    M = head_warp(P, angle)
    if M is None:
        return None, None
    import shape_guide
    H, W = P.image(FULL[angle]).shape[:2]
    k = int(round(ct.HEAD_ZOOM))
    a_, th_ = model_camera(FULL[angle])
    got = shape_guide.model_picture(H * k, FRONT_HEIGHT[0], a_, th_, parts=True)
    if not isinstance(got, tuple) or len(got) < 4 or got[2] is None:
        return None, None
    big, _, pts, near = got[:4]
    M2 = M.copy(); M2[:, :2] /= k
    pts = np.c_[pts, np.ones(len(pts))] @ M2.T
    pic = cv2.warpAffine(big, M2, (W, H), flags=cv2.INTER_AREA, borderValue=(255, 255, 255))
    A = fit_head_affine(pic, head_reference(P, angle)[1])
    if A is not None:
        pts = np.c_[pts, np.ones(len(pts))] @ A.T
    return pts, np.asarray(near, bool)


def opposite_head(P, name, L, figure):
    """`figure` (the model's outline in the guide of a right diagonal) with, above the neck, the outline of the photo
    opposite flipped about the axis: the head she is to have in this photo, hair and bun included. None when the
    photo opposite is not drawn yet (the first time the four diagonals are drawn) or this is not a right diagonal"""
    a = next((a for a in ANGLES if FULL[a] == name), None)
    if a not in HEAD_MIRROR:
        return None
    opp = FULL[(a + 180) % 360]
    if not P.has(opp) or P.image(opp) is None:
        return None
    m = P.mask(opp) > 0
    if m.shape != figure.shape:
        return None
    H, W = m.shape
    shift = int(round(2 * L['cx'] - (W - 1)))            # flipped about the axis, not about the middle of the picture
    flip = np.zeros_like(m); src = m[:, ::-1]
    if shift >= 0:
        flip[:, shift:] = src[:, :W - shift]
    else:
        flip[:, :shift] = src[:, -shift:]
    import shape_guide
    neck = int(round(L['floor'] - shape_guide.NECK * (L['floor'] - L['top'])))
    near = np.abs(np.arange(W) - L['cx']) < 0.16 * (L['floor'] - L['top'])      # the head, not a raised hand
    out = figure > 0
    out[:neck] = np.where(near[None, :], flip[:neck], out[:neck])
    return out


def head_rows(mm):
    """the rows of a close-up outline that are the head: from its top down to 25 cm below it (above the shoulders)"""
    rows = np.flatnonzero(mm.any(1))
    if not len(rows):
        return slice(0, 0)
    px = ct.HEAD_ZOOM * mm.shape[1] / ct.BODY_FRAME          # px per m in a close-up
    return slice(int(rows[0]), int(min(mm.shape[0], rows[0] + 0.25 * px)))


# ---------------------------------------------------------------------------------------------------------------
# measuring: did the photo follow its lines

def _r(photo, item, value, limit, unit, msg):
    limit = round(ease.le(limit), 2)                # the flow's one coefficient (ease.py): 1 is the limit as written
    return dict(photo=photo, item=item, value=round(float(value), 2), limit=limit, unit=unit,
                level='FAIL' if abs(value) > limit else 'PASS', msg=msg)


def leg_centres(m, top, floor, cx, s, steps=24):
    """where the two legs are, as a list of (her right leg's, her left leg's) distance from the axis in mm, at `steps`
    heights between 58 % and 94 % of the way from the head top to the floor. Legs that touch are one run of the row:
    it is taken as two legs of half its width. The middle of a leg does not depend on how thick it is, so this
    says how she stands, not her build"""
    out = []
    for t in np.linspace(0.58, 0.94, steps):
        row = m[int(round(top + t * (floor - top)))]; cols = np.flatnonzero(row)
        if len(cols) < 4:
            out.append((np.nan, np.nan)); continue
        gaps = np.flatnonzero(np.diff(cols) > 1)
        if len(gaps):                                  # two legs: the widest gap between them
            g = gaps[np.argmax(np.diff(cols)[gaps])]
            a, b = (cols[0] + cols[g]) / 2, (cols[g + 1] + cols[-1]) / 2
        else:
            q = (cols[-1] - cols[0]) / 4; a, b = cols[0] + q, cols[-1] - q
        out.append((1000 * (a - cx) / s, 1000 * (b - cx) / s))
    return np.array(out)


FACE_WORD = {'eye_l': '左眼', 'eye_r': '右眼', 'brow_l': '左眉', 'brow_r': '右眉', 'nose': '鼻子', 'lips': '嘴'}


def face_in_photo(image, top, floor, cx, zoom=3):
    """the facial landmarks (468, 2), in the photo's pixels, of the face in a full-body front photo; None when no face
    is found or the finder is not installed. The head is a tenth of the picture: it is cut out and enlarged first"""
    import facemesh
    if facemesh.available():
        return None
    h = floor - top; r0, r1 = int(max(0, top - 0.04 * h)), int(top + 0.22 * h); c0, c1 = int(max(0, cx - 0.13 * h)), int(cx + 0.13 * h)
    crop = cv2.resize(image[r0:r1, c0:c1], None, fx=zoom, fy=zoom, interpolation=cv2.INTER_CUBIC)
    L = facemesh.find(crop)
    if L is None:
        return None
    return np.c_[c0 + L[:, 0] * crop.shape[1] / zoom, r0 + L[:, 1] * crop.shape[0] / zoom]


BANDS = (('小腿', 0.06, 0.28), ('大腿', 0.28, 0.47), ('臀', 0.47, 0.56), ('腰', 0.56, 0.66), ('胸', 0.66, 0.76))


def worst_band(model, photo, top, floor, s, cols=None):
    """(mm, name) of the part of the body whose outline lies furthest from the model's. The mean over the whole body
    hides a part that is off: Gemini's front photo passed at 7.3 mm with her waist 16 mm off, and a bust two cup
    sizes larger than the model's moves the front outline about 1 cm over a few centimetres of height (2.5 cm
    seen from the side). Each part is measured on its own rows"""
    import part_compare
    h = floor - top; out = (0.0, '')
    for name, a, b in BANDS:
        r0, r1 = int(floor - b * h), int(floor - a * h); c = slice(*cols) if cols else slice(None)
        d = part_compare.edge_distance(model[r0:r1, c], photo[r0:r1, c])
        if d is not None and 1000 * d / s > out[0]:
            out = (1000 * d / s, name)
    return out


def check_front(P, stance=False):
    """the front photo against the spec; stance: also against the stance of the template its guide shows (an avatar
    drawn on the template)"""
    name = FULL[0]; m = P.mask(name); out = []
    L = front_lines(m)
    if L is None:
        return [dict(photo=name, item='T 字姿勢', value=0, limit=0, unit='', level='FAIL',
                     msg='找不到向兩側平伸的手臂：正面照要是 T 字姿勢、白色背景、全身入鏡')]
    H, W = m.shape; s = L['s']
    share = (L['floor'] - L['top']) / H
    want, said = FRONT_HEIGHT[0], '規格'
    if stance and dressed():
        # a model that wears a hair is drawn with it: the photo is as tall as the model in its guide, hair and all, not
        # as the spec's bare figure (Gemini avatar_001 v134, 2026-12-04: the frozen model stands 87.6 % of the frame with
        # its bun; five front photos drawn on it, the last 87.8 %, all stopped at 84.6 % +- 3 %)
        try:
            import shape_guide
            t_ = shape_guide.model_picture(H, FRONT_HEIGHT[0], 0.0, parts=True)[1]
            rows_ = np.flatnonzero((t_ > 0).any(1))
            if len(rows_):
                want, said = (rows_[-1] - rows_[0]) / H, '底圖的模型'
        except Exception:
            pass
    out.append(dict(photo=name, item='人物高度', value=round(100 * share, 1), limit=100 * FRONT_HEIGHT[1], unit='%',
                    level='FAIL' if abs(share - want) > FRONT_HEIGHT[1] else 'PASS',
                    msg=f'人物高佔畫面 {100 * share:.1f}%（{said} {100 * want:.1f}%）'))
    mid = (L['top'] + L['floor']) / 2
    out.append(_locked(name, '上下置中', 1000 * (mid - H / 2) / s, ROUND_CENTRE_FAIL, 'mm',
                  f'身體中心比畫面中心低 {1000 * (mid - H / 2) / s:+.0f} mm（頭頂（含頭髮）和腳底到上下邊緣要一樣遠）'))
    torso = np.flatnonzero(m[int(L['arm_bot'] + 0.05 * s):int(L['arm_bot'] + 0.25 * s)].any(0))
    if len(torso):
        off = 1000 * ((torso[0] + torso[-1]) / 2 - W / 2) / s
        out.append(_r(name, '左右置中', off, FRONT_CENTRE_FAIL, 'mm', f'軀幹的中線偏畫面中線 {off:+.0f} mm'))
    for side, word in ((-1, '畫面左邊'), (1, '畫面右邊')):
        k = ct.SPEC_HEIGHT / 1.65
        mid_rows = []
        for d in (0.30, 0.55):
            col = int(round(L['cx'] + side * d * k * s)); r = first_run(m[:, min(W - 1, max(0, col))])
            mid_rows.append((r[0] + r[1]) / 2 if r else np.nan)
        if not np.isnan(mid_rows).any():
            d = 1000 * (mid_rows[1] - mid_rows[0]) / s
            out.append(_r(name, f'手臂水平（{word}）', d, FRONT_ARM_FAIL, 'mm',
                          f'{word}的手臂往外{"下垂" if d > 0 else "上揚"} {abs(d):.0f} mm（要水平）'))
    if stance:
        m = P.drawn_mask(name)                         # against the model where its guide stands it: the photo as drawn
        try:
            import shape_guide
            # the guide is the frame the photo is drawn in: the photo is compared with it where it lies, not after
            # being laid on its own head top and floor (hair stands above the template's bare head)
            t, (t0, t1), _ = shape_guide.first_outline(H, FRONT_HEIGHT[0])
            if dressed():
                # a model that wears clothes is drawn with them on: the photo is as wide as the dressed model, not as the
                # bare one under it (Gemini avatar_001 v117, 2026-12-03: the first front photo on the dressed model, every
                # item passed but "hips 6.0 % wider than the model", the model being the bare body under the trousers)
                t = shape_guide.model_picture(H, FRONT_HEIGHT[0], 0.0, parts=True)[1]
            want = leg_centres(t, t0, t1, W / 2, s); got = leg_centres(m, t0, t1, W / 2, s)
            d = float(np.nanmean(np.abs(got - want)))
            wide = float(np.nanmean((got[:, 1] - got[:, 0]) - (want[:, 1] - want[:, 0])))
            # her build is the template's too (the user, 2026-11-29: the build follows the template; only a whole
            # body and limbs drawn on it can match): the outline below the neck. The head and hair are hers
            neck = int(t1 - shape_guide.NECK * (t1 - t0))
            import part_compare
            e = part_compare.edge_distance(t[neck:], m[neck:])
            if e is not None:
                e = 1000 * e / s
                out.append(_r(name, '模板的正面外形', e, FRONT_SHAPE_FAIL, 'mm',
                              f'脖子以下的身體外形離模型圖平均 {e:.0f} mm：身體、手臂、腿的粗細和位置都要和模型一樣（頭髮照這個人物）'))
            r_ = hair_item(name, m, 0, s)
            if r_:
                out.append(r_)
            half = 0.16 * (t1 - t0)                    # the body, not the arms
            w = worst_band(t, m, t0, t1, s, (int(W / 2 - half), int(W / 2 + half)))
            if w[1]:
                out.append(_r(name, '模板的正面外形（最差的部位）', w[0], BAND_FAIL, 'mm',
                              f'「{w[1]}」這一段的外形離模型圖 {w[0]:.0f} mm：每個部位的粗細都要和模型一樣（胸、腰、臀、腿），不能只有平均對上'))
            # and as wide as the model where gate 1 compares widths (the user, 2026-11-30: the same limit here as there).
            # ChatGPT avatar_001's 2nd front photo: hips and thighs 2 cm (6 %) wider than the model, inside the 12 mm
            # of the worst part above, and every photo after it is drawn on the model
            devs = []; c0, c1 = int(W / 2 - half), int(W / 2 + half)
            def span(mask, r):                         # outer edge to outer edge of the body; nothing where the arms join
                x = np.flatnonzero(mask[r, c0:c1])
                return float(x[-1] - x[0]) if len(x) > 3 and x[0] > 0 and x[-1] < c1 - c0 - 1 else np.nan
            for word, lo, hi in BANDS:                 # the mean over each part: one row at the knee says little
                rows_ = range(int(t1 - hi * (t1 - t0)), int(t1 - lo * (t1 - t0)))
                a = np.array([span(t, r) for r in rows_]); b = np.array([span(m, r) for r in rows_]); both = np.isfinite(a) & np.isfinite(b)
                if both.sum() > 5:
                    devs.append((100.0 * (b[both].mean() / a[both].mean() - 1), word))
            if devs:
                wv, ww = max(devs, key=lambda v: abs(v[0]))
                out.append(_r(name, '模板的寬度', wv, WIDTH_FAIL, '%',
                              f'「{ww}」平均比模型{"寬" if wv > 0 else "窄"} {abs(wv):.1f}%（胸、腰、臀、大腿、小腿的寬度都要和模型一樣；第 1 關比照片之間的寬度也是 5%）'))
            out.append(_r(name, '模板的站姿（腿）', d, POSE_FAIL, 'mm',
                          f'兩條腿的中線離模型圖（模板的站姿）平均 {d:.0f} mm：兩腳{"比模型併攏" if wide < 0 else "比模型張開"} '
                          f'{abs(wide):.0f} mm。腿要站在模型的腿的位置上'))
            # and the face: the eyes, brows, nose and lips where the guide draws the template's (the user: can the
            # eyes, nose, mouth and chin be drawn from the template too?)
            face = getattr(shape_guide.first_outline, 'face', None); found = face_in_photo(P.drawn_image(name), t0, t1, W / 2)
            if face is not None and found is not None:
                worst = max(((1000 * float(np.linalg.norm(found[np.unique(ids)].mean(0) - face[0][np.unique(ids)].mean(0))) / s, FACE_WORD[k])
                             for k, ids in face[1].items() if k in FACE_WORD), key=lambda v: v[0])
                out.append(_r(name, '模板的五官', worst[0], FACE_FAIL, 'mm',
                              f'五官裡離模型圖最遠的是{worst[1]}，差 {worst[0]:.0f} mm：眼睛、眉毛、鼻子、嘴要畫在模型臉上原本的位置'))
        except Exception:                              # no template: the spec's lines alone
            pass
    return out


_MODEL_MID = {}                  # (model, where it stands, angle, size) -> the middle of the model's view off its axis, px


HAIR_ROWS = 0.20                 # m below the top of the model's hair: the head with its hair, above the shoulders
_MODEL_HEAD = {}


def hair_item(name, m, angle, s):
    """the head of a photo with its hair against the model's, which wears a hair (model_wear): the mean distance between
    the two outlines over the head, where the model stands in the frame. None when the model is bald. The person,
    2026-12-03: 「這整個 flow 改成 AI 生圖的時候、要 align 模型的頭髮」"""
    try:
        import shape_guide
        import part_compare
        if not shape_guide.WEAR.get('hair'):
            return None
        key = (shape_guide.TEMPLATE, str(shape_guide.PLACE), shape_guide.ZERO, str(sorted(shape_guide.WEAR.items())), angle, m.shape[0])
        if key not in _MODEL_HEAD:
            _MODEL_HEAD[key] = shape_guide.model_picture(m.shape[0], FRONT_HEIGHT[0], float(angle), parts=True)[1]
        model = _MODEL_HEAD[key]; rows = np.flatnonzero(model.any(1))
        r0 = max(0, int(rows[0] - 0.05 * s)); r1 = int(rows[0] + HAIR_ROWS * s)
        axis = shape_guide.place_cx() * m.shape[1]
        c0, c1 = int(axis - 0.25 * s), int(axis + 0.25 * s)
        d = part_compare.edge_distance(model[r0:r1, c0:c1], (m > 0)[r0:r1, c0:c1])
        if d is None:
            return dict(photo=name, item='頭髮的外形（對模型）', value=0, limit=0, unit='', level='FAIL', msg='模型的頭髮那一帶，照片上沒有東西')
        d = 1000 * d / s
        return _r(name, '頭髮的外形（對模型）', d, HAIR_FAIL, 'mm',
                  f'頭和頭髮的外形離模型（戴著頭髮）平均 {d:.0f} mm：髮型、頭髮的外緣、髮髻的位置和大小都照模型，每一張都一樣')
    except Exception:
        return None


def check_level(P, angle, L, stance=False):
    """a level photo against the front photo's lines and, when the opposite photo is there, its flipped outline.
    stance: the left side photo also against the template's side outline (an avatar drawn on the template)"""
    name = FULL[angle]; m = P.mask(name); out = []
    rows = np.flatnonzero(m.any(1)); cols = np.flatnonzero(m.any(0)); s = L['s']
    if len(rows) < 50:
        return [dict(photo=name, item='人物', value=0, limit=0, unit='', level='FAIL', msg='照片裡找不到人物（背景要白）')]
    out.append(_r(name, '頭頂的高度', 1000 * (rows[0] - L['top']) / s, ROW_FAIL, 'mm',
                  f'頭頂比正面照{"低" if rows[0] > L["top"] else "高"} {abs(1000 * (rows[0] - L["top"]) / s):.0f} mm'))
    out.append(_r(name, '腳底的高度', 1000 * (rows[-1] - L['floor']) / s, ROW_FAIL, 'mm',
                  f'腳底比正面照{"低" if rows[-1] > L["floor"] else "高"} {abs(1000 * (rows[-1] - L["floor"]) / s):.0f} mm'))
    c = abs(np.cos(np.radians(angle)))
    opp = FULL[(angle + 180) % 360]
    flipped = P.has(opp) and angle in FLIPS
    if c > 0.6 and (angle == 180 or not flipped):
        band = arm_band(m, L, c)
        if band is None:
            out.append(dict(photo=name, item='手臂', value=0, limit=0, unit='', level='FAIL',
                            msg='在兩條指尖直線之間找不到平伸的手臂'))
        else:
            for got, ref, word in ((band[0], L['arm_top'], '上緣'), (band[1], L['arm_bot'], '下緣')):
                d = 1000 * (got - ref) / s
                out.append(_r(name, f'手臂{word}的高度', d, ARM_ROW_FAIL, 'mm',
                              f'手臂{word}比正面照{"低" if d > 0 else "高"} {abs(d):.0f} mm'))
        want = (L['tip_r'] - L['tip_l']) * c
        d = 100 * ((cols[-1] - cols[0]) - want) / want
        out.append(_r(name, '指尖到指尖', d, SPAN_FAIL, '%',
                      f'雙手指尖的距離比兩條直線{"寬" if d > 0 else "窄"} {abs(d):.1f}%'))
    if stance and angle == 90:
        try:
            import shape_guide
            import part_compare
            # the model of the guide, where the spec puts it (the same model the front photo is made from)
            _, side, _, _ = shape_guide.model_picture(m.shape[0], FRONT_HEIGHT[0], 90.0, parts=True)
            t0 = m.shape[0] * (1 - FRONT_HEIGHT[0]) / 2; t1 = t0 + FRONT_HEIGHT[0] * m.shape[0]
            r0, r1 = int(t1 - 0.76 * (t1 - t0)), int(t1)          # below the raised arm
            md = P.drawn_mask(name)                    # against the model where its guide stands it: as drawn
            d = part_compare.edge_distance(side[r0:r1], md[r0:r1])
            if d is not None:
                d = 1000 * d / s
                out.append(_r(name, '模板的側面外形', d, STANCE_FAIL, 'mm',
                              f'肩膀以下的身體外形離模型圖（模板的站姿）平均 {d:.0f} mm：胸、背、臀、腿的前後位置和粗細要和模型一樣'))
                w = worst_band(side, md, t0, t1, s)
                if w[1]:
                    out.append(_r(name, '模板的側面外形（最差的部位）', w[0], BAND_FAIL, 'mm',
                                  f'從側面看，「{w[1]}」這一段的外形離模型圖 {w[0]:.0f} mm：胸往前多少、臀往後多少都要和模型一樣'))
        except Exception:                              # no template, no scipy: the lines alone
            pass
    if stance and angle in (90, 270) and model_only():
        # how thick she is from the side, at the chest, waist, hip, thigh and calf, against the model's own side picture,
        # in mm. Gemini avatar_001 v122, 2026-12-04: both side photos passed
        # 「模板的側面外形」 (6.0 mm on average, the worst part 7.4 of 12 mm; the right side only by its flipped outline)
        # and were 12-13 % thicker than the model at the waist and 8-9 % at the thigh. The tilted photos are drawn on
        # the model's own picture: the one seen from the side at +30 deg, 0-4 mm from the model, then cut 5.4 % of the
        # shape carved from the level photos and failed gate 1 after all 33 were drawn (3.3 % with the model's own two
        # side pictures in their place), and five rounds went into the tilted photos, which were right. An average
        # distance of the outline lets a part that is too thick on both edges through; a width does not
        try:
            import shape_guide
            mm_ = shape_guide.model_picture(m.shape[0], FRONT_HEIGHT[0], float(angle), parts=True)[1] > 0
            rm_ = np.flatnonzero(mm_.any(1))
            # in mm, not in %: from the side a calf is 11 cm deep, and 5 % of it is 3 px of a 1024 px photo
            devs = 1000 * (ct.build_widths(m) * (rows[-1] - rows[0]) - ct.build_widths(mm_) * (rm_[-1] - rm_[0])) / s
            k_ = int(np.argmax(np.abs(devs))); d = float(devs[k_]); lv = ct.BUILD_LEVELS[k_]
            out.append(_r(name, '側面的厚度（對模型）', d, SIDE_THICK_FAIL, 'mm',
                          f'從側面看，「{lv}」那一段比模型{"厚" if d > 0 else "薄"} {abs(d):.0f} mm（胸、腰、臀、大腿、小腿的前後厚度都要和模型一樣）：'
                          f'那一段的前緣和後緣都照底圖的模型畫，{"不要畫到模型的外面" if d > 0 else "要畫到模型的邊"}'))
        except Exception:
            pass
    if stance and angle in (45, 135, 225, 315):
        # one diagonal photo at a time (the user, 2026-11-30: "1 要加"). Gate 1 measures the middle of a pair, which
        # is right for the camera's aim: arms that lie a little before or behind the axis put a perfect T-pose off
        # the middle of a diagonal view, to opposite sides in opposite views (the synthetic set: -21 and +19 mm;
        # the model: +16 and -16 mm). But two pairs that say two different things pass it too: Gemini avatar_001
        # v059 had 45 deg at +48 mm and 135 deg at +10 mm, and the hull carved from them lost a hand. The model says
        # where the arms are, so each diagonal photo is held against the model seen from its angle
        try:
            import shape_guide
            key_ = (shape_guide.TEMPLATE, str(shape_guide.PLACE), shape_guide.ZERO, angle, m.shape[0])
            if key_ not in _MODEL_MID:
                mm_ = shape_guide.model_picture(m.shape[0], FRONT_HEIGHT[0], float(angle), parts=True)[1]
                mc = np.flatnonzero(mm_.any(0)); axis = shape_guide.place_cx() * m.shape[1]
                _MODEL_MID[key_] = (mc[0] + mc[-1]) / 2 - axis
            d = 1000 * (((cols[0] + cols[-1]) / 2 - L['cx']) - _MODEL_MID[key_]) / s
            out.append(_r(name, '左右的位置（對模型）', d, DIAG_CENTRE_FAIL, 'mm',
                          f'指尖到指尖的中間比模型從這個角度看的偏{"右" if d > 0 else "左"} {abs(d):.0f} mm：手臂在身體前後的位置照模型圖，'
                          '兩隻手伸得一樣長；身體中心在畫面正中央'))
        except Exception:
            pass
    if stance and angle in (90, 45, 135, 225, 315):     # the back and the right side are drawn on a flipped outline
        r_ = hair_item(name, P.drawn_mask(name), angle, s)
        if r_:
            out.append(r_)
    if stance and angle in FACE_ANGLES and angle != 0:     # drawn on the model; the front photo is kept (the model was fitted to it)
        r_ = face_item(name, P, angle, head_reference(P, angle)[1])
        if r_:
            out.append(r_)
    if stance and angle != 0 and wears_hair():      # a model without a hair (the template) has no bun to be held to
        r_ = head_model_item(name, P, angle)
        if r_:
            out.append(r_)
    if angle == 180 and P.has(FULL[0]) and P.mask(FULL[0]) is not None:
        # the back's width at the chest, waist, hip, thigh and calf against the front photo's, with the rule and the
        # limit of gate 1 (check_turnaround section 7). Until 2026-12-03 the back was measured here by its flipped
        # outline only (non-overlap, 10 %): Gemini avatar_001 v118's back passed it at 5.5 % and failed gate 1 after
        # all 33 were drawn, its chest 11 % narrower than the front's (seen from behind, her bust does not stand out at
        # the sides). The same symmetry, two rules, two answers: the stage now asks what gate 1 will ask
        try:
            wa, wb = ct.build_widths(P.mask(FULL[0])), ct.build_widths(m)
            devs = np.abs(wb / wa - 1); k_ = int(np.argmax(devs)); d = 100 * float(devs[k_])
            lv = ct.BUILD_LEVELS[k_]; way_ = '窄' if wb[k_] < wa[k_] else '寬'
            out.append(_r(name, '正面背面的寬度', d, 100 * ct.BUILD_FAIL, '%',
                          f'背面照在「{lv}」那一段比正面照{way_} {d:.0f}%：從正後方看，身體兩側的外形和正面一樣'
                          '（胸部也會從兩側凸出來），照藍色的點畫，那一段的兩側要碰到藍點'))
        except Exception:
            pass
    if angle in HEAD_MIRROR and P.has(opp) and P.image(opp) is not None:
        pm = ct.head_profile_mirror(head_reference(P, (angle + 180) % 360)[1], head_reference(P, angle)[1])
        if pm:
            d = 100 * (1 - pm[0])
            out.append(_r(name, '頭的輪廓（對正對面那一張）', d, HEAD_MIRROR_FAIL, '%',
                          f'頭和頭髮的輪廓，和 {opp} 的頭左右翻轉後不重疊的部分佔 {d:.1f}%（這一張的頭面積{"大" if pm[1] > 0 else "小"} '
                          f'{100 * abs(pm[1]):.1f}%）：這兩張是從正對面看同一顆頭，輪廓互為鏡像。只改頭：後腦勺的形狀、'
                          f'髮髻的高度和大小、瀏海和下巴的位置照 {opp}（輪廓圖上頭部那一圈點，就是它左右翻轉後的輪廓）'))
    if flipped:
        d = differ(m, P.mask(opp)[:, ::-1])
        out.append(_r(name, '翻轉的輪廓', d, FLIP_FAIL, '%',
                      f'輪廓和 {opp} 左右翻轉後不重疊的部分佔 {d:.1f}%（完美照片 0.2–0.3%）'))
    return out


_FACE_CURVE = {}


def face_curve(P, angle, L=None):
    """the outline of the model's face in the close-up of `angle`, as the guide enlarges it (head_warp): ([(side, rows,
    columns)], px per m), side +1 the right of the picture, -1 the left. The front: both jaws from the nose down to
    2 cm under the chin; a side or a diagonal: the profile (the side the nose is on) from the forehead down to 2 cm
    under the chin. None for the close-ups that do not show the face's outline or when the photo is not there"""
    if angle not in FACE_ANGLES:
        return None
    M = head_warp(P, angle)
    if M is None:
        return None
    import shape_guide
    H, W = P.image(FULL[angle]).shape[:2]
    key = (shape_guide.TEMPLATE, str(shape_guide.PLACE), shape_guide.ZERO, str(sorted(shape_guide.WEAR.items())), angle, H, W,
           None if L is None else str(sorted((k, v) for k, v in L.items() if not hasattr(v, 'shape'))), M.tobytes())
    if key not in _FACE_CURVE:
        a_, th_ = model_camera(FULL[angle])
        _, mask, lm, _ = shape_guide.model_picture(H, FRONT_HEIGHT[0], a_, th_, L=L, parts=True)
        out = None
        if lm is not None:
            mm = cv2.warpAffine((mask > 0).astype(np.float32), M, (W, H), flags=cv2.INTER_LINEAR) > 0.5   # enlarged smooth
            q = lm[:, :2] @ M[:, :2].T + M[:, 2]
            px = ct.HEAD_ZOOM * W / ct.BODY_FRAME
            top = q[1, 1] if angle == 0 else q[10, 1]
            rows = np.arange(int(np.ceil(top)), int(min(H - 1, q[152, 1] + 0.02 * px)))
            cols = np.flatnonzero(mm[int(round(q[1, 1]))])
            if len(rows) > 10 and len(cols):
                sides = (1.0, -1.0) if angle == 0 else ((1.0,) if q[1, 0] > (cols[0] + cols[-1]) / 2 else (-1.0,))
                out = ([(d, rows, row_edge(mm, rows, d)) for d in sides], px)
        _FACE_CURVE[key] = out
    return _FACE_CURVE[key]


def row_edge(m, rows, d):
    """the column of the edge of a mask on side d (+1 its right end, -1 its left) at each row; nan where it is empty"""
    out = np.full(len(rows), np.nan)
    for i, r in enumerate(rows):
        if 0 <= r < m.shape[0]:
            xs = np.flatnonzero(m[int(r)])
            if len(xs):
                out[i] = xs[-1] if d > 0 else xs[0]
    return out


def face_outline(P, angle, m, L=None, around=(0.0, 0.0), shift=None):
    """how far the face's outline in the close-up `m` (its mask) lies off the model's (face_curve), as a shape: the
    close-up's outline is moved up to FACE_SHIFT to lie best, then (90th percentile of the rows in mm, the rows the
    close-up has nothing on in %, the move in mm (right, down)). None when there is no curve for this close-up.
    around: (right, down) in mm, where the moves are centred (a close-up: where its full-body photo has the face)"""
    c = face_curve(P, angle, L)
    if c is None:
        return None
    sides, px = c
    lim = int(round((FACE_SHIFT if shift is None else shift) * px)); best = None
    cx, cy = (int(round(v / 1000 * px)) for v in around)
    for dy in range(cy - lim, cy + lim + 1):
        raw = np.concatenate([row_edge(m, rows + dy, d) - xm for d, rows, xm in sides])
        ok = np.isfinite(raw)
        if ok.sum() < 10:
            continue
        dx = float(np.clip(np.median(raw[ok]), cx - lim, cx + lim))
        v = float(np.percentile(np.abs(raw[ok] - dx), 90)) / px * 1000
        if best is None or v < best[0]:
            best = (v, 100.0 * (1 - ok.mean()), (1000 * dx / px, 1000 * dy / px))
    return best


def face_dots(im, P, angle, L=None):
    """the model's face outline (face_curve) on the guide of a close-up, as a row of small teal points. Returns their
    number"""
    import figure_garments
    c = face_curve(P, angle, L)
    if c is None:
        return 0
    n = 0; apart = max(3.0, im.shape[0] / 170)
    for d, rows, xm in c[0]:
        ok = np.isfinite(xm)
        pts = np.c_[xm[ok], rows[ok]].astype(float)
        if len(pts) < 2:
            continue
        s_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        for t in np.arange(0, s_[-1], apart):
            figure_garments.dot(im, np.interp(t, s_, pts[:, 0]), np.interp(t, s_, pts[:, 1]), TEAL); n += 1
    return n


def head_model_item(name, P, angle):
    """the head of a full-body photo, enlarged 4 times, against the model's head at the close-up's framing (model_head,
    laid on it by fit_head): the outline above the shoulders that the one does not share with the other, with the
    close-ups' limit (HEAD_FAIL). The person, 2026-12-06, decision 30 B (「模型不動：加一項檢查，讓六張全身照照模型的髮髻
    重畫」): Gemini avatar_001 v181's full-body photos at 45-315° had the image tool's own small bun, 7.0-10.2 % off the
    model's head (0° 2.3 %, 180° 2.5 %), and passed: on a full-body photo the head is a few dozen pixels, 3 mm each. The
    close-up drawn on the model's head was then measured against them and failed whatever it did (head_225deg: ears
    15.7 mm off, the base itself as much as the drawing). None when either cannot be had"""
    try:
        mh = model_head(P, angle)
        ref = head_reference(P, angle)[1]
        if mh is None or ref is None or not ref.any():
            return None
        m = cv2.cvtColor(mh, cv2.COLOR_BGR2GRAY) < 245
        if m.shape != ref.shape:
            m = cv2.resize(m.astype(np.uint8), ref.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0
        r, rm = head_rows(ref), head_rows(m)
        if r.stop <= r.start or rm.stop <= rm.start:
            return None
        dy = rm.start - r.start; dx = float(np.nonzero(m[rm])[1].mean() - np.nonzero(ref[r])[1].mean())
        M = np.float32([[1, 0, -dx], [0, 1, -dy]])
        ms = cv2.warpAffine(m.astype(np.uint8), M, m.shape[::-1], flags=cv2.INTER_NEAREST) > 0
        d = differ(ms[r], ref[r])
    except Exception:
        return None
    return _r(name, '頭對模型的頭', d, HEAD_FAIL, '%',
              f'這張的頭放大 4 倍，肩膀以上的輪廓和模型的頭不重疊的部分佔 {d:.1f}%：頭、頭髮和髮髻的外形、大小、高度照模型圖畫，'
              '髮髻不要畫小、不要貼得比模型近（頭部放大圖照模型的頭畫，再拿這張來量）')


def face_item(name, P, angle, m, L=None):
    """the item 臉的輪廓（對模型）of a photo whose head enlarged 4x is `m` (a close-up's mask, or a full-body photo's
    head_reference): its face's outline against the model's (face_outline). None when it has no face outline to
    measure. A full-body photo is held to it as well: its close-up copies its head, and a close-up drawn again on a
    full-body face that is off the model's is off it again (Gemini avatar_001 v151-v169: the right side's profile
    2 cm before the model's, the full-body photo's as well as the close-up's)"""
    try:
        around = (0.0, 0.0)
        if name.startswith('head_'):
            # a close-up copies its full-body photo's head, and is held to where that photo has the head (頭在畫面裡的
            # 左右／高度): its face's outline is compared where that photo has the face. Gemini avatar_001 v170: the
            # 315 deg full-body face 7 mm right of the model's line (it passed, at 5.7 mm loosened to 6); its close-up
            # could not both follow it within 10 mm and lie within 4 mm of the model's line, eight drawings in a row
            full = face_outline(P, angle, head_reference(P, angle)[1], L)
            if full is not None:
                around = full[2]
            # and it is drawn on the model's head fitted onto that photo's head (model_head, fit_head): where that base
            # has the face is where the drawing is asked to have it. Gemini avatar_001 v200, head_315deg: the base
            # 9.5 mm right of the model's line, the full-body photo 3.8: the base itself was 1.9 mm past the 4 mm
            base = model_head(P, angle, L)
            base = None if base is None else face_outline(P, angle, cv2.cvtColor(base, cv2.COLOR_BGR2GRAY) < 245, L, around, FACE_BASE)
            if base is not None and base[0] <= FACE_SAME:
                around = base[2]
        f = face_outline(P, angle, m, L, around)
    except Exception:
        return None
    if f is None:
        return None
    v, gone, (fx, fy) = f
    if gone > 20:
        return dict(photo=name, item='臉的輪廓（對模型）', value=round(gone, 1), limit=20, unit='%', level='FAIL',
                    msg=f'模型的臉那一帶有 {gone:.0f}% 的高度照片上沒有臉：臉要畫在模型的臉的位置')
    where = '兩邊的下顎和下巴' if angle == 0 else '側臉：額頭、鼻子、嘴、下巴'
    return _r(name, '臉的輪廓（對模型）', v, FACE_OUTLINE_FAIL, 'mm',
              f'臉的外形（{where}）離模型的那條線 {v:.0f} mm（九成的高度在這以內；整張臉先平移對齊，'
              f'{1000 * FACE_SHIFT:.0f} mm 以內的位置差不算）：臉的形狀和位置照模型'
              + ('，頭部放大圖上是青色的一排點' if name.startswith('head_') else '，頭部放大圖會照這一張畫'))


def check_head(P, angle, stance=False):
    name = f'head_{angle:03d}deg'
    ref = head_reference(P, angle)[1]
    m = P.mask(name)
    if ref is None or m is None:
        return []
    if m.shape != ref.shape:
        m = cv2.resize(m.astype(np.uint8), ref.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0
    r, rm = head_rows(ref), head_rows(m)
    if r.stop <= r.start or rm.stop <= rm.start:
        return [dict(photo=name, item='人物', value=0, limit=0, unit='', level='FAIL', msg='照片裡找不到頭（背景要白）')]
    # where the head sits in the frame, then its shape with the framing taken out: the two are different mistakes
    px = ct.HEAD_ZOOM * ref.shape[1] / ct.BODY_FRAME
    dy = rm.start - r.start
    dx = float(np.nonzero(m[rm])[1].mean() - np.nonzero(ref[r])[1].mean())
    out = [_r(name, '頭在畫面裡的高度', 1000 * dy / px, HEAD_AIM_FAIL, 'mm',
              f'頭頂比全身照放大後的位置{"低" if dy > 0 else "高"} {abs(1000 * dy / px):.0f} mm（頭頂離上緣要約 24%）'),
           _r(name, '頭在畫面裡的左右', 1000 * dx / px, HEAD_AIM_FAIL, 'mm',
              f'頭比全身照放大後的位置偏{"右" if dx > 0 else "左"} {abs(1000 * dx / px):.0f} mm')]
    M = np.float32([[1, 0, -dx], [0, 1, -dy]])
    ms = cv2.warpAffine(m.astype(np.uint8), M, m.shape[::-1], flags=cv2.INTER_NEAREST) > 0
    d = differ(ms[r], ref[r])
    out.append(_r(name, '和全身照的頭同一個輪廓', d, HEAD_FAIL, '%',
                  f'對齊位置之後，肩膀以上的輪廓和 {FULL[angle]} 的頭放大 4 倍不重疊的部分佔 {d:.1f}%'))
    f = face_item(name, P, angle, m) if stance else None       # a figure drawn on the model (stance)
    if f:
        out.append(f)
    return out


def arm_depth(top, s):
    """how far the arms lie before (+) or behind the middle of the trunk's depth in a top view, in metres: {-1 | 1 (the
    side of the picture): depth}. The middle of the arm, column by column from 0.35 to 0.65 m off the axis (the
    forearm: past the shoulder, short of the hand), against the middle of the trunk within 0.10 m of the axis"""
    m = np.asarray(top) > 0; cols = np.flatnonzero(m.any(0))
    if len(cols) < 50:
        return {}
    cx = (cols[0] + cols[-1]) / 2
    tr = np.flatnonzero(m[:, int(cx - 0.10 * s):int(cx + 0.10 * s)].any(1))
    if not len(tr):
        return {}
    trc = (tr[0] + tr[-1]) / 2; out = {}
    for side in (-1, 1):
        mids = []
        for x in np.arange(0.35, 0.65, 0.01):
            c = int(round(cx + side * x * s))
            if 0 <= c < m.shape[1]:
                r = np.flatnonzero(m[:, c])
                if len(r) and r[-1] - r[0] < 0.25 * s:               # an arm, not the body
                    mids.append((r[0] + r[-1]) / 2)
        if len(mids) >= 10:
            out[side] = float((np.mean(mids) - trc) / s)             # the front of her is toward the bottom of the picture
    return out


def check_top(P, L, hull, stance=False):
    m = P.mask('top'); out = []
    cols = np.flatnonzero(m.any(0))
    if len(cols) < 50:
        return [dict(photo='top', item='人物', value=0, limit=0, unit='', level='FAIL', msg='照片裡找不到人物（背景要白）')]
    want = L['tip_r'] - L['tip_l']
    d = 100 * ((cols[-1] - cols[0]) - want) / want
    out.append(_r('top', '指尖到指尖', d, TOP_SPAN_FAIL, '%', f'俯視圖的寬度比正面照{"寬" if d > 0 else "窄"} {abs(d):.1f}%（要一樣寬）'))
    if hull is not None:
        bound = cv2.dilate(seen(hull[0], hull[1], 0, 90.0, m.shape).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        o = 100 * (m & ~bound).sum() / max(1, m.sum())
        out.append(_r('top', '在綠線裡面', o, TOP_OUT_FAIL, '%', f'人物有 {o:.1f}% 畫到綠線外面'))
    elif model_only():                 # no green line on this guide: the model's own outline from above (its teal points)
        try:
            bound = cv2.dilate(model_seen('top', m.shape[0], None if stance else L).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
            o = 100 * (m & ~bound).sum() / max(1, m.sum())
            out.append(_r('top', '在模型的輪廓裡面', o, TOP_OUT_FAIL, '%', f'人物有 {o:.1f}% 畫到模型的輪廓（青色的點）外面'))
        except Exception:
            pass
    if stance:
        # where the arms lie before or behind the trunk is the top view's to say (the arms are rebuilt from the front
        # and the top photo, and the guides of the tilted rings take them from it), and nothing held it to the model
        # (the user, 2026-12-01: "都ok"; ChatGPT avatar_001 v100: a top view with the arms 3 cm behind the model's
        # passed, and the guides made from it stood 21 px to the side)
        try:
            import shape_guide
            mine = arm_depth(m, L['s'])
            hers = arm_depth(shape_guide.model_picture(m.shape[0], FRONT_HEIGHT[0], 0.0, 90.0, parts=True)[1], L['s'])
            both = [(1000 * (mine[k] - hers[k]), k) for k in mine if k in hers]
            if both:
                d, k = max(both, key=lambda x: abs(x[0]))
                out.append(_r('top', '手臂的前後（對模型）', d, TOP_ARM_FAIL, 'mm',
                              f'畫面{"左" if k < 0 else "右"}邊的手臂比模型{"靠前" if d > 0 else "靠後"} {abs(d):.0f} mm（從上面看，手臂在身體前後的位置照模型圖）'))
        except Exception:
            pass
    return out


_MODEL_SEEN = {}


def model_seen(name, size, L=None):
    """the model as the camera of a photo sees it, with what it wears: the mask its guide's teal points go round"""
    import shape_guide
    key = (shape_guide.TEMPLATE, str(shape_guide.PLACE), shape_guide.ZERO, str(shape_guide.WEAR), name, size, None if L is None else (L['top'], L['floor'], L['cx']))
    if key not in _MODEL_SEEN:
        a, th = model_camera(name)
        _MODEL_SEEN[key] = shape_guide.model_picture(size, FRONT_HEIGHT[0], a, th, L=L, parts=True)[1] > 0
    return _MODEL_SEEN[key]


def check_tilted(P, name, L, hull, stance=False):
    """a photo of a tilted ring against the level ring's hull seen from its own camera (the green line of its guide).
    The hull is an upper bound, fatter than the person, but its outermost points are the person's: the head top, the
    lowest point, the hand tips. A photo drawn at another angle, another distance or another height shows there, and
    in what it draws outside the line. The user, 2026-11-30: "1.7 要補檢查" (Gemini avatar_001 v041-v057: about 55 of
    77 items at gate 1 were these 16 photos, drawn in one go and measured only after the whole run).
    Perfect photos (synth, 1024): outside 0.0 %, rows <= 8 mm, width <= 0.7 %, centre <= 3 mm; Gemini v036 (drawn
    without this check): outside up to 4.9 %, rows up to 44 mm, width up to 2.0 %, centre up to 25 mm"""
    m = P.mask(name); ring, a = name.split('_')[0], int(name.split('_')[1][:3])
    rows, cols = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
    if len(rows) < 50 or len(cols) < 50:
        return [dict(photo=name, item='人物', value=0, limit=0, unit='', level='FAIL', msg='照片裡找不到人物（背景要白）')]
    whole = hull is None               # a model that wears everything (model_only): the photo is drawn on its picture alone
    try:
        h = model_seen(name, m.shape[0], None if stance else L) if whole else seen(hull[0], hull[1], a, ct.RING_TILT[ring], m.shape)
    except Exception:
        return []
    hr, hc = np.flatnonzero(h.any(1)), np.flatnonzero(h.any(0))
    if len(hr) < 50 or len(hc) < 50:
        return []
    # the hand tips are not the hull's to give: two diagonal photos a few cm off the axis in opposite ways pass gate 1
    # as a pair and carve a hand off the hull (Gemini avatar_001 v061: the green line 30-57 mm off the orange arms and
    # 5-6 % narrower at 0 and 180 deg; drawn on either, a photo failed here or at gate 1). The arms the reconstruction
    # builds from the released front photo and the top view (the orange of the guide) say where the hands are; the
    # hull says it only where the arms point at the camera and the body is the widest thing. Neither is right every
    # time (on the synthetic set the rebuilt arms sit 25 mm off at the diagonals and the hull is right), so a photo's
    # width and middle are held against the one it is nearer to: a photo that is wrong is off both
    arms = None
    if P.has('top') and not whole:      # the model has its arms: nothing is rebuilt from photos
        try:
            got = ct.rebuilt_arms(P.mask(FULL[0]), P.mask('top'))
            arms = ct.arms_seen(got[0], got[1], a, ct.RING_TILT[ring], m.shape) > 0 if got else None
        except Exception:
            arms = None
    sides = [hc]                                       # the photo is held against the one it is nearer to
    if arms is not None and arms.any():
        ac = np.flatnonzero(arms.any(0))
        if ac[-1] - ac[0] >= 0.8 * (hc[-1] - hc[0]):
            sides.append(ac)
        h = h | arms
    k = 2 * max(1, round(4 * m.shape[1] / 2048)) + 1                      # 9 px at 2048, 5 at 1024
    bound = cv2.dilate(h.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
    mm = lambda px: 1000.0 * px / L['s']
    o = 100.0 * (m & ~bound).sum() / max(1, m.sum())
    top, low = mm(rows[0] - hr[0]), mm(rows[-1] - hr[-1])
    w = min((100.0 * ((cols[-1] - cols[0]) - (x[-1] - x[0])) / (x[-1] - x[0]) for x in sides), key=abs)
    c = min((mm((cols[0] + cols[-1]) / 2 - (x[0] + x[-1]) / 2) for x in sides), key=abs)
    way = lambda v, up, down: up if v < 0 else down
    # in pixels, for the calibration (align): where the reference stands against the photo
    RAW[name] = dict(top=int(rows[0] - hr[0]), low=int(rows[-1] - hr[-1]), height=int(rows[-1] - rows[0]),
                     w=float(w), c=float(c) * L['s'] / 1000.0)
    if whole:
        # against the model, the head top and the lowest point fail only where the photo cuts the model: a head top
        # drawn below the model's, a lowest point drawn above the model's. The user, 2026-12-05: "頭頂不能被切掉，最重要的是
        # 跟輪廓圖比、跟模型比，這樣就好". Drawn past them is held by the outline item (outside the teal points). Gemini
        # avatar_001 v170: all 16 tilted photos had the head top 11-24 mm above the model's and the lowest point
        # 9-35 mm below it (its released front photo stands 2.3 % taller than the model and the AI draws every photo
        # at that size), and low20_270deg was drawn 4 times for the lowest point alone; none of the 16 cut the model
        cut_top, cut_low = max(0.0, top), max(0.0, -low)
        say_top = (f'頭頂比模型的頭頂低 {top:.0f} mm：頭頂被切掉了（要畫到青色的點的頂端：相機的俯仰角和對準的高度照底圖）' if top > 0
                   else f'頭頂比模型的頭頂高 {-top:.0f} mm（沒有切到模型；畫到青色的點外面多少看「在模型的輪廓裡面」）')
        say_low = (f'人物的最低點比模型的最低點高 {-low:.0f} mm：腳被切掉了（要畫到青色的點的最低點）' if low < 0
                   else f'人物的最低點比模型的最低點低 {low:.0f} mm（沒有切到模型；畫到青色的點外面多少看「在模型的輪廓裡面」）')
        return [_r(name, '在模型的輪廓裡面', o, TILT_OUT_FAIL, '%', f'人物有 {o:.1f}% 畫到模型的輪廓（青色的點）外面'),
                _r(name, '頭頂的高度', cut_top, TILT_ROW_FAIL, 'mm', say_top),
                _r(name, '最低點的高度', cut_low, TILT_ROW_FAIL, 'mm', say_low),
                _r(name, '寬度', w, TILT_SPAN_FAIL, '%', f'人物比模型{way(w, "窄", "寬")} {abs(w):.1f}%（最左到最右照青色的點：不要把人畫大或畫小）'),
                _r(name, '左右置中', c, TILT_CENTRE_FAIL, 'mm', f'人物的中間比模型的中間偏{way(c, "左", "右")} {abs(c):.0f} mm（左右照青色的點）')]
    return [_r(name, '在綠線裡面', o, TILT_OUT_FAIL, '%', f'人物有 {o:.1f}% 畫到綠線和橘色手臂的外面（它們是上限：整個人要在裡面）'),
            _r(name, '頭頂的高度', top, TILT_ROW_FAIL, 'mm', f'頭頂比綠線的頂端{way(top, "高", "低")} {abs(top):.0f} mm（要一樣高：相機的俯仰角和對準的高度照規格）'),
            _r(name, '最低點的高度', low, TILT_ROW_FAIL, 'mm', f'人物的最低點比綠線的最低點{way(low, "高", "低")} {abs(low):.0f} mm（要一樣高）'),
            _r(name, '寬度', w, TILT_SPAN_FAIL, '%', f'人物比底圖{way(w, "窄", "寬")} {abs(w):.1f}%（指尖到指尖照橘色的手臂，手臂朝鏡頭的角度照綠線：相機的方向和距離照規格，不要把人畫大或畫小）'),
            _r(name, '左右置中', c, TILT_CENTRE_FAIL, 'mm', f'人物的中間比底圖的中間偏{way(c, "左", "右")} {abs(c):.0f} mm（左右照橘色的手臂；身體中心在畫面正中央）')]


def _locked(photo, item, value, limit, unit, msg):
    """an item of a photo the review locks: held to its limit as written, at every coefficient of the ladder (a
    locked photo is not drawn again when the ladder comes down to 1)"""
    return dict(_r(photo, item, value, limit, unit, msg), limit=round(float(limit), 2),
                level='FAIL' if abs(value) > limit else 'PASS')


def vertical_centre(P, name, L):
    """the figure of `name` (hair and all) up or down off the frame's middle, in mm (ROUND_CENTRE_FAIL): the back and
    the sides are locked with the front photo by the review, and gate 1 reads the whole main ring against it"""
    rows = np.flatnonzero(P.mask(name).any(1))
    if not len(rows):
        return []
    H = P.mask(name).shape[0]; off = 1000 * ((rows[0] + rows[-1]) / 2 - H / 2) / L['s']
    return [_locked(name, '上下置中', off, ROUND_CENTRE_FAIL, 'mm',
               f'身體中心比畫面中心低 {off:+.0f} mm（頭頂（含頭髮）和腳底到上下邊緣要一樣遠，和正面照一樣）')]


RAW = {}                          # {tilted photo: its offsets against its reference, in px} (check_tilted)

# the program calibrates the small errors of a photo it has just been handed, before it is measured (the person,
# 2026-12-06: 「最後要用程式把細微的誤差校準回來」, after ChatGPT's whole main ring stood 20-25 mm high): moved, and for
# a tilted photo evenly scaled, onto what it is measured against. Only small errors: a larger one is drawn again.
# Never a photo that passed before as it is (others may be drawn from it), nor one released or locked
ALIGN = False                     # next_step turns it on: status() then calibrates the photos of the stage it measures
ALIGN_SHIFT_MM = 30.0             # at most this far, up, down or sideways (gate 1's FAIL of 上下對準)
ALIGN_SCALE = 0.03                # at most this much larger or smaller ...
ALIGN_TILT_V = 'mid'
ALIGN_AGREE = 0.01                # ... and only when the height and the width ask for the same scale (else it is drawn so)
ALIGNED = '#aligned'              # in the stage log: {photo: {'digest': after, 'was': before, 'dx_mm', 'dy_mm', 'scale'}}
BEFORE_ALIGN = 'photos_before_align'
ALIGNED_FILE = 'aligned.json'       # beside the photos as drawn: {photo: the calibration, 'digest' of its result}


def align_one(P, n, key, L, stance=False):
    """(scale, dx px, dy px) that puts photo `n` of stage `key` onto what it is measured against, or None: nothing to
    do, or more than ALIGN_SHIFT_MM / ALIGN_SCALE (drawn again)"""
    m = P.mask(n)
    if m is None or L is None:
        return None
    rows, cols = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
    if len(rows) < 50 or len(cols) < 50:
        return None
    H, W = m.shape; k = 1.0; dx = 0.0
    if key in ('front',) + LEVEL_KEYS:
        # the front photo: hair and all in the middle (上下置中 / gate 1 上下對準); the other level photos: where the
        # front photo stands (their head top and soles are measured against its lines)
        dy = (H / 2 if key == 'front' else (L['top'] + L['floor']) / 2) - (rows[0] + rows[-1]) / 2
        if key == 'front':
            Lf = front_lines(m)
            torso = np.flatnonzero(m[int(Lf['arm_bot'] + 0.05 * Lf['s']):int(Lf['arm_bot'] + 0.25 * Lf['s'])].any(0)) if Lf else []
            if len(torso):
                dx = W / 2 - (torso[0] + torso[-1]) / 2
    elif key == 'tilted':
        RAW.pop(n, None)
        whole = model_only(); hull = None if whole else level_hull(P)
        if hull is None and not whole:
            return None
        check_tilted(P, n, L, hull, stance)
        r = RAW.get(n)
        if not r or not r['height']:
            return None
        kh = (r['height'] - r['low'] + r['top']) / r['height']; kw = 1.0 / (1.0 + r['w'] / 100.0)
        if abs(kh - kw) <= ALIGN_AGREE and abs((kh + kw) / 2 - 1) <= ALIGN_SCALE:
            k = (kh + kw) / 2
        # the middle of the photo's figure goes to the middle of the reference's (scaled about the figure's middle)
        dy = {'mid': -((r['top'] + r['low']) / 2), 'low': -r['low'], 'none': 0.0}[ALIGN_TILT_V]; dx = -r['c']
    else:
        return None
    mm = lambda px: 1000.0 * abs(px) / L['s']
    if mm(dx) > ALIGN_SHIFT_MM or mm(dy) > ALIGN_SHIFT_MM:
        return None
    if mm(dx) < 1.0 and mm(dy) < 1.0 and abs(k - 1) < 0.002:
        return None
    cy, cx = (rows[0] + rows[-1]) / 2, (cols[0] + cols[-1]) / 2
    ny = [k * (rows[0] - cy) + cy + dy, k * (rows[-1] - cy) + cy + dy]
    nx = [k * (cols[0] - cx) + cx + dx, k * (cols[-1] - cx) + cx + dx]
    if ny[0] < 1 or nx[0] < 1 or ny[1] > H - 2 or nx[1] > W - 2:
        return None                                    # it would leave the frame: drawn again
    return k, dx, dy


def align_stage(P, key, names, log, released=(), stance=False):
    """calibrate the photos of a stage that were just handed in (ALIGN): each moved (and scaled) once, the photo as
    drawn kept in photos_before_align/. Returns the names done"""
    deps = log.get(DEPENDS) or {}; done_ = log.setdefault(ALIGNED, {}); out = []
    keys_ = [k for k, _, _ in STAGES]
    later = [x for k, _, ns_ in STAGES[keys_.index(key) + 1:] for x in ns_] if key in keys_ else []
    if any(P.has(x) for x in later):
        return out                                     # photos drawn after these were drawn from them as they are
    for n in names:
        if not P.has(n) or n in released or n in FROZEN_NOW:
            continue
        d = P.digest(n)
        if (deps.get(n) or {}).get('self') == d or (done_.get(n) or {}).get('digest') == d:
            continue                                   # passed before as it is, or calibrated already
        L = front_lines(P.mask(FULL[0])) if P.has(FULL[0]) else None
        got = align_one(P, n, key, L, stance)
        if got is None:
            continue
        k, dx, dy = got
        im = P.image(n); m = P.mask(n); H, W = m.shape
        rows, cols = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
        cy, cx = (rows[0] + rows[-1]) / 2, (cols[0] + cols[-1]) / 2
        A = np.float32([[k, 0, (1 - k) * cx + dx], [0, k, (1 - k) * cy + dy]])
        new = cv2.warpAffine(im, A, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
        kept = os.path.join(os.path.dirname(os.path.abspath(P.folder)), BEFORE_ALIGN)
        os.makedirs(kept, exist_ok=True)
        if not os.path.exists(os.path.join(kept, n + '.jpg')):
            shutil.copy2(P.path(n), os.path.join(kept, n + '.jpg'))
        cv2.imwrite(P.path(n), new, [cv2.IMWRITE_JPEG_QUALITY, 97])
        P._im.pop(n, None); P._m.pop(n, None)
        s_ = L['s'] if L else 1.0
        done_[n] = dict(digest=P.digest(n), was=d, dx_mm=round(1000 * dx / s_, 1), dy_mm=round(1000 * dy / s_, 1),
                        scale=round(float(k), 4))
        side_ = os.path.join(kept, ALIGNED_FILE); rec_ = load_json(side_) or {}
        rec_[n] = dict(done_[n]); json.dump(rec_, open(side_, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        out.append(n)
    return out


def _item(photo, item, level, msg, value=0.0, limit=0.0, unit=''):
    """an item measured by gate 1's own rule (check_turnaround), its limits as gate 1 has them: a WARN there blocks
    nothing, so it passes here"""
    return dict(photo=photo, item=item, value=round(float(value), 2), limit=round(float(limit), 2), unit=unit,
                level='FAIL' if level == 'FAIL' else 'PASS', msg=msg)


def own_items(P, n):
    """what gate 1 asked of every photo on its own (its sections 1 and 8b): the figure clear of the frame's edges, no
    shadow on the floor, a sharp outline. Measured as each photo is handed in (the person, 2026-12-06: 「第一項裡不需要的
    部分就不要，或者合併進每張圖的檢查」)"""
    out = []; im = P.image(n)
    if im is None:
        return out
    full = n in FULL.values()
    try:
        m, lab, bg = ct.segment(im)
    except Exception:
        m = None
    if full and m is not None and m.sum() > 0.02 * m.size:
        H, W = m.shape; t, b, l, r = ct.bbox(m)
        if t < 0.02 * H or b > 0.98 * H or l < 2 or r > W - 3:
            out.append(_item(n, '碰到畫面邊緣', 'FAIL', '人物碰到畫面邊緣：整個人要在畫面裡，四邊留白'))
        fig_h = b - t; band = slice(int(b - 0.06 * fig_h), min(H, int(b + 0.04 * fig_h)))
        dark = (lab[band, :, 0] < np.median(bg[band, :, 0]) - 12) & \
            ~cv2.dilate(m[band].astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
        frac = dark.sum() / max(1, dark.size)
        out.append(_item(n, '地面陰影', 'FAIL' if frac > ct.SHADOW_FAIL else 'PASS',
                         f'腳邊的地面陰影佔底部 {100 * frac:.1f}%（應 ≤ {100 * ct.SHADOW_FAIL:g}%）：背景純白，腳下沒有影子',
                         100 * frac, 100 * ct.SHADOW_FAIL, '%'))
    w = ct.outline_width(im)
    if w is not None:
        out.append(_item(n, '輪廓清晰度', 'FAIL' if w > ct.EDGE_FAIL else 'PASS',
                         f'人物邊緣過渡 {w:.1f} px（應 ≤ {ct.EDGE_PASS:g}，> {ct.EDGE_FAIL:g} 判 FAIL）：不要模糊、不要放大重取樣',
                         w, ct.EDGE_FAIL, 'px'))
    return out


ANKLE_PAIRS = {180: 0, 270: 90, 225: 45, 315: 135}   # the later-drawn of two photos 180 deg apart: the earlier one


def pair_items(P, a):
    """what gate 1 held a level photo to against one drawn before it (sections 6b and 7c): not a flipped copy of
    another photo, the ankles as wide as in the photo from straight opposite"""
    n = FULL[a]; out = []
    A = cv2.resize(P.image(n), (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32)
    for b in LEVEL_ORDER[:LEVEL_ORDER.index(a)]:
        if not P.has(FULL[b]) or P.image(FULL[b]) is None:
            continue
        B = cv2.resize(P.image(FULL[b]), (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32)
        fg = cv2.resize((P.mask(n) | P.mask(FULL[b])[:, ::-1]).astype(np.uint8), (256, 256)) > 0
        if fg.any() and np.abs(A - B[:, ::-1]).max(2)[fg].mean() < 4:
            out.append(_item(n, '翻轉複製', 'FAIL', f'這張是 {FULL[b]} 左右翻轉的複製：要真的從這個角度畫（臉、髮線、衣服的細節不對稱）'))
    b = ANKLE_PAIRS.get(a)
    if b is not None and P.has(FULL[b]) and P.mask(FULL[b]) is not None:
        x, y = ct.ankles(P.mask(FULL[b])), ct.ankles(P.mask(n))
        if a == 180:            # the front's image-left leg is her right one, on the image right from behind
            legs = (('她的右腳', x[0], y[1]), ('她的左腳', x[1], y[0]))
        else:
            legs = (('兩腳', x[2], y[2]),)
        for leg, fa, fb in legs:
            if fa and fb:
                d = 100 * abs(fb / fa - 1)
                out.append(_item(n, f'腳踝（{leg}）', 'FAIL' if d >= 100 * ct.ANKLE_FAIL else 'PASS',
                                 f'{leg}的腳踝比 {FULL[b]}（從正對面看）{"粗" if fb > fa else "細"} {d:.0f}%（應 < {100 * ct.ANKLE_FAIL:.0f}%）：'
                                 '腳踝、腳的形狀和站的位置照正對面那一張', d, 100 * ct.ANKLE_FAIL, '%'))
    return out


def head_items(P, a):
    """what gate 1 held a close-up to against the others and its full-body photo (sections 10h, 11, 11e, 11b, 11c):
    the ears where the full-body photo has them, the face's proportions those of the front close-up, the head the
    mirror of the one from straight opposite, the face turned to the angle, the face where the model has it"""
    n = f'head_{a:03d}deg'; out = []
    view = lambda name: dict(im=P.image(name), m=P.mask(name), name=name)
    heads = {b: view(f'head_{b:03d}deg') for b in ANGLES if P.has(f'head_{b:03d}deg')}
    good = {b: view(FULL[b]) for b in ANGLES if P.has(FULL[b])}
    try:
        e = ct.ear_check({a: good[a]}, {a: heads[a]}).get(a) if a in good else None
    except Exception:
        e = None
    if e:
        d = 1000 * e[0]
        out.append(_item(n, '耳朵位置', 'FAIL' if e[0] > ct.EAR_FAIL else 'PASS',
                         f'耳朵相對頭部和 {FULL[a]} 差 {d:.1f} mm（應 ≤ {1000 * ct.EAR_FAIL:g} mm）：耳朵的高度和前後位置照同角度的全身照',
                         d, 1000 * ct.EAR_FAIL, 'mm'))
    b = (a + 180) % 360
    if a >= 180 and b in heads:
        pm = ct.head_profile_mirror(heads[b]['m'], heads[a]['m'])
        if pm:
            d, lim = 100 * (1 - pm[0]), 100 * (1 - ct.PROFILE_MIRROR_FAIL)
            out.append(_item(n, '放大圖鏡像', 'FAIL' if d > lim else 'PASS',
                             f'和 head_{b:03d}deg 左右鏡像後不重合的部分 {d:.1f}%（應 ≤ {lim:.0f}%）：從正對面看是同一顆頭，'
                             '頭的大小、後腦勺、髮髻、鼻尖和下巴的高度照它', d, lim, '%'))
    if model_only():                                   # where its camera really stood (photo_angle: measured once, then written down)
        try:
            import photo_angle
            r = photo_angle.check(P, a)
        except Exception as error:                     # said, never silently: the comparisons rest on it
            print(f'{n}：相機角度量不了（{type(error).__name__}: {error}）', flush=True); r = None
        if r and r['turn'] is not None:
            d = abs(r['turn'])
            out.append(_item(n, '相機角度', 'FAIL' if d > photo_angle.MOST else 'PASS',
                             f'{photo_angle.said(a, r["turn"])}：頭朝正前方、和身體同方向，只有相機繞著轉到 {a}°',
                             d, photo_angle.MOST, '°'))
    if a in (0, 45, 315):
        def mine(rows):
            return [_item(n, lab, lvl, msg) for lvl, lab, msg in rows if lab.startswith(f'head {a}°')]
        extra = dict(head=heads)
        try:
            if a != 0 and 0 in heads:
                out += mine(ct.face_check(dict(head={b: heads[b] for b in (0, a)})))
            out += mine(ct.head_yaw_check({b: good[b] for b in (0, a) if b in good}, dict(head={b: heads[b] for b in (0, a) if b in heads})))
            # the model of this run is the one in place (ct.model_faces would set up the workspace's own again)
            ct.MODEL_FACES.clear()
            if model_only():
                for b in ((45, 315) if a != 0 else ()) + (a,):
                    pts, near = model_face(P, b)
                    if pts is not None:
                        ct.MODEL_FACES[b] = (pts, near)
            if a != 0:
                out += mine(ct.face_position_check(good, extra))
            if a in ct.MODEL_FACES:
                out += mine(ct.mouth_check(good, extra))
        except Exception:
            pass
    return out


def check_stage(P, key, stance=False):
    """[{photo, item, value, limit, unit, level, msg}] for the photos of a stage that are there: held to the model and
    the lines (_check_stage), and to what gate 1 asked of each photo on its own and against the ones before it"""
    out = _check_stage(P, key, stance)
    if any(r['item'] in ('檔案', '大小') for r in out) or not P.has(FULL[0]):
        return out
    names = [n for n in STAGES_BY_KEY[key] if P.has(n)]
    for n in names:
        out += own_items(P, n)
    if key in LEVEL_KEYS:
        out += [r for a in ANGLES if FULL[a] in names for r in pair_items(P, a)]
    if key == 'heads':
        out += [r for a in ANGLES if f'head_{a:03d}deg' in names for r in head_items(P, a)]
        # a close-up is held to the mirror of the one from straight opposite only when that one is right itself:
        # otherwise the wrong one is sent back, and this one waits for it
        bad = {r['photo'] for r in out if r['level'] == 'FAIL' and r['item'] != '放大圖鏡像'}
        out = [r for r in out if not (r['item'] == '放大圖鏡像' and r['level'] == 'FAIL'
                                      and f"head_{(int(r['photo'][5:8]) - 180) % 360:03d}deg" in bad)]
    return out


def _check_stage(P, key, stance=False):
    """[{photo, item, value, limit, unit, level, msg}] for the photos of a stage that are there"""
    unread = [n for n in STAGES_BY_KEY[key] if P.has(n) and P.image(n) is None]
    if unread:
        return [dict(photo=n, item='檔案', value=0, limit=0, unit='', level='FAIL', msg='這個檔案讀不出來（要是 JPEG 圖片）')
                for n in unread]
    if P.has(FULL[0]) and P.image(FULL[0]) is None:
        return []
    if P.has(FULL[0]):
        H0, W0 = P.image(FULL[0]).shape[:2]
        if key == 'front' and (H0 != W0 or H0 not in ct.FRAME_SIZES):
            # the size was never checked before gate 1: ChatGPT drew 33 photos at 1254, Gemini at 1024. The user,
            # 2026-11-30: the scripts take 1024 or 2048, as the photo was drawn; a photo is never rescaled
            return [dict(photo=FULL[0], item='大小', value=0, limit=0, unit='', level='FAIL',
                         msg=f'正面照是 {W0} × {H0}：規格是 {ct.FRAME_SPEC} × {ct.FRAME_SPEC}，生圖工具直接輸出的大小'
                             f'（不可以放大或縮小；{max(ct.FRAME_SIZES)} × {max(ct.FRAME_SIZES)} 也收；工具給不出來就照 next_step 求救）')]
        odd = [n for n in STAGES_BY_KEY[key] if P.has(n) and P.image(n).shape[:2] != (H0, W0)]
        if odd:                       # the lines and outlines are in the front photo's pixels: nothing else to measure
            return [dict(photo=n, item='大小', value=0, limit=0, unit='', level='FAIL',
                         msg=f'這張是 {P.image(n).shape[1]} × {P.image(n).shape[0]}，正面照是 {W0} × {H0}：每一張都要和正面照一樣大')
                    for n in odd]
    L = front_lines(P.mask(FULL[0])) if P.has(FULL[0]) else None
    if key == 'front':
        return check_front(P, stance) if P.has(FULL[0]) else []
    if L is None:
        return []
    if key in LEVEL_KEYS:
        names = dict(STAGES_BY_KEY[key])
        out = [r for a in ANGLES if FULL[a] in names and P.has(FULL[a]) for r in check_level(P, a, L, stance)]
        if key in ('back', 'sides'):                   # locked by the review with the front photo: centred as it is
            out += [r for a in ANGLES if FULL[a] in names and P.has(FULL[a]) for r in vertical_centre(P, FULL[a], L)]
        return out
    if key == 'heads':
        return [r for a in ANGLES if P.has(f'head_{a:03d}deg') for r in check_head(P, a, stance)]
    whole = model_only()               # the guides of these photos are the model's own picture: they are held to it
    if key == 'top' and P.has('top'):
        return check_top(P, L, None if whole else level_hull(P), stance)
    if key == 'tilted':
        hull = None if whole else level_hull(P)
        if hull is None and not whole:
            return []
        return [r for n in STAGES_BY_KEY[key] if P.has(n) for r in check_tilted(P, n, L, hull, stance)]
    return []


STAGES_BY_KEY = {key: {n: 1 for n in names} for key, _, names in STAGES}


# ---------------------------------------------------------------------------------------------------------------
# drawing the guides

def _canvas(shape):
    return np.full((shape[0], shape[1], 3), 255, np.uint8)


def _hline(im, row, label, colour=GREY):
    W = im.shape[1]; row = int(round(row))
    for x in range(0, W, 36):
        cv2.line(im, (x, row), (min(W - 1, x + 20), row), colour, 2)
    cv2.putText(im, label, (12, row - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, colour, 2, cv2.LINE_AA)


def _vline(im, col, label, colour=GREY):
    H = im.shape[0]; col = int(round(col))
    for y in range(0, H, 36):
        cv2.line(im, (col, y), (col, min(H - 1, y + 20)), colour, 2)
    cv2.putText(im, label, (col + 8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, colour, 2, cv2.LINE_AA)


def _outline(im, mask, colour, fill=None, thick=None):
    if fill is not None:
        im[mask] = (0.25 * im[mask] + 0.75 * np.array(fill)).astype(np.uint8)
    cnt, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(im, cnt, -1, colour, thick or max(3, im.shape[1] // 500), cv2.LINE_AA)


FACE_COLOUR = {'eye_l': (170, 60, 0), 'eye_r': (170, 60, 0), 'brow_l': (40, 110, 0), 'brow_r': (40, 110, 0),
               'nose': (0, 130, 190), 'lips': (40, 40, 200), 'oval': (150, 0, 150)}


def _dotted(im, mask, colour, fill=None):
    """an outline as a row of small points over a light fill: the flipped outline of the back view and of the right
    side. The person, 2026-12-03: 「輪廓圖應該一個一個點」; asked whether these two, still drawn as a blue line, should be
    points too: 「要」. The fill stays: it shows which side of the row of points is her"""
    import figure_garments
    if fill is not None:
        im[mask] = (0.25 * im[mask] + 0.75 * np.array(fill)).astype(np.uint8)
    figure_garments.outline_dots(im, mask, colour)


def draw_face(im, pts, parts, thick=None):
    """the lines of a face (shape_guide.face_points) on a guide image: pts (468, 2) in its pixels"""
    thick = thick or max(1, im.shape[1] // 1000)
    for name, pairs in parts.items():
        for a, b in pairs:
            cv2.line(im, tuple(np.round(pts[a] * 16).astype(int)), tuple(np.round(pts[b] * 16).astype(int)),
                     FACE_COLOUR.get(name, (90, 90, 90)), thick, cv2.LINE_AA, shift=4)


def references(name, P):
    """the photos already drawn that are handed to the image AI with the guide of `name`, nearest source first: the
    figure in them is who she is (face, hair, skin, the cut and colour of her clothes). The user, 2026-11-29: do the
    later pictures stress that the earlier ones are the reference? They named the front photo alone, in one line at
    the end. One makes two, two make four: a photo is drawn from the ones it comes from, and those are named"""
    F = FULL
    if name == F[0]:
        want = []
    elif name == F[180]:
        want = [F[0]]
    elif name == F[90]:
        want = [F[0], F[180]]
    elif name == F[270]:
        want = [F[90], F[0], F[180]]
    elif name in (F[45], F[135]):
        want = [F[0] if name == F[45] else F[180], F[90], F[180] if name == F[45] else F[0]]
    elif name in (F[225], F[315]):
        want = [F[135] if name == F[225] else F[45], F[180] if name == F[225] else F[0], F[270]]
    elif name.startswith('head_'):
        a = int(name[5:8]); want = [F[a]] + (['head_000deg'] if a else []) + [F[0]]
    elif name == 'top':
        want = [F[0], F[180], F[90], F[270]]
    else:                                              # a tilted ring: the level photo of its angle, and its third (tilted_source)
        a = int(name.split('_')[1][:3]); want = [f'head_{a:03d}deg' if name in LEVEL_COPIED else F[a]] + ([tilted_source(name)] if tilted_source(name) else [F[0]])
    out = []
    for n in want:
        if n not in out and n != name and P.has(n) and P.image(n) is not None:
            out.append(n)
    return out


def model_camera(name):
    """(angle, tilt) of the spec camera of a photo, for the model picture under its guide"""
    if name == 'top':
        return 0.0, 90.0
    if name.split('_')[0] in ct.RING_TILT:
        return float(int(name.split('_')[1][:3])), ct.RING_TILT[name.split('_')[0]]
    return float(next(a for a in ANGLES if FULL[a] == name)), 0.0


def pasted_guide(photos, name, stance=False, cache=None):
    """the pasted guide of one photo that is already drawn, for the retouch sheet: the level photos laid on the model
    and seen from this photo's camera, as its stage would hand it (make). A diagonal's guide is pasted from the front,
    the back and the two sides only (its own picture and the other diagonals' may be what is wrong); the top view's
    and a tilted photo's from all eight. (image, share of the body that carries the photos' colour) or (None, why).
    Gemini avatar_001 v093-v096, 2026-12-02: a diagonal whose top had a different back was to be redrawn from a
    sentence ("a strap down the middle"); what came back was worse and four photos failed after it"""
    try:
        import shape_guide
        P = Photos(photos)
        if not P.has(FULL[0]) or P.mask(FULL[0]) is None:
            return None, '沒有正面照'
        L = front_lines(P.mask(FULL[0]))
        if model_only():                 # no photo is laid on a model that wears everything: its own picture, with its points
            return model_guide(name, P.image(FULL[0]).shape[0], None if stance else L), 1.0
        level = name in FULL.values()
        have = [a for a in ANGLES if P.has(FULL[a]) and P.image(FULL[a]) is not None and (not level or a % 90 == 0)]
        if not L or any(a not in have for a in (0, 180)) or not {90, 270} & set(have):
            return None, '要有正面照、背面照和一張側面照才算得出來'
        arms = None
        if not level and P.has('top') and P.image('top') is not None and name != 'top':
            arms = ct.rebuilt_arms(P.mask(FULL[0]), P.mask('top'))
        pts = None if not arms else arms[0] + [0.0, (L['floor'] - L['top']) / L['s'] / 2, 0.0]
        shape = shape_guide.Shape({a: P.image(FULL[a]) for a in have}, {a: P.mask(FULL[a]) for a in have}, L, cache, arms=pts)
        a_, th_ = model_camera(name)
        under = shape_guide.model_picture(P.image(FULL[0]).shape[0], FRONT_HEIGHT[0], a_, th_, L=None if stance else L, parts=True)
        pic, _, share = shape.pasted(a_, th_, base=under[0])
        return pic, float(share)
    except Exception as error:
        return None, f'{type(error).__name__}: {error}'


def model_guide(name, size, L=None):
    """the guide of a photo drawn on a model that wears everything (model_only): the model's picture from the photo's
    camera in its own colours, the row of teal points round it, the red points of its garments' edges and the violet
    points of its hair. Nothing in it comes from a photo"""
    import shape_guide
    import figure_garments
    a_, th_ = model_camera(name)
    under = shape_guide.model_picture(size, FRONT_HEIGHT[0], a_, th_, L=L, parts=True)
    im = under[0].copy()
    figure_garments.outline_dots(im, under[1], TEAL)
    lab = shape_guide.model_picture(size, FRONT_HEIGHT[0], a_, th_, L=L, labels=True)
    worn_dots(im, lab); hair_dots(im, lab)
    return im


MAX_IMAGES = 3                   # images handed to the image AI for one photo: Gemini's tool takes three, no more
LOOK_SHEET = 'look_sheet.jpg'    # in a version's folder: the look of a figure drawn again, as pieces (look_sheet)


def look_sheet(look, out):
    """the look of a figure that is drawn again, as a sheet of pieces cut from her old front photo: the head enlarged,
    the top down to below its hem, the trousers. Gemini, 2026-11-30: handed the whole old photo (a T-pose on white, as
    the model picture is) the image AI copies it pixel for pixel (0.49 / 255 apart) and the model's build is ignored;
    cropped by hand to the face and chest, the hem was cut off and a short top came back long. So the program cuts it:
    nothing here can be laid over the model, and every edge of her clothes is in it. No text on it (it would be drawn)"""
    im = cv2.imread(look)
    if im is None:
        return None
    H, W = im.shape[:2]
    fig = im.min(2) < 236
    rows = np.flatnonzero(fig.sum(1) > 0.004 * W)
    if len(rows) < 50:
        return None
    top, floor = int(rows[0]), int(rows[-1]); h = floor - top
    trunk = np.flatnonzero(fig[top + int(0.45 * h):top + int(0.55 * h)].any(0)); cx = int((trunk[0] + trunk[-1]) / 2)
    # the head is centred on itself: her original look (the person's input, 2026-12-04) stands with the arms slanting
    # down, a hand reaches the trunk's band and pulled its centre off the head (half the face cut away)
    crown = np.flatnonzero(fig[top:top + int(0.10 * h)].any(0)); hx = int((crown[0] + crown[-1]) / 2) if len(crown) else cx

    def cut(r0, r1, half, c=None):
        c = cx if c is None else c
        y0, y1 = max(0, top + int(r0 * h)), min(H, top + int(r1 * h)); x0, x1 = max(0, c - int(half * h)), min(W, c + int(half * h))
        return im[y0:y1, x0:x1]

    def fit(piece, w, hh):
        k = min(w / piece.shape[1], hh / piece.shape[0]); p2 = cv2.resize(piece, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        box = np.full((hh, w, 3), 255, np.uint8); y, x = (hh - p2.shape[0]) // 2, (w - p2.shape[1]) // 2
        box[y:y + p2.shape[0], x:x + p2.shape[1]] = p2
        return box
    S = ct.FRAME_SPEC; half = S // 2; gap = np.full((S, 12, 3), 255, np.uint8)
    head = fit(cut(-0.02, 0.16, 0.075, hx), half, S)                     # the head and the neck, enlarged
    upper = fit(cut(0.15, 0.50, 0.17), half - 12, half)                 # the top, to below its hem and the waistband
    lower = fit(cut(0.36, 1.01, 0.17), half - 12, half)                  # the trousers, to the feet
    sheet = np.hstack([head, gap, np.vstack([upper, lower])])
    cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 93])
    return out


SHEET_FILE = 'model_views.png'   # in a guides folder: the model seen from six sides, to hand to the image AI with every guide


def retouch_second(n):
    """the second image of a photo, as when it was first drawn (make): SHEET_FILE for the front and the back photo, else
    the name of the photo it is drawn from. A retouch sheet hands the same two, then the photo to be improved (the
    person, 2026-12-05: 「重畫就是把第三張換成現有的，要改善的圖」)"""
    a = {v: k for k, v in FULL.items()}
    if n in (FULL[0], FULL[180]):
        return SHEET_FILE
    if n in a:
        return {90: FULL[0], 270: FULL[0], 45: FULL[0], 135: FULL[180], 225: FULL[180], 315: FULL[0]}.get(a[n])
    if n == 'top':
        return FULL[0]
    if n in LEVEL_COPIED:                        # the tool hands its level photo back: the close-up (decision 46 A)
        return f'head_{int(n.split("_")[1][:3]):03d}deg'
    try:                                         # a close-up or a tilted photo: the level full-body photo of its angle
        return FULL.get(int((n[5:8] if n.startswith('head_') else n.split('_')[1][:3])))
    except (ValueError, IndexError):
        return None


def retouch_third(n):
    """the third image of a photo drawn again (not the front or the back): a photo drawn before it, never the drawing to
    be improved (the person, 2026-12-06: 「重畫改成真的完全重畫，不要給上次錯誤的」: the image tool handed that drawing back
    unchanged, Gemini avatar_001 v182)"""
    a = {v: k for k, v in FULL.items()}
    if n in (FULL[0], FULL[180]):
        return None
    if n in a:
        return {90: FULL[180], 270: FULL[90], 45: FULL[90], 135: FULL[90], 225: FULL[270], 315: FULL[270]}.get(a[n])
    if n.startswith('head_'):
        return None if n == 'head_000deg' else 'head_000deg'
    if n.split('_')[0] in ('el30', 'low20') and tilted_source(n):
        return tilted_source(n)                  # as when first drawn (the person, 2026-12-06: 「只改第三張的做法」)
    return FULL[0] if retouch_second(n) != FULL[0] else None


def model_views():
    """the model from five sides, as handed with the front and the back photo (SHEET_FILE); the model loaded first"""
    import shape_guide
    return shape_guide.model_sheet(ct.FRAME_SPEC)
FAINT = 0.38                     # how much of the model picture shows under a guide's lines


def on_canvas(im, canvas):
    """a guide on the canvas of an image tool that cannot give the frame of the flow: the guide in the middle, a white
    margin around it. ChatGPT's tool gives 1254 x 1254 and nothing else; the user, 2026-11-30: its photos are not
    rescaled, the 230 px too many are cut off (photo_size.py). So what is drawn has to leave them empty"""
    if not canvas or canvas <= im.shape[0]:
        return im
    a = (canvas - im.shape[0]) // 2
    out = np.full((canvas, canvas) + im.shape[2:], 255, im.dtype)
    out[a:a + im.shape[0], a:a + im.shape[1]] = im
    return out


def faint(picture, share=FAINT):
    """the model picture washed out towards white, to lie under the lines of a guide"""
    return (255 - share * (255 - picture.astype(np.float32))).astype(np.uint8)


def side_lines(im, P, L, side):
    """on a side guide: the outlines of the garments, on the model. The user, 2026-11-29: the outline needs no head;
    find the outline of the top and of the trousers and put them with the model picture. Each garment is the part of
    the model's body between two lines that cross the side view from a height read off the front photo (at the front
    of the body) to the height read off the back photo (at its back): the neckline to the hem, the waistband to the
    hem at the ankle"""
    import shape_guide
    if not (P.has(FULL[180]) and P.image(FULL[180]) is not None):
        return
    try:
        lv = shape_guide.garment_levels(P.image(FULL[0]), P.mask(FULL[0]), P.image(FULL[180]), P.mask(FULL[180]), L)
    except Exception:
        return
    H, W = side.shape; thick = max(3, W // 400); cols = np.arange(W)

    def below(rf, rb):
        """the pixels under the line from the front of the body at row rf to its back at row rb"""
        a, b = np.flatnonzero(side[int(rf)]), np.flatnonzero(side[int(rb)])
        if not (len(a) and len(b)):
            return None
        x0, x1 = float(a[0]), float(b[-1])             # a left side photo looks to the left of the picture
        line = rf + (rb - rf) * np.clip((cols - x0) / max(x1 - x0, 1.0), 0, 1)
        return np.arange(H)[:, None] >= line[None, :]
    body = side.copy(); body[:int(L['arm_top'] - 0.5 * (L['arm_bot'] - L['arm_top']))] = False
    top, low = lv.get('上身的衣物', {}), lv.get('下身的衣物', {})
    if 'front' in top and 'back' in top:
        a, b = below(top['front'][0], top['back'][0]), below(top['front'][1], top['back'][1])
        if a is not None and b is not None:
            _outline(im, body & a & ~b, PINK, thick=thick)
    if 'front' in low and 'back' in low:
        a = below(low['front'][0], low['back'][0]); b = below(low['hem'], low['hem']) if 'hem' in low else None
        if a is not None:
            _outline(im, body & a & (~b if b is not None else True), DARK, thick=thick)


def guide_first(size=None):
    """what the very first photo is made from: the model picture, the template in its T-pose shaded like a plaster
    figure where the spec wants the figure (image, 'first'); (None, None) when the template cannot be read.
    The user, 2026-11-29: give the picture of the model itself, no extra outline; the flow is model picture ->
    front photo -> back outline -> back photo -> ... Lines drawn over it (heights, an outline, the face) said the
    same thing twice and the image AI had to turn a drawing into a person; the picture is already the figure"""
    size = size or ct.FRAME_SPEC                 # the model picture the front photo is made from: the size the SOP asks for
    try:
        import shape_guide
        return shape_guide.first_picture(size, FRONT_HEIGHT[0]), 'first'
    except Exception:
        return None, None


def guide_frame(size=None):
    """what the front photo of a figure whose model follows it is drawn in: the frame of the spec and nothing of a
    model (the user, 2026-11-30: "正面照應該不需要模型照"): where the head top and the soles are, the axis. Her build,
    her face and how she stands are hers; the model is fitted to them afterwards"""
    size = size or ct.FRAME_SPEC; im = _canvas((size, size)); top = size * (1 - FRONT_HEIGHT[0]) / 2
    _hline(im, top, 'head top'); _hline(im, top + FRONT_HEIGHT[0] * size, 'soles of the feet'); _vline(im, size / 2, 'axis')
    return im, 'frame'


def guide_level(P, angle, L):
    """(image, what it is: 'exact' with the opposite photo's flipped outline, else 'lines', the lines to say)"""
    im = _canvas(L['shape'])
    opp = FULL[(angle + 180) % 360]
    # only the back view and the right side are drawn on a flipped outline (FLIPS); the diagonals, left and right, are
    # drawn on the level photos laid on the model
    kind = 'exact' if P.has(opp) and angle in FLIPS else 'lines'
    c = np.cos(np.radians(angle))
    _hline(im, L['top'], 'head top'); _hline(im, L['floor'], 'floor'); _vline(im, L['cx'], 'axis')
    if kind == 'exact' and angle != 180:
        # the flipped outline says where the arms are: no second set of lines beside it
        _dotted(im, P.mask(opp)[:, ::-1], BLUE, fill=(245, 225, 200))
        return im, kind
    if abs(c) > 0.6:
        _hline(im, L['arm_top'], 'arm upper edge'); _hline(im, L['arm_bot'], 'arm lower edge')
        for tip in (L['tip_l'], L['tip_r']):
            _vline(im, L['cx'] + c * (tip - L['cx']), 'hand tip')
    else:
        pass                           # seen along the arms: the model picture under the lines shows the hand end at the shoulder
    if L.get('crotch') and angle in (0, 180):
        _hline(im, L['crotch'], 'crotch')
    if kind == 'exact':                 # the outline last, on top of the lines
        _dotted(im, P.mask(opp)[:, ::-1], BLUE, fill=(245, 225, 200))
    return im, kind


def guide_top(P, L, hull):
    im = _canvas(L['shape'])
    if hull is not None:
        _outline(im, seen(hull[0], hull[1], 0, 90.0, L['shape']), GREEN)
    for tip in (L['tip_l'], L['tip_r']):
        _vline(im, tip, 'hand tip')
    _vline(im, L['cx'], 'axis')
    return im, 'bound'


def guide_tilted(P, name, L, hull):
    ring, a = name.split('_')[0], int(name.split('_')[1][:3]); th = ct.RING_TILT[ring]
    im = _canvas(L['shape'])
    if hull is not None:
        _outline(im, seen(hull[0], hull[1], a, th, L['shape']), GREEN)
    if P.has('top'):
        arms = ct.rebuilt_arms(P.mask(FULL[0]), P.mask('top'))
        if arms:
            am = ct.arms_seen(arms[0], arms[1], a, th, L['shape']) > 0
            _outline(im, am, ORANGE, fill=(170, 215, 255))
    return im, 'bound'


# who is drawn, the same words in every photo's text: her order's model.person, {'zh', 'en'}: face, hair, clothes and
# expression (the person, 2026-12-07: 「所有的出圖input text 就要有一段人的描述，這個描述把它寫在模型的setting，下一個人可能沒有露
# 牙齒，就改這個」). the_model sets it; nothing here describes one figure
PERSON_PLAIN = dict(zh='照片裡的這個人；33 張照片都是同一個人、同一個表情。', en='the person in the photos given; the same person with the same expression in all 33 photos.')
PERSON = PERSON_PLAIN
SAY = {
    'curves': '衣服的輪廓用一排很小的紅點標出來（比青色的點密）。這些點是這個人物模型上固定的一組 3D 點，從正面、背面、左側面、右側面的衣服圖找出來的：衣服貼著皮膚的邊上有點，衣服外面只有背景的地方沒有點。每一張輪廓圖都是同一組點從這個角度看。衣服的邊要通過這些點。',
    'model_outline': '青色的一排小點是模型從這個角度看的輪廓：身體的外形照它。',
    'face_outline': '**青色的一排小點是模型臉的輪廓**（正面：兩邊的下顎和下巴；側面和斜角：額頭、鼻子、嘴、下巴的側影）：'
                    '臉的外形照這排點畫，會量，對不上就要重畫；五官和膚色照前面的照片。點不可以留在照片上。',
    'hair_outline': '**紫色的一排小點是模型頭髮的輪廓**（髮際線、鬢角、後頸的髮根、髮髻、頭頂的外緣），每一張都是同一頭頭髮從這個角度看：'
                    '頭髮照這一圈點畫，髮際線和髮髻的位置、大小都一樣；髮色和髮絲照前面的照片。點不可以留在照片上。',
    'worn': '**模型穿著衣服：紅色的一排小點是衣服貼著身體的邊（領口、肩帶、下襬、褲頭、褲腳），每一張都是同一件衣服從這個角度看。** '
            '衣服的款式和邊的位置照模型：邊要通過這些點，不要畫長、畫短或換款式；顏色和布料照前面的照片。點不可以留在照片上。',
    'head_mirror': '**頭部那一圈青色的點不是模型的光頭，是 `{opp}.jpg` 的頭左右翻轉後的輪廓**（頭髮和髮髻都在裡面；這兩張從正對面看同一顆頭）：'
                   '這一張的頭、頭髮、髮髻照這一圈點畫，髮髻的高度和大小要一樣（會量）。',
    'exact': '**準確的輪廓：照著畫。** 藍色的一排小點是對面那張照片左右翻轉的輪廓，人物的外形要和這排點重合（填滿淺色區域，不要超出）。'
             '虛線是正面照量到的高度：頭頂、手臂的上下緣、腳底都要落在線上。',
    'lines': '**準確的線：照著畫。** 橫的虛線是正面照量到的高度（頭頂 head top、手臂上緣／下緣、腳底 floor），每一條都要對上；'
             '直的虛線是旋轉軸（axis）與雙手指尖該到的位置（hand tip）：兩條指尖線之間的距離是準確的，左右位置假設手臂在身體正中間的平面上，整體差 1–2 cm 沒關係。側面照的手臂正對鏡頭，只看得到手掌的端面在肩膀上（像模型圖那樣），不要畫出往前或往後伸的前臂。線只定高度與指尖，身體的寬度照這個人物畫。',
    'lines_side': '**準確的線：照著畫。** 橫的虛線是正面照量到的高度：頭頂（head top）和腳底（floor），兩條都要對上；'
                  '直的虛線是旋轉軸（axis）。側面照的手臂正對鏡頭，只看得到手掌的端面在肩膀上（像模型圖那樣），'
                  '不要畫出往前或往後伸的前臂。線只定高度：身體的前後位置和粗細照模型。',
    'head': '**底圖：只補細節。** 這張是同一個角度的全身照，頭的部分放大 4 倍（所以模糊）。用它當底圖／參考圖（image-to-image），'
            '畫成清楚的頭部放大圖：頭的外形、髮型的輪廓、眼睛鼻子嘴巴耳朵的位置都不要動，只把細節畫清楚。背景白色。'
            '**它只是放大，不是另一種照片**：同一個人、同一個光線、同一種寫實的程度，和全身照一模一樣，只是頭佔滿畫面。'
            '對生圖 AI 不要說「特寫」「close-up」「portrait」「人像照」：這些字會帶來柔焦、妝感、棚拍人像的畫風；'
            '要說的是「把這張全身照的頭放大 4 倍，畫清楚，其他都不變」。',
    'garment': '**衣服的邊線：照著畫。** 粉紅線是上衣的邊（領口、肩帶、下襬），深灰線是褲頭和兩腳的褲腳。它們是把正面照和背面照的衣服'
               '貼到這個人物的身體形狀上、再從這張照片的角度看到的位置：衣服的邊要落在線上（差 1 cm 以內）。'
               '正面照和背面照看不到的身體兩側，用已經畫好的側面照補上，所以下襬和褲頭是繞一整圈的；褲腳是照正面照的高度繞腳踝一圈。'
               '線蓋住約 {cover}% 的人物，剩下沒有線的地方（主要是手臂下面那一小段）照這個人物的衣服接著畫，'
               '要和有線的地方連得起來。',
    'body': '**身體的形狀（接近，差約 1 cm）：** 青色線是把人體模板貼合到已經畫好的水平照片後，從這個角度看到的身體外形（肩膀以下）。'
            '它比綠線準：人物的身體大致落在青色線上。頭和頭髮沒有青色線：照淡灰色的模型和前面的照片畫。',
    'frame': '**規格的框：正面照畫在這三條線上，沒有模型。** 這個人物的模型是照正面照配合出來的，所以這一張**先畫漂亮**：'
             '臉、身材、髮型、衣服都照這個人物（有長相表就照長相表）。要守的只有規格：T 字姿勢（雙臂向兩側水平伸直、兩腿伸直略分開）、'
             '正面平視、正交投影、白色背景、沒有方向性的光、赤腳；頭頂在上面那條線、腳底在下面那條線、身體的中線在直線上。線不要畫進照片。'
             '**畫完會量**：人物的高度、上下左右置中、手臂水平。Claude 複核（漂不漂亮、像不像）放行之後，程式照這一張調模型的身體和臉；'
             '**配合好之後，這張正面照和模型都不可以再改**，之後的 32 張都照它們畫。',
    'canvas': '**這張底圖是 {c} × {c}，照片的範圍是中間的 {f} × {f}：外圍四邊各 {m} px 是留白。** 你的生圖工具只出 {c} × {c}，'
              '所以底圖已經放在 {c} 的畫布正中間。畫的時候人物的位置和大小**完全照底圖**，外圍那一圈保持白色、不要把人物畫大去填滿畫面；'
              '畫好後程式會把外圍裁掉（不縮放），留下中間的 {f} × {f}。人物畫到外圍的部分會被裁掉。',
    'first': '**模型圖：直接拿它生成正面照。** 這張是人體模型（灰色、沒有頭髮、沒有衣服）的 T 字姿勢，已經放在規格要的位置。'
             '把它當底圖（image-to-image）交給生圖 AI，畫成這個人物的正面照：**模型的姿勢、身材、手和腳的位置、'
             '臉上眼睛眉毛鼻子嘴巴下巴的位置都不要動**，只把它變成真人：加上膚色、五官的樣子、髮型、衣服。'
             '頭髮畫在模型的頭外面（模型是光頭，所以畫好之後頭頂會比模型高一點，這是對的；不要把臉往下移）。背景白色，'
             '照片上不能留下灰色的模型。**身材每個部位都照模型**：胸、腰、臀、腿的粗細和模型一樣（胸部的大小也是：不要畫得比模型大或小）。'
             '**畫完會量**：脖子以下的外形離模型平均超過 8 mm、任何一個部位（胸、腰、臀、大腿、小腿）超過 12 mm、兩條腿的中線超過 10 mm、'
             '或五官的位置超過 9 mm，就要重畫。之後的 32 張都照這一張。',
    'model': '**淡灰色的人像是模型圖：照它畫。** 它是人體模型從這張照片的角度看到的樣子（沒有頭髮、沒有衣服）。'
             '這個人物的身體、手腳的位置、身材、臉的方向都和它一樣；圖上有顏色的線是從已經畫好的照片算出來的準確位置（衣服的邊、輪廓）。'
             '頭髮畫在模型的頭外面。交出去的照片上不能留下灰色的模型和任何線。',
    'stance': '**側面：身體照模型（會量），衣服照輪廓。** 正面照和背面照看不出這個人多厚、怎麼站，所以側面用模型的側面當定義：'
              '胸、背、腰、臀、腿的前後位置和粗細照淡灰色的模型（肩膀以下的外形離模型平均超過 8 mm 就要重畫）。'
              '平舉的手臂正對鏡頭：只看得到手掌的端面在肩膀上，就像模型那樣，不要畫出前臂。'
              '粉紅色那一圈是上衣、深灰色那一圈是褲子：它們的上緣和下緣是正面照與背面照量到的高度，'
              '衣服的邊要落在這些線上（上衣的肩帶和袖口這張圖沒有畫出來，照正面照與背面照的樣子接上）。',
    'whole': '**底圖是模型從這張照片的相機看到的樣子：照它畫。** 底圖上沒有照片：它是人體模型，戴著它的頭髮、穿著它的上衣和褲子'
             '（有顏色的三塊），皮膚和臉是灰色。人物的位置、大小、手臂和腿的方向、身體每個部位的粗細、頭髮的外形、衣服的邊都照底圖；'
             '**不要畫大、不要移動、不要換姿勢**；手臂照底圖的長度（斜著看比正面照短）。'
             '臉、膚色、髮色和髮絲、衣服的顏色和布料照一起交給你的照片：畫成同一個人。成品上不可以留下灰色、任何點或模型的表面。',
    # the words for the image tool itself, as the pasted guides had them (the user, 2026-12-01: "要用描述的")
    'whole_prompt': '**把下面這一段原文交給生圖工具（中文或英文擇一，一字不改；可以再加你自己的話，不可以少）：**\n\n'
                    '```text\n'
                    '這張底圖不是照片，是一個人體模型從這個角度看的樣子。請把它畫成一張真人的照片：同樣的位置、同樣的大小、同樣的姿勢、同一個相機角度。\n'
                    '- 在底圖上原地畫：底圖四周的留白要留著，手臂照底圖的長度（斜著看的手臂比正面照短），不要畫成正面照那麼寬。\n'
                    '- 灰色的皮膚和臉是沒有上色的地方：換成一起交給你的照片裡這個人的臉和膚色。臉的位置、大小、朝向照灰色的頭。\n'
                    '- 有顏色的三塊是頭髮、上衣、褲子：外形和邊的位置照底圖，顏色、髮絲和布料照一起交給你的照片。\n'
                    '- 人物的外輪廓要和底圖上的模型一模一樣：身體（胸、背、臀、腿、腳）和頭髮都貼著模型的邊畫；不可以畫在模型的裡面（畫扁、畫瘦），也不可以畫到模型的外面（畫胖、畫大）。胸和臀的形狀照底圖，不照一起交給你的照片。\n'
                    '- 成品上不可以留下任何灰色或模型的表面。\n'
                    '- 光線照底圖（模型圖）的光：從四周每個方向均勻地照、固定在人身上、不跟著相機轉；左右一樣亮，沒有高光、沒有投下來的影子，只有凹進去的地方（下巴下面、腋下）稍微暗一點。亮度和膚色照一起交給你的照片，不要畫暗、不要畫亮。\n'
                    '- 不要加任何配件：沒有耳機、耳環、項鍊、手錶、髮飾。\n'
                    '- 背景純白。\n'
                    '```\n\n'
                    '```text\n'
                    'This base image is not a photo: it is a body model seen from this camera. Turn it into a photo of a real person, '
                    'in the same place, at the same size, in the same pose, from the same camera angle.\n'
                    '- Draw in place: keep the white margins of the base image; the arms are as long as in the base image '
                    '(arms seen at an angle are shorter than in the front photo).\n'
                    '- The grey skin and face are not coloured yet: replace them with the face and skin of the person in the photos given with it. '
                    'The face keeps the place, size and direction of the grey head.\n'
                    '- The three coloured areas are the hair, the top and the trousers: keep their shape and their edges where the base image has them; '
                    'take their colour, the strands of hair and the fabric from the photos given with it.\n'
                    '- The outline of the person must be exactly the model\'s in the base image: the body (chest, back, hips, legs, feet) '
                    'and the hair right on the model\'s edges; never inside them (flatter, thinner) and never outside them (fatter, larger). '
                    'The shape of the chest and the hips is the base image\'s, not that of the photos given with it.\n'
                    '- No grey and no model surface may remain.\n'
                    '- Light as in the base image (the model picture): even soft light from every direction, fixed to the person, not following '
                    'the camera; both sides equally bright, no highlights, no cast shadows, only recesses (under the chin, the armpits) a little darker. '
                    'Brightness and skin colour as in the photos given with it; not darker, not brighter.\n'
                    '- No accessories: no earphones, earrings, necklace, watch or hair ornaments.\n'
                    '- Pure white background.\n'
                    '```',
    'pasted': '**底圖是這個人從這個角度看的樣子：照它畫。** 程式把已經畫好的水平全身照貼到模型上，再從這張照片的相機看過去。'
              '人物的位置、大小、手臂和腿的方向、衣服的邊都照底圖；**不要畫大、不要移動、不要換姿勢**。'
              '**頭（脖子以上）在底圖上是灰色的模型**：臉、頭髮照一起交給你的那張照片畫，位置和大小照灰色的頭，頭髮長在頭的外面。'
              '**身體上還是灰色或有雜紋的地方，是那幾張照片都看不到的**（手臂的上緣、肩膀上面、腳背、遠的那條腿的內側）：照旁邊的膚色或衣服補上。'
              '底圖的顏色交界有接縫、有點糊，畫成乾淨的照片；灰色不可以留在照片上。',
    # the user, 2026-12-01: "要用描述的：生圖工具不要把接縫和灰色" (told in words, to the image tool itself)
    'pasted_prompt': '**把下面這一段原文交給生圖工具（中文或英文擇一，一字不改；可以再加你自己的話，不可以少）：**\n\n'
                     '```text\n'
                     '這張底圖不是照片，是把幾張照片投影到人體模型上算出來的草圖。請把它重畫成一張乾淨的照片：同一個人、同樣的位置、同樣的大小、同樣的姿勢。\n'
                     '- 在底圖上原地重畫：底圖兩邊的留白要留著，手臂照底圖的長度（斜著看的手臂比正面照短），不要畫成正面照那麼寬。\n'
                     '- 灰色的頭是沒有資料的地方：換成一起交給你的照片裡這個人的臉和頭髮，大小和位置照灰色的頭。\n'
                     '- 身體上的灰色塊（手臂上緣、肩膀上面、腳背、腿的內側）也是沒有資料的地方：照旁邊的膚色或衣服補上。\n'
                     '- 顏色交界的接縫、條紋、鋸齒、雜點都是計算留下的，不是衣服或皮膚的一部分：全部去掉。\n'
                     '- 成品上不可以留下任何灰色、接縫或模型的表面。\n'
                     '- 亮度和顏色照底圖上有照片顏色的地方：不要畫暗、不要畫亮、不要加陰影或新的光。\n'
                     '- 不要加任何配件：沒有耳機、耳環、項鍊、手錶、髮飾。\n'
                     '```\n\n'
                     '```text\n'
                     'This base image is not a photograph. It is a rough projection of several photos onto a body model. '
                     'Redraw it as one clean photograph of the same person in exactly the same position, size and pose.\n'
                     '- Redraw in place on the base image: keep its empty margins on both sides and the arms as long as the base image shows them (seen at an angle they are shorter than in the front photo); do not widen her to the front photo.\n'
                     '- The grey head has no data: replace it with her face and hair from the reference photo, at the size and place of the grey head.\n'
                     '- Grey patches on the body (tops of the arms, shoulders, insteps, inner legs) have no data: fill them with the skin or clothing around them.\n'
                     '- Seams, streaks, jagged colour borders and speckles are artefacts of the projection, not part of her skin or clothes: remove them all.\n'
                     '- No grey, no seam and no model surface may remain in the result.\n'
                     '- Keep the brightness and colours of the photo-coloured parts of the base image: do not darken, brighten, or add shadows or new light.\n'
                     '- Do not add any accessory: no earbuds, earrings, necklace, watch or hair ornament.\n'
                     '```',
    # the user, 2026-12-01 ("白色耳機 原圖有嗎？"): none in the front photo; ChatGPT's tool put a white earbud in the left ear
    # of eight photos (v106: three level photos, four head close-ups, one low photo). Only the pasted guides said so
    # the scene, 2026-12-02 (the user: "所以要把人，光，相機，位置都交代清楚", "是不是光要弱一點，看的清楚？"): the image tool
    # sees one photo's instructions at a time and does not know the 33 are one shoot, so it set up its own light for
    # each (Gemini avatar_001: the light followed the camera, 13 / 255 between neighbours all the way round). One
    # sentence about the light (1.7.3) said what the light is not; this says where everything is and what moves.
    # {camera}: this photo's camera, from scene_words
    'plain': '**場景（把這一段也交給生圖工具，一字不改）：**\n\n'
             '這是同一個攝影棚裡拍的 33 張照片中的一張。棚裡的東西都不動，只有相機換位置：\n\n'
             '1. 人：{person}站在棚正中央的轉軸上，T 字站姿（雙臂向兩側平舉），整組照片都不動。\n'
             '2. 光：棚的四面、上方和地面都是固定不動的柔光，從每個方向均勻地照。沒有哪一邊比較亮，沒有高光，沒有投下來的影子；'
             '只有凹進去的地方（下巴下面、腋下、衣服的皺褶）自然地稍微暗一點。同一塊皮膚、同一件衣服，從哪個方向拍亮度都一樣。'
             '畫面裡看不到燈。\n'
             '3. 亮度：{bright}\n'
             '4. 相機：在離人固定距離的圓上繞著人走，遠到沒有透視變形（正交投影）。動的只有相機，光不跟著相機轉。\n'
             '5. 這一張：{camera}\n'
             '6. 不要加任何配件：沒有耳機、耳環、項鍊、手錶、髮飾；耳朵上什麼都沒有。\n\n'
             '（One of 33 photos of the same studio shoot. Nothing in the studio moves except the camera. The person: {person_en} The person stands '
             'still in a T-pose on the turntable axis at the centre. The studio walls, ceiling and floor are fixed soft '
             'lights, lighting evenly from every direction: no side brighter than the other, no highlights, no cast '
             'shadows, only recesses (under the chin, armpits, folds) naturally a little darker; the same skin and '
             'clothing brightness from every direction; no lamp in the picture. Brightness: {bright_en} The camera '
             'circles the person at a fixed distance, orthographic, no perspective; the light does not follow the '
             'camera. This photo: {camera_en} Do not add any accessory: no earbuds, earrings, necklace, watch or hair '
             'ornament; nothing on the ears.）',
    # the brightness as numbers (the user, 2026-12-02: "亮度要定義！"): "medium, soft" is not a definition. The front
    # photo has nothing to be compared with, so it is told the ends of the scale and the two halves; every later photo
    # is told the front photo is the measure, by the number the program checks it with (gate1.BALANCE_FAIL, 25 / 255)
    'bright_first': ('背景是純白（255）。人身上不過曝也不死黑：最亮的地方（皮膚、淺色衣服）不到純白，大約 240 以下；'
                     '皮膚和淺色衣服最暗的凹處不低於 60。畫面左半和右半的人，平均亮度差不超過 5%。',
                     'the background is pure white (255). No overexposure and no crushed blacks on the person: the brightest '
                     'skin and light clothing stay below about 240, the darkest recess of skin or light clothing not below 60. '
                     'The left and right halves of the figure differ by no more than 5% in mean brightness.'),
    'bright_next': ('以正面照為準：背景是純白（255）；同一塊皮膚、同一件衣服、同一處頭髮，亮度和正面照上的一樣，'
                    '差不超過 10%（0–255 的刻度上 25）。畫面左半和右半的人，同樣的材質一樣亮。',
                    'the front photo is the measure: pure white background (255); the same skin, the same clothing and the '
                    'same hair as bright as in the front photo, within 10% (25 on the 0-255 scale). The same material equally '
                    'bright in the left and right halves of the figure.'),
    # the light, 2026-12-02 (the user: "這個有講嗎？畫圖的指令有嗎？"): the spec has had it since 2026-11 (docs/Workflow-and-
    # Validation.md, with the words for the image tool); guides.md, the one thing an executor hands on, said "no
    # directional light" for the front photo only. Gemini avatar_001: in every level photo the same side of the picture
    # is the brighter one, 13 / 255 between neighbours all the way round (check_turnaround 光線跟著相機轉)
    'pasted_seen': '（這張底圖是 {n} 張水平全身照貼出來的：脖子以下有 {seen}% 有它們的顏色，其餘是灰色的模型。）',
    'bound': '**輪廓的上限：不要照著填。** 綠線是水平那一圈照片雕出來的外殼，從這個角度看到的樣子：人物要在綠線裡面，'
             '而且比綠線瘦（外殼比真的人胖，手臂尤其是；照著綠線填滿，手臂會變成扁平的厚板）。'
             '橘色（俯角、仰角才有）：手臂要在的位置，由正面照定高度、俯視圖定前後。',
}


SIDE_WORD = {0: ('正前方', 'directly in front of'), 45: ('左前方（她的左手那一側）', 'front left of (her left-hand side)'),
             90: ('正左方（她的左手那一側）', 'directly left of (her left-hand side)'), 135: ('左後方', 'back left of'),
             180: ('正後方', 'directly behind'), 225: ('右後方', 'back right of'),
             270: ('正右方（她的右手那一側）', 'directly right of (her right-hand side)'), 315: ('右前方（她的右手那一側）', 'front right of (her right-hand side)')}


TOOL_DONT = ('不要：不要加任何配件（耳機、耳環、項鍊、手錶、髮飾）；不要畫第一張沒有的髮髻或辮子（頭頂不要多一個髮髻）；不要加陰影、高光或有方向的光；不要把標記、點、線或灰色留在照片上；'
             '不要改變底圖上人物的位置、大小和姿勢；不要柔焦、不要棚拍的打光。背景純白。')
TOOL_DONT_EN = ('Do not: add any accessory (earbuds, earrings, necklace, watch, hair ornament); draw any bun or braid the first image does not have (exactly two buns, one on each side); add shadows, highlights or light from '
                'one side; leave marks, points, lines or grey in the photo; change the place, size or pose of the person on the base '
                'image; soften the focus or light it like a studio portrait. Pure white background.')
# what a check found, said as how to draw it (the person, 2026-12-05: the words for the image tool tell it the scene and
# how to use each image; a check's advice was written for the executor: "these two photos differ, draw one again")
FIX_WORDS = [
    (('沒有重畫',), '照底圖重新畫一張新的照片，不要交回之前的那一張。',
     'Draw a new picture from the base image; do not hand back the earlier one.'),
    (('相鄰一致', '放大圖亮度', '曝光', '亮度'),
     '光和亮度照場景第 2、3 條：從四周每個方向均勻地照，臉的左右一樣亮，臉頰、下巴、耳後、脖子沒有影子也沒有反光；膚色和亮度和正面的照片一樣。',
     'Light and brightness as items 2 and 3 of the scene: even from every direction, both halves of the face equally bright, '
     'no shadow and no shine on the cheeks, the jaw, behind the ears or on the neck; skin and brightness as in the frontal photo.'),
    (('放大倍率', '大小一致', '頭在畫面裡', '頭部高度'), '頭的大小和位置照底圖：不要畫大、不要畫小、不要移動。',
     'The size and place of the head as in the base image: not larger, not smaller, not moved.'),
    (('耳朵',), '耳朵的位置和大小照底圖。', 'The place and size of the ears as in the base image.'),
    (('五官', '臉部位置', '臉的輪廓', '臉的位置'), '臉的位置、大小和朝向照底圖；眼睛、鼻子、嘴巴、下巴的位置照底圖。',
     'The place, size and direction of the face as in the base image; the eyes, nose, mouth and chin where the base image has them.'),
    # not a bare 鏡像: the cause of an ankle pair (diagnose.py) says 「鏡像的兩張」 too, and an ankle fail was handed a line
    # on the bun (Gemini avatar_001 v181 06_225deg_back_right: what it was to mend was the ankles). Nor the photo opposite:
    # the lines are the base image's alone (the person, 2026-12-06: 「Text input 要嚴格要求 模型圖 線條要100%match」)
    (('頭對模型的頭', '和模型的頭不重疊', '頭部放大圖鏡像', '頭的輪廓（對正對面'), '頭和頭髮的外形照底圖，髮髻的高度和大小照底圖。',
     'The outline of the head and hair as in the base image; the height and size of the bun as in the base image.'),
    (('腳踝', '腳底', '腳的位置', '腳形'), '腳和腳踝照底圖畫：兩隻腳踝的寬度、兩腳站開的距離、腳的方向和腳底的高度都照底圖。',
     'Feet and ankles as in the base image: the width of both ankles, how far apart the feet stand, which way they point and '
     'the height of the soles.'),
    (('置中', '旋轉軸', '左右的位置'), '人物的身體中心在畫面正中央，位置照底圖，不要往左或往右移。',
     'The middle of the body at the middle of the frame, where the base image has it; not moved left or right.'),
    (('頭髮',), '頭髮的外形照底圖上模型的頭髮。', "The outline of the hair as the model's hair in the base image."),
    (('臉的外形', '側臉'),
     '整個人和頭的位置照底圖，不要往前或往後移；側臉照底圖上模型的臉畫：額頭、鼻子、嘴唇、下巴的位置和形狀都照模型，髮髻的大小和位置照模型；'
     '頭不要往上仰、不要往下低，不要往前伸或往後縮，臉朝的方向照底圖：臉轉向鏡頭的程度和模型一樣，不要多轉過來'
     '（正側面 90°、270° 是純側面：只看得到一隻眼睛，鼻子和嘴唇就在臉的輪廓上）。',
     'The whole person and the head where the base image has them, not moved forward or back; the side of the face as the '
     "model's face in the base image: forehead, nose, lips and chin where and as the model has them, the bun as large and "
     'where the model has it; the head not tilted up or down, not pushed forward or back, facing the way the base image faces: '
     "turned towards the camera exactly as much as the model's head, no more (at 90° and 270° a pure profile: one eye only, "
     'the nose and the lips on the outline of the face).'),
    (('翻轉的輪廓', '左右翻轉'),
     '人物的外形照底圖：和另一側的照片左右翻轉後要重合（身體的前後厚度、手臂和腳的位置都一樣），不要把另一側的照片翻過來照抄。',
     'The shape of the person as in the base image: flipped left to right it lies on the photo from the other side (the same '
     'depth of the body, the same arms and feet); do not copy the other photo flipped.'),
    (('外殼切割', '在模型的輪廓裡面', '在綠線裡面', '外形', '厚度', '寬度', '胸'),
     '人物的外輪廓貼著底圖上模型的邊畫：胸、背、臀、腿、手臂不可以畫在模型的裡面（畫扁、畫瘦），也不可以畫到模型的外面（畫胖、畫大）。',
     "The outline of the person right on the model's edges in the base image: chest, back, hips, legs and arms never inside "
     'the model (flatter, thinner) and never outside it (fatter, larger).'),
    (('手臂', '指尖'), '手臂的方向、長度和指尖的位置照底圖。',
     'Which way the arms point, how long they are and where the fingertips are, as in the base image.'),
    (('頭頂', '最低點', '高度'), '頭頂和腳底的高度照底圖。', 'The height of the head top and the soles as in the base image.'),
]
AGAIN_EN = ('The last drawing did not follow the base image and is not given to you: draw this photo anew from the '
            'images below; what the last drawing got wrong is under "What to fix".')
FIX_DEFAULT = ('人物的外形、位置和大小照底圖畫。', 'The shape, place and size of the person as in the base image.')
# the images handed with a photo, said in English: (a piece of the Chinese words, the English words), the first that
# fits; the Chinese stays in the translation for the person
IMPROVE_USE = ('要改善的圖：上一次畫的這一張，現在的樣子：這個人的臉、膚色、髮色和髮絲、衣服的顏色和布料照它（同一個人），'
               '頭和臉轉的角度、頭髮、髮髻、身體和衣服的形狀不照它，照底圖；它錯的地方照下面「要修的」改；它的光不要照，光照場景第 2 條')
USES_EN = [
    ('要改善的圖：上一次畫的這一張', "the photo to improve: the last drawing of this photo, as it is now: this person's face, skin, hair "
     'colour and strands, the colour and fabric of the clothes as in it (the same person); not the turn of its head and face, '
     'nor the shape of its hair, bun, body or clothes: those follow the base image; mend what it got wrong as said under "What to fix"; do not take its light: the light is '
     "the scene's"),
    ('同角度的水平全身照（最接近的、之前畫好的圖）', 'the level full-body photo of the same angle (the nearest drawing made before): '
     "this person, the skin, hair colour, the colour and fabric of the clothes as in it; it is taken level: not its camera tilt, "
     'framing or size, those follow the base image; do not hand this photo back'),
    ('同角度的頭部放大圖（之前畫好的）', "the close-up of the head from the same angle (drawn before): only this person's face, skin, "
     'hair colour and strands as in it; it is an enlarged head: not its framing, size or camera; the whole body follows the base image'),
    ('旁邊角度（左後）的頭部放大圖', 'the close-up of her head from the back left (drawn before): the same person, the bun, hair colour '
     'and strands as in it, the bun as large and as full as here; the angle as in the base image: seen from straight behind, the bun '
     'faces the camera and is as wide as in the base image'),
    ('同角度的全身照（最接近的、之前畫好的圖）', 'the full-body photo of the same angle (the nearest drawing made before): '
     "this person's face, skin, hair colour and strands at this angle as in it; it is a full-body photo: not its framing or "
     'size, those follow the base image (draw the head only)'),
    ('同一個俯仰角、最接近的角度', 'a photo from the same tilt, the nearest angle already drawn: how she looks from this height, the skin, '
     'the colour and fabric of the clothes as in it; not its turn, place or size: those follow the base image'),
    ('原圖：這個人原本的樣子', "this person's original picture (the input she was made from): face, expression, skin, hair colour, the "
     'colour and fabric of the clothes as in it; the pose, angle, build, hair style and the cut of the clothes as in the base image, not as in it'),
    ('模型的頭，同一個角度、和這張放大圖完全一樣的框', "the model's head from the same angle, in exactly this picture's frame, drawn at 4 times the "
     'resolution: the size, place and direction of the head, the shape of the face and chin, the ears, the hair style and the bun '
     "all as in it; draw on it in place, replacing the grey skin and face with this person's face and skin"),
    ('最接近的、之前畫好的圖：同角度的全身照', 'the nearest drawing made before: the full-body photo of the same angle with its head '
     "enlarged 4 times (so it is blurred): this person's face, skin, hair colour and strands at this angle as in it; the size and "
     'shape of the head as in the base image, not as in it'),
    ('模型的頭', "the model's head, from the same angle at the same size: the outline of the head, the shape of the face "
     'and chin, the ears, the hair style and the bun as in it; it is a grey model: not its skin, the look of its features or its light'),
    ('只有規格的線', 'only the lines of the spec (head top, floor, middle line); the person stands on them'),
    ('已經畫好的水平照貼到模型上', 'the level photos already drawn, laid on the model and seen from this angle; draw on it'),
    ('模型（戴著頭髮、穿著衣服）從這張照片的相機', "the model, wearing its hair and clothes, as this photo's camera sees it: place, size, "
     'pose, the hair and the edges of the clothes as in it'),
    # ChatGPT avatar_001 v160, 2026-12-06: five front photos, each with a fringe the model does not have, the first one
    # larger than the model and off its place: "make the front photo from it" never said to draw on it in place
    ('頭髮照它：沒有瀏海', 'the model picture: draw the front photo on it in place: the outline of the person, her place, size, '
     'pose and build, and where the features are, all as in it; her hair as in it: drawn back, with the two round buns '
     'exactly where the model has them, and a short side-swept fringe lying flat on the forehead inside its outline'),
    ('直接拿它生成正面照：在它上面原地畫', 'the model picture: draw the front photo on it in place: the outline of the person, her '
     'place, size, pose and build, and where the features are, all as in it'),
    ('直接拿它生成正面照', 'the model picture: make the front photo from it (pose, build and where the features are as in it)'),
    ('同角度全身照的頭放大 4 倍', 'the full-body photo of the same angle with its head enlarged 4 times: only make the details sharp'),
    ('底圖：模型圖，這個人物的模型從這張照片的相機看到的樣子', "the model picture: this figure's model as this photo's camera sees it; "
     'the shape of the body, its place, size and pose, the hair and the edges of the clothes all as in it'),
    ('身體照它的模型', 'the model the body follows; its place as its lines'),
    # the look sheet as it is handed now: her hair style and the cut of her clothes are the model's (the English said
    # "hair style ... as in it", the Chinese 「髮型…不要照它」)
    ('髮型、衣服的款式、身材、姿勢、頭的大小、五官的位置不要照它', 'a look sheet: this person as she was, cut in three (the enlarged '
     'head, the top, the trousers). Face, expression, brows, hair colour, skin, the colour and fabric of the clothes as in it; '
     'not her hair style, the cut of her clothes, her build, pose, head size or where the features are: those follow the model '
     "picture (the model's hair and clothes are how this person is now: where her fringe, the place of the bun, the neckline "
     'or the trouser hems differ from the model, follow the model). Her fringe is as in this '
     'sheet, flat on the forehead'),
    ('身材、姿勢、頭的大小、五官的位置不要照它', 'a look sheet: this person as she was, cut in three (the enlarged head, the top, '
     'the trousers). Face, expression, brows, hair style and colour, skin, the cut and colour of the clothes as in it; not her '
     'build, pose, head size or where the features are: those follow the model picture'),
    ('長相表', 'a look sheet: this person as she was, cut in three (the enlarged head, the top, the trousers). Face, expression, '
     'brows, hair style and colour, skin, the cut and colour of the clothes as in it; the pose and place in the frame as the base image'),
    ('模型的五個方向', 'the model from five sides: a reference only, so you know how deep the body is. It is scaled down to '
     "fit five views in one picture, not at the base image's scale: do not match it pixel for pixel"),
    ('原本同一個角度的頭部放大圖', "this person's own enlarged head from the same angle: the look, hair style, skin texture, light "
     'and how real it is, as in it'),
    ('只用它補底圖上灰色的頭', "this person's enlarged head from the same angle: use it only to fill the grey head of the base "
     'image (face, hair, hair style); body, clothes, place, size and camera angle all as in the base image'),
    ('同一個角度的頭部放大圖', "this person's enlarged head from the same angle: face, skin, hair colour and strands as in it; the "
     'place and size of the head, the outline of the hair (violet points), the body, the clothes and the camera angle as in the base image'),
    ('從旁邊 45 度看的水平照', 'a photo already drawn (the level photo 45 degrees to the side): the same person; skin and the colour '
     'and fabric of the clothes as in it; not its camera angle, place or size'),
    ('另一側已經畫好的照片', 'the photo from the other side, already drawn, left and right reversed: the same person; face, skin, '
     'hair colour, the colour and fabric of the clothes as in it; do not copy it flipped: the face, the angle of the head and '
     'the depth of the body as in the base image'),
    ('它是從別的角度拍的', 'a photo already drawn: the same person; face, skin, hair colour, the colour and fabric of the clothes '
     'as in it. It is taken from another angle: not the way the person faces, the angle of the head or the framing; those, the '
     'hair style and the edges of the clothes follow the base image'),
    ('髮型和衣服的邊照底圖', 'a photo already drawn: the same person; face, skin, hair colour, the colour and fabric of the clothes '
     'exactly as in it (hair style and the edges of the clothes as in the base image)'),
    ('已經畫好的照片', 'a photo already drawn: the same person; face, hair style, skin, the cut and colour of the clothes exactly as in it'),
]


def use_en(zh):
    """the English words of an image's use (USES_EN); the canvas note kept"""
    # 「模型的頭髮」 is not 「模型的頭」: a look sheet's words name the model's hair, and were handed to the image tool as
    # "the model's head ... it is a grey model" (found on the redraw-all order of Gemini avatar_001, 2026-12-06)
    zz = zh.replace('模型的頭髮', '模型之頭髮')
    w = next((e for k, e in USES_EN if k in zz), 'as its Chinese words say: ' + zh)
    return w + (' (on a canvas as large as the base image: the size and place of the person as in the base image too)'
                if '放在和底圖一樣大的畫布上' in zh else '')


def fix_words(texts, en=False):
    """what the checks found (their items and messages), said as how to draw it, once each (en: in English)"""
    out = []
    for t in texts:
        hit = [w for keys, *w in FIX_WORDS if any(k in t for k in keys)]
        for w in hit[:1] or [list(FIX_DEFAULT)]:
            w = w[1] if en else w[0]
            if w not in out:
                out.append(w)
    return out


def prompt_body(key, en=False):
    """the words of a verbatim prompt (SAY[key]): its first text fence (Chinese) or its second (English)"""
    t = SAY[key]; i = t.find('```text\n') + 8
    if en:
        i = t.find('```text\n', t.find('```', i) + 3) + 8
    return t[i:t.find('```', i)].strip()


def scene_en(n):
    """the English of photo n's scene words, item by item as the Chinese has them (one line of a thousand characters
    showed cut off on the person's screen: 「英文的部分不完整，中文的部分卻完整了」)"""
    w = scene_words(n)
    w = w[w.rfind('（') + 1:w.rfind('）')].strip()
    for i, k in enumerate(('The person:', 'The studio walls', 'Brightness:', 'The camera circles', 'This photo:',
                           'Do not add any accessory'), 1):
        w = w.replace(' ' + k, f'\n\n{i}. ' + k if i == 1 else f'\n{i}. ' + k, 1)
    return w


# the lines are the model picture's, to the line; the other images give no shape (the person, 2026-12-06, after Gemini
# avatar_001's full-body photos had drawn the bun of the photo before, not the model's, 7-10 % off its head at six angles:
# 「Text input 要嚴格要求 模型圖 線條要100%match, input 2 / input 3 並沒有這樣的要求」)
LINES_ZH = ('線條：只有第 1 張（模型圖）決定線條。人物、頭、頭髮和髮髻的外輪廓、衣服的邊，都要和第 1 張 100% 一樣，一條線都不差：'
            '不畫小、不畫大、不移動。第 2、3 張不決定任何線條和形狀：只拿它們的臉、膚色、髮色和髮絲、衣服的顏色和布料。'
            '它們的頭髮、髮髻、身體或衣服的形狀、大小、位置和第 1 張不一樣時，照第 1 張。')
LINES_EN = ('Lines: only image 1 (the model picture) sets the lines. The outline of the person, of the head, the hair and the bun, '
            'and the edges of the clothes match image 1 100 %, line for line: not smaller, not larger, not moved. Images 2 and 3 '
            'set no line and no shape: take from them only the face, skin, hair colour and strands, and the colour and fabric of '
            'the clothes. Where their hair, bun, body or clothes have another shape, size or place than image 1, follow image 1.')


# the line rule said in each image's own description, not as a line of its own (the person, 2026-12-06: 「line 100% match
# 的要直接寫在image 描述, 不要寫成獨立一行」)
LINES_FIRST = ('它決定線條：人物、頭、頭髮和髮髻的外輪廓、衣服的邊都和它 100% 一樣，一條線都不差：不畫小、不畫大、不移動。',
               'It sets the lines: the outline of the person, of the head, the hair and the bun, and the edges of the clothes '
               'match it 100 %, line for line: not smaller, not larger, not moved.')
LINES_OTHER = ('它不決定任何線條和形狀：只拿它的臉、膚色、髮色和髮絲、衣服的顏色和布料；它的頭髮、髮髻、身體或衣服的形狀、大小、位置和第一張不一樣時，照第一張。它的表情也不照：表情照場景第 1 條對人的描述。',
               'It sets no line and no shape: take from it only the face, skin, hair colour and strands, and the colour and '
               'fabric of the clothes; where its hair, bun, body or clothes have another shape, size or place than the first '
               'image, follow the first image. Not its expression either: that is the one described in item 1 of the scene.')


def model_first(images):
    """whether the first image handed with a photo is a model picture (the model, its head, the photos laid on it), whose
    lines the drawing is to keep; not a guide of the spec lines only"""
    if not images:
        return False
    a, b = images[0]
    return '模型' in f'{a}{b}' and '只有規格的線' not in f'{a}{b}'


ORDINAL = (('第一張', 'first'), ('第二張', 'second'), ('第三張', 'third'), ('第四張', 'fourth'))


def size_of(path):
    """(width, height) of the picture at path in pixels, or None when it is not one"""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def looks_of(label, i):
    """(zh, en) what image i looks like, so the image tool can tell the images apart without their file names (it
    sees the pictures in the order they are attached, not their names; the person, 2026-12-06: 「這些生圖工具如何知道誰是
    圖1，誰是圖2？」)"""
    import re as re_
    m = re_.search(r'`([^`]+)`', label)
    f = os.path.basename(m.group(1)) if m else label
    for k_ in ('_來源_', '_參考_'):         # a retouch sheet's reference: named after the photo it is a copy of
        f = f.split(k_, 1)[1] if k_ in f else f
    if i == 0 or f.endswith('_tool.png') or '模型底圖' in f or '模型的頭' in f or 'model_head' in f or '底圖' in label:
        return ('灰色皮膚的人體模型，戴著有顏色的頭髮、穿著有顏色的上衣和褲子，白色背景',
                'a grey-skinned body model with coloured hair, top and trousers, on white')
    if f == SHEET_FILE or '模型的五個方向' in f:
        return '同一個灰色模型從五個方向看，排在一張圖裡', 'the same grey model seen from five sides, side by side in one picture'
    if '長相表' in f or 'look' in f:
        return '她的三塊照片拼在一起：放大的頭、上衣、褲子', 'three crops of her photo in one picture: the enlarged head, the top, the trousers'
    if f.startswith('head_') or '_head_' in f:
        return '她的頭的真人照片，頭佔滿畫面', 'a real photo of her head, filling the frame'
    return '她的真人全身照片', 'a real full-body photo of her'


def tool_words(n, task, images, how=None, fixes=(), problem='', en=None):
    """the text handed to the image tool with photo n, in English, and its Chinese translation for the person (the person,
    2026-12-05: 「給AI 生圖的文字要交代場景、每張參考圖怎麼用」, 「給AI 生圖的是英文，給我review 補上中文翻譯」): what to do,
    the scene (its light is the model picture's), each image and how to use it, how to draw on the base, what to mend,
    what not to do. images: (label, use) in Chinese; how: lines on drawing on the base; en: the same in English, as a
    dict with task, images, how, fixes"""
    scene = scene_words(n).split('\n\n', 1)[1].split('\n\n（', 1)[0]
    clean = lambda x: x.replace('**', '').strip()
    zh = [f'要做的事：{task}' + (f'上一次畫的問題：{clean(problem)}。' if problem else ''), '', '場景：' + scene, '',
          '交給你的圖（照這個順序附上；用看起來的樣子分辨，不是用檔名）：'] + [
        f'{i + 1}. {ORDINAL[i][0] if i < len(ORDINAL) else i + 1}（{looks_of(a, i)[0]}）{clean(a)}：{clean(b)}'
        + (('' if clean(b).endswith('。') else '。') + (LINES_FIRST if i == 0 else LINES_OTHER)[0] if model_first(images) else '')
        for i, (a, b) in enumerate(images)]
    if how:
        zh += ['', '怎麼照底圖畫：', clean(how)]
    if fixes:
        zh += ['', '要修的：'] + [f'- {clean(x)}' for x in fixes]
    en = en or {}
    e = [f'Task: {en.get("task", task)}', '', 'Scene: ' + scene_en(n), '',
         'The images you are given, attached in this order; tell them apart by how they look, not by their file names:'] + [
        f'{i + 1}. The {ORDINAL[i][1] if i < len(ORDINAL) else str(i + 1)} image ({looks_of(a, i)[1]}), {clean(a)}: {clean(b)}'
        + (('' if clean(b).endswith('.') else '.') + ' ' + (LINES_FIRST if i == 0 else LINES_OTHER)[1] if model_first(images) else '')
        for i, (a, b) in enumerate(en.get('images', images))]
    if en.get('how'):
        e += ['', 'How to draw on the base image:', clean(en['how'])]
    if en.get('fixes'):
        e += ['', 'What to fix:'] + [f'- {clean(x)}' for x in en['fixes']]
    return ('**交給生圖工具的話（一字不改，英文；只交這一段）：**\n\n```text\n' + '\n'.join(e + ['', TOOL_DONT_EN]) + '\n```\n\n'
            '**中文翻譯（給人 review，不要交給生圖工具）：**\n\n```text\n' + '\n'.join(zh + ['', TOOL_DONT]) + '\n```')


def camera_of(name):
    """(zh, en) where the camera of the photo `name` stood, as scene_words says it, or None for a picture that is not a
    photo of the set (the person, 2026-12-06: 「要寫給生圖的文字：描述這張圖的相機位置，讓他做為要生成新相機位置的參考圖」)"""
    b = os.path.splitext(os.path.basename(name))[0]
    for pre in ('ref_',):
        b = b[len(pre):] if b.startswith(pre) else b
    for suf in ('_to_improve',):
        b = b[:-len(suf)] if b.endswith(suf) else b
    if b == 'top':
        return '相機在她的正上方，垂直往下拍', 'the camera directly above her, looking straight down'
    try:
        angle = int(b.split('_')[1][:3]) if b.startswith(('head_', 'el30_', 'low20_')) else int(b[3:6])
    except (ValueError, IndexError):
        return None
    if angle not in SIDE_WORD or not (b in FULL.values() or b.startswith(('head_', 'el30_', 'low20_'))):
        return None
    side, side_en = SIDE_WORD[angle]
    if b.startswith('head_'):
        return f'相機在她的{side} {angle}°，和頭同高，平視，拉近到頭佔滿畫面', f'the camera {side_en} her, at head height, level, moved in until the head fills the frame'
    if b.startswith('el30_'):
        return f'相機在她的{side} {angle}°，升高到比頭還高，往下 30° 看', f'the camera {side_en} her, raised above the head, looking 30 degrees down'
    if b.startswith('low20_'):
        return f'相機在她的{side} {angle}°，降到接近地面，往上 20° 看', f'the camera {side_en} her, lowered near the floor, looking 20 degrees up'
    return f'相機在她的{side} {angle}°，和身體的一半同高，平視', f'the camera {side_en} her, at half her height, level'


def scene_words(n):
    """the words that go to the image tool with photo `n`: the one studio (person, light, camera, where each is and
    which of them moves) and where this photo's camera stands in it"""
    if n == 'top':
        zh, en = '相機在人的正上方，垂直往下拍。', 'the camera is directly above the person, looking straight down.'
    else:
        angle = int(n.split('_')[1][:3]); side, side_en = SIDE_WORD[angle]
        if n.startswith('head_'):
            zh = (f'相機在人的{side} {angle}°，和頭同高，平視；只是拉近到頭佔滿畫面。光照第 2 條，不照全身照上畫出來的光：'
                  '臉的左右一樣亮，臉頰、下巴、耳後、脖子沒有影子也沒有反光。頭的大小和位置照底圖。')
            en = (f'the camera is {side_en} the person, at head height, level; only moved in until the head fills the frame. The light is the studio light above, '
                  'not whatever light a full-body photo was drawn with: both halves of the face equally bright, '
                  'no shadow and no shine on the cheeks, the jaw, behind the ears or on the neck. The size and place of the head as in the base image.')
        elif n.startswith('el30_'):
            zh = f'相機在人的{side} {angle}°，升高到比頭還高，往下 30° 看著人。'
            en = f'the camera is {side_en} the person, raised above the head, looking 30 degrees down at the person.'
        elif n.startswith('low20_'):
            zh = f'相機在人的{side} {angle}°，降到接近地面，往上 20° 看著人。'
            en = f'the camera is {side_en} the person, lowered near the floor, looking 20 degrees up at the person.'
        else:
            zh = f'相機在人的{side} {angle}°，和身體的一半同高，平視。'
            en = f'the camera is {side_en} the person, at half her height, level.'
            if angle % 90 == 45:
                # how far she is turned, in so many words: Gemini avatar_001 v182 (2026-12-06) drew all four diagonals
                # facing the camera like the front or the back photo, fingertip to fingertip 15-33 % too wide
                near, far = ('正面照', '側面照') if angle in (45, 315) else ('側面照', '背面照')
                near_en, far_en = ('front photo', 'side photo') if angle in (45, 315) else ('side photo', 'back photo')
                face = '她的身體轉開 45°，不是正對鏡頭' if angle in (45, 315) else '她的背轉開 45°，不是背對鏡頭'
                face_en = ('her body is turned 45 degrees away from the camera, not facing it'
                           if angle in (45, 315) else 'her back is turned 45 degrees away from the camera, not square to it')
                zh += (f'這一張在{near}和{far}的正中間：{face}；離鏡頭近的肩膀在前，兩隻手臂都斜著看，'
                       '比正面照短（指尖到指尖大約是正面照的七成），身體的輪廓照底圖。')
                en += (f' This photo lies halfway between the {near_en} and the {far_en}: {face_en}; the nearer shoulder is '
                       'towards the camera and both arms are seen at an angle, shorter than in the front photo (fingertip to '
                       "fingertip about 70 % of the front photo's); the outline of the body as in the base image.")
    bz, be = SAY['bright_first'] if n == FULL[0] else SAY['bright_next']
    return SAY['plain'].format(camera=zh, camera_en=en, bright=bz, bright_en=be, person=PERSON['zh'], person_en=PERSON['en'])


# ---------------------------------------------------------------------------------------------------------------
# which stage, and its guides

def body_shape(P, L, cache=None, need=(0, 180), top=True):
    """the template fitted to the level photos that are there, with the front and the back photo on it
    (shape_guide.Shape), or None with the reason: (shape, why). It needs the front and the back photo (they define
    what the figure wears) and a side photo (the thickness: front and back have the same outline)"""
    have = [a for a in ANGLES if P.has(FULL[a]) and P.image(FULL[a]) is not None]
    if any(a not in have for a in need) or not {90, 270} & set(have):
        return None, '要有正面照、背面照和一張側面照才算得出來'
    try:
        import shape_guide
        # top=False: the arms stay where the level outlines put them. The diagonals are drawn before the top view;
        # when an order keeps an old top view, its arms may not decide where the diagonals' arms are (ChatGPT
        # avatar_001 v103: the kept top view had the arms 3 cm behind the model's, the 225 and 315 deg guides stood
        # 21 px to the side, and the photos, drawn on them to the pixel, were sent back three times)
        arms = ct.rebuilt_arms(P.mask(FULL[0]), P.mask('top')) if top and P.has('top') and P.image('top') is not None else None
        pts = None if not arms else arms[0] + [0.0, (L['floor'] - L['top']) / L['s'] / 2, 0.0]      # heights from the floor
        shape = shape_guide.Shape({a: P.image(FULL[a]) for a in have}, {a: P.mask(FULL[a]) for a in have}, L, cache, arms=pts)
    except Exception as error:                     # no scipy / trimesh, outlines that carve nothing: the old guides stand
        return None, f'沒有算出來（{type(error).__name__}: {error}）'
    return shape, ''


def garment_set(P, L, cache=None):
    """what she wears, as the one set of curves on her model (figure_garments): every guide's garment lines are that
    set seen from the guide's camera (the person, 2026-12-03: 「我要的是 3D 模型只有一套，圖形只是它的投影」; 「輪廓圖的
    衣服就要直接使用這個 curve」). Found from the front and the back photo alone, so it is there from the side guides on.
    (the set, '') or (None, why): a guide without it says so"""
    if not all(P.has(FULL[a]) and P.image(FULL[a]) is not None for a in (0, 180)):
        return None, '還沒有正面照和背面照'
    try:
        import figure_garments
        G = figure_garments.of(P, L, cache)
        if G is None:                                  # a figure without garment pictures: its guides as before, and no word about it
            return None, ''
        return (G, '') if G.get('dots') else (None, '衣服圖裡找不到衣服的邊')
    except Exception as error:
        return None, f'衣服的邊線沒有算出來（{type(error).__name__}: {error}）'


def add_garments(im, shape, angle, tilt=0.0, body=False):
    """the garments' edges (and the body's shape) on a guide image; the share of the figure they cover, 0-1"""
    return shape.draw(im, angle, tilt, colours={'上身的衣物': PINK, '下身的衣物': DARK}, body=TEAL if body else None)


# what a guide says of the head when the model wears a hair (model_wear): the sentences written for a bald model, and
# what they become. The hair is the model's: its shape, where it ends, its bun. Its colour and strands are the figure's
HAIR_WORDS = (
    ('（灰色、沒有頭髮、沒有衣服）', '（身體是灰色；頭上有顏色的那一塊是它的頭髮，身上有顏色的兩塊是上衣和褲子：髮型、衣服的款式和邊的位置照模型，'
                                   '它們的顏色就是這個人物的髮色和衣服的顏色）'),
    ('（沒有頭髮、沒有衣服）', '（頭上有顏色的那一塊是它的頭髮，身上有顏色的兩塊是上衣和褲子）'),
    ('頭髮畫在模型的頭外面（模型是光頭，所以畫好之後頭頂會比模型高一點，這是對的；不要把臉往下移）。',
     '**模型有頭髮（頭上有顏色的那一塊）：頭髮照它畫。** 髮型、頭髮的外緣、髮髻的位置和大小都和模型一樣，不要畫大、畫小或換髮型；'
     '髮色照模型頭髮的顏色（和長相表的髮色一樣），畫成真的髮絲（會量：頭和頭髮的外形離模型平均超過 10 mm 就要重畫）。'),
    ('頭髮畫在模型的頭外面。', '**模型有頭髮（頭上有顏色的那一塊）：頭髮照它畫**，髮型、外緣、髮髻的位置和大小都和模型一樣（會量）；髮色和髮絲照前面的照片。'),
    ('**頭（脖子以上）在底圖上是灰色的模型**：臉、頭髮照一起交給你的那張照片畫，位置和大小照灰色的頭，頭髮長在頭的外面。',
     '**頭（脖子以上）在底圖上是灰色的模型，戴著模型的頭髮**（有髮色的那一塊）：頭髮的外形、髮髻的位置和大小照底圖，'
     '髮絲照一起交給你的那張照片；臉照那張照片畫，位置和大小照灰色的頭。'),
    ('- 灰色的頭是沒有資料的地方：換成參考照片裡這個人的臉和頭髮，大小和位置照灰色的頭。',
     '- 頭上有髮色的那一塊是模型的頭髮：頭髮的外形、位置、大小照它（髮髻也是），不要換髮型，只把它畫成真的髮絲。\n'
     '- 灰色的臉是沒有資料的地方：換成參考照片裡這個人的臉，大小和位置照灰色的頭。'),
    ('- The grey head has no data: replace it with her face and hair from the reference photo, at the size and place of the grey head.',
     '- The hair-coloured mass on the head is the hair of the model: keep its shape, its place and its size (the bun too), do not change the hairstyle; only render it as real strands.\n'
     '- The grey face has no data: replace it with her face from the reference photo, at the size and place of the grey head.'),
    ('頭和頭髮沒有青色線：照淡灰色的模型和前面的照片畫。', '頭和頭髮照模型：模型戴著頭髮。'),
    # the look of a figure drawn again (look_sheet): her old hairstyle and the cut of her old clothes are not the model's
    ('臉、表情、眉毛、髮型髮色、膚色、衣服的款式和顏色照它；**身材、姿勢、頭的大小、五官的位置不要照它，照模型圖**',
     '臉、表情、眉毛、髮色、膚色、衣服的顏色和布料照它；**髮型、衣服的款式、身材、姿勢、頭的大小、五官的位置不要照它，照模型圖**'
     '（模型的頭髮和衣服是這個人物現在的樣子：原本的瀏海、髮髻的位置、領口和褲腳和模型不一樣的地方，照模型）'),
    ('**頭部那一圈青色的點不是模型的光頭，是', '**頭部那一圈青色的點是'),
)


# a model that wears a top or a bottom: its garments' edges are its own points, not lines found in the photos
WORN_WORDS = (
    ('圖上有顏色的線是從已經畫好的照片算出來的準確位置（衣服的邊、輪廓）。',
     '藍色的一排小點（背面、右側面才有）是對面那張照片左右翻轉的輪廓；衣服的邊和頭髮的輪廓是模型自己的（紅色、紫色的小點）。'),
    ('**側面：身體照模型（會量），衣服照輪廓。**', '**側面：身體、頭髮、衣服都照模型（身體和頭髮會量）。**'),
    ('粉紅色那一圈是上衣、深灰色那一圈是褲子：它們的上緣和下緣是正面照與背面照量到的高度，'
     '衣服的邊要落在這些線上（上衣的肩帶和袖口這張圖沒有畫出來，照正面照與背面照的樣子接上）。',
     '衣服的邊照紅色的小點：那是模型的衣服從側面看的樣子，肩帶、袖口、下襬、褲頭、褲腳都在上面。'),
    ('已經畫好的照片：**這是同一個人**，臉、髮型、膚色、衣服的款式和顏色要和它一模一樣',
     '已經畫好的照片：**這是同一個人**，臉、膚色、髮色、衣服的顏色和布料要和它一模一樣（髮型和衣服的邊照底圖）'),
)


def worn_words(text):
    """the text of a guide for a model that wears a top or a bottom; unchanged for a bare one"""
    if not dressed():
        return text
    for a, b in WORN_WORDS:
        text = text.replace(a, b)
    return text


def wears_hair():
    """the model wears a hair (model_wear)"""
    try:
        import shape_guide
        return bool((shape_guide.WEAR or {}).get('hair'))
    except Exception:
        return False


def wears():
    """the model wears anything at all (a hair, a top, a bottom: model_wear)"""
    try:
        import shape_guide
        return bool(shape_guide.WEAR)
    except Exception:
        return False


def model_only():
    """the model wears a hair, a top and a bottom (model_wear): everything a photo shows is on it, and the guide of a
    photo is the model's own picture from that photo's camera, with nothing laid on it. The person, 2026-12-03:
    「輪廓圖不要照片了」. Until then the diagonals, the top view and the tilted rings were drawn on the level photos laid
    on the model: the seams, the white specks and the grey patches of those guides were all that layer's, and it had a
    shape of its own (the template fitted to her photos) beside the model's in the same picture"""
    try:
        import shape_guide
        return all(shape_guide.WEAR.get(k) for k in ('hair', 'top', 'bottom'))
    except Exception:
        return False


def dressed():
    """the model wears a top or a bottom (model_wear): its garments' edges are its own"""
    try:
        import shape_guide
        return bool(shape_guide.WEAR.get('top') or shape_guide.WEAR.get('bottom'))
    except Exception:
        return False


def worn_dots(im, lab, apart=None):
    """the edges of what the model wears on a guide, as the row of small red points every guide draws a garment's edge
    with (the person, 2026-12-03: 「衣服＆身體要點，衣服跟背景不要點，衣服＆身體＆背景要點」): where a garment of the model
    lies against its bare body or its other garment. lab: shape_guide.model_picture(labels=True) from the guide's
    camera. Returns the number of points"""
    import figure_garments
    apart = apart or max(3.0, im.shape[0] / 340); n = 0; k3 = np.ones((3, 3), np.uint8)
    figure = lab > 0
    for v in (3, 4):
        g = lab == v
        if g.sum() < 30:
            continue
        other = cv2.dilate((figure & ~g & (lab != 2)).astype(np.uint8), k3) > 0        # her skin or her other garment beside it (not her hair)
        cs, _ = cv2.findContours(g.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        for c in cs:
            c = c[:, 0, :]
            if len(c) < 12:
                continue
            on = other[c[:, 1], c[:, 0]]
            if not on.any():
                continue
            start = int(np.argmin(on)) if not on.all() else 0      # begin where the edge is against the background: runs are not cut in two
            c = np.roll(c, -start, 0); on = np.roll(on, -start); i = 0
            while i < len(c):
                if not on[i]:
                    i += 1; continue
                j = i
                while j < len(c) and on[j]:
                    j += 1
                run = c[i:j].astype(float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(run, axis=0), axis=1))]
                for t in np.arange(0, d[-1] + 1e-6, apart):       # both ends of a run are points: where garment, body and background meet
                    figure_garments.dot(im, np.interp(t, d, run[:, 0]), np.interp(t, d, run[:, 1]), figure_garments.DOT); n += 1
                figure_garments.dot(im, run[-1, 0], run[-1, 1], figure_garments.DOT); n += 1
                i = j
    return n


HAIR_DOT = (190, 40, 150)        # BGR: the points of the model's hair (violet: not the body's teal, the garments' red or a flipped outline's blue)


def hair_dots(im, lab, apart=None):
    """the outline of the model's hair on a guide, as a row of small points of its own colour: all the way round it,
    where it ends against her skin (the hairline, the nape) and where it ends against the background (the bun, the
    top of her head). The person, 2026-12-03: 「頭髮是不是另一個輪廓？」. Until then her hair was part of the body's
    outline and a mass of colour: nothing drew where the hair ends on her forehead and her neck.
    lab: shape_guide.model_picture(labels=True) from the guide's camera. Returns the number of points"""
    import figure_garments
    import shape_guide
    apart = apart or max(3.0, im.shape[0] / 340); n = 0
    h = (lab == shape_guide.LABEL['hair']).astype(np.uint8)
    if h.sum() < 30:
        return 0
    h = cv2.morphologyEx(h, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))      # strands a pixel apart are one head of hair
    cs, _ = cv2.findContours(h, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    for c in cs:
        c = c[:, 0, :].astype(float)
        if len(c) < 20:
            continue
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        for t in np.arange(0, d[-1], apart):
            figure_garments.dot(im, np.interp(t, d, c[:, 0]), np.interp(t, d, c[:, 1]), HAIR_DOT); n += 1
    return n


def head_hair_dots(im, P, angle, L=None):
    """the outline of the model's hair on the guide of an enlarged head (the person, 2026-12-05: 「把頭髮的輪廓圖點出來」):
    the model seen from the camera of the full-body photo of `angle`, enlarged with the warp that made the guide
    (head_warp), so the points lie where the model's hair is on her enlarged head. Returns the number of points"""
    import shape_guide
    M = head_warp(P, angle)
    if M is None:
        return 0
    a_, th_ = model_camera(FULL[angle])
    lab = shape_guide.model_picture(im.shape[0], FRONT_HEIGHT[0], a_, th_, L=L, labels=True)
    hair = (lab == shape_guide.LABEL['hair']).astype(np.float32)          # enlarged smooth, not in 4-pixel steps
    hair = cv2.warpAffine(hair, M, (im.shape[1], im.shape[0]), flags=cv2.INTER_LINEAR, borderValue=0) > 0.5
    return hair_dots(im, np.where(hair, shape_guide.LABEL['hair'], 0).astype(np.uint8), apart=max(3.0, im.shape[0] / 170))


def hair_words(text):
    """the text of a guide for a model that wears a hair; unchanged for a bald one"""
    try:
        import shape_guide
        if not shape_guide.WEAR.get('hair'):
            return text
    except Exception:
        return text
    for a, b in HAIR_WORDS:
        text = text.replace(a, b)
    return text


def misnamed(folder, names):
    """{name: the file in the folder that was meant to be name.jpg}: the same name with another extension or in
    capitals (01_000deg_front.png, HEAD_000DEG.JPG). The photo was drawn; asking to draw it again goes on forever"""
    have = {}
    for f in (os.listdir(folder) if os.path.isdir(folder) else []):
        stem, ext = os.path.splitext(f)
        if ext.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
            have.setdefault(stem.lower(), f)
    return {n: have[n.lower()] for n in names if n.lower() in have and have[n.lower()] != n + '.jpg'}


def the_model(build=None, cache=None, front=None):
    """the model this figure is drawn on (model_build): the one in the repository, the one of its own build (made
    once in `cache`), or, for a figure whose model follows its front photo ({'follow': True} in the build), the model
    fitted to that photo once it was made (model_build.fit, by next_step when the photo is released). Returns its
    record ({'build', 'measured', ..., 'fitted_to' when it is the fitted one}) or None when it cannot be had"""
    global PERSON
    build = dict(build or {}); person = build.pop('person', None); PERSON = person or PERSON_PLAIN   # words, not shape
    try:
        import model_build
        import shape_guide
        follow = bool(build.pop('follow', False)); fitted = build.pop('fitted', None)
        face = build.pop('face', None)                  # a tuned face laid over the model (model_build.with_face)
        import model_wear
        wear = model_wear.worn(build)                  # what her model wears: names, beside cup, kg and cm
        tint = model_wear.colours(build); shown = build.pop('colours', None)
        hair_fit = model_wear.fitted(build); build.pop('hair_fit', None); build.pop('hair_fit_base', None)   # the hair made to lie on her photos (decision 20)
        skin = build.pop('skin', None)                  # the bake's skin target (skin_tone.py, decision 50): not part of the body
        for k in model_wear.KINDS:
            build.pop(k, None)
        npz, record = model_build.ensure(build or None, cache)
        place = None
        if follow and fitted and cache:               # the newest model of this figure: the one fitted to front photo `fitted`
            d = os.path.join(cache, 'fitted_' + str(fitted))
            if os.path.exists(os.path.join(d, 'mh_template.npz')) and os.path.exists(os.path.join(d, 'model.json')):
                npz, record = os.path.join(d, 'mh_template.npz'), json.load(open(os.path.join(d, 'model.json'), encoding='utf-8'))
                if int(record.get('fit') or 1) < model_build.FIT and front and os.path.isfile(front) \
                        and hashlib.sha1(open(front, 'rb').read()).hexdigest()[:12] == str(fitted):
                    # kept from an older way of fitting (model_build.FIT): fitted again to the same front photo, which
                    # is still here. The photo does not change; the model that follows it is put right (Gemini
                    # avatar_001 v118, 2026-12-03: a locked model whose head top stood 18.5 mm above its photo's)
                    if os.path.abspath(npz) != os.path.abspath(shape_guide.TEMPLATE) or wear != shape_guide.WEAR or tint != shape_guide.TINT or shape_guide.PLACE:
                        base_npz, _ = model_build.ensure(build or None, cache)
                        shape_guide.use_model(base_npz, wear=wear, colours=tint, hair_fit=hair_fit)        # the fit starts from the model of her build
                    npz, record = model_build.fit(front, dict(build or {}), cache, say=lambda *_: None)
                place = record.get('place')
        if face and face.get('id') and face.get('targets') and cache and record.get('sliders') and os.path.exists(os.path.join(os.path.dirname(npz), 'mh_face.npz')):
            npz, record = model_build.with_face(npz, record, face, cache, say=lambda *_: None)
        if os.path.abspath(npz) != os.path.abspath(shape_guide.TEMPLATE) or place != shape_guide.PLACE or wear != shape_guide.WEAR or tint != shape_guide.TINT or hair_fit != shape_guide.HAIR_FIT:
            for k, n in wear.items():
                model_wear.load(k, n)                  # a name that is not in the repository: no model, said by whoever asked
            shape_guide.use_model(npz, place=place, wear=wear, colours=tint, hair_fit=hair_fit)
        return dict(record, build=dict(record.get('build') or {}, **wear, **({'colours': shown} if shown else {}),
                                       **({'hair_fit': hair_fit} if hair_fit else {}), **({'skin': skin} if skin else {}), **({'person': person} if person else {}))) if wear else record
    except Exception:
        return None


DEPENDS = '#depends'      # in the stage log: {photo: {'self': its digest when it passed, 'refs': {source: digest}}}


def upstream(n, P):
    """every photo `n` is drawn from, and what those are drawn from, all the way up (references)"""
    out, todo = [], list(references(n, P))
    while todo:
        r_ = todo.pop(0)
        if r_ not in out and r_ != n:
            out.append(r_); todo += references(r_, P)
    return out


def tracked(depend, P):
    """the photos depend looks after: all of them (true); or the ones it names and every photo they are drawn from, up
    to the source, as make does with a target (the person, 2026-12-05: 「depend 填45度放大圖，它會把用到的 check，其它
    不加」「規格改成 depend: ["head_045deg"] 就一路檢查有沒有需要更新到源頭」)"""
    if depend is True:
        return set(ALL)
    out = set()
    for n in depend or []:
        out |= {n} | set(upstream(n, P))
    return out


def code_key():
    """a fingerprint of the code that draws the guides (every .py and .json under body3d/ but next_step.py,
    which draws none): when it changes the guides are drawn again and compared (guide_digest)"""
    h = hashlib.sha1()
    for d, dirs, files in sorted(os.walk(HERE)):
        dirs[:] = sorted(x for x in dirs if x != '__pycache__')
        for f in sorted(files):
            if f.endswith(('.py', '.json')) and f != 'next_step.py':
                q = os.path.join(d, f); h.update(os.path.relpath(q, HERE).encode()); h.update(open(q, 'rb').read())
    return h.hexdigest()[:12]


def guide_digest(P, n, stance=False, follow=False, fitted=False, work=None, ctxs=None):
    """a fingerprint of the guide photo `n` is drawn on, as the code of now draws it (None when it has none). The
    person, 2026-12-05: 「另外輪廓圖的生成也要考慮進去，包含 code change」. ctxs: {stage key: stage_context}, kept
    by the caller so a stage's shape and lines are made once"""
    key = next((k for k, _, names in STAGES if n in names), None)
    if key is None or key == 'front':
        return None
    import tempfile
    work = work or tempfile.mkdtemp(prefix='guide_digest_')
    ctxs = {} if ctxs is None else ctxs
    try:
        if key not in ctxs:
            ctxs[key] = stage_context(P, key, [n], work, stance)
        im = guide_image(P, n, key, ctxs[key], stance, follow, fitted)[0]
    except Exception:
        return None
    return None if im is None else hashlib.sha1(cv2.imencode('.png', im)[1].tobytes()).hexdigest()[:12]


def stale_photos(P, deps, model_key, depend=True, guide=None, also=(), frozen=(), relink=False):
    """{photo: [why]} the photos to draw again because what they were drawn from changed (depend): a source drawn
    again, or the model changed (every photo but the front one), since the photo passed; and then, all the way down,
    every photo drawn from one of those (the person, 2026-12-05: 「depend 的 depend 也要自動加入」). A record from
    before the model counted gets it filled in, not sent back. relink: a small tweak of the model (微整型) that keeps
    the photos: the photo is taken as drawn on the model and the guide of now, its record re-linked to them, nothing
    sent back for the model or the guide (the person, 2026-12-07: 「微整型的時候，不重畫照片，只修正照片的依賴」), the
    frozen photos re-linked too; a source photo drawn again still sends it back"""
    out = {}; mine = tracked(depend, P); code = code_key() if guide else None
    # a photo Claude released with the model (frozen) is never drawn again, so it sends nothing down either: ChatGPT
    # avatar_001 v160 (2026-12-06) redrew its back diagonals every round "drawn from the back and the side, changed
    # since", the released back and sides marked stale by the model tuned after the round and dropped only afterwards
    for n in ALL:
        # relink re-links the frozen photos too: they may be unfrozen later (the person, 2026-12-07: 「7 張是已凍結的照片，
        # relink 也要改依賴，因為之後可能凍結會改變」); they are still never sent back
        if n not in mine or (n in frozen and not relink):
            continue
        rec = deps.get(n)
        if not rec or not P.has(n) or rec.get('self') != P.digest(n):
            continue
        moved = [r_ for r_, d_ in (rec.get('refs') or {}).items() if P.has(r_) and P.digest(r_) != d_]
        if guide and n != FULL[0] and rec.get('code') != code:
            # the code changed since: its guide drawn again; another picture is another guide to draw it on. A guide
            # that comes out the same (the change was elsewhere) changes nothing
            g_ = guide(n)
            if rec.get('guide') and g_ and g_ != rec['guide'] and not relink:
                moved.append('輪廓圖')
            else:
                rec['guide'] = g_ or rec.get('guide'); rec['code'] = code
        if n != FULL[0]:                               # the model too (「要把模型也加進 depend」), not for the front
            if 'model' not in rec:                     # photo: the model was fitted to it
                rec['model'] = model_key
            elif rec['model'] != model_key and rec['model'] not in also:
                if relink:
                    rec['model'] = model_key
                else:
                    moved.append('模型')
        if moved and n not in frozen:
            out[n] = moved
    grew = True
    while grew:                                        # what was drawn from a photo to draw again is drawn again too,
        grew = False                                   # within what depend looks after
        for n in ALL:
            if n in out or n == FULL[0] or not P.has(n) or n not in mine or n in frozen:
                continue
            up = [r_ for r_ in references(n, P) if r_ in out]
            if up:
                out[n] = up; grew = True
    return out


def status(photos, log=None, stance=False, model=None, cache=None, released=(), depend=False, frozen=(), relink=False):
    """{'stage': 1..7 (階段 1.1-1.7) or None when all 33 are drawn and measured, 'key', 'title', 'draw': the photos to draw now,
    'results': this stage's measurements, 'waived': photos let through after MAX_TRIES}. log: {photo: [digests of
    the versions that failed]} from earlier calls, updated here. depend: a photo whose sources (references) were drawn
    again after it passed is drawn again too, locked or not (the person, 2026-12-05: 「再加一個 depend，就是前面的有改就要
    更新」); what each passed photo was drawn from is kept in the log (DEPENDS)"""
    P = Photos(photos); log = log if log is not None else {}
    record = the_model(model, cache, P.path(FULL[0]))   # before anything is measured against it
    # the user, 2026-11-30: a pretty front photo comes first and the model is fitted to it; then neither changes. Until
    # the model is fitted the front photo is measured against the spec alone (its frame and pose), not against a model
    follow = bool(model and model.get('follow')); fitted = bool(record and record.get('fitted_to'))
    waived = []; before = []                           # before: what the stages already passed measured (state_page)
    # the model the photos are drawn on, as one fingerprint (its build, face, hair, what it wears, the fitted one)
    key_ = lambda m_: hashlib.sha1(json.dumps(m_ or {}, sort_keys=True, default=str).encode()).hexdigest()[:12]
    # the hair tuned to the photos drawn so far (next_step: hair_tune, the order's hair kept as hair_fit_base) does not
    # make those photos "drawn on another model": the fingerprint is the model with the order's hair. A record written
    # with the tuned hair in it is taken too (ChatGPT avatar_001 v160, 2026-12-06: its released back photo was sent back
    # as 「前面的照片改了」 right after the hair was tuned to it)
    model_ = {k: v for k, v in (model or {}).items() if k != 'person'}    # other words about her are no other model
    base_ = {k: v for k, v in model_.items() if k != 'hair_fit_base'}
    if model and 'hair_fit_base' in model:
        if model['hair_fit_base'] is None:
            base_.pop('hair_fit', None)
        else:
            base_['hair_fit'] = model['hair_fit_base']
    model_key = key_(base_)
    model_keys = {model_key, key_({k: v for k, v in model_.items() if k != 'hair_fit_base'})}
    deps = log.setdefault(DEPENDS, {}) if depend else {}
    import tempfile
    _ctxs, _work = {}, []                              # one shape and one set of lines a stage, made when first needed
    guide_of = lambda n: guide_digest(P, n, stance, follow, fitted,
                                      _work[0] if _work else _work.append(tempfile.mkdtemp(prefix='guide_digest_')) or _work[0], _ctxs)
    STALE = stale_photos(P, deps, model_key, depend, guide_of, also=model_keys, frozen=frozen, relink=relink) if depend else {}
    # the photos Claude reviewed and released with the model (front, back, the two sides: the person, 2026-12-06:
    # 「側面review放行之後正面背面側面模型都要鎖定」) are never drawn again, not for a source or the model either
    released = set(released) | set(frozen); FROZEN_NOW.clear(); FROZEN_NOW.update(frozen)
    for n in frozen:
        STALE.pop(n, None)
    for i, (key, title, names) in enumerate(STAGES):
        missing = [n for n in names if not P.has(n)]
        if ALIGN:                      # the program calibrates the small errors of what was just drawn (align_stage)
            align_stage(P, key, names, log, released, stance)
        if key == 'front':             # locked with its model once released: measured as written, on whatever rung the flow is
            was = os.environ.get('AVATAR_EASE'); os.environ['AVATAR_EASE'] = '1'
            try:
                # a model that wears a hair or clothes: its front photo is drawn on it, so it is held to it from the first one
                res = check_stage(P, key, stance and (not follow or wears()) and not FRONT_SPEC)
            finally:
                os.environ.pop('AVATAR_EASE') if was is None else os.environ.__setitem__('AVATAR_EASE', was)
        else:
            res = check_stage(P, key, stance)
        for r in res:                  # a limit the person eased for this photo
            lim = PHOTO_LIMITS.get((r['photo'], r['item']))
            if lim is not None and r.get('limit') is not None and lim > r['limit']:
                r['limit'] = lim; r['msg'] += f'（人放寬了這一張：{lim:g} {r["unit"]}）'
                r['level'] = 'PASS' if abs(r['value']) <= lim else r['level']
        # a released photo is not sent back: it was measured and looked at as it was drawn. Gemini, v040: its released
        # front photo, enlarged from 1024 to 2048 (an enlargement step tried and withdrawn on 2026-11-30), measured 8.2 mm where it had measured 7.7 (limit 8)
        same = {}                      # {photo: grey difference} of the photos handed back unchanged
        if key != 'front':             # never the front photo: every photo is drawn from it, and the model has to be met
            items = log.setdefault(ITEMS, {})           # {photo: {item: [the versions that missed it]}}
            for r in res:
                n = r['photo']
                if r['level'] != 'FAIL' or n in released or not r.get('limit'):
                    continue
                if n not in same:
                    same[n] = unchanged(P, n)
                if same[n] is not None:
                    continue               # not drawn again: not a try, nothing eased
                d = P.digest(n)
                # a log from before: the photo's tries; not for an item that came after them (FRESH_ITEMS), which would
                # be eased on the first look by tries that never measured it
                seen = items.setdefault(n, {}).setdefault(r['item'], [] if r['item'] in FRESH_ITEMS else list(log.get(n, [])))
                k = max(0, len([x for x in seen if x != d]) - (MAX_TRIES - 1))
                if k:
                    r['grown'] = round(GROW ** k, 2); r['limit'] = round(r['limit'] * GROW ** k, 2)
                    r['msg'] += f'（這一項重畫 {len([x for x in seen if x != d])} 次都沒過，對這張放寬到 {r["grown"]:g} 倍：{r["limit"]:g} {r["unit"]}）'
                    if abs(r['value']) <= r['limit']:
                        r['level'] = 'PASS'
                if r['level'] == 'FAIL' and d not in seen:
                    seen.append(d)
            res = res + [dict(photo=n, item='沒有重畫', value=round(g, 2), limit=UNCHANGED, unit='', level='FAIL',
                              msg=f'交回來的照片和要改善的那一張幾乎一樣（灰階平均差 {g:.1f}，0–255）：沒有重畫，這一次不算；'
                                  '要把三張圖和英文那段交給生圖工具，照底圖重新畫一張')
                         for n, g in same.items() if g is not None]
        stale = [n for n in names if n in STALE]
        for n in stale:
            why = STALE[n]
            res = res + [dict(photo=n, item='前面的照片改了（依賴）', value=len(why), limit=0, unit='張', level='FAIL',
                              msg='這一張是照 ' + '、'.join(why) + ' 畫的，'
                                  + ('它們之後改過了' if len(why) > 1 else '模型之後改過了' if why == ['模型'] else '那一張之後改過了')
                                  + '：這一張也要照新的重畫')]
        bad = sorted({r['photo'] for r in res if sends_back(r, released, stale)})
        redo = []
        for n in bad:
            tries = log.setdefault(n, [])
            d = P.digest(n)
            if d not in tries and same.get(n) is None:
                tries.append(d)
            redo.append(n)             # no photo is let through unmet (GROW)
        if missing or redo:
            draw = missing + redo
            if key == 'sides':
                # the left one first: the right one is drawn on the flip of its opposite, which has to be drawn and
                # measured before it can be a source. The four diagonals are drawn together: none comes from another
                left = [n for n in draw if LEFT_OF[n]]
                if left:
                    draw = left; redo = [n for n in redo if n in left]; missing = [n for n in missing if n in left]
            if key == 'tilted':
                # each ring as the level photos: 0°, then 180°, then 90°, then 270°, then the four diagonals, so that the
                # photo a third image is (tilted_source) is drawn and measured first; both rings together (the person,
                # 2026-12-06: 「順序跟平視的邏輯一樣」)
                wave = next(w for w in TILTED_WAVES if any(int(n.split('_')[1][:3]) in w for n in draw))
                draw = [n for n in draw if int(n.split('_')[1][:3]) in wave]
                redo = [n for n in redo if n in draw]; missing = [n for n in missing if n in draw]
            return dict(stage=i + 1, key=key, title=title, draw=draw, redo=redo, results=res, waived=waived, P=P,
                        misnamed=misnamed(photos, missing), model=record, before=before, follow=follow, fitted=fitted)
        for n in names if depend else []:              # passed: what it was drawn from, as it is now
            if n in tracked(depend, P) and P.has(n) and (deps.get(n) or {}).get('self') != P.digest(n):
                deps[n] = dict(self=P.digest(n), refs={r_: P.digest(r_) for r_ in references(n, P)}, model=model_key,
                               guide=guide_of(n) if n != FULL[0] else None, code=code_key())
        before.append(dict(stage=i + 1, results=res))
    return dict(stage=None, key=None, title='33 張都畫好了', draw=[], redo=[], results=[], waived=waived, P=P, misnamed={},
                model=record, before=before, follow=follow, fitted=fitted)


def guide_image(P, n, key, ctx, stance=False, follow=False, fitted=False):
    """the guide of photo `n` (its stage `key`; ctx: stage_context): (the picture or None, its kind, the lines said
    about it). make writes it; depend fingerprints it (guide_digest)"""
    L, whole, hull, shape, curves, curves_why = (ctx[k] for k in ('L', 'whole', 'hull', 'shape', 'curves', 'curves_why'))
    if key == 'front':
        # the first front photo of a figure whose model follows it is drawn in the bare frame; unless its model
        # wears a hair or clothes: then the photo is drawn on the dressed model, and the model's face follows it
        im, kind = guide_frame() if follow and not fitted and not wears() else guide_first()
    elif whole and L:
        im, kind = _canvas(L['shape']), 'whole'
    elif key in LEVEL_KEYS and L:
        a = next(a for a in ANGLES if FULL[a] == n); im, kind = guide_level(P, a, L)
    elif key == 'heads':
        a = int(n[5:8]); im, kind = head_reference(P, a)[0], 'head'
    elif key == 'top' and L:
        im, kind = guide_top(P, L, hull)
    elif key == 'tilted' and L:
        im, kind = guide_tilted(P, n, L, hull)
    else:
        im, kind = None, None
    extra = []; under = None
    if im is not None and key != 'front' and key != 'heads' and L:
        # every guide carries the picture of the model, faintly, seen from the camera of the photo to be drawn
        # (the user, 2026-11-29); the front photo has nothing drawn before it, so its guide is the model
        # picture alone. An avatar drawn on the template stands where the spec puts the model; one that is
        # not gets the model where its own front photo stands
        try:
            import shape_guide
            a_, th_ = model_camera(n)
            under = shape_guide.model_picture(im.shape[0], FRONT_HEIGHT[0], a_, th_, L=None if stance else L, parts=True)
            im[:] = under[0] if kind == 'whole' else np.minimum(im, faint(under[0]))
        except Exception as error:
            under = None; extra = [f'（這一張沒有模型圖：{type(error).__name__}: {error}。照線畫。）']
    if under is not None:
        extra = [SAY['model']]
    if under is not None and kind == 'whole':
        import figure_garments
        figure_garments.outline_dots(im, under[1], TEAL)
        extra = [SAY['whole_prompt'], SAY['model_outline']]
    if under is not None and key == 'sides' and kind == 'lines':
        # two make four: no photo says how deep the body is, so the left side is the model's side, with the
        # outlines of the garments as the front and the back photo have them (the right side is drawn on the
        # left side's flip)
        import figure_garments
        figure_garments.outline_dots(im, under[1], TEAL)                # the model's outline, as a row of small dots
        if curves is not None:                  # the garments' edges: the one set on her model, seen from the side
            import figure_garments
            figure_garments.on_model(curves, im, a_, th_, FRONT_HEIGHT[0], None if stance else L,
                                     colours=dict(top=PINK, bot=DARK), thick=max(3, im.shape[0] // 400))
        else:
            if not dressed():
                side_lines(im, P, L, under[1])
        extra = [SAY['model'], SAY['stance'] if stance else SAY['stance'].replace('（會量）', '')]
        extra.append(SAY['model_outline'])
        if curves is not None:
            extra.append(SAY['curves'])
        elif curves_why:
            extra.append(f'（衣服的線是從正面、背面照的高度估的：{curves_why}）')
    if im is not None and shape is not None and key in ('diagonals', 'tilted'):
        a_, th_ = (next(a for a in ANGLES if FULL[a] == n), 0.0) if key != 'tilted' else \
            (int(n.split('_')[1][:3]), ct.RING_TILT[n.split('_')[0]])
        if a_ not in (0, 180) or th_:               # the front and the back photo are the definition
            body = kind != 'exact'                  # a flipped outline is exact: no second outline beside it
            if dressed():                            # the garments' edges are the model's own, drawn last (worn_dots)
                extra = extra + ([SAY['body']] if body else [])
            else:
                cover = add_garments(im, shape, a_, th_, body=body)
                extra = extra + [SAY['curves'] if shape.curves else SAY['garment'].format(cover=round(100 * cover))] + ([SAY['body']] if body else [])
            if curves is None and curves_why:
                extra.append(f'（衣服的線是從照片的顏色估的：{curves_why}）')
    if im is not None and shape is not None and under is not None and (
            key in ('top', 'tilted') or (key == 'diagonals' and kind != 'exact')):
        # the level photos that are there are laid on the model and looked at from this photo's camera: all
        # eight for the top view and the tilted rings; for the left diagonals the front, the back and the two
        # sides (the user, 2026-12-01: "當我有 4 張圖的時候"; from the fourth photo on every point of her
        # surface is seen by one of them within 45 degrees, and the photos after them define nothing new).
        # The right diagonals too (2026-12-01): see FLIPS.
        # The guide is that picture, not a line she must stay inside of (the hull is carved from photos and
        # loses what two of them disagree on; the model is one shape from every side)
        try:
            a_, th_ = model_camera(n)
            pic, _, share_ = shape.pasted(a_, th_, base=under[0])
            im, kind = pic, 'pasted'; extra = [SAY['pasted_seen'].format(seen=round(100 * share_), n=len(shape.photos)), SAY['pasted_prompt']]
            # the outline of the model as its newest picture has it, from this camera (the person, 2026-12-03: 「畫最新
            # 的畫模型圖的輪廓線」): a thin line, over the pasted picture
            import figure_garments
            mirrored = opposite_head(P, n, L, under[1]) if key == 'diagonals' else None
            figure_garments.outline_dots(im, under[1] if mirrored is None else mirrored, TEAL); extra.append(SAY['model_outline'])
            if mirrored is not None:
                extra.append(SAY['head_mirror'].format(opp=FULL[(a_ + 180) % 360]))
            if shape.curves:                        # the garments' edges over the pasted picture: the one set on her model
                shape.draw(im, a_, th_, colours={'上身的衣物': PINK, '下身的衣物': DARK})
                extra.append(SAY['curves'])
        except Exception:
            pass
    if im is not None and under is not None and wears() and key not in ('front', 'heads'):
        # the edges of what the model wears, from this photo's camera: the one set every photo is drawn on.
        # Its hair is an outline of its own (the person, 2026-12-03: 「頭髮是不是另一個輪廓？」)
        try:
            import shape_guide
            a_, th_ = model_camera(n)
            lab_ = shape_guide.model_picture(im.shape[0], FRONT_HEIGHT[0], a_, th_, L=None if stance else L, labels=True)
            if dressed():
                worn_dots(im, lab_); extra = extra + [SAY['worn']]
            if hair_dots(im, lab_):
                extra = extra + [SAY['hair_outline']]
        except Exception:
            pass
    if im is not None and key == 'heads' and stance:
        # the model's face outline: the curve the close-up is measured on (check_head)
        try:
            if face_dots(im, P, int(n[5:8])):
                extra = extra + [SAY['face_outline']]
        except Exception as error:
            extra = extra + [f'（這一張沒有畫模型臉的輪廓點：{type(error).__name__}: {error}）']
    if im is not None and key == 'heads' and wears():
        try:
            if head_hair_dots(im, P, int(n[5:8]), None if stance else L):
                extra = extra + [SAY['hair_outline']]
        except Exception as error:
            extra = extra + [f'（這一張沒有畫模型頭髮的點：{type(error).__name__}: {error}）']
    return im, kind, extra


def stage_context(P, key, draw, out, stance=False):
    """what every guide of a stage is drawn from: the front photo's lines, the model-only flag, the hull, the body
    shape and the garments' lines (some are cached in `out`)"""
    L = front_lines(P.mask(FULL[0])) if P.has(FULL[0]) else None
    whole = model_only() and key in ('diagonals', 'top', 'tilted')     # the guide is the model's picture alone
    hull = level_hull(P) if key in ('top', 'tilted') and not whole else None
    # the garments' lines: the front and the back photo on the fitted template (1.1.0), for the diagonals (the
    # front, the back and both side photos are there by then) and the tilted rings
    shape, shape_why = (None, '')
    curves, curves_why = (None, '')
    if L and key in ('sides', 'diagonals', 'top', 'tilted') and draw:
        if not dressed():                          # a model that wears its clothes has their edges itself (worn_dots)
            curves, curves_why = garment_set(P, L, os.path.join(out, 'shape_cache'))
    if L and key in ('diagonals', 'top', 'tilted') and draw and not whole:
        shape, shape_why = body_shape(P, L, os.path.join(out, 'shape_cache'), top=key != 'diagonals')
        if shape is not None:
            shape.curves = curves
    return dict(L=L, whole=whole, hull=hull, shape=shape, shape_why=shape_why, curves=curves, curves_why=curves_why)


FAILS = 'fails'           # in a version's folder: one folder for every drawing a stage check sent back


def record_fails(out, st, P):
    """keep every drawing a stage check sends back, with what it was drawn from (the person, 2026-12-05: 「每個一次無法
    check 過，導致要多產生一次的 check fail 都要把 fail input 圖，文字描述，輸出圖，fail 的原因，都保存在 Google drive 那版的
    新目錄」): <version>/fails/<photo>_<its digest>/ with the drawing (output_…), the pictures handed to the image AI for
    it (input_…: its guide and references, as the last stage.json in `out` listed them), and README.md: the words it was
    given (its section of guides.md) and why it failed. next_step has the executor put each new one on the Drive.
    Returns the folders made"""
    import shutil
    made = []
    if not st.get('redo'):
        return made
    prev = {}
    if os.path.isfile(os.path.join(out, 'stage.json')):
        try:
            prev = json.load(open(os.path.join(out, 'stage.json'), encoding='utf-8'))
        except ValueError:
            prev = {}
    words = open(os.path.join(out, 'guides.md'), encoding='utf-8').read() if os.path.isfile(os.path.join(out, 'guides.md')) else ''
    for n in st['redo']:
        if not P.has(n):
            continue
        d = os.path.join(os.path.dirname(os.path.abspath(out)), FAILS, f'{n}_{P.digest(n)}')
        if os.path.isdir(d):
            continue                                   # this drawing was kept before
        os.makedirs(d)
        src = P.path(n); shutil.copyfile(src, os.path.join(d, 'output_' + os.path.basename(src)))
        handed = []
        for i, path in enumerate((prev.get('hand') or {}).get(n) or [], 1):
            if os.path.isfile(path):
                name_ = f'input_{i}_{os.path.basename(path)}'; shutil.copyfile(path, os.path.join(d, name_)); handed.append(name_)
        i0 = words.find(f'## `{n}.jpg`'); i1 = words.find('\n## ', i0 + 1) if i0 >= 0 else -1
        said = words[i0:i1 if i1 > 0 else None].strip() if i0 >= 0 else '（沒有找到這一張的說明：第一次畫，或說明已經換過了）'
        rows = [r for r in st['results'] if r['photo'] == n and r['level'] == 'FAIL']
        open(os.path.join(d, 'README.md'), 'w', encoding='utf-8').write(
            f'# {n}：沒有過，要重畫\n\n{stage_name(st["stage"])}（{st["title"]}）\n\n## 沒過的原因\n\n'
            + '| 量什麼 | 量到 | 門檻 | 說明 |\n| --- | --- | --- | --- |\n'
            + ''.join(f'| {r["item"]} | {r["value"]} {r["unit"]} | {r["limit"]} | {r["msg"]} |\n' for r in rows)
            + '\n## 交給生圖 AI 的圖（輸入）\n\n' + ('\n'.join(f'- `{h}`' for h in handed) or '（沒有找到上一次交出去的圖）')
            + f'\n\n## 畫出來的圖（輸出）\n\n- `output_{os.path.basename(src)}`\n\n## 文字說明（guides.md 這一張的部分）\n\n{said}\n')
        made.append(d)
    return made


def record_front_fail(gdir, front, digest, rows):
    """keep a front photo the front loop sets aside (next_step: it does not meet the model) as a fail pack, like
    record_fails: <version>/fails/01_000deg_front_<digest>/ with the drawing, the images it was handed (the last
    stage.json in gdir), the words (its section of guides.md) and why. The person, 2026-12-06, after ChatGPT
    avatar_001 v160's first front photo was set aside in front_tries/ with no pack: 「Where is the dir fails」.
    rows: the results that set it aside ({item, value, limit, unit, level}). Returns the folder, or None"""
    import shutil
    n = FULL[0]
    d = os.path.join(os.path.dirname(os.path.abspath(gdir)), FAILS, f'{n}_{digest}')
    if os.path.isdir(d) or not os.path.isfile(front):
        return None
    os.makedirs(d)
    shutil.copyfile(front, os.path.join(d, f'output_{n}.jpg'))
    prev = {}
    try:
        prev = json.load(open(os.path.join(gdir, 'stage.json'), encoding='utf-8'))
    except (OSError, ValueError):
        pass
    handed = []
    for i, path in enumerate((prev.get('hand') or {}).get(n) or [], 1):
        if os.path.isfile(path):
            name_ = f'input_{i}_{os.path.basename(path)}'; shutil.copyfile(path, os.path.join(d, name_)); handed.append(name_)
    words = open(os.path.join(gdir, 'guides.md'), encoding='utf-8').read() if os.path.isfile(os.path.join(gdir, 'guides.md')) else ''
    i0 = words.find(f'## `{n}.jpg`'); i1 = words.find('\n## ', i0 + 1) if i0 >= 0 else -1
    said = words[i0:i1 if i1 > 0 else None].strip() if i0 >= 0 else '（沒有找到這一張的說明）'
    bad = [r for r in rows if r.get('level') == 'FAIL']
    open(os.path.join(d, 'README.md'), 'w', encoding='utf-8').write(
        f'# {n}：正面照沒有對上模型，要重畫\n\n階段 1.1（正面照）\n\n## 沒過的原因\n\n'
        + '| 量什麼 | 量到 | 門檻 |\n| --- | --- | --- |\n'
        + ''.join(f'| {r["item"]} | {r["value"]:.1f} {r["unit"]} | {r["limit"]:g} |\n' for r in bad)
        + '\n## 交給生圖 AI 的圖（輸入）\n\n' + ('\n'.join(f'- `{h}`' for h in handed) or '（沒有找到交出去的圖）')
        + f'\n\n## 畫出來的圖（輸出）\n\n- `output_{n}.jpg`\n\n## 文字說明（guides.md 這一張的部分）\n\n{said}\n')
    return d


SHIFT_MAX = 0.08          # of the frame's height: a photo moved further than this is drawn wrong, not placed wrong
SHIFT_DIR = 'shifted_from'   # beside the photos: a photo as it was drawn, before it was moved onto the model


def shift_offset(pic, tool):
    """(dx, dy) in px that lays the figure of a drawn photo on the model picture it was drawn on (the `_tool.png` handed
    with it), or None: the two outlines by phase correlation, kept only when the shift makes them overlap more"""
    if pic is None or tool is None:
        return None
    H, W = pic.shape[:2]
    if tool.shape[:2] != (H, W):                  # handed on a wider canvas: the photo's frame is its middle
        y0, x0 = (tool.shape[0] - H) // 2, (tool.shape[1] - W) // 2
        if y0 < 0 or x0 < 0:
            return None
        tool = tool[y0:y0 + H, x0:x0 + W]
    mp = (ct.segment(pic)[0] > 0).astype(np.float32)
    mt = (cv2.cvtColor(tool, cv2.COLOR_BGR2GRAY) < 245).astype(np.float32)
    if mp.sum() < 100 or mt.sum() < 100:
        return None
    (dx, dy), _ = cv2.phaseCorrelate(mp, mt)      # how far the photo's figure lies from the model's
    if np.hypot(dx, dy) < 1.5 or max(abs(dx), abs(dy)) > SHIFT_MAX * H:
        return None
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    moved_ = cv2.warpAffine(mp, M, (W, H)) > 0.5
    iou = lambda a: (a & (mt > 0)).sum() / max(1, (a | (mt > 0)).sum())
    return (float(dx), float(dy)) if iou(moved_) > iou(mp > 0) + 0.01 else None


def shift_photo(path, dxy, keep):
    """move a drawn photo by dxy (px), white where it was moved from; the photo as drawn kept in `keep`"""
    pic = cv2.imread(path); H, W = pic.shape[:2]
    os.makedirs(keep, exist_ok=True)
    shutil.copyfile(path, os.path.join(keep, os.path.basename(path)))
    out = cv2.warpAffine(pic, np.float32([[1, 0, dxy[0]], [0, 1, dxy[1]]]), (W, H), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
    cv2.imwrite(path, out, [cv2.IMWRITE_JPEG_QUALITY, 95])


def make(photos, out, log_path=None, stance=False, model=None, cache=None, look=None, released=(), canvas=None, depend=False, frozen=(), scale_to=None, relink=False):
    """write the guides of the stage to draw now into `out` (one PNG per photo, guides.md, stage.json); returns the
    status without the photo cache. log_path: where the failed tries of every photo are kept (default: in `out`).
    next_step keeps one for the whole avatar: a photo let through after MAX_TRIES stays let through in the next
    version, which copies the photos (a retouch round used to start its three tries again)"""
    os.makedirs(out, exist_ok=True)
    log_path = log_path or os.path.join(out, 'stage_log.json')
    log = json.load(open(log_path, encoding='utf-8')) if os.path.exists(log_path) else {}
    before_ = json.dumps(log)
    st = status(photos, log, stance, model, cache, released, depend, frozen, relink)
    # a photo that misses only because the figure is in the wrong place: moved onto the model picture it was drawn on and
    # measured again; if every item passes it is kept, as the image tool's drawing (the person, 2026-12-05: 「如果shift 就
    # 可以解決問題的，我們就shift 一下，就把它當AI 生成的」). Gemini avatar_001 v179's right side: the whole figure 20 mm
    # forward, its depth within 1-4 mm of the model's, failed as a "side face 29 mm off"
    shifted = {}
    for n in list(st.get('redo') or []):
        why_ = {r['item'] for r in st['results'] if r['photo'] == n and r['level'] == 'FAIL'}
        tool_ = os.path.join(out, f'{n}_tool.png')
        if n == FULL[0] or n in released or not why_ or why_ <= {'前面的照片改了（依賴）', '大小', '檔案'} or not os.path.isfile(tool_):
            continue
        path_ = os.path.join(photos, n + '.jpg')
        dxy = shift_offset(cv2.imread(path_), cv2.imread(tool_))
        if dxy is None:
            continue
        keep_ = os.path.join(os.path.dirname(os.path.abspath(photos)), SHIFT_DIR)
        trial = json.loads(before_)
        shift_photo(path_, dxy, keep_)
        st2 = status(photos, trial, stance, model, cache, released, depend, frozen, relink)
        if n in (st2.get('redo') or []) or st2.get('stage') is not None and st2['stage'] < st['stage']:
            shutil.copyfile(os.path.join(keep_, n + '.jpg'), path_)      # not enough: the photo as it was drawn
            os.remove(os.path.join(keep_, n + '.jpg'))
            continue
        shifted[n] = dxy; log.clear(); log.update(trial); st = st2; before_ = json.dumps(log)
    json.dump(log, open(log_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    st['shifted'] = shifted
    P = st.pop('P')
    try:
        record_fails(out, st, P)                   # before the guides it was drawn on are made again
    except Exception:
        pass
    for f in os.listdir(out):                      # the guides of earlier stages were made from photos since redrawn
        if f.endswith(('_guide.png', '_tool.png', '_model_head.png')):
            os.remove(os.path.join(out, f))
    lines = [f'# 輪廓圖：{stage_name(st["stage"])}（階段 1 照片，分 1.1–1.{len(STAGES)} 畫）　{st["title"]}' if st['stage'] else '# 33 張都畫好了：跑 run_all', '']
    if shifted:
        lines += ['**程式移過位置、量過了的照片**（只差在整個人的位置：照它交的模型圖移好，當成生圖工具畫的收下；畫的原樣在 '
                  f'`{SHIFT_DIR}/`）：' + '、'.join(f'`{k}.jpg` 往{"右" if v[0] > 0 else "左"} {abs(v[0]):.0f} px、往{"下" if v[1] > 0 else "上"} {abs(v[1]):.0f} px'
                                                 for k, v in sorted(shifted.items())), '']
    files = {}; refs = {}; hand = {}
    look = look or {}          # {'sheet': the look sheet of a figure drawn again, 'heads': the folder of her old enlarged heads}
    if st['stage']:
        ctx = stage_context(P, st['key'], st['draw'], out, stance)
        L, whole, hull, shape, shape_why, curves, curves_why = (ctx[k] for k in ('L', 'whole', 'hull', 'shape', 'shape_why', 'curves', 'curves_why'))
        fails = {}
        for r in st['results']:
            if r['level'] == 'FAIL' and r['photo'] in st['redo']:
                fails.setdefault(r['photo'], []).append(r['msg'])
        if st['key'] == 'front':
            lines += ['照 `docs/Workflow-and-Validation.md#生圖規格` 畫**正面全身照 1 張**，'
                      f'存成 `{FULL[0]}.jpg`。之後的 32 張都從這一張長出來，所以這一張要最仔細：T 字姿勢（雙臂水平）、'
                      '人物高佔畫面 84.6%、上下左右置中、白色背景、沒有方向性的光。', '']
        for n in st['draw']:
            im, kind, extra = guide_image(P, n, st['key'], ctx, stance, st.get('follow'), st.get('fitted'))
            if im is not None:
                f = f'{n}_guide.png'; files[n] = f; tool = f
                cv2.imwrite(os.path.join(out, f), on_canvas(im, canvas))
                if kind in ('whole', 'pasted', 'head', 'first', 'lines', 'exact'):
                    # the image tool gets the model's picture alone; the guide with its points is for review (2026-12-05)
                    with plain():
                        clean = guide_image(P, n, st['key'], ctx, stance, st.get('follow'), st.get('fitted'))[0]
                    tool = f'{n}_tool.png'
                    cv2.imwrite(os.path.join(out, tool), on_canvas(clean if clean is not None else im, canvas))
                    extra = extra + [f'（交給生圖 AI 的是沒有點的 `{tool}`；有點的 `{f}` 是給你和 Claude 對照、檢查用的，不要交出去。）']
                if canvas and canvas > im.shape[0]:
                    extra = extra + [SAY['canvas'].format(c=canvas, f=im.shape[0], m=(canvas - im.shape[0]) // 2)]
                prompt = next((k for k in ('whole_prompt', 'pasted_prompt') if SAY[k] in extra), None)
                extra = [e for e in extra if e not in (SAY['whole_prompt'], SAY['pasted_prompt'])]   # in the one text below
                lines += [f'## `{n}.jpg`　輪廓圖 `{f}`', '', SAY['lines_side' if kind == 'lines' and st['key'] == 'sides' else kind], ''] + [x for e in extra for x in (e, '')]
                refs[n] = references(n, P)
                # what is handed to the image AI for this photo, MAX_IMAGES at most (Gemini's tool takes three): its
                # guide, the model from five sides (the user, 2026-11-30: "模型圖很重要"), and one picture for the look:
                # the nearest photo it comes from; for the front photo of a figure drawn again, her look sheet; for an
                # enlarged head, her old enlarged head of the same angle. The user: what is not needed is left out
                # The user, later the same day: the model from five sides goes with the front photo only ("畫正面照的
                # 時候要模型圖，之後的就不用"): every later guide has the model under its lines already, and the place is
                # better used for a second photo she is drawn from
                old_head = os.path.join(look['heads'], n + '.jpg') if look.get('heads') else None
                more = []
                if st['key'] == 'front' and st.get('follow') and not st.get('fitted') and not wears():
                    if look.get('sheet'):
                        more = [(look['sheet'], '長相表：這個人原本的樣子，裁成三塊（放大的頭、上衣、褲子）。臉、表情、眉毛、髮型髮色、膚色、'
                                                 '衣服的款式和顏色照它；姿勢和在畫面裡的位置照底圖的線')]
                elif st['key'] == 'front':
                    more = [(os.path.join(os.path.abspath(out), SHEET_FILE), '模型的五個方向：只當參考，讓它知道身體有多厚。這張是縮小後五個方向排在一起，比例和底圖不一樣：不可以一個像素對一個像素地照它')]
                    if look.get('sheet'):
                        more += [(look['sheet'], '長相表：這個人原本的樣子，裁成三塊（放大的頭、上衣、褲子）。臉、表情、眉毛、髮型髮色、膚色、'
                                                 '衣服的款式和顏色照它；**身材、姿勢、頭的大小、五官的位置不要照它，照模型圖**')]
                else:
                    src = list(refs[n])
                    # the person, 2026-12-05: 「背面需要原圖，之後的就不要了」「側面背面的第三張，就是正面圖」「45度就是第一張是0度跟
                    # 第二張90度」: after the model, the back gets the model from five sides and the front photo (below); a side the photo
                    # drawn just before it and the front photo; a diagonal the two level photos it lies between
                    if st['key'] == 'sides':                  # the front photo, then the one drawn just before (「側面的23對調」)
                        src = [r for r in ([FULL[0], FULL[180]] if n == FULL[90] else [FULL[0], FULL[90]]) if P.has(r)]
                    if st['key'] == 'back':
                        # the model, the model from five sides as with the front photo, then the front photo (the
                        # person, 2026-12-05: 「背面也要跟正面一樣，2nd 也是 模型的五個方向」「只改第二個，第三不動」)
                        src = [FULL[0]] if P.has(FULL[0]) else []
                        more = [(os.path.join(os.path.abspath(out), SHEET_FILE), '模型的五個方向：只當參考，讓它知道身體有多厚。這張是縮小後五個方向排在一起，比例和底圖不一樣：不可以一個像素對一個像素地照它')]
                    elif st['key'] == 'diagonals':
                        a_ = next(a for a in ANGLES if FULL[a] == n)
                        src = [FULL[b] for b in {45: (0, 90), 135: (180, 90), 225: (180, 270), 315: (0, 270)}[a_] if P.has(FULL[b])]
                    if st['key'] == 'heads':
                        src = [r for r in src if not r[:2].isdigit() or r == FULL[0]]     # the same-angle photo is the guide itself
                        if old_head and os.path.isfile(old_head):
                            more = [(old_head, '這個人原本同一個角度的頭部放大圖：長相、髮型、膚質、光影、寫實的程度照它')]
                    if kind in ('pasted', 'whole') and st['key'] == 'tilted':
                        # a tilted photo on a pasted guide: her body is in the guide in her colours, and what is missing
                        # is the head. Handed the level full-body photo of the same angle, the image tool gave that
                        # photo back (Gemini avatar_001 v069: 8 of 9 drawings were the level photo, to the pixel; with
                        # the enlarged head of the angle in its place, v065 had 13 of 16 right at the first try)
                        head_ = f'head_{int(n.split("_")[1][:3]):03d}deg'
                        ring_, a_ = n.split('_')[0], int(n.split('_')[1][:3])
                        level_ = FULL.get(a_)
                        if kind == 'whole':
                            # on the model's picture: the second is the level photo of the same angle, the third a photo of
                            # the same tilt, the nearest angle already drawn (the person, 2026-12-05: 「仰角：2nd 同角度，3rd
                            # 同仰角」). On a pasted guide the tool gave the level photo back (v069); the base is the
                            # model's picture now, and the words say what to take from it and what not
                            src = []
                            if n in LEVEL_COPIED and P.has(head_) and P.image(head_) is not None:
                                more.append((os.path.join(os.path.abspath(photos), head_ + '.jpg'),
                                             '同角度的頭部放大圖（之前畫好的）：只照這個人的臉、膚色、髮色和髮絲；'
                                             '它是放大的頭：構圖、大小、相機都不要照它，全身照底圖畫'))
                            elif level_ and P.has(level_) and P.image(level_) is not None:
                                more.append((os.path.join(os.path.abspath(photos), level_ + '.jpg'),
                                             '同角度的水平全身照（最接近的、之前畫好的圖）：這個人、膚色、髮色、衣服的顏色和布料照它；它是平視的：'
                                             '相機的俯仰角、構圖和大小不要照它，照底圖，不要把這一張交回來'))
                            # drawn before it in the ring's order (the level order), the nearest angle; of two as near,
                            # the one drawn first, as the level 135° takes the back before the side (references)
                            same = tilted_source(n)
                            same = same if same and P.has(same) and P.image(same) is not None else None
                            if same:
                                more.append((os.path.join(os.path.abspath(photos), same + '.jpg'),
                                             '同一個俯仰角、最接近的角度、已經畫好的照片：從這個高度看的樣子、膚色、衣服的顏色和布料照它；'
                                             '相機的水平角度、人物的位置和大小不要照它，照底圖'))
                            else:
                                # none of its ring drawn yet: the other ring at this angle, else the nearest level photo;
                                # never a close-up (the person, 2026-12-06: 「Gemini input 3的圖不應該是放大圖」)
                                other_ = [f'{r_}_{a_:03d}deg' for r_ in ct.RING_TILT if r_ != ring_]
                                near_ = [FULL[b] for b in sorted(ANGLES, key=lambda b: (min(abs(b - a_), 360 - abs(b - a_)), b)) if b != a_]
                                alt_ = next((r for r in other_ + near_ if P.has(r) and P.image(r) is not None), None)
                                if alt_:
                                    more.append((os.path.join(os.path.abspath(photos), alt_ + '.jpg'),
                                                 '已經畫好的另一張照片（最接近的）：這個人、膚色、髮色、衣服的顏色和布料照它；'
                                                 '相機的角度、人物的位置和大小不要照它，照底圖'))
                        elif P.has(head_) and P.image(head_) is not None:
                            more.append((os.path.join(os.path.abspath(photos), head_ + '.jpg'),
                                         '這個人同一個角度的頭部放大圖：**只用它補底圖上灰色的頭**（臉、頭髮、髮型）。'
                                         '身體、衣服、位置、大小、相機的角度全部照底圖，不要照這一張的構圖'))
                            src = []
                    for r in src:
                        ref = os.path.join(os.path.abspath(photos), r + '.jpg')
                        if canvas and im is not None and canvas > im.shape[0] and os.path.isfile(ref):
                            # a tool that draws on a wider canvas: the photo it is shown lies on that canvas too. Handed
                            # as it is kept (cut to the frame, the figure filling more of it), the tool follows the
                            # photo's framing, not the guide's: ChatGPT avatar_001 v098 drew every photo after the
                            # front one too large (the back's head at the top edge), 24 photos let through unmet
                            pic = cv2.imread(ref)
                            if pic is not None and pic.shape[0] < canvas:
                                ref = os.path.join(os.path.abspath(out), f'ref_{r}.jpg')
                                cv2.imwrite(ref, on_canvas(pic, canvas), [cv2.IMWRITE_JPEG_QUALITY, 95])
                        # from another angle: what is the same is the person, not the picture (Gemini avatar_001 v179: the
                        # right side handed the left one came back with the head tilted up and the waist 22 mm too deep)
                        other = {FULL[90]: FULL[270], FULL[270]: FULL[90]}.get(n) == r
                        more.append((ref, ('另一側已經畫好的照片，從另一側拍的，左右相反：**這是同一個人**，臉、膚色、髮色、衣服的顏色和布料照它；'
                                           '不要把它翻過來照抄，臉、頭的角度和身體的厚度照底圖' if other else
                                           '已經畫好的照片：**這是同一個人**，臉、髮型、膚色、衣服的款式和顏色要和它一模一樣；'
                                           '它是從別的角度拍的：人朝的方向、頭的角度和構圖不要照它，照底圖')
                                          + ('（放在和底圖一樣大的畫布上：人物的大小和位置也和底圖一致）' if os.path.basename(ref).startswith('ref_') else '')))
                hand[n] = [(os.path.join(os.path.abspath(out), tool), '底圖：只有規格的線（頭頂、腳底、中線），人物站在線上' if kind == 'frame'
                            else '底圖：已經畫好的水平照貼到模型上、從這個角度看的樣子，照它畫' if kind == 'pasted'
                            else '底圖：模型（戴著頭髮、穿著衣服）從這張照片的相機看到的樣子，位置、大小、姿勢、頭髮和衣服的邊都照它' if kind == 'whole'
                            else ('底圖：模型圖，直接拿它生成正面照：在它上面原地畫，人的外形、位置、大小、姿勢、身材、五官的位置都照它'
                                  + ('；頭髮照它：沒有瀏海，額頭露出來，頭髮往後梳成模型的髮髻' if wears_hair() else '')) if kind == 'first'
                            else '底圖：同角度全身照的頭放大 4 倍，只補細節' if kind == 'head'
                            else '底圖：模型圖，這個人物的模型從這張照片的相機看到的樣子，身體的外形、位置、大小、姿勢、頭髮和衣服的邊都照它')] + more
                if st['key'] == 'heads':
                    # the model's head at the close-up's framing (the person, 2026-12-05: 「一定要有模型圖。模型圖有更多的細節」)
                    try:
                        mh = model_head(P, int(n[5:8]), None if stance else L)
                        if mh is not None:
                            # the first image is the model, matching to the pixel; then the drawings nearest it, nearest
                            # first (the person: 「第一張就是可以100% match 的模型圖」, 「第二張是最接近的第一張之前產生的圖，
                            # 第三張是最接近的第二張之前產生的圖」)
                            f_ = f'{n}_model_head.png'; cv2.imwrite(os.path.join(out, f_), on_canvas(hair_seen(mh, int(n[5:8])), canvas))
                            hand[n][0] = (os.path.join(os.path.abspath(out), f_),
                                          '底圖：模型的頭，同一個角度、和這張放大圖完全一樣的框，用 4 倍解析度直接畫的：頭的大小、位置、朝向、臉型和下巴、'
                                          '耳朵、髮型和髮髻都照它，在它上面原地畫；灰色的皮膚和臉換成這個人的臉和膚色')
                            # then the full-body photo of the same angle and the frontal close-up (the person: 「放大圖：全身圖+正面放大圖」)
                            full_ = os.path.join(os.path.abspath(photos), FULL[int(n[5:8])] + '.jpg')
                            # the back of the head: the close-up beside it. ChatGPT avatar_001 v181: the full-body back photo
                            # has a bun half the model's, and the close-up drawn with it had that bun again
                            side_ = os.path.join(os.path.abspath(photos), 'head_135deg.jpg')
                            if n == 'head_180deg' and os.path.isfile(side_):
                                hand[n].insert(1, (side_, '旁邊角度（左後）的頭部放大圖（之前畫好的）：同一個人的髮髻、髮色和髮絲照它，髮髻一樣大、一樣飽滿；'
                                                          '角度照底圖：從正後面看，髮髻正對鏡頭'))
                            elif os.path.isfile(full_):
                                hand[n].insert(1, (full_, '同角度的全身照（最接近的、之前畫好的圖）：這個人在這個角度的臉、膚色、髮色和髮絲照它；'
                                                          '它是全身照，構圖和大小不要照它，照底圖（只畫頭）'))
                            seen_ = set(); hand[n] = [h for h in hand[n] if not (h[0] in seen_ or seen_.add(h[0]))]
                            hand[n] = [h for h in hand[n] if os.path.basename(h[0]) not in ('head_000deg.jpg',) or n != 'head_000deg']
                    except Exception:
                        pass
                # drawn again: images 1 and 2 as the first time, the third the photo to improve (the person, 2026-12-05:
                # 「重畫就是把第三張換成現有的，要改善的圖」), the front and the back excepted (「正面背面，不能套用要改善的圖」).
                # A stage redraw kept the first time's third (Gemini avatar_001 v181, the left side: the back photo)
                own_ = os.path.join(os.path.abspath(photos), n + '.jpg')
                # drawn anew with the first time's images, never the drawing to improve (the person, 2026-12-06: 「重畫改成真的
                # 完全重畫，不要給上次錯誤的」); it is kept beside the guides to tell a drawing handed back unchanged (UNCHANGED)
                if n in fails and n not in (FULL[0], FULL[180]) and os.path.isfile(own_):
                    # a copy beside the guides, as it is now: the executor puts its new drawing over photos/<n>.jpg, and
                    # the fail pack then showed the new drawing as the photo it was to improve (ChatGPT avatar_001 v160,
                    # 2026-12-06: the left side's packs, input 3 = output)
                    # On a canvas (an image tool that draws N x N) it lies on the canvas like the other references:
                    # handed at 1024 against a 1254 base, the left side was drawn 107 mm too tall twice
                    snap_ = os.path.join(os.path.abspath(out), f'{n}_to_improve.jpg')
                    if canvas:
                        cv2.imwrite(snap_, on_canvas(cv2.imread(own_), canvas))
                    else:
                        shutil.copyfile(own_, snap_)
                    hand[n] = [h for h in hand[n] if h[0] not in (own_, snap_)]
                hand[n] = hand[n][:MAX_IMAGES]
                if canvas:
                    # every image handed with the base lies on the same canvas, at the same scale: ChatGPT avatar_001 v160
                    # (2026-12-06) was handed its tilted photos' level photo and neighbour at 1024 beside a 1254 base, the
                    # person 22 % larger than on the base, and drew them 20-31 % too wide (the person: 「ChatGPT input 2 /
                    # input 3 為什麼比較大」). Only the references of the full-body stages were put on the canvas
                    for k_, (path_, what_) in enumerate(hand[n][1:], 1):
                        pic_ = cv2.imread(path_) if path_.lower().endswith(('.jpg', '.jpeg', '.png')) and os.path.isfile(path_) else None
                        if pic_ is None or pic_.shape[0] >= canvas:
                            continue
                        ref_ = os.path.join(os.path.abspath(out), 'ref_' + os.path.splitext(os.path.basename(path_))[0] + '.jpg')
                        cv2.imwrite(ref_, on_canvas(pic_, canvas), [cv2.IMWRITE_JPEG_QUALITY, 95])
                        hand[n][k_] = (ref_, what_ + ('' if '畫布' in what_ else '（放在和底圖一樣大的畫布上：人物的大小和位置也和底圖一致）'))
                # each image says its size in pixels, and so does the photo to draw (the person, 2026-12-06: 「每一個ref 都要寫他是
                # 1024x1024，要他輸出的也要寫1024x1024」: ChatGPT's tool, handed 1024 images and no size, drew at 1254 and
                # enlarged the person 20 %, ChatGPT avatar_001 v160 low20_270deg)
                for path_, _ in hand[n]:
                    if os.path.basename(path_) == SHEET_FILE and not os.path.exists(path_):
                        try:                                            # drawn below; its size is said here
                            import shape_guide
                            cv2.imwrite(path_, shape_guide.model_sheet(ct.FRAME_SPEC))
                        except Exception:
                            pass
                if scale_to:
                    # an image tool that draws only at its own size (ChatGPT: 1254): every image is handed enlarged to it
                    # and what it draws is reduced to the flow's size afterwards (photo_size.py --scale), so the work stays
                    # at 1024 and no size is said in the words (the person, 2026-12-06: 「ChatGPT 這條路就是在生圖前 input
                    # scale up, 生的圖 output scale down, 所以核心處理都是1024x1024, input text 就不要寫1024 這些字」)
                    big_ = os.path.join(os.path.abspath(out), f'tool_{int(scale_to)}')
                    for k_, (path_, what_) in enumerate(hand[n]):
                        pic_ = cv2.imread(path_) if path_.lower().endswith(('.jpg', '.jpeg', '.png')) and os.path.isfile(path_) else None
                        if pic_ is None or pic_.shape[0] != pic_.shape[1] or pic_.shape[0] == int(scale_to):
                            continue
                        os.makedirs(big_, exist_ok=True)
                        dst_ = os.path.join(big_, os.path.basename(path_))
                        cv2.imwrite(dst_, cv2.resize(pic_, (int(scale_to), int(scale_to)), interpolation=cv2.INTER_CUBIC),
                                    [cv2.IMWRITE_JPEG_QUALITY, 95] if dst_.lower().endswith(('.jpg', '.jpeg')) else [])
                        hand[n][k_] = (dst_, what_)
                px_ = [None if scale_to else size_of(path) for path, _ in hand[n]]
                out_px = None if scale_to else (canvas and (canvas, canvas) or px_[0] if hand[n] else None)
                lines += [f'**交給生圖 AI 的圖：就這 {len(hand[n])} 張，不多不少（生圖工具一次最多收 {MAX_IMAGES} 張）。** 參考照片不要裁切、不要換成別張：'] \
                    + [f'{i}. `{path}`　' + (f'（{px_[i - 1][0]} × {px_[i - 1][1]} 像素）' if px_[i - 1] else '') + what
                       for i, (path, what) in enumerate(hand[n], 1)] + ['']
                # the one text that goes with them (the person, 2026-12-05: 「給AI 生圖的文字要交代場景、每張參考圖怎麼用」)
                shown = [(('底圖 ' if i == 0 else '') + f'`{os.path.basename(path)}`', hair_words(worn_words(what.split('：', 1)[1] if i == 0 and '：' in what else what)))
                         for i, (path, what) in enumerate(hand[n])]
                shown_en = [(('Base image ' if i == 0 else 'Image ') + f'`{os.path.basename(path)}`', use_en(hair_words(worn_words(what))))
                            for i, (path, what) in enumerate(hand[n])]
                # each photo handed with it says where its camera stood, so the tool takes it as the reference for this
                # photo's camera (the person, 2026-12-06: 「描述這張圖的相機位置，讓他做為要生成新相機位置的參考圖」: the
                # tilted photos of both executors were drawn as their level photo, Gemini avatar_001 v182, ChatGPT v160)
                here = camera_of(n)
                told_wrong = set()                                # images whose camera is said to be wrong (tilted photos)
                if here and st['key'] == 'tilted' and shown:
                    # the person, 2026-12-06: 「第一張圖補寫：是正確的交代相機位置、角度，第二張圖補寫：錯誤的相機位置、角度」
                    # (Gemini avatar_001 v182 drew its low20 photos 42 times as their level photo, the second image)
                    shown[0] = (shown[0][0], f'（這一張的相機位置和角度是對的：{here[0]}。）' + shown[0][1])
                    shown_en[0] = (shown_en[0][0], f'(This image has the right camera place and angle: {here[1]}.) ' + shown_en[0][1])
                    for k_ in range(1, len(shown)):              # 「第 3張前面也要寫跟第2張一樣的」
                        cam2 = camera_of(hand[n][k_][0])
                        if cam2 and cam2 != here:
                            told_wrong.add(k_)
                            shown[k_] = (shown[k_][0], f'（這一張的相機位置和角度是錯的：{cam2[0]}。要用第一張的相機位置和角度：{here[0]}）' + shown[k_][1])
                            shown_en[k_] = (shown_en[k_][0], f'(This image has the wrong camera place and angle: {cam2[1]}. Use the camera place '
                                            f'and angle of the first image: {here[1]}) ' + shown_en[k_][1])
                for i_ in range(1, len(shown)):
                    # ... and only that: 「照它的樣子，畫成這一張相機看到的」 read as "draw it as this one" beside "its camera
                    # is wrong" (Gemini avatar_001 v183, low20_135deg handed back its level photo twice in four; the
                    # person, 2026-12-06: 「沒有錯才是retry」)
                    cam = camera_of(hand[n][i_][0])
                    if cam and here and i_ not in told_wrong:
                        shown[i_] = (shown[i_][0], f'（這張的{cam[0]}；這一張要畫的是{here[0]}：照它的樣子，畫成這一張相機看到的）' + shown[i_][1])
                        shown_en[i_] = (shown_en[i_][0], f'(photographed with {cam[1]}; this photo is taken with {here[1]}: '
                                        'the reference for the person as seen from that camera, to be drawn as this camera sees her) ' + shown_en[i_][1])
                if canvas and shown:
                    # the match is in pixels on the canvas the tool draws on (the person, 2026-12-06: 「ChatGPT 會有畫布大小不
                    # 一樣的問題，所以我們是以pixel 為單位定義match 模型圖，text input 要把這個描述清楚」)
                    fr_ = P.image(FULL[0]).shape[0] if P.has(FULL[0]) else canvas
                    m_ = (canvas - fr_) // 2
                    shown[0] = (shown[0][0], shown[0][1] + f'（底圖是 {canvas} × {canvas} 像素，照片是中間的 {fr_} × {fr_}，外圍四邊各 {m_} 像素留白：'
                                f'畫出來的圖也是 {canvas} × {canvas}，人物的每一條線都在底圖同一個像素的位置，不縮放、不移動；外圍留白，之後裁掉）')
                    shown_en[0] = (shown_en[0][0], shown_en[0][1] + f' (the base image is {canvas} x {canvas} pixels; the photo is its middle '
                                   f'{fr_} x {fr_}, a white margin of {m_} pixels on each side. Draw at {canvas} x {canvas}: every line of the '
                                   'person on the very pixel where the base image has it, not scaled, not moved; the margin stays white and is '
                                   'cut off afterwards)')
                for i_, wh_ in enumerate(px_):
                    if wh_:
                        shown[i_] = (shown[i_][0], f'（{wh_[0]} × {wh_[1]} 像素）' + shown[i_][1])
                        shown_en[i_] = (shown_en[i_][0], f'({wh_[0]} x {wh_[1]} pixels) ' + shown_en[i_][1])
                if out_px and not canvas:
                    shown[0] = (shown[0][0], shown[0][1] + f'（畫出來的圖也是 {out_px[0]} × {out_px[1]} 像素：人物的每一條線都在底圖同一個像素的位置，'
                                '不放大、不縮小、不移動）')
                    shown_en[0] = (shown_en[0][0], shown_en[0][1] + f' (Draw at {out_px[0]} x {out_px[1]} pixels, the same size as the base image: '
                                   'every line of the person on the very pixel where the base image has it; not enlarged, not shrunk, not moved)')
                px_words = f'，{out_px[0]} × {out_px[1]} 像素' if out_px else ''
                px_en = f', {out_px[0]} x {out_px[1]} pixels' if out_px else ''
                lines += ['（連同上面這幾張圖交出去；上面的說明是給你看的。）', '',
                          tool_words(n, ('重畫' if n in fails else '畫') + f'一張照片（{n}{px_words}）。', shown,
                                     prompt_body(prompt) if prompt else None, fix_words(fails.get(n, [])),
                                     '；'.join(fails.get(n, [])),
                                     dict(task=(f'Draw this photo again ({n}{px_en}). {AGAIN_EN}' if n in fails else f'Draw a photo ({n}{px_en}).'), images=shown_en,
                                          how=prompt_body(prompt, True) if prompt else None, fixes=fix_words(fails.get(n, []), True))), '']
            elif n in fails:
                lines += [f'## `{n}.jpg`', '']
            if n in fails:
                lines += ['上一次畫的沒有照著線（重畫是照底圖重新畫一張：上一次畫的那張不交給生圖工具，也不要拿它來改）：'] \
                    + [f'- {m}' for m in fails[n]] + ['']
        if shape is None and shape_why and st['key'] in ('diagonals', 'tilted'):
            lines += [f'（這一段沒有衣服的邊線：{shape_why}。照其餘的線畫。）', '']
        if st.get('model'):
            import model_build
            lines += [f'**這個人物的模型身材：{model_build.words(st["model"])}。** 畫的時候身材照這個：不要畫得更豐滿或更瘦。'
                      '（罩杯是用胸部的體積定的；模型是 MakeHuman 的標準女性身體調成這個身材。）', '']
        # the model from every side, on one sheet beside the guides (the user, 2026-11-29: then the information is
        # complete; a front view alone does not show how deep the chest is); 2026-11-30: with the front photo only
        try:
            if st['key'] not in ('front', 'back'):      # the back as the front (the person, 2026-12-05)
                raise LookupError
            import shape_guide
            sheet = os.path.join(out, SHEET_FILE)
            if not os.path.exists(sheet):
                cv2.imwrite(sheet, shape_guide.model_sheet(ct.FRAME_SPEC))          # each view the size the SOP asks for
            st['sheet'] = sheet
            lines += [f'**模型的五個方向：`{SHEET_FILE}`。** 同一個模型從正面（中間）、她的左側（右邊那格）、她的右側（左邊那格）、'
                      '上面、下面看的樣子，像零件的三視圖那樣排：每一張放在「從那一邊看」的位置，五張同一個比例、縮小到一起放進一張圖（和照片的比例不一樣，不能一個像素對一個像素）。'
                      '這張**只是參考，不要照著它畫成一張圖**：畫正面照和背面照時交給生圖 AI（清單裡有它），讓它知道這個身體從別的方向看有多厚：'
                      '胸往前多少、臀往後多少、腰有多細都照模型，不要畫得比模型豐滿或單薄（從正面看不出厚度，畫錯了要到側面才對不上）。', '']
        except Exception:
            pass
        lines += ['每一張要交給生圖 AI 的圖，上面各自列了：照清單給，不多不少。後面的照片是從前面的照片長出來的，'
                  '不給它看前面的照片，它會畫出另一個人。**交出去的照片上不能留下任何線、框或文字**（那是給你看的）。'
                  '同一個人物、同樣的衣服與光線；規格其餘的部分照 `docs/Workflow-and-Validation.md#生圖規格`。',
                  f'畫好的照片放進 `{os.path.abspath(photos)}`，檔名如上，再跑一次 next_step。', '']
    if st['misnamed']:
        lines += ['**檔名不對的照片（已經畫了，改檔名就好，不用重畫）：**'] + [f'- `{f}` 要改成 `{n}.jpg`（JPEG 格式、小寫 .jpg）'
                                                                    for n, f in sorted(st['misnamed'].items())] + ['']
    open(os.path.join(out, 'guides.md'), 'w', encoding='utf-8').write(hair_words(worn_words('\n'.join(lines))))
    st['files'] = files; st['guides'] = os.path.join(out, 'guides.md'); st['references'] = refs
    st['hand'] = {n: [path for path, _ in v] for n, v in hand.items()}
    json.dump({k: v for k, v in st.items()}, open(os.path.join(out, 'stage.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return st


def main(argv=None):
    ap = argparse.ArgumentParser(description=f'guides {__version__}：先給輪廓再畫')
    ap.add_argument('photos'); ap.add_argument('out', nargs='?')
    ap.add_argument('--check', action='store_true', help='每一段都量，只印結果，不寫圖')
    ap.add_argument('--stance', action='store_true', help='左側面照也量有沒有照著模板的側面外形（照模板畫的 avatar）')
    ap.add_argument('--version', action='version', version=f'guides {__version__}')
    a = ap.parse_args(argv)
    if a.check or not a.out:
        P = Photos(a.photos)
        for i, (key, title, names) in enumerate(STAGES):
            print(f'{stage_name(i + 1)} {title}：{sum(P.has(n) for n in names)}/{len(names)} 張')
            for r in check_stage(P, key, a.stance):
                print(f'  [{r["level"]}] {r["photo"]} {r["item"]}: {r["value"]:+g}{r["unit"]}（門檻 {r["limit"]:g}）{r["msg"]}')
        return 0
    st = make(a.photos, a.out, stance=a.stance)
    print(f'{stage_name(st["stage"])} {st["title"]}：要畫 {"、".join(st["draw"])}；說明在 {st["guides"]}' if st['stage']
          else '33 張都畫好了：跑 run_all')
    return 0


if __name__ == '__main__':
    sys.exit(main())
