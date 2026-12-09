"""the head's figures of a release as pictures (the person, 2026-12-09: 「以後的release 就是要用圖示的呈現頭的數據」):

  report.jpg              the release's report (the person, 2026-12-09: 「用這種圖出release report」): the score and the tally, then every key
                          point of the face on the photo and on the result, one direction under the other
  head_data.jpg           one page for a phone: how many points pass, the outline (hair included) in eight directions, every point of the
                          face in five, and where each close-up's camera stood
  head_points.jpg         every key point of the face, photo and result (face_sheet)
  head_face_outline.jpg   the face's outline (face_sheet)
  head_outline.jpg        the whole head's outline, hair included (head_sheet)

usage: python body3d/head_data.py RUN_OUTPUT PHOTOS FOLDER [PREFIX]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, 'steps'), HERE]
import numpy as np
import acceptance, client_report as cr

FILES = ('report.jpg', 'head_data.jpg', 'head_points.jpg', 'head_face_outline.jpg', 'head_outline.jpg')
NAMES = {0: '正面 0°', 45: '左前 45°', 90: '左側面 90°', 135: '左後 135°', 180: '背面 180°', 225: '右後 225°', 270: '右側面 270°', 315: '右前 315°'}
W, K = 1080, 2                                           # px wide; drawn K times as large, then made smaller
PAPER, INK, SOFT, LINE, BLUE = '#fcfcfb', '#0b0b0b', '#52514e', '#e1e0d9', '#2a78d6'
LEVEL = {'PASS': ('#0ca30c', '過'), 'WARN': ('#fab219', '小心'), 'FAIL': ('#d03b3b', '跑掉')}


def level(mm):
    return 'FAIL' if mm > acceptance.OFF else 'WARN' if mm > acceptance.NEAR else 'PASS'


def tally(face):
    """({level: how many points and parts of the outline}, how many could not be measured)"""
    mm = [x for v in face.values() for _, x in [*v['points'], *v['outline'].items()]]; sure = [level(x) for x in mm if x is not None]
    return {k: sure.count(k) for k in LEVEL}, len(mm) - len(sure)


class Page:
    def __init__(self, tall):
        from PIL import Image, ImageDraw
        self.im = Image.new('RGB', (W * K, tall * K), PAPER); self.d = ImageDraw.Draw(self.im)

    def text(self, x, y, s, px=30, colour=INK, anchor='lm'):
        self.d.text((x * K, y * K), s, font=cr.font(px * K), fill=colour, anchor=anchor)

    def line(self, x0, y0, x1, y1, colour=LINE, wide=1):
        self.d.line([x0 * K, y0 * K, x1 * K, y1 * K], fill=colour, width=wide * K)

    def bar(self, x0, x1, y, tall=24, colour=BLUE):
        self.d.rounded_rectangle([x0 * K, (y - tall / 2) * K, max(x1, x0 + 4) * K, (y + tall / 2) * K], 4 * K, fill=colour, corners=(False, True, True, False))

    def dot(self, x, y, colour, r=8):
        for q, c in ((r + 2, PAPER), (r, colour)): self.d.ellipse([(x - q) * K, (y - q) * K, (x + q) * K, (y + q) * K], fill=c)

    def scale(self, x, per, most, top, bottom):
        for v in range(0, int(most) + 1):
            strong = v in (int(acceptance.NEAR), int(acceptance.OFF)); self.line(x + v * per, top, x + v * per, bottom, '#898781' if strong else LINE)
            self.text(x + v * per, bottom + 20, f'{v}' + (' mm' if v == int(most) else ''), 22, SOFT, 'mm')

    def save(self, out):
        from PIL import Image
        self.im.resize((W, self.im.height // K), Image.LANCZOS).save(out, quality=92)


def page(face, outline, title, out):
    """face: face_sheet's figures; outline: head_sheet's {angle: (mean mm, worst mm)}"""
    n, unsure = tally(face); angles = sorted(outline); views = [a for a in NAMES if a in face]; turns = [a for a in views if a]
    y2 = 380; y3 = y2 + 110 + 54 * len(angles) + 60; y4 = y3 + 140 + 92 * len(views) + 60; P = Page(y4 + 90 + 56 * len(turns) + 30)
    x0, x1 = 250, 1000
    P.text(40, 56, title, 40); P.line(40, 100, W - 40, 100)
    stats = [*((str(n[k]), LEVEL[k][1], LEVEL[k][0]) for k in LEVEL), (f'{np.mean([m for m, _ in outline.values()]):.1f} mm', '輪廓平均差', None)]
    for (big, small, colour), x in zip(stats, (40, 250, 460, 670)):
        P.text(x, 170, big, 64)
        if colour: P.dot(x + 10, 235, colour)
        P.text(x + (30 if colour else 0), 235, small, 28, SOFT)
    P.text(40, 295, f'臉 {sum(n.values())} 項：過 ≤ {acceptance.NEAR:g} mm，跑掉 > {acceptance.OFF:g} mm' + (f'；另有 {unsure} 項量不準' if unsure else ''), 26, SOFT)
    P.line(40, 335, W - 40, 335)

    P.text(40, y2, '頭的輪廓（含頭髮）和照片平均差幾 mm', 34); top = y2 + 55; bottom = top + 54 * len(angles); most = max(6, np.ceil(max(m for m, _ in outline.values()))); per = (x1 - x0) / most
    P.scale(x0, per, most, top, bottom)
    for i, a in enumerate(angles):
        y = top + 27 + 54 * i; m = outline[a][0]; P.text(40, y, NAMES[a], 28); P.bar(x0, x0 + m * per, y); P.text(x0 + m * per + 10, y, f'{m:.1f}', 26)

    P.text(40, y3, '臉的每一個點差幾 mm（一點一個，越左邊越準）', 34)
    for (colour, said), x in zip(LEVEL.values(), (40, 150, 290)): P.dot(x + 8, y3 + 46, colour); P.text(x + 26, y3 + 46, said, 26, SOFT)
    top = y3 + 80; bottom = top + 92 * len(views); every = [mm for a in views for _, mm in face[a]['points'] if mm is not None]
    most = max(6, np.ceil(max(every, default=0))); per = (x1 - x0) / most; P.scale(x0, per, most, top, bottom)
    for i, a in enumerate(views):
        y = top + 34 + 92 * i; P.text(40, y, NAMES[a], 28); pts = sorted((mm, k) for k, mm in face[a]['points'] if mm is not None); row = []
        for mm, k in pts:                                # points that would cover each other stand one above the other
            x = x0 + mm * per; up = next(u for u in range(99) if all(abs(x - z) >= 15 or u != v for z, v in row)); row.append((x, up)); P.dot(x, y + 14 - 13 * min(up, 5), LEVEL[level(mm)][0], 6)
        if pts:
            x = x0 + pts[-1][0] * per; right = x > 780; P.text(x, y + 36, f'最差：{pts[-1][1]} {pts[-1][0]:.1f}', 24, SOFT, 'rm' if right else 'lm')

    P.text(40, y4, '頭部放大圖：相機真正的角度（差 10° 以上要重畫）', 34)
    for i, a in enumerate(turns):
        y = y4 + 62 + 56 * i; t = face[a].get('turn'); P.text(40, y, NAMES[a], 28)
        P.text(x0, y, '量不準，照檔名比' if t is None else f'實際 {a + t:.0f}°，差 {abs(t):.1f}°', 28, SOFT)
    P.save(out)


def report(face, outline, points, title, facts, out):
    """the report: the title, the facts, the tally, and under them the sheet of key points"""
    from PIL import Image
    sheet = Image.open(points).convert('RGB'); sheet = sheet.resize((W, round(sheet.height * W / sheet.width)), Image.LANCZOS)
    n, unsure = tally(face); bad = [f'{NAMES[a]} {k} {mm:.1f} mm' for a in NAMES if a in face for k, mm in [*face[a]['points'], *face[a]['outline'].items()] if mm is not None and level(mm) == 'FAIL']
    lines = [*facts, '跑掉的：' + ('沒有' if not bad else '、'.join(bad[:4]) + (f'，還有 {len(bad) - 4} 項' if len(bad) > 4 else ''))]
    wrap = [x[i:i + 38] for x in lines for i in range(0, len(x), 38)]
    tall = 290 + 42 * len(wrap); P = Page(tall); P.text(40, 56, title, 40); P.line(40, 100, W - 40, 100)
    stats = [*((str(n[k]), LEVEL[k][1], LEVEL[k][0]) for k in LEVEL), (str(unsure), '量不準', None), (f'{np.mean([m for m, _ in outline.values()]):.1f} mm', '頭的輪廓平均差', None)]
    for (big, small, colour), x in zip(stats, (40, 220, 400, 580, 780)):
        P.text(x, 165, big, 60)
        if colour: P.dot(x + 10, 228, colour)
        P.text(x + (30 if colour else 0), 228, small, 28, SOFT)
    for i, x in enumerate(wrap): P.text(40, 280 + 42 * i, x, 26, SOFT)
    head = P.im.resize((W, tall), Image.LANCZOS); im = Image.new('RGB', (W, tall + sheet.height), PAPER); im.paste(head, (0, 0)); im.paste(sheet, (0, tall)); im.save(out, quality=92)


def make(run, photos, folder, prefix='', title='頭的數據', facts=()):
    """draw the five into folder; their names (FILES)"""
    import face_sheet, head_sheet
    at = lambda f: os.path.join(folder, prefix + f); os.makedirs(folder, exist_ok=True)
    face = face_sheet.sheets(run, photos, at(FILES[2]), at(FILES[3])); outline = head_sheet.sheet(os.path.join(run, 'work'), photos, at(FILES[4]))
    page(face, outline, title, at(FILES[1])); report(face, outline, at(FILES[2]), title, facts, at(FILES[0])); return list(FILES)


if __name__ == '__main__':
    if len(sys.argv) not in (4, 5): sys.exit(__doc__)
    print('\n'.join(make(*sys.argv[1:])))
