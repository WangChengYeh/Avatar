"""Every close-up of a demo on one tall picture: its first, middle and last frame, with the second and what it films
(docs/Demo-Camera.md). With --every N: the whole film, a frame every N seconds, to choose the moments from.

usage: python demo/closeup_sheet.py DEMO AVATAR.glb OUT.jpg [--every N] [--plain] [--rival OTHER.glb]"""
import argparse, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'body3d')]
PAGE = {'yoga': 'yoga_gym.html', **{n: n + '.html' for n in ('athlete', 'fighter', 'ice', 'archer', 'house', 'beach', 'ktv', 'wrestle')}}


def cuts(demo):
    """the pieces of the page's timeline that the film keeps"""
    c = json.load(open(os.path.join(HERE, 'cuts.json'))).get(demo)
    if c: return c
    import make_audio
    return make_audio.FIGHT_CUTS


def film_second(demo, t):
    """where the page's second t stands in the film; None when it is cut out"""
    s = 0.0
    for a, b in cuts(demo):
        if a - 1e-6 <= t <= b + 1e-6: return s + min(max(t, a), b) - a
        s += b - a


def page_second(demo, s):
    for a, b in cuts(demo):
        if s < b - a: return a + s
        s -= b - a


def faults(demo, shots):
    """what is wrong with the list, in words"""
    said = []; before = -1.0
    for c in sorted(shots, key=lambda c: c['at']):
        a, b = c['at']; e = c.get('until', b); k = c.get('slow', 1); end = max(b, e)
        inside = any(x - 1e-6 <= a and end <= y + 1e-6 for x, y in cuts(demo))
        if not inside: said.append(f'{demo} {a}：不在影片留的那幾段裡（cuts）')
        if a < before - 1e-6: said.append(f'{demo} {a}：和前一個疊到')
        if k < 1 and e - b < (b - a) * (1 - k) / 2: said.append(f'{demo} {a}：追回來的時間太短（會快到 3 倍以上）')
        if not .5 <= b - a <= 2.5: said.append(f'{demo} {a}：一個特寫 0.5–2.5 秒')
        before = end
    return said


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('demo', choices=PAGE); ap.add_argument('glb'); ap.add_argument('out'); ap.add_argument('--every', type=float); ap.add_argument('--plain', action='store_true'); ap.add_argument('--rival'); a = ap.parse_args()
    import cv2, numpy as np, client_report as cr, release
    from PIL import Image, ImageDraw
    shots = json.load(open(os.path.join(HERE, 'closeups.json'))).get(a.demo, [])
    if a.every: rows = [[(s, f'{page_second(a.demo, s):.2f}') for s in np.arange(i, min(30, i + 3 * a.every - 1e-6), a.every)] for i in np.arange(0, 30, 3 * a.every)]
    else:
        for x in faults(a.demo, shots): print(x)
        rows = [[(film_second(a.demo, t) , f'{t:.2f}  {"、".join(c["on"])}') for t in (c['at'][0] + .02, sum(c['at']) / 2, c['at'][1] - .04)] for c in shots]
    flat = [round(s * 60) for r in rows for s, _ in r]
    with tempfile.TemporaryDirectory() as d:
        release.demo_video(a.demo, PAGE[a.demo], a.demo, 23, a.glb, 'avatar', d, rival=a.rival, only=flat, query='&plain=1' if a.plain else '')
        sheet = []
        for r in rows:
            tiles = []
            for s, said in r:
                im = Image.open(os.path.join(d, f'{round(s * 60):05d}.jpg')).convert('RGB').resize((540, 304)); ImageDraw.Draw(im).text((8, 6), said, font=cr.font(20), fill='#ffe14d', stroke_width=2, stroke_fill='#000'); tiles.append(np.asarray(im))
            sheet.append(np.hstack(tiles + [np.full((304, 540, 3), 255, np.uint8)] * (3 - len(tiles))))
        Image.fromarray(np.vstack(sheet)).save(a.out, quality=88)


if __name__ == '__main__': main()
