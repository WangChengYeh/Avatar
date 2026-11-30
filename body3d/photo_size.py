"""the one conversion a photo may get after it is drawn, and only when the image tool cannot give the size itself: its
size. The flow is 1024 x 1024 (check_turnaround.FRAME_SPEC). Gemini's tool gives exactly that. ChatGPT's gives 1254 x
1254 and nothing else, and the user ruled (2026-11-30): "ChatGPT 不行就 scaling". An executor may not post-process a
photo (next_step.MUST), so the program does this one thing, the same way every time: the whole frame is reduced to
1024 x 1024 (area averaging), nothing else. The photos as they were drawn are kept beside the result.

    python body3d/photo_size.py --photos <vNNN/photos>                      # in place; the originals go to <vNNN>/photos_as_drawn
    python body3d/photo_size.py --photos <vNNN/photos> --to <vMMM/photos>   # copies of the right size, the source untouched
"""
import argparse
import os
import shutil
import sys

SIZE = 1024
TAKEN = (1024, 2048)     # read as they are (check_turnaround.FRAME_SIZES): never rescaled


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
    """({file: (w, h)} that the program reduces: square, larger than SIZE and not a size that is read as it is,
    {file: (w, h)} that it cannot: not square, or smaller than SIZE: those are drawn again)"""
    fix, cannot = {}, {}
    for f, (w, h) in sizes(photos).items():
        if w == h and w in TAKEN:
            continue
        (fix if w == h and w > SIZE else cannot)[f] = (w, h)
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
        cv2.imwrite(os.path.join(dst, f), cv2.resize(im, (SIZE, SIZE), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 95])
        done.append(f)
    return done, cannot


def main(argv=None):
    ap = argparse.ArgumentParser(description='照片的大小改成 1024 × 1024（只改大小，原圖留著）；只給生圖工具出不了 1024 的情況用')
    ap.add_argument('--photos', required=True); ap.add_argument('--to')
    a = ap.parse_args(argv)
    done, cannot = convert(a.photos, a.to)
    print(f'縮成 {SIZE} × {SIZE}：{len(done)} 張' + (f'（原圖留在 {os.path.join(os.path.dirname(os.path.abspath(a.photos)), "photos_as_drawn")}）' if done and not a.to else ''))
    for f, (w, h) in cannot.items():
        print(f'不能改（{w} × {h}，不是正方形或小於 {SIZE}）：{f}：要重畫')
    return 1 if cannot else 0


if __name__ == '__main__':
    sys.exit(main())
