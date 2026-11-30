"""the one conversion a photo may get after it is drawn: its size. The spec is 2048 x 2048 (run_all, gate 1); the image
tools of the executors give 1024 or 1254 square. ChatGPT, v095: 33 photos drawn, every stage passed, and gate 1 refused
all of them for their size. An executor may not post-process a photo (next_step.MUST), so the program does this one
thing, the same way for everybody: a Lanczos enlargement of the whole frame, nothing else. The photos as they were
drawn are kept beside the result.

    python body3d/photo_size.py --photos <vNNN/photos>                  # in place; the originals go to <vNNN>/photos_as_drawn
    python body3d/photo_size.py --photos <vNNN/photos> --to <vMMM/photos>   # copies of the right size, the source untouched
"""
import argparse
import os
import shutil
import sys

SIZE = 2048
SMALLEST = 1000          # below this an enlargement is no photo for a 2048 texture: draw it again


def sizes(photos):
    """{file: (width, height)} of the JPEGs in a folder (unreadable ones are left to the photo check)"""
    import cv2
    out = {}
    for f in sorted(os.listdir(photos)) if os.path.isdir(photos) else []:
        if f.lower().endswith('.jpg'):
            im = cv2.imread(os.path.join(photos, f))
            if im is not None:
                out[f] = (im.shape[1], im.shape[0])
    return out


def wrong(photos):
    """the files that are not SIZE x SIZE and can be made so: square and at least SMALLEST. ({file: (w, h)}, the ones
    that cannot: not square or too small)"""
    fix, cannot = {}, {}
    for f, (w, h) in sizes(photos).items():
        if (w, h) == (SIZE, SIZE):
            continue
        (fix if w == h and w >= SMALLEST else cannot)[f] = (w, h)
    return fix, cannot


def convert(photos, to=None):
    import cv2
    fix, cannot = wrong(photos)
    dst = to or photos
    os.makedirs(dst, exist_ok=True)
    kept = os.path.join(os.path.dirname(os.path.abspath(photos)), 'photos_as_drawn')
    done = []
    for f in sorted(sizes(photos)):
        src = os.path.join(photos, f)
        if f not in fix:
            if to:
                shutil.copy2(src, os.path.join(dst, f))
            continue
        im = cv2.imread(src)
        if not to:                                     # in place: the photo as it was drawn is kept
            os.makedirs(kept, exist_ok=True)
            if not os.path.exists(os.path.join(kept, f)):
                shutil.copy2(src, os.path.join(kept, f))
        big = cv2.resize(im, (SIZE, SIZE), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(os.path.join(dst, f), big, [cv2.IMWRITE_JPEG_QUALITY, 95])
        done.append(f)
    return done, cannot


def main(argv=None):
    ap = argparse.ArgumentParser(description='照片的大小改成 2048 × 2048（只改大小，原圖留著）')
    ap.add_argument('--photos', required=True); ap.add_argument('--to')
    a = ap.parse_args(argv)
    done, cannot = convert(a.photos, a.to)
    print(f'放大成 {SIZE} × {SIZE}：{len(done)} 張' + (f'（原圖留在 {os.path.join(os.path.dirname(os.path.abspath(a.photos)), "photos_as_drawn")}）' if done and not a.to else ''))
    for f, (w, h) in cannot.items():
        print(f'不能放大（{w} × {h}，不是正方形或小於 {SMALLEST}）：{f}：要重畫')
    return 1 if cannot else 0


if __name__ == '__main__':
    sys.exit(main())
