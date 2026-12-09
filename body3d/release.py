#!/usr/bin/env python3
"""release.py - put one avatar's release together in a folder, every file named with the release number.

    python body3d/release.py OUTPUT_DIR --agent gemini --avatar avatar_001 --release 0.3 --seen seen.json --to DEST

OUTPUT_DIR is a finished run of run_all (the two GLBs, gates.json, fit_report.json, the pictures of gate 4).
DEST/Release <N>/ gets (the person, 2026-12-02: "Release 內的file name 要有release 0.1 0.2 version name";
"demo mp4 影片是release 的一部分，放進release script"):

    <agent>_<avatar>_release_<N>_rigged.glb          unlit material (the photos carry their light)
    <agent>_<avatar>_release_<N>_rigged_lit.glb      PBR material
    <agent>_<avatar>_release_<N>_preview.jpg         the result from four sides
    <agent>_<avatar>_release_<N>_arms_down.jpg       arms lowered (gate 4)
    <agent>_<avatar>_release_<N>_poses.jpg           nine yoga poses (gate 4)
    <agent>_<avatar>_release_<N>_yoga_coach_demo.mp4 the yoga coach demo, 60 s, with sound (demo/)
    <agent>_<avatar>_release_<N>_athlete_demo.mp4    the athlete demo, 60 s, with sound (demo/)
    <agent>_<avatar>_release_<N>_fighter_demo.mp4    the fighting demo, 30 s, with sound (demo/)
    <agent>_<avatar>_release_<N>_wrestle_demo.mp4    the women's wrestling demo, 30 s, with sound (demo/)
    <agent>_<avatar>_release_<N>_ice_demo.mp4        the ice magic demo, 60 s, with sound (demo/)
    <agent>_<avatar>_release_<N>_archer_demo.mp4     the elf archer demo, 60 s, with sound (demo/)
    <agent>_<avatar>_release_<N>_house_demo.mp4      the house tour demo, 60 s, with sound (demo/)
    <agent>_<avatar>_release_<N>_beach_demo.mp4      the beach volleyball demo, 60 s, with sound (demo/)
    <agent>_<avatar>_release_<N>_body_compare.jpg    photo beside result, the body from eight sides (run_all's deliver/review)
    <agent>_<avatar>_release_<N>_head_compare.jpg    photo beside result, the head from eight sides
    <agent>_<avatar>_release_<N>_head_data.jpg       the head's figures as a chart, and head_points, head_face_outline, head_outline .jpg:
                                                     where on the head they lie (head_data.py; --photos)
    <agent>_<avatar>_release_<N>_REVIEW.md           Claude's review: what is good, what is wrong and whose it is, what
                                                     happens next (--review; without it the script ends with code 3)
    <agent>_<avatar>_release_<N>_QUALITY.md          the quality out of 100 (release_score.py)
    <agent>_<avatar>_release_<N>_README.md           what this is, the gates, what is in the folder

The quality decides the number: a release that does not reach its bar (0.1: 60, 0.2: 70, 0.3: 80, and from 80 on
nothing torn in a pose) is still put together, its pages say "沒有達到", and the script ends with code 2 unless
--below-bar is given: someone has to decide to release it anyway.

The demo videos are rendered by the pages in demo/ in a headless Chrome, frame by frame (1800 frames each), the sound
is made by demo/make_audio.py (synthesized, with the voice of macOS `say`), and ffmpeg puts them together. --no-demos
leaves them out (a machine without Chrome, ffmpeg or `say`); the README then says they are missing.

Nothing here uploads: the folder goes to the Drive (avatar/<agent>/<avatar>/Release <N>/) by whoever runs this.
Never to GitHub: the GLBs and the videos show the person (the person, 2026-12-02: "Repo 不放GLB 也不放mp4")."""
import re
import argparse
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import release_score

DEMO = os.path.join(os.path.dirname(HERE), 'demo')


def demo_list():
    """(name, page, sound, title, crf, note) of the videos a release holds"""
    return (('yoga_coach', 'yoga_gym.html', 'yoga', '瑜伽教練 demo', 20, '3D 建的健身房'),
            ('athlete', 'athlete.html', 'athlete', '運動選手 demo', 23, '體操賽的場館'),
            ('fighter', 'fighter.html', 'fighter', '格鬥 demo', 23, '老街的夜市，和另一個 avatar 對打'),
            ('ice', 'ice.html', 'ice', '冰雪魔法 demo', 23, '極光下的雪山：雪花、冰宮、冰的禮服'),
            ('archer', 'archer.html', 'archer', '精靈弓手 demo', 23, '月光下的森林：連箭、扇射、大招'),
            ('house', 'house.html', 'house', '看房 demo', 23, '走進一棟現代平房，用中文一間一間介紹'),
            ('beach', 'beach.html', 'beach', '沙灘排球 demo', 23, '海邊：換上比基尼，和自己的分身打沙灘排球'),
            ('wrestle', 'wrestle.html', 'wrestle', '女子摔角 demo', 23, '坐滿人的場館、四角的擂台，和另一個 avatar 打冠軍賽'))
FRAMES, FPS = 1800, 60        # every video: 30 seconds, 60 frames a second, 1080 lines (the person, 2026-12-08: 「改成30 sec 可以放到YouTube」); demo/cuts.json says which
CHROME = ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium',
          'google-chrome', 'chromium', 'chromium-browser')


def prefix(agent, avatar, release):
    return f'{agent}_{avatar}_release_{release}_'


def glbs(out):
    """(unlit, lit) of a run's output folder"""
    lit = sorted(glob.glob(os.path.join(out, '*_rigged_lit.glb'))); unlit = [f for f in sorted(glob.glob(os.path.join(out, '*_rigged.glb')))]
    if len(lit) != 1 or len(unlit) != 1:
        raise SystemExit(f'release: {out} 裡要剛好有一個 *_rigged.glb 和一個 *_rigged_lit.glb（找到 {len(unlit)}、{len(lit)}）')
    return unlit[0], lit[0]


def preview(out, dest):
    """the four renders of the run side by side; None when the run has none"""
    import cv2
    import numpy as np
    tiles = []
    for v in ('front', 'three_q', 'side', 'back'):
        f = os.path.join(out, f'v2_{v}_FLAT.png')
        if os.path.exists(f):
            im = cv2.imread(f); tiles.append(cv2.resize(im, (int(im.shape[1] * 700 / im.shape[0]), 700)))
    if not tiles:
        return None
    w = max(t.shape[1] for t in tiles); tiles = [cv2.copyMakeBorder(t, 0, 0, 0, w - t.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for t in tiles]
    tiles += [np.full_like(tiles[0], 255)] * (len(tiles) % 2)          # two across, upright (the person: 「Release 也是直的並排」)
    cv2.imwrite(dest, np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return dest


def upright(src, dest, per_row=4):
    """a compare sheet from before 2.66.111 (four photo-and-result pairs across each row) laid out again one pair per
    row, so the release reads on a phone held upright (the person, 2026-12-07: 「Release 也是直的並排」); a sheet
    already upright is copied as it is"""
    import cv2
    import numpy as np
    im = cv2.imread(src)
    if im is None or im.shape[1] <= im.shape[0]:
        shutil.copyfile(src, dest); return dest
    cw = im.shape[1] // per_row
    n_rows = max(1, round(im.shape[0] / (cw * 0.56)))                   # a pair of 320-wide tiles is about 0.56 as tall as it is wide
    rh = im.shape[0] // n_rows
    cells = [im[r * rh:(r + 1) * rh, c * cw:(c + 1) * cw] for r in range(n_rows) for c in range(per_row)]
    cells = [x for x in cells if (x < 250).mean() > 0.002]              # an empty cell at the end of the last row
    cv2.imwrite(dest, np.vstack(cells), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return dest


def chrome():
    for c in CHROME:
        p = c if os.path.isabs(c) else shutil.which(c)
        if p and os.path.exists(p):
            return p
    return None


def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


VIDEO_MAX = 7.0e6      # bytes: the Drive connector the releases are uploaded with takes a request of 10 MB, base64: a file of about 7.4 MB


def fit_size(path, limit=VIDEO_MAX, seconds=FRAMES / FPS, hevc=False):
    """A video over the upload limit is encoded again, two passes, at the bit rate that fits (sound 128k). hevc: as H.265, twice the
    picture for the size (60 frames a second in 7 MB, at 720 lines: a 1080-line picture has too few bits there; phones play it). True when it was."""
    if os.path.getsize(path) <= limit:
        return False
    rate = int(limit * 8 * 0.97 / seconds) - 128000
    tmp, log = path + '.fit.mp4', path + '.2pass'
    if hevc:
        try:
            for n in (1, 2):
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.abspath(path), '-c:v', 'libx265', '-tag:v', 'hvc1', '-vf', 'scale=-2:720', '-pix_fmt', 'yuv420p', '-b:v', str(rate), '-preset', 'medium', '-x265-params',
                                f'pass={n}:stats={os.path.basename(log)}.log:log-level=error'] + (['-an', '-f', 'null', os.devnull] if n == 1 else ['-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', os.path.basename(tmp)]),
                               check=True, cwd=os.path.dirname(os.path.abspath(path)))
            os.replace(tmp, path)
        finally:
            for f in glob.glob(log + '*') + [tmp]:
                if os.path.exists(f): os.remove(f)
        return True
    base = ['ffmpeg', '-y', '-loglevel', 'error', '-i', path, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-b:v', str(rate), '-preset', 'slow', '-passlogfile', log]
    try:
        subprocess.run(base + ['-pass', '1', '-an', '-f', 'null', os.devnull], check=True)
        subprocess.run(base + ['-pass', '2', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', tmp], check=True)
        os.replace(tmp, path)
    finally:
        for f in glob.glob(log + '*') + [tmp]:
            if os.path.exists(f): os.remove(f)
    return True


def demo_video(name, page, sound, crf, glb, agent, dest, say=print, timeout=1800, rival=None, only=None, query=''):
    """render one demo with this GLB in a headless Chrome and put its sound on it; returns dest. rival: the GLB she fights
    in the fighting demo (none: herself in the other suit); only: just these frames, as pictures in the folder dest"""
    browser = chrome(); fps, need_n, seconds = FPS, len(set(only)) if only else FRAMES, FRAMES // FPS
    for need, have in (('Chrome（無頭瀏覽器）', browser), ('ffmpeg', shutil.which('ffmpeg')), ('say（macOS 的語音）', shutil.which('say'))):
        if not have:
            raise RuntimeError(f'這台機器沒有 {need}')
    work = tempfile.mkdtemp(prefix='release_demo_')                 # a copy of demo/ with this avatar's GLB in it: the repo's stays clean
    try:
        site = os.path.join(work, 'demo'); shutil.copytree(DEMO, site, symlinks=True, ignore=shutil.ignore_patterns('frames', 'out', 'audio', '*.glb', '*.mp4', '*.wav'))
        os.makedirs(os.path.join(site, 'assets'), exist_ok=True); shutil.copyfile(glb, os.path.join(site, 'assets', f'{agent}.glb'))
        if rival:
            shutil.copyfile(rival, os.path.join(site, 'assets', 'rival.glb'))
        port = free_port(); run = f'{agent}_{name}'; frames = os.path.join(site, 'frames', run)
        server = subprocess.Popen([sys.executable, os.path.join(site, 'server.py'), str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        view = None
        try:
            time.sleep(1.0)
            view = subprocess.Popen([browser, '--headless=new', '--no-first-run', '--no-default-browser-check', '--mute-audio', '--hide-scrollbars',
                                     '--enable-unsafe-swiftshader', '--window-size=1400,900', f'--user-data-dir={os.path.join(work, "profile")}',
                                     f'http://localhost:{port}/{page}?avatar={agent}&' + ('frames=' + ','.join(map(str, only)) if only else 'record=1') + f'&run={run}{query}'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            t0 = time.time(); seen_ = -1
            while not os.path.exists(os.path.join(frames, 'done')):
                if time.time() - t0 > timeout:
                    raise RuntimeError(f'{name}: {timeout} 秒內沒有錄完（收到 {len(glob.glob(os.path.join(frames, "*.jpg")))}／{need_n} 格）')
                if view.poll() is not None:
                    raise RuntimeError(f'{name}: 瀏覽器中途結束（結束碼 {view.returncode}）')
                n = len(glob.glob(os.path.join(frames, '*.jpg')))
                if n // 300 != seen_ // 300:
                    say(f'  {name}: {n}／{need_n} 格'); seen_ = n
                time.sleep(2.0)
        finally:
            for p in (view, server):
                if p is not None and p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(10)
                    except subprocess.TimeoutExpired:
                        p.kill()
        got = len(glob.glob(os.path.join(frames, '*.jpg')))
        if got != need_n:
            raise RuntimeError(f'{name}: 收到 {got} 格，應該是 {need_n} 格')
        if only:
            for f in glob.glob(os.path.join(frames, '*.jpg')): shutil.copy(f, dest)
            return dest
        wav = os.path.join(work, f'{sound}.wav')
        subprocess.run([sys.executable, os.path.join(site, 'make_audio.py'), sound, wav], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(frames, '%05d.jpg'), '-i', wav, '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-crf', str(crf), '-preset', 'slow', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', dest], check=True)
        fit_size(dest, seconds=seconds, hevc=True)
        return dest
    finally:
        shutil.rmtree(work, ignore_errors=True)


REPO = 'https://github.com/WangChengYeh/Avatar'


def shape_of(out, glb):
    """the figure's cup and girths, measured; None where there is no Blender or no locked model"""
    import model_build
    try:
        with tempfile.TemporaryDirectory() as w: return model_build.said(model_build.measured(json.load(open(os.path.join(out, 'work', 'mh_model.json'), encoding='utf-8')), w, glb=glb))
    except Exception:
        return None


def readme(pre, who, release, out, res, files, missing, below, notes=None, tag=None, build=None):
    g = json.load(open(os.path.join(out, 'gates.json'))); code = g.get('code') or {}
    gates = '、'.join(f'{k} {v["FAIL"]} FAIL' for k, v in g['gates'].items())
    bar = release_score.bar_of(release)
    lines = [f'# Release {release}：{who}', '',
             f'- 程式：body3d {code.get("body3d", "?")}（commit {str(code.get("commit") or "?")[:7]}），檢查係數 {g.get("ease", "?")}。',
             *([f'- GitHub 標籤：**`{tag[0]}`**（{REPO}/tree/{tag[0]}，commit `{tag[1]}`）。這一份就是用這個標籤的程式做的。'] if tag else []),
             f'- 四道關卡：{gates}。可交付：{"是" if g.get("deliverable") else "否"}。',
             f'- 品質：**{res["total"]:.0f} 分**' + ('' if bar is None else f'，這一號的門檻 {bar} 分：{"達到" if not below else "**沒有達到**"}') + f'。細項在 `{pre}QUALITY.md`。',
             f'- 破圖（九個瑜伽姿勢）：{ {"none": "沒有", "torn": "有", "unknown": "不知道"}[res["tear"][0]] }（{res["tear"][1]}）。', *([f'- 身材：{build}。'] if build else []), '',
             '## 檔案', '']
    what = {'rigged.glb': '帶骨架，無光照材質（照片已含光影，建議用這個）', 'rigged_lit.glb': '帶骨架，一般 PBR 材質', 'preview.jpg': '成品四個方向',
            'arms_down.jpg': '手放下來，六個方向（第 4 關）', 'poses.jpg': '九個瑜伽姿勢（第 4 關）', 'yoga_coach_demo.mp4': '瑜伽教練 demo，60 秒，有聲音',
            'athlete_demo.mp4': '運動選手 demo，60 秒，有聲音', 'fighter_demo.mp4': '格鬥 demo，30 秒，有聲音', 'wrestle_demo.mp4': '女子摔角 demo，30 秒，有聲音', 'ice_demo.mp4': '冰雪魔法 demo，60 秒，有聲音', 'archer_demo.mp4': '精靈弓手 demo，60 秒，有聲音', 'house_demo.mp4': '看房 demo，60 秒，有聲音', 'beach_demo.mp4': '沙灘排球 demo，60 秒，有聲音', 'QUALITY.md': '品質分數', 'README.md': '這一頁',
            'REVIEW.md': 'Claude 的評價：好的地方、毛病是誰的、接下來怎麼做',
            'report.jpg': '報告，先看這一張：分數，和驗收的每一張圖（臉的點、輪廓、五官、全身、姿勢）',
            'head_data.jpg': '頭的數據，一頁的圖：臉過幾項、頭的輪廓差幾 mm、每一個點、照片的角度', 'head_points.jpg': '臉的每一個點標在照片和成品上，跑掉幾 mm',
            'head_face_outline.jpg': '臉的輪廓，綠是照片、紅是成品', 'head_outline.jpg': '整顆頭的輪廓（含頭髮），綠是照片、紅是成品',
            'body_compare.jpg': '全身 8 個角度，一列一個角度，左邊是照片、右邊是成品', 'head_compare.jpg': '頭 8 個角度，一列一個角度，左邊是照片、右邊是成品'}
    lines += [f'- `{pre}{f}`：{what[f]}' + (f'（{notes[f]}）' if notes and f in notes else '') for f in files]
    if missing:
        lines += ['', '## 這一次沒有的', ''] + [f'- `{pre}{f}`：{why}' for f, why in missing]
    lines += ['', '這個資料夾放在雲端硬碟 `avatar/<執行者>/<avatar>/Release <N>/`。GLB 和影片帶著人物的樣子，不放 GitHub。', '']
    return '\n'.join(lines)


REVIEW_PARTS = ('一句話', '好的地方', '毛病', '決定')       # what Claude's review of a release has to say (docs/Release-Quality.md)
COMPARE = (('04_body_compare.jpg', 'body_compare.jpg'), ('05_head_compare.jpg', 'head_compare.jpg'))    # run_all's deliver/review: photo beside result


def must_check():
    """the numbers of docs/Release-Quality.md's list for 1.0 and up: every fault the person found after the first 1.0
    (2026-12-08: 「把release 1.0 之後找到的issue, 都列為release 1.0 要查的」)"""
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'Release-Quality.md'), encoding='utf-8').read()
    return re.findall(r'^\| ([A-Z]\d+) \|', text.split('## Release 1.0 的檢查表')[1].split('\n## ')[0], re.M)


def review_gaps(path, release=None):
    """what a review lacks: [] when it can go into the release. The person, 2026-12-04: 「每個 Release Claude 都要給出
    評價放在 release 目錄」. A score says how far; the review says what is wrong, whose it is and what happens next"""
    if not path or not os.path.exists(path):
        return ['沒有評價的檔（--review）']
    text = open(path, encoding='utf-8').read()
    part_ = text.split('## 1.0 檢查表')[-1].split('\n## ')[0] if '## 1.0 檢查表' in text else ''
    first = int(str(release or '0').split('.')[0]) >= 1
    lost = [k for k in must_check() if not re.search(rf'^\| {k} \|.*(沒過|過|還沒查)', part_, re.M)] if first else []
    return ([f'1.0 檢查表少了 {"、".join(lost)}'] if lost else []) + [f'少了「{part}」那一段' for part in REVIEW_PARTS if f'## {part}' not in text] + (['太短，不到 200 個字'] if len(text) < 200 else [])


def tag_name(agent, avatar, release):
    return f'{agent}-{avatar}-release-{release}'


def tag_of(out, agent, avatar, release, push=False, git=None):
    """(the tag of this release, the commit that made it). The person, 2026-12-08: the tag says which program made which
    release, and it stands in the release. The tag points at the commit of gates.json; an output of uncommitted code has
    none to point at, and a tag that already points at another commit is not moved. push: make it and push it"""
    git = git or (lambda *a: subprocess.run(['git', '-C', os.path.dirname(os.path.abspath(__file__)), *a], capture_output=True, text=True, check=True).stdout.strip())
    code = json.load(open(os.path.join(out, 'gates.json'), encoding='utf-8')).get('code') or {}; commit, name = code.get('commit'), tag_name(agent, avatar, release)
    if not commit or code.get('dirty'):
        raise RuntimeError('成品不是用提交過的程式做的（gates.json 的 code），沒有版本可以標；從乾淨的 checkout 重跑')
    if push:
        there = git('ls-remote', 'origin', f'refs/tags/{name}', f'refs/tags/{name}^{{}}').split()
        if there and commit not in there:
            raise RuntimeError(f'標籤 {name} 已經在別的版本上')
        if not there:
            git('tag', '-f', name, commit); git('push', 'origin', f'refs/tags/{name}')
    return name, commit


def build(out, agent, avatar, release, seen=None, to='.', demos=True, say=print, review=None, tag=None, photos=None):
    """put the release together; returns (folder, files, missing, reaches its bar)"""
    pre = prefix(agent, avatar, release); dest = os.path.join(to, f'Release {release}'); os.makedirs(dest, exist_ok=True)
    who = f'{agent[:1].upper() + agent[1:]} {avatar}' if agent != 'chatgpt' else f'ChatGPT {avatar}'
    doc = dict(json.load(open(seen, encoding='utf-8')) if seen else {}, release=str(release), who=who)
    res = release_score.score(out, doc); bar = release_score.bar_of(release); below = bar is not None and not release_score.reaches(res, bar)
    files, missing, notes = [], [], {}
    unlit, lit = glbs(out)
    shutil.copyfile(unlit, os.path.join(dest, pre + 'rigged.glb')); shutil.copyfile(lit, os.path.join(dest, pre + 'rigged_lit.glb')); files += ['rigged.glb', 'rigged_lit.glb']
    if preview(out, os.path.join(dest, pre + 'preview.jpg')):
        files.append('preview.jpg')
    else:
        missing.append(('preview.jpg', '這一次的輸出沒有四個方向的預覽圖'))
    for f, why in (('arms_down.jpg', 'body3d 2.50.0 以前的輸出沒有'), ('poses.jpg', 'body3d 2.54.0 以前的輸出沒有')):
        if os.path.exists(os.path.join(out, f)):
            shutil.copyfile(os.path.join(out, f), os.path.join(dest, pre + f)); files.append(f)
        else:
            missing.append((f, why))
    for name, page, sound, title, crf, note in demo_list():
        f = f'{name}_demo.mp4'
        if not demos:
            missing.append((f, '沒有做（--no-demos）')); continue
        say(f'{title}：錄 {FRAMES} 格')
        try:
            demo_video(name, page, sound, crf, unlit, agent, os.path.join(dest, pre + f), say=say); files.append(f); notes[f] = note
        except Exception as error:                               # a release without its videos is said to be without them, not half-made
            missing.append((f, f'沒有做成：{error}')); say(f'  {title} 沒有做成：{error}')
    for src, name in COMPARE:                              # the pictures the review points at
        f = os.path.join(out, 'deliver', 'review', src)
        if os.path.exists(f):
            upright(f, os.path.join(dest, pre + name)); files.append(name)
        else:
            missing.append((name, '這一次的輸出沒有照片和成品的對照圖（deliver/review/）'))
    import head_data
    try:
        if not photos: raise RuntimeError('沒有給照片（--photos）')
        files += head_data.make(out, photos, dest, pre, f'{who} Release {release}', [f'品質 {res["total"]:.0f} 分' + ('' if bar is None else f'（門檻 {bar} 分，{"沒有達到" if below else "達到"}）')])
    except (Exception, SystemExit) as error:
        missing += [(f, f'頭的數據圖沒有做成：{error}') for f in head_data.FILES]
    if review and not review_gaps(review, release):
        shutil.copyfile(review, os.path.join(dest, pre + 'REVIEW.md')); files.append('REVIEW.md')
    else:
        missing.append(('REVIEW.md', 'Claude 的評價：' + '、'.join(review_gaps(review, release))))
    open(os.path.join(dest, pre + 'QUALITY.md'), 'w', encoding='utf-8').write(release_score.page(res, release=str(release), who=who)); files.append('QUALITY.md')
    files.append('README.md')
    open(os.path.join(dest, pre + 'README.md'), 'w', encoding='utf-8').write(readme(pre, who, release, out, res, files, missing, below, notes, tag, shape_of(out, unlit)))
    return dest, files, missing, not below


def main(argv=None):
    ap = argparse.ArgumentParser(description='把一個 avatar 的 release 組成一個資料夾（檔名都帶 release 號碼）')
    ap.add_argument('out'); ap.add_argument('--agent', required=True); ap.add_argument('--avatar', default='avatar_001'); ap.add_argument('--release', required=True)
    ap.add_argument('--seen', help='看出來的分數（release_score.py 的 seen.json）'); ap.add_argument('--to', default='.')
    ap.add_argument('--no-demos', action='store_true', help='不錄三支 demo 影片'); ap.add_argument('--below-bar', action='store_true', help='沒有達到門檻也照發（結束碼 0）')
    ap.add_argument('--photos', required=True, help='做出這一份的 33 張照片：頭的數據圖要用（head_data.py）')
    ap.add_argument('--review', help='Claude 對這一份的評價（Markdown；要有「一句話」「好的地方」「毛病」「決定」四段，見 docs/Release-Quality.md）')
    ap.add_argument('--tag', action='store_true', help='在做出這一份的 commit 標 GitHub 標籤（<執行者>-<avatar>-release-<N>）並推上去，寫進 README（正式發的都要）')
    a = ap.parse_args(argv)
    tag = tag_of(a.out, a.agent, a.avatar, a.release, push=True) if a.tag else None
    dest, files, missing, reached = build(a.out, a.agent, a.avatar, a.release, a.seen, a.to, not a.no_demos, review=a.review, tag=tag, photos=a.photos)
    print(f'{dest}：{len(files)} 個檔')
    for f in files:
        print('  ' + prefix(a.agent, a.avatar, a.release) + f)
    for f, why in missing:
        print(f'  （沒有）{prefix(a.agent, a.avatar, a.release)}{f}：{why}')
    if not reached:
        print(f'這個 release 沒有達到 {a.release} 的門檻（見 QUALITY.md）。' + ('照發（--below-bar）。' if a.below_bar else '要照發請加 --below-bar。'))
    gaps = review_gaps(a.review, a.release)
    if gaps:
        print('這一份不能發：每一個 release 都要有 Claude 的評價（' + '、'.join(gaps) + '）。寫好再用 --review 帶進來。')
        return 3
    if any(f == 'head_data.jpg' for f, _ in missing):
        print('這一份不能發：沒有頭的數據圖（人，2026-12-09：「以後的release 就是要用圖示的呈現頭的數據」）。')
        return 3
    return 0 if reached or a.below_bar else 2


if __name__ == '__main__':
    sys.exit(main())
