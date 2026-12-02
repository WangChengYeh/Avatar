#!/usr/bin/env python3
"""garment_pictures.py — the two pictures that say what the figure wears: her clothes alone, as the image tool draws
them from her front photo and from her back photo.

The person, 2026-12-03: 「可以請 AI 只把衣服畫出來」「要 AI 根據正背面圖，畫出衣服正背圖」. Telling a pink top from
shaded skin by colour, in the photo itself, went wrong where the shadow fell (Gemini avatar_001: the back armhole). The
image tool knows what a garment is: it is asked for the same picture with everything but the clothes taken away. Where
that picture is not white is the garment; the program no longer has to guess.

    <workspace>/garments/garment_front.jpg, garment_back.jpg     the two pictures
    <workspace>/garments/source_front.jpg, source_back.jpg       the photos they are drawn from (copies)
    <workspace>/garments/衣服圖_怎麼畫.md                          what to hand the image tool, and the words

    worn(picture)                 where the picture has a garment (a mask)
    check(picture, photo)         [what is wrong with a garment picture], empty when it can be used
    status(ws, photos)            {name: None (not drawn) | [what is wrong]}
    request(ws, photos)           writes the folder; returns the file to read"""
import os
import shutil

import cv2
import numpy as np

import ease

FOLDER = 'garments'
NAMES = {'front': ('01_000deg_front', 'garment_front', '正面'), 'back': ('05_180deg_back', 'garment_back', '背面'),
         # the person, 2026-12-03: 「衣服的點要正面背面左側右側的點」「還要俯視」. From the front and the back alone, where
         # the garment goes round her side (under her arm) nothing is seen
         'left': ('03_090deg_left', 'garment_left', '左側面'), 'right': ('07_270deg_right', 'garment_right', '右側面'),
         'top': ('top', 'garment_top', '俯視')}
ANGLES = {'front': (0.0, 0.0), 'back': (180.0, 0.0), 'left': (90.0, 0.0), 'right': (270.0, 0.0), 'top': (0.0, 90.0)}   # (angle, tilt) of each
SHEET = '衣服圖_怎麼畫.md'
WHITE = 235                                            # a pixel with every channel above this is the white paper
OUT_FAIL = ease.rule('garment.OUT_FAIL', 0.03, scale=False)          # of the garment: drawn outside the photo's figure
AREA_MIN = ease.rule('garment.AREA_MIN', 0.08, kind='ge', scale=False)   # of the figure: less garment than this is no garment
AREA_MAX = ease.rule('garment.AREA_MAX', 0.85, scale=False)          # of the figure: more than this and the body was left in
TOP_AREA_MIN = 0.01                                    # of the figure: the least garment in the picture from above
COLOUR_FAIL = ease.rule('garment.COLOUR_FAIL', 30.0, scale=False)    # /255: the garment's colour against the photo's at the same place

WORDS = ('附上的圖是一張人物照。請畫出「同一張圖，只留下她穿的衣服」：\n'
         '- 留下：她身上的衣服（上衣和褲子），這個角度看得到多少就畫多少。每一件的位置、大小、形狀、顏色、皺褶都和附圖完全一樣，不要移動、不要放大縮小。\n'
         '- 去掉：人。皮膚、臉、頭髮、手臂、手、腳全部不要畫，那些地方是純白。\n'
         '- 背景純白，沒有影子、沒有地面、沒有文字。\n'
         '- 圖的大小和附圖一樣（同樣的寬和高）。\n'
         '畫出來應該像衣服自己浮在白紙上，擺的位置就是她穿著時的位置。')


def worn(picture):
    """where a garment picture has a garment: not the white paper, without specks"""
    m = (picture.min(2) < WHITE).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0


def figure(photo):
    """the photo's figure: everything that is not its white background"""
    import check_turnaround as ct
    return ct.segment(photo)[0] > 0


def check(picture, photo, least=None):
    """what is wrong with a garment picture drawn from `photo`, in words the executor can act on; [] when it can be used"""
    if picture is None:
        return ['讀不到這張圖']
    if picture.shape[:2] != photo.shape[:2]:
        return [f'大小是 {picture.shape[1]}×{picture.shape[0]}，要和照片一樣 {photo.shape[1]}×{photo.shape[0]}']
    g = worn(picture); f = figure(photo); bad = []
    k = max(3, int(round(0.006 * photo.shape[0]))) | 1
    near = cv2.dilate(f.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
    area = g.sum() / max(1, f.sum()); out = (g & ~near).sum() / max(1, g.sum())
    least = AREA_MIN if least is None else least
    if area < least:
        return [f'衣服只佔人物的 {100 * area:.1f}%（應 ≥ {100 * least:.0f}%）：衣服沒有畫出來']
    if area > AREA_MAX:
        bad.append(f'不是白色的地方佔人物的 {100 * area:.0f}%（應 ≤ {100 * AREA_MAX:.0f}%）：人還在圖裡，皮膚、頭髮要去掉')
    if out > OUT_FAIL:
        bad.append(f'衣服有 {100 * out:.1f}% 畫在照片的人物外面（應 ≤ {100 * OUT_FAIL:.0f}%）：衣服的位置或大小和照片不一樣')
    core = cv2.erode((g & f).astype(np.uint8), np.ones((k, k), np.uint8)) > 0
    if core.sum() > 100:
        diff = float(np.median(np.abs(picture[core].astype(int) - photo[core].astype(int)).max(1)))
        if diff > COLOUR_FAIL:
            bad.append(f'衣服的顏色和照片同一個地方差 {diff:.0f}／255（應 ≤ {COLOUR_FAIL:.0f}）：顏色要和照片一樣')
    return bad


def folder(ws):
    return os.path.join(ws, FOLDER)


def status(ws, photos):
    """{'front' | 'back': None when the picture is not there, else [what is wrong with it]}"""
    out = {}
    for key, (photo, name, _) in NAMES.items():
        p = os.path.join(folder(ws), name + '.jpg'); src = cv2.imread(os.path.join(photos, photo + '.jpg'))
        if src is None:                                # that photo is not drawn yet: its garment picture is not asked for
            continue
        # from above little of what she wears is seen (her shoulders and her bust): the least share is not asked of it
        out[key] = None if not os.path.isfile(p) else check(cv2.imread(p), src, least=TOP_AREA_MIN if key == 'top' else None)
    return out


def request(ws, photos, wrong=None):
    """write the folder the garment pictures are drawn in: the two source photos and the sheet. Returns the sheet"""
    d = folder(ws); os.makedirs(d, exist_ok=True); lines = ['# 衣服圖：請影像工具只把衣服畫出來', '',
        '這幾張圖（正面、背面、左側面、右側面、俯視）告訴程式這個人物穿什麼、穿到哪裡。程式會把衣服的邊線定在模型上，之後每一張輪廓圖的衣服線都從它來。', '',
        '每一張分開畫（一次只給影像工具一張圖）：', '']
    for key, (photo, name, word) in NAMES.items():
        src = os.path.join(photos, photo + '.jpg'); dst = os.path.join(d, f'source_{key}.jpg')
        if not os.path.isfile(src):
            continue
        shutil.copyfile(src, dst)
        lines += [f'## {word}', f'- 給影像工具的圖：`{dst}`', f'- 畫好存成：`{os.path.join(d, name + ".jpg")}`']
        if wrong and wrong.get(key):
            lines += ['- 上一張要改的地方：' + '；'.join(wrong[key])]
        lines += ['']
    lines += ['## 給影像工具的話（每一張都用這一段）', '', WORDS, '']
    path = os.path.join(d, SHEET); open(path, 'w', encoding='utf-8').write('\n'.join(lines))
    return path
