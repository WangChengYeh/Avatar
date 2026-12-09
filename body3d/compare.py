"""every comparison picture that is not made by the rebuild itself (which picture, which command: docs/Compare-Pictures.md). The
person, 2026-12-09: 「所有的比較圖都要有程式產生」. Rows go down, at most a few columns: the person reads on a phone held upright.

  compare.py result OUT.jpg NAME=RUN [NAME=RUN ...] [--photos DIR] [--area head] [--angles 0,45,90] [--pose 手臂上舉] [--lit]
        a result beside its photos, or results beside each other. RUN: the output folder of run_all.py, or a GLB
  compare.py photos OUT.jpg NAME=DIR [NAME=DIR ...] --names head_000deg,head_090deg
        the same photo in two or more sets
  compare.py video OUT.jpg NAME=FILE [NAME=FILE ...] --at 1,2.5,4            the same moments of two or more videos (seconds)
  compare.py demo OUT.jpg NAME=GLB [NAME=GLB ...] --page ice --at 2,8,15     frames of a demo, drawn now
  compare.py round OUT.jpg WORKSPACE AGENT/AVATAR [--angles 0,180,90,270]    a round's photos beside the model: body, head, clothes
  compare.py fails OUT.jpg DIR [DIR ...]                                     failed drawings: what was handed, what came back"""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, 'steps'), HERE]
import cv2
import numpy as np
import client_report as cr

CELL = 480
# area: (its name, half its width in metres, where its middle is, the head close-ups?). Where: points of the face (MediaPipe's numbers), a bone, or
# 'body' / 'bun'; left and right are hers
AREAS = {
    'body': ('全身', .945, 'body', False), 'head': ('頭', .185, [10, 10, 152], True), 'face': ('臉', .095, [1, 168], True), 'eyes': ('眼睛', .06, [133, 362], True),
    'eye-l': ('左眼', .03, [263, 362], True), 'eye-r': ('右眼', .03, [33, 133], True), 'nose': ('鼻子', .035, [1], True), 'mouth': ('嘴', .035, [13, 14], True),
    'chin': ('下巴', .05, [152], True), 'ear-l': ('左耳', .05, [454], True), 'ear-r': ('右耳', .05, [234], True), 'bun': ('髮髻', .08, 'bun', True),
    'neck': ('脖子', .09, 'Neck', True), 'chest': ('上身', .20, 'Spine2', False), 'waist': ('腰', .18, 'Spine', False), 'hips': ('臀', .22, 'Hips', False),
    'armpit-l': ('左腋下', .13, 'LeftArm', False), 'armpit-r': ('右腋下', .13, 'RightArm', False), 'elbow-l': ('左手肘', .12, 'LeftForeArm', False),
    'elbow-r': ('右手肘', .12, 'RightForeArm', False), 'hand-l': ('左手', .12, 'LeftHand', False), 'hand-r': ('右手', .12, 'RightHand', False),
    'knee-l': ('左膝', .14, 'LeftLeg', False), 'knee-r': ('右膝', .14, 'RightLeg', False), 'foot-l': ('左腳', .16, 'LeftFoot', False), 'foot-r': ('右腳', .16, 'RightFoot', False)}
FACES = {0: '正面', 45: '左前', 90: '左側面', 135: '左後', 180: '背面', 225: '右後', 270: '右側面', 315: '右前'}


def named(items):
    """[(name, path)] of NAME=PATH arguments"""
    out = []
    for x in items:
        n, eq, p = x.partition('=')
        if not eq or not n or not p:
            raise SystemExit(f'「{x}」要寫成 名字=路徑')
        if not os.path.exists(p):
            raise SystemExit(f'沒有這個檔案或資料夾：{p}')
        out.append((n, os.path.abspath(p)))
    return out


def picked(text, known, what):
    out = [x.strip() for x in str(text).split(',') if x.strip()]; bad = [x for x in out if x not in known]
    if bad or not out:
        raise SystemExit(f'沒有這個{what}：' + '、'.join(bad) + '。可以用：' + '、'.join(map(str, known)))
    return out


def cell(im, label, w=CELL):
    """one picture w wide under its name; a picture that is missing says so"""
    if im is None:
        im = np.full((w, w, 3), 235, np.uint8); label += '（缺少）'
    k = w / im.shape[1]; im = cv2.resize(im, (w, max(1, round(im.shape[0] * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    return cr.put_label(cv2.copyMakeBorder(im, 34, 0, 0, 0, cv2.BORDER_CONSTANT, value=cr.WHITE), label)


def write(out, rows):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if not cv2.imwrite(out, cr.grid(rows, gap=8), [cv2.IMWRITE_JPEG_QUALITY, 90]):
        raise SystemExit(f'寫不出 {out}')
    return out


def cut(im, col, row, half):
    """the square of `im` round (col, row), white where it runs past the edge"""
    h = max(1, round(half)); c, r = round(col), round(row)
    return cv2.copyMakeBorder(im, h, h, h, h, cv2.BORDER_CONSTANT, value=cr.WHITE)[r:r + 2 * h, c:c + 2 * h]


def over_white(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im is None or im.shape[2] < 4:
        return im
    a = im[..., 3:] / 255.0
    return (im[..., :3] * a + 255 * (1 - a)).round().astype(np.uint8)


# ---- results ---------------------------------------------------------------------------------------------------------------------

def pose(gl, turns):
    """(local, world) matrices of the file's nodes with its bones turned (pose_view.posed's turns)"""
    import verify_glb as vg
    local = {i: vg.trs_matrix(n) for i, n in enumerate(gl['nodes'])}; W, _ = vg.world_matrices(gl); idx = {gl['nodes'][i].get('name'): i for i in gl['skins'][0]['joints']}; new = dict(local)
    for bone, rots in (turns or {}).items():
        a = idx[bone]; R = np.eye(4); T = np.eye(4); T[:3, 3] = W[a][:3, 3]
        for axis, deg in rots:
            R = vg.axis_rot(list(axis), deg) @ R
        new[a] = local[a] @ (np.linalg.inv(W[a]) @ T @ R @ np.linalg.inv(T) @ W[a])
    return new, vg.world_matrices(gl, new)[0]


def posed_file(src, dst, turns):
    """a copy of the GLB standing in the pose"""
    import struct
    import verify_glb as vg
    gl, bin_ = vg.load_glb(src); local, _ = pose(gl, turns); idx = {gl['nodes'][i].get('name'): i for i in gl['skins'][0]['joints']}
    for bone in turns:
        n = gl['nodes'][idx[bone]]
        for k in ('translation', 'rotation', 'scale'): n.pop(k, None)
        n['matrix'] = [float(x) for x in local[idx[bone]].T.ravel()]
    j = json.dumps(gl, ensure_ascii=False).encode(); j += b' ' * (-len(j) % 4)
    with open(dst, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(j) + 8 + len(bin_)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(bin_), b'BIN\0') + bin_)
    return dst


class Result:
    """one finished model: its file, its run's cameras (when it is a run's folder), and where the parts of it are"""

    def __init__(self, name, path, lit=False, turns=None):
        import part_compare, verify_glb as vg
        self.name, self.turns, self.cams, self.face = name, turns, None, None
        if os.path.isdir(path):
            import release
            self.glb = release.glbs(path)[1 if lit else 0]; w = os.path.join(path, 'work')
            if os.path.exists(os.path.join(w, 'cams33.json')):
                self.cams = json.load(open(os.path.join(w, 'cams33.json'))); lm = os.path.join(w, 'face_lm33.npy')
                if os.path.exists(lm):
                    c = self.cams['head_000deg']; lm = np.load(lm); self.face = np.c_[(lm[:, 0] - c['cu']) / c['s'], (c['cv'] - lm[:, 1]) / c['s']]
        else:
            self.glb = path
        gl, _ = vg.load_glb(self.glb); self.W, _ = vg.world_matrices(gl); self.W2 = pose(gl, turns)[1]
        self.idx = {gl['nodes'][i].get('name'): i for i in gl['skins'][0]['joints']}; self.V = part_compare.load_glb(self.glb)[0]

    def middle(self, area, face=None):
        """the middle of an area, carried along by the head when the model is posed"""
        where = AREAS[area][2]; V = self.V
        if isinstance(where, str) and where in self.idx:
            return self.W2[self.idx[where]][:3, 3]
        if where == 'body':
            return np.r_[0, (V[:, 1].min() + V[:, 1].max()) / 2, 0]
        if where == 'bun':
            p = V[V[:, 1] > self.W[self.idx['Head']][1, 3]]; p = p[p[:, 2] < p[:, 2].min() + .05].mean(0)      # what stands out at the back of the head
        else:
            face = self.face if self.face is not None else face
            if face is None:
                raise SystemExit(f'{self.name}：要看「{AREAS[area][0]}」，至少一個成品要給重建的輸出資料夾（裡面有 work/），只給 GLB 不知道五官在哪裡')
            xy = face[where].mean(0); near = V[np.hypot(*(V[:, :2] - xy).T) < .012]
            p = np.r_[xy, near[:, 2].max() if len(near) and area != 'head' and not area.startswith('ear') else self.W[self.idx['Head']][2, 3]]
        return (self.W2[self.idx['Head']] @ np.linalg.inv(self.W[self.idx['Head']]) @ np.r_[p, 1])[:3]


def photo_name(angle, close):
    """the photo of an angle: the head close-up or the full body; a photo's own name is taken as it is"""
    if not str(angle).isdigit():
        return angle
    a = int(angle) % 360
    if a % 45:
        return None
    return f'head_{a:03d}deg' if close else cr.MAIN[cr.ANGLES.index(a)]


def result(out, results, photos=None, areas=('head',), angles=('0', '45', '90', '270'), pose_name=None, lit=False, size=720):
    """draw the sheet: a row for each area and angle; the photo, then each result from the photo's camera"""
    import camera, pose_view, run_all
    blender = run_all.find_blender(None)
    if not blender:
        raise SystemExit('找不到 Blender')
    poses = dict(pose_view.POSES + (pose_view.FIST,)); turns = None
    if pose_name:
        picked(pose_name, poses, '姿勢'); turns = poses[pose_name]
    res = [Result(n, p, lit, turns) for n, p in results]; first = next((r for r in res if r.cams), None)
    if photos and not pose_name and not first:
        raise SystemExit('要和照片比，至少一個成品要給重建的輸出資料夾（裡面有 work/cams33.json）')
    if photos and not turns and any(AREAS[x][3] for x in areas):       # each close-up from where its camera really stood
        import part_compare, photo_angle
        close = [n for n in photo_angle.VIEWS if n in (photo_name(x, True) for x in angles)]
        for r, (_, d) in zip(res, results):
            if r.cams and close: r.cams.update({n: p['cam'] for n, p in photo_angle.poses(d, photos, *part_compare.load_glb(r.glb)[:2], close).items()})
    tmp = tempfile.mkdtemp(prefix='compare_'); views, plan = [], []
    try:
        file = {}
        for i, r in enumerate(res):
            file[i] = posed_file(r.glb, os.path.join(tmp, f'{i}.glb'), turns) if turns else r.glb
        for area in areas:
            title, half, _, close = AREAS[area]
            for angle in angles:
                name = photo_name(angle, close); row = []; label = f'{title} ' + (f'{FACES.get(int(angle) % 360, "")} {angle}°' if str(angle).isdigit() else str(angle))
                if not str(angle).isdigit() and not (first and name in first.cams):
                    raise SystemExit(f'沒有這個角度或照片：{angle}')
                if photos and not turns:
                    im = cv2.imread(os.path.join(photos, f'{name}.jpg')) if name in (first.cams if name else ()) else None
                    if im is not None:
                        c = first.cams[name]; (col,), (rw,) = camera.project(first.middle(area)[None], c); k = im.shape[0] / 1024
                        im = cut(im, col * k, rw * k, half * c['s'] * k)
                    row.append((im, '照片 ' + label))
                for i, r in enumerate(res):
                    c = (r.cams or {}).get(name) or (first.cams if first else {}).get(name) or dict(phi=float(angle), th=0.0)      # a result made without this photo: the camera of one that had it
                    f = os.path.join(tmp, f'{len(views)}.png'); views.append(dict(glb=file[i], out=f, centre=[float(x) for x in r.middle(area, first and first.face)], axes=[list(map(float, a)) for a in camera.axes(c['phi'], c['th'])], half=half))
                    row.append((f, f'{r.name} {label}'))
                plan.append(row)
        job = os.path.join(tmp, 'jobs.json'); json.dump(dict(size=size, lit=lit, views=sorted(views, key=lambda v: v['glb'])), open(job, 'w'))
        p = subprocess.run([blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python', os.path.join(HERE, 'bl_compare.py'), '--', job], capture_output=True, text=True)
        if p.returncode:
            raise SystemExit('Blender 畫不出來：\n' + (p.stdout + p.stderr)[-1500:])
        return write(out, [[cell(over_white(x) if isinstance(x, str) else x, label) for x, label in row] for row in plan])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---- photos, videos, demos ---------------------------------------------------------------------------------------------------------

def photos(out, sets, names):
    return write(out, [[cell(cv2.imread(os.path.join(d, n + '.jpg')), f'{label} {n}') for label, d in sets] for n in names])


def seconds(text):
    try:
        out = [float(x) for x in text.split(',')]
    except ValueError:
        raise SystemExit(f'「{text}」要是秒數，用逗號分開')
    return out


def video(out, files, at):
    tmp = tempfile.mkdtemp(prefix='compare_')
    try:
        rows = []
        for t in at:
            row = []
            for i, (label, f) in enumerate(files):
                png = os.path.join(tmp, f'{i}_{t}.png')
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(t), '-i', f, '-frames:v', '1', png], check=False)
                row.append(cell(cv2.imread(png), f'{label} {t:g} 秒', 960 if len(files) == 1 else 640))
            rows.append(row)
        return write(out, [[c] for r in rows for c in r])                     # one under the other: frames are wide
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def demo(out, glbs, page, at, timeout=240, rival=None):
    import release as R
    if not R.chrome():
        raise SystemExit('這台機器沒有 Chrome')
    tiles = []
    for label, glb in glbs:
        tmp = tempfile.mkdtemp(prefix='compare_'); ps = []
        try:
            site = os.path.join(tmp, 'demo'); shutil.copytree(R.DEMO, site, symlinks=True, ignore=shutil.ignore_patterns('frames', 'out', 'audio', '*.glb', '*.mp4', '*.wav'))
            os.makedirs(os.path.join(site, 'assets'), exist_ok=True); shutil.copyfile(glb, os.path.join(site, 'assets', 'chatgpt.glb'))
            if rival: shutil.copyfile(rival, os.path.join(site, 'assets', 'rival.glb'))
            port = R.free_port(); ps.append(subprocess.Popen([sys.executable, os.path.join(site, 'server.py'), str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)); time.sleep(1)
            ps.append(subprocess.Popen([R.chrome(), '--headless=new', '--no-first-run', '--no-default-browser-check', '--mute-audio', '--enable-unsafe-swiftshader', '--window-size=1400,900', f'--user-data-dir={tmp}/profile',
                                        f'http://localhost:{port}/{page}?avatar=chatgpt&cols=1&sheet={",".join(f"{t:g}" for t in at)}'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            t0 = time.time(); done = os.path.join(site, 'frames', 'sheet')
            while not os.path.exists(os.path.join(done, 'done')):
                if time.time() - t0 > timeout:
                    raise SystemExit(f'{page}：{timeout} 秒內沒有畫完')
                time.sleep(1)
            tiles.append([cell(cv2.imread(os.path.join(done, '00000.jpg')), label + ' ' + '、'.join(f'{t:g}' for t in at) + ' 秒', 960)])
        finally:
            for p in reversed(ps):
                p.terminate()
                try: p.wait(10)
                except subprocess.TimeoutExpired: p.kill()
            shutil.rmtree(tmp, ignore_errors=True)
    return write(out, tiles)


# ---- the drawings ------------------------------------------------------------------------------------------------------------------

def round_(out, workspace, key, angles):
    """a round's photos beside the model, each angle three rows: the body, the head, the clothes; photo, model, one over the
    other (the person, 2026-12-06: 「背面review 要正面背面 x 全身頭部都要比對模型跟照片」「衣服位置差很多！」)"""
    import guides, next_step, shape_guide
    order = next_step.orders().get(key)
    if order is None:
        raise SystemExit(f'沒有 {key} 的指令')
    v = [d for d in os.listdir(workspace) if re.fullmatch(r'v\d+', d)]
    if not v:
        raise SystemExit(f'{workspace} 裡沒有版本')
    ph_dir = os.path.join(workspace, max(v, key=lambda d: int(d[1:])), 'photos'); state = next_step.load(os.path.join(workspace, 'avatar_state.json'), {})
    with tempfile.TemporaryDirectory(prefix='compare_') as tmp:               # an executor's workspace is only read: the model's files are copied
        cache = os.path.join(tmp, 'model'); src = os.path.join(workspace, 'model')
        if os.path.isdir(src): shutil.copytree(src, cache)
        guides.the_model(next_step.figure_model(order, state), cache, os.path.join(ph_dir, guides.FULL[0] + '.jpg')); rows = []
        for a in angles:
            ph = cv2.imread(os.path.join(ph_dir, guides.FULL[a] + '.jpg'))
            if ph is None:
                rows.append([cell(None, f'{FACES[a]}照片')]); continue
            H, W = ph.shape[:2]; pic = shape_guide.model_picture(H, guides.FRONT_HEIGHT[0], *guides.model_camera(guides.FULL[a])); pic = pic[0] if isinstance(pic, tuple) else pic
            if pic.shape[:2] != (H, W): pic = cv2.resize(pic, (W, H))
            mix = cv2.addWeighted(ph, .5, pic, .5, 0); g = np.minimum(pic, ph).min(2) < 245; top = np.flatnonzero(g.any(1))[0]; c = np.flatnonzero(g[top:top + 40].any(0)); cx = (c[0] + c[-1]) / 2
            for what, f in (('全身', lambda im: im), ('頭', lambda im: cut(im, cx, top + .075 * H, .1 * H)), ('衣服', lambda im: cut(im, cx, .4 * H, .2 * H))):
                rows.append([cell(f(im), f'{FACES[a]} {what}：{n}', 360) for n, im in (('照片', ph), ('模型', pic), ('疊在一起', mix))])
        return write(out, rows)


def failed(readme):
    """['what failed, how much (the limit)'] of a fail pack's README"""
    return [f'{a.strip()} {b.strip()}（門檻 {c}）' for a, b, c in re.findall(r'^\| ([^|\n]+) \| ([-\d.]+ ?(?:mm|%)) \| ([\d.]+) \|', readme, re.M)]


def base_under(base, photo, name):
    """the model picture as it lies under the drawing: on a larger canvas its middle is the photo; a tool_N copy is scaled whole"""
    H, W = photo.shape[:2]
    if base.shape[1] > W and '_tool.' not in name and 'tool_' not in name:
        k = (base.shape[1] - W) // 2; base = base[k:k + H, k:k + W]
    return cv2.resize(base, (W, H), interpolation=cv2.INTER_AREA)


def fails(out, dirs):
    """each failed drawing: what failed; the three images handed over; what came back, and it over the model picture"""
    rows = []
    for d in dirs:
        one = lambda p: next(iter(sorted(glob.glob(os.path.join(d, p)))), None); f = [one(f'input_{i}_*') for i in (1, 2, 3)]; o = one('output_*')
        if not o:
            raise SystemExit(f'{d} 裡沒有 output_* 的圖')
        ims = [cv2.imread(x) if x else None for x in f]; got = cv2.imread(o); mix = None if ims[0] is None else cv2.addWeighted(got, .5, base_under(ims[0], got, os.path.basename(f[0])), .5, 0)
        r = os.path.join(d, 'README.md'); why = failed(open(r, encoding='utf-8').read()) if os.path.exists(r) else []
        for t in [os.path.basename(os.path.normpath(d))] + why:
            rows.append([cr.put_label(np.full((34, 1096, 3), 255, np.uint8), t, color=(0, 0, 200))])
        rows.append([cell(im, f'交出去 {i + 1}' + ('（模型圖）' if not i else ''), 360) for i, im in enumerate(ims)])
        rows.append([cell(got, '畫出來的', 544), cell(mix, '疊在模型圖上', 544)])
    return write(out, rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description='比較圖（docs/Compare-Pictures.md）'); sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('result'); p.add_argument('out'); p.add_argument('items', nargs='+'); p.add_argument('--photos'); p.add_argument('--area', default='head'); p.add_argument('--angles', default='0,45,90,270')
    p.add_argument('--pose'); p.add_argument('--lit', action='store_true'); p.add_argument('--size', type=int, default=720)
    p = sub.add_parser('photos'); p.add_argument('out'); p.add_argument('items', nargs='+'); p.add_argument('--names', required=True)
    p = sub.add_parser('video'); p.add_argument('out'); p.add_argument('items', nargs='+'); p.add_argument('--at', required=True)
    p = sub.add_parser('demo'); p.add_argument('out'); p.add_argument('items', nargs='+'); p.add_argument('--page', required=True); p.add_argument('--rival', help='格鬥的對手（GLB）'); p.add_argument('--at', required=True)
    p = sub.add_parser('round'); p.add_argument('out'); p.add_argument('workspace'); p.add_argument('key'); p.add_argument('--angles', default='0,180,90,270')
    p = sub.add_parser('fails'); p.add_argument('out'); p.add_argument('dirs', nargs='+')
    a = ap.parse_args(argv)
    if a.cmd == 'result':
        done = result(a.out, named(a.items), a.photos, picked(a.area, AREAS, '部位'), [x.strip() for x in a.angles.split(',')], a.pose, a.lit, a.size)
    elif a.cmd == 'photos':
        done = photos(a.out, named(a.items), a.names.split(','))
    elif a.cmd == 'video':
        done = video(a.out, named(a.items), seconds(a.at))
    elif a.cmd == 'demo':
        import release
        pages = {n: pg for n, pg, *_ in release.demo_list()}; done = demo(a.out, named(a.items), pages[picked(a.page, pages, 'demo')[0]], seconds(a.at), rival=a.rival)
    elif a.cmd == 'round':
        done = round_(a.out, a.workspace, a.key, [int(x) for x in picked(a.angles, [str(x) for x in FACES], '角度')])
    else:
        done = fails(a.out, a.dirs)
    print(done)
    return 0


if __name__ == '__main__':
    sys.exit(main())
