#!/usr/bin/env python3
"""
run_all.py — 33 張 T-pose 環繞照片 → 附骨架、有貼圖的 GLB（整條流程一支 Python 指令）

用法:
    python run_all.py IMG_DIR OUT_DIR [--name body] [--blender /path/to/blender] [--force] [--from STEP] [--only STEP]

關卡有 FAIL 就停（--force 才繼續，供診斷）。停或不停，做出來的東西都打包成各階段的成果（docs/SOP.md）：
該階段與之前的關卡全部 0 FAIL 是好的 zip，否則是 _FAIL.zip（停下的那個階段有多少給多少）。
結束碼：全部完成且 0 FAIL 為 0，其餘為 1。

步驟（每一步都是 Python；Blender 步驟以 `blender -b --python` 執行 Python 腳本）:
   1 check     check_turnaround.py 檢查照片規範；打包階段 1 成果（33 張照片）
   2 cams      去背、建立正交相機（cams33.py）
   3 refine    聯合微調相機 + 視覺外殼（refine33.py）
   4 arms      T-pose 手臂重建為橢圓柱（arms33.py）
   5 round     3D 開運算讓外形圓滑（round33.py）
   6 legs      腿部嚴格雕刻：兩腿之間的外殼殘留；軀幹前後厚度以水平側面照為準（legs33.py）
   7 mesh      Marching cubes + 平滑 + 減面 → body33s.ply（mesh33s.py）
   8 headreg   頭部放大圖相機對位（headreg33.py），再把頭修到 8 張放大圖的輪廓（headsil33.py）
   9 face      MediaPipe 臉部特徵點（face_landmarks.py，必要）
  10 face3d    用臉部特徵點對齊 3/4 頭部放大圖相機、補出鼻子 / 眼窩（face33.py，必要）
  11 uv        Blender 展 UV（bl_uv33s.py）；--template makehuman：擬合 MakeHuman 人體（mh33.py）
  12 bake      頭部投影重疊檢查、多視角貼圖烘焙（bake33.py）
  13 export    Blender 匯出有貼圖的 GLB + 預覽圖（bl_export.py）
  14 joints    從網格量測關節位置（joints.py）
  15 rig       Blender 建 22 根骨頭、自動權重、匯出（rig.py）；makehuman 版跳過 14、15，第 13 步直接匯出含骨架 GLB
  16 unlit     材質標為 KHR_materials_unlit（glb_unlit.py）
  17 verify    verify_glb.py 驗證兩個 GLB（有 FAIL 時結束碼 1）
  18 fit       最終驗收：成品網格以最終相機投影回 24 張全身原圖，剪影平均不一致 > 10% 判 FAIL（fit_report.py --accept）；
               再把成品 GLB 和 8 張水平全身圖、8 張頭部放大圖做差異，依關節分區（part_compare.py）
               ；手放下來的樣子：圖一張，和手臂外側的亮度（pose_view.py）
               ；九個瑜伽姿勢和握拳有沒有破圖（pose_view.py）
               ；衣服：褲腳的邊、兩腿之間的顏色（clothes_check.py）
               ；五官逐項比：正面、左前、右前放大圖的眼、眉、鼻、嘴的位置與形狀，左右側面放大圖的側臉線（feature_compare.py）

輸出（OUT_DIR）:
    {name}_rigged.glb        無光照材質（照片已含光影，建議用這個）
    {name}_rigged_lit.glb    一般 PBR 材質
    v2_*.png                 Blender 預覽圖
    gates.json               4 道關卡各自的 FAIL / WARN / PASS / 共計、deliverable（見 docs/SOP.md）
    client/index.html        給客戶看的進度與各階段圖（中文，每一步更新；client_report.py）
    progress.json            18 個步驟的狀態與時間
    deliver/{name}_stage1_photos.zip  階段 1 交付物：33 張照片 + 照片檢查報告 + manifest（照片檢查 0 FAIL）
    deliver/{name}_stage1_photos_FAIL.zip  照片檢查有 FAIL 時：一樣打包，不能交付，manifest 列出未通過項目
    turnaround_report.png    照片檢查報告；work/ 內是中間檔
"""
import argparse, json, os, shutil, subprocess, sys, time

__version__ = '2.66.140'
HERE = os.path.dirname(os.path.abspath(__file__))
AUTOFIX_ROUNDS = 3                 # photo-stage fix-and-check rounds (autofix.py)
STEPS_DIR = os.path.join(HERE, 'steps')
STEPS = ['check', 'cams', 'refine', 'arms', 'round', 'legs', 'mesh', 'headreg', 'face', 'face3d', 'uv', 'bake', 'export',
         'joints', 'rig', 'unlit', 'verify', 'fit']


MPFB_PROBE = ("import addon_utils; "
              "print('MPFB_FOUND' if any(m.__name__.split('.')[-1] == 'mpfb' for m in addon_utils.modules(refresh=True)) "
              "else 'MPFB_MISSING')")


def has_mpfb(blender):
    """is the MPFB extension (MakeHuman for Blender) installed in this Blender? mh_prep.py needs it"""
    if not blender:
        return False
    try:
        r = subprocess.run([blender, '-b', '--factory-startup', '--python-expr', MPFB_PROBE],
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return 'MPFB_FOUND' in r.stdout


def install_mpfb(blender, timeout=300):
    """have Blender install the MakeHuman extension from its own extension repository (extensions.blender.org):
    blender --online-mode --command extension install -s -e mpfb. (installed, what happened)"""
    if not blender:
        return False, '找不到 Blender'
    try:
        r = subprocess.run([blender, '--online-mode', '--command', 'extension', 'install', '-s', '-e', 'mpfb'],
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, f'安裝超過 {timeout} 秒沒有完成（多半是連不到 extensions.blender.org）'
    except OSError as error:
        return False, f'Blender 無法執行（{error}）'
    if has_mpfb(blender):
        return True, '已從 Blender 官方擴充庫安裝'
    said = [l.strip() for l in (r.stderr + '\n' + r.stdout).splitlines() if l.strip()]
    return False, f'安裝沒有成功（結束碼 {r.returncode}' + (f'：{said[-1][:160]}' if said else '') + '）'


INSTALL_HINT = 'blender --online-mode --command extension install -s -e mpfb'


def pick_template(asked, blender, work, resuming, probe=has_mpfb, install=install_mpfb):
    """(template, why, {'mpfb': Blender has the MakeHuman extension, 'mpfb_install': what an install attempt did}).
    The default is the MakeHuman template (asked None or 'auto'). Without the extension it is installed; only when
    that fails is the hull used instead, and the reason is kept with the run. A resumed output folder keeps the
    template it was built with. Asked for by name: 'hull' is the hull; 'makehuman' without the extension, when it
    cannot be installed either, is an error"""
    info = dict(mpfb=None, mpfb_install=None)
    if asked == 'hull':
        return 'hull', '', info
    if asked in (None, 'auto') and resuming:
        note = os.path.join(work, 'template.txt')
        if os.path.exists(note):
            t = open(note).read().strip()
            if t in ('makehuman', 'hull'):
                return t, '接續這個輸出資料夾原本用的模板', info
        if os.path.exists(os.path.join(work, 'uvmesh.npz')):
            # a folder built before 2.34.0 has no note: its files say which template it was (the MakeHuman path
            # leaves body_mh.ply). Without this a hull folder resumed on a machine with MPFB was taken for
            # MakeHuman and the last step looked for a mesh that was never made
            t = 'makehuman' if os.path.exists(os.path.join(work, 'body_mh.ply')) else 'hull'
            return t, '接續這個輸出資料夾原本用的模板（依資料夾裡的檔案判斷）', info
    info['mpfb'] = bool(probe(blender))
    if info['mpfb']:
        return 'makehuman', '預設' if asked in (None, 'auto') else '', info
    if os.environ.get('BODY3D_NO_INSTALL'):
        ok, what = False, '沒有嘗試安裝（BODY3D_NO_INSTALL）'
    else:
        print(f'模板：這台機器的 Blender 沒有 MakeHuman 擴充（MPFB），自動安裝：{INSTALL_HINT}')
        ok, what = install(blender)
    info['mpfb'] = bool(ok); info['mpfb_install'] = ('installed: ' if ok else 'failed: ') + what
    if ok:
        return 'makehuman', f'預設；MakeHuman 擴充原本沒有，{what}', info
    if asked == 'makehuman':
        raise RuntimeError(f'--template makehuman 需要 Blender 的 MakeHuman 擴充（MPFB），{what}。手動安裝：{INSTALL_HINT}')
    return 'hull', (f'預設是 MakeHuman，但這台機器的 Blender 沒有 MakeHuman 擴充（MPFB），{what}，所以這一次退回外殼流程'
                    f'（22 根骨頭、手是一塊）。手動安裝：{INSTALL_HINT}'), info


def find_blender(given):
    for c in [given, os.environ.get('BLENDER'), shutil.which('blender'), '/opt/homebrew/bin/blender',
              '/Applications/Blender.app/Contents/MacOS/Blender', r'C:\Program Files\Blender Foundation\Blender\blender.exe']:
        if c and os.path.exists(c):
            return c
    return None


EASE = 1.0                       # set in main (--ease / AVATAR_EASE)


def run(cmd, cwd, log, ok_codes=(0,), show_output=False):
    print('   $', ' '.join(os.path.basename(c) if i < 2 else c for i, c in enumerate(cmd)), flush=True)
    t = time.time()
    with open(log, 'a+') as f:
        f.write('\n$ ' + ' '.join(cmd) + '\n'); f.flush()
        start = f.tell()
        p = subprocess.Popen(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
        peak = None
        if hasattr(os, 'wait4'):                      # peak memory of this step (the child and what it waited for)
            _, status, ru = os.wait4(p.pid, 0)
            rc = os.waitstatus_to_exitcode(status); p.returncode = rc
            peak = ru.ru_maxrss / (1 if sys.platform == 'darwin' else 1 / 1024) / 2 ** 30   # macOS: bytes, Linux: KiB
        else:
            rc = p.wait()
        if show_output:
            f.seek(start)
            print(f.read(), end='', flush=True)
        msg = f'({time.time() - t:.0f} s, exit {rc}' + (f', peak memory {peak:.2f} GiB' if peak is not None else '') + ')'
        f.write(f'STEP {os.path.basename(cmd[-1] if cmd[-1].endswith(".py") else cmd[1] if len(cmd) > 1 else cmd[0])} {msg}\n')
    print(f'     {msg}', flush=True)
    if rc not in ok_codes:
        tail = open(log, errors='replace').read().splitlines()[-25:]
        raise RuntimeError(f'步驟失敗（exit {rc}），log: {log}\n' + '\n'.join(tail))
    return rc


def code_version():
    """the git commit of this checkout (and whether body3d/ has uncommitted changes): which code made an output"""
    def git(*a):
        try:
            r = subprocess.run(['git', '-C', HERE, *a], capture_output=True, text=True, timeout=30)
            return r.stdout.strip() if r.returncode == 0 else ''
        except (OSError, subprocess.SubprocessError):
            return ''
    commit = git('rev-parse', 'HEAD')
    return dict(commit=commit or None, dirty=bool(git('status', '--porcelain', '--', HERE)), body3d=__version__,
                hash=code_hash())


# decide what to do next or what to draw; make no result of a run
CONTROL_FILES = ('next_step.py', 'escalate.py', 'data_repo.py', 'guides.py', 'shape_guide.py', 'model_build.py', 'state_page.py', 'photo_size.py', 'orders.json')


def code_hash(root=HERE, control=False):
    """fingerprint of the code that makes the results (every .py / .json under body3d/, committed or not, except
    CONTROL_FILES): next_step reruns an output whose code_hash differs from the code now, and only then (uncommitted
    edits while fixing code are the same code). A change to next_step.py alone changes no number, so it forces no
    rerun. control=True: all of it (a wait on Claude ends when anything changed)."""
    import hashlib
    h = hashlib.sha256()
    for d, dirs, files in sorted(os.walk(root)):
        dirs[:] = sorted(x for x in dirs if x != '__pycache__')
        for f in sorted(files):
            if not control and d == root and f in CONTROL_FILES:
                continue
            if f.endswith(('.py', '.json')):
                p = os.path.join(d, f)
                h.update(os.path.relpath(p, root).encode()); h.update(open(p, 'rb').read())
    return h.hexdigest()[:16]


# ---------------------------------------------------------------------------------------------------------------
# Rerun from the first step whose code changed (docs/SOP.md#改了程式之後從哪一步重跑).
# Every change under body3d/ used to rerun all 18 steps for every avatar: 27 commits touched body3d/ in two days, most
# of them in the late steps (2.35.0 the last step only), and one run takes 5 minutes here and up to 24 in an
# executor's sandbox. Each step now has a fingerprint: the photos, the options, the code it runs and everything
# before it. A new version reuses the steps of the last one whose fingerprints are the same.

# the scripts each step runs; what they import or call (found in their source) counts too
STEP_SCRIPTS = {
    'check': ['check_turnaround.py'], 'cams': ['steps/cams33.py'], 'refine': ['steps/refine33.py'],
    'arms': ['steps/arms33.py'], 'round': ['steps/round33.py'], 'legs': ['steps/legs33.py'], 'mesh': ['steps/mesh33s.py'],
    'headreg': ['steps/headreg33.py', 'steps/facering.py', 'steps/headsil33.py'], 'face': ['steps/face_landmarks.py'],
    'face3d': ['steps/face33.py'], 'uv': ['steps/bl_uv33s.py', 'steps/mh33.py'],
    'bake': ['check_turnaround.py', 'steps/bake33.py', 'steps/facealign.py', 'steps/facematch.py'],
    'export': ['steps/bl_export.py', 'steps/mh_export.py', 'steps/bl_client_render.py', 'steps/skin_smooth.py'],
    'joints': ['steps/joints.py'], 'rig': ['steps/rig.py'], 'unlit': ['steps/glb_unlit.py'],
    'verify': ['verify_glb.py'], 'fit': ['fit_report.py'],
}
# a run can be taken up again at these steps and give what a run from the start gives. Measured (luna, MakeHuman
# template, 2026-11-28): two runs from the start are the same byte for byte, the GLBs included; a copy of the first
# run taken up at each of these steps ends with every file the same again (work/*.npy / .json / .ply / .png, the
# GLBs, gates.json, fit_report.json). 'refine' leaves another work/ring_consistency.json and is not in the list;
# arms / round / legs / mesh / joints / rig / unlit were not tried: a change there goes back to the safe step before.
SAFE_FROM = ('check', 'cams', 'headreg', 'face', 'face3d', 'uv', 'bake', 'export', 'verify', 'fit')
SAFE_TEMPLATES = ('makehuman',)          # measured with this template only; the hull flow starts over


def _code_files(root=HERE):
    """every .py / .json under body3d/ by its path from there"""
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != '__pycache__')
        for f in files:
            if f.endswith(('.py', '.json')):
                p = os.path.join(d, f)
                out[os.path.relpath(p, root).replace(os.sep, '/')] = p
    return out


def step_closure(step, root=HERE, _files=None):
    """the code files a step runs: its scripts and, followed through their source, every module they import and
    every other script they name (a Blender script started with subprocess is named, not imported)"""
    import re
    files = _files or _code_files(root)
    by_name = {}
    for rel in files:
        by_name.setdefault(os.path.basename(rel), []).append(rel)
    seen, todo = set(), [s for s in STEP_SCRIPTS[step] if s in files]
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        seen.add(rel)
        src = open(files[rel], encoding='utf-8', errors='replace').read()
        names = {m.split('.')[0] + '.py' for m in re.findall(r'^\s*(?:import|from)\s+([\w.]+)', src, re.M)}
        names |= {os.path.basename(m) for m in re.findall(r'[\'"]([\w./]+\.py)[\'"]', src)}
        names |= {m + '.py' for m in re.findall(r'^\s*import\s+([\w, ]+)$', src, re.M) for m in re.split(r'[, ]+', m) if m}
        for n in names:
            todo += [r for r in by_name.get(n, []) if r not in seen]
    return seen


def step_fingerprints(photos, opts, root=HERE):
    """{step: fingerprint} for a run of these photos with these options by the code under root. A step's fingerprint
    covers the photos, the options, the code no step owns (run_all.py itself without its version line, the reports,
    the diagnosis: a change there reruns everything), and the code of this step and of every step before it.
    CONTROL_FILES make no result and are left out"""
    import hashlib
    files = _code_files(root)
    sha = lambda b: hashlib.sha256(b).hexdigest()
    read = lambda rel: open(files[rel], 'rb').read()
    closures = {s: step_closure(s, root, files) for s in STEPS}
    owned = set().union(*closures.values())
    h = hashlib.sha256(json.dumps(opts, sort_keys=True, ensure_ascii=False).encode())
    for f in sorted(os.listdir(photos) if os.path.isdir(photos) else []):
        if f.lower().endswith(('.jpg', '.jpeg', '.png')):
            h.update(f.encode()); h.update(sha(open(os.path.join(photos, f), 'rb').read()).encode())
    for rel in sorted(files):
        if rel in owned or ('/' not in rel and rel in CONTROL_FILES):
            continue
        body = read(rel)
        if rel == 'run_all.py':                      # the version line changes with every release and makes no result
            body = b'\n'.join(l for l in body.split(b'\n') if not l.startswith(b'__version__'))
        h.update(rel.encode()); h.update(sha(body).encode())
    out, done = {}, set()
    for s in STEPS:
        for rel in sorted(closures[s] - done):
            h.update(rel.encode()); h.update(sha(read(rel)).encode())
        done |= closures[s]
        out[s] = h.copy().hexdigest()[:16]
    return out


def load_checkpoint(out):
    try:
        return json.load(open(os.path.join(out, 'work', 'checkpoint.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return None


def first_changed(prev_out, photos, root=HERE):
    """the first step of the run in prev_out that the code now, with these photos, would do differently:
    (step or None when every step it ran is the same, the steps it ran and finished in order); ('check', []) when the
    run left no record"""
    ck = load_checkpoint(prev_out)
    if not ck or not ck.get('steps'):
        return 'check', []
    now = step_fingerprints(photos, ck['opts'], root)
    ran = [s for s in STEPS if s in ck['steps']]
    done = []
    for s in ran:
        if ck['steps'][s].get('fp') != now[s]:
            return s, done
        if ck['steps'][s].get('status') == 'done':
            done.append(s)
    return None, done


def still_valid(prev_out, photos, root=HERE):
    """the result in prev_out is what the code now would make of these photos: no step it ran (the one it stopped in
    included) has other code. A change after the step a run stopped in changes nothing for it"""
    step, _ = first_changed(prev_out, photos, root)
    return step is None


def resume_point(prev_out, photos, root=HERE):
    """where a new version can take the run in prev_out up again: the last step of SAFE_FROM that is not after the
    first changed step and whose earlier steps all finished; 'check' = from the start; None = nothing to run, every
    step ran, finished and is the same"""
    step, done = first_changed(prev_out, photos, root)
    if step is None and len(done) == len(STEPS):
        return None
    if ((load_checkpoint(prev_out) or {}).get('opts') or {}).get('template') not in SAFE_TEMPLATES:
        return 'check'
    limit = STEPS.index(step) if step is not None else len(done)      # an unfinished run: go on where it stopped
    limit = min(limit, len(done))
    for s in reversed(STEPS[:limit + 1]):
        if s in SAFE_FROM and STEPS.index(s) <= limit:
            return s
    return 'check'


def main(argv=None):
    ap = argparse.ArgumentParser(description=f'body3d run_all {__version__}')
    ap.add_argument('img_dir'); ap.add_argument('out_dir')
    ap.add_argument('--name', default='body')
    ap.add_argument('--blender')
    ap.add_argument('--force', action='store_true', help='關卡有 FAIL 也繼續做完（診斷用，之後的成果都標 _FAIL）')
    ap.add_argument('--ease', type=float, default=None,
                    help='整個流程的檢查係數（ease.py）：1 是原來的門檻，2 放寬兩倍，0.5 嚴一倍；沒給就用環境變數 AVATAR_EASE，再沒有就是 1')
    ap.add_argument('--no-autofix', action='store_true', help='照片檢查未通過時不自動修正')
    ap.add_argument('--from', dest='start', choices=STEPS, default='check')
    ap.add_argument('--only', choices=STEPS)
    ap.add_argument('--reuse', metavar='上一版的輸出資料夾',
                    help='同一組照片換了程式重跑：沿用上一版裡程式沒有變的那幾步，從第一個有變的步驟開始（輸出資料夾要是新的）')
    ap.add_argument('--pose', choices=['tpose', 'apose'], default='tpose')
    ap.add_argument('--template', choices=['makehuman', 'hull', 'auto'], default=None,
                    help='預設是 makehuman：把 MakeHuman 人體擬合到外殼，用它的拓樸、Mixamo 骨架（52 根，含手指）與權重，'
                         '頭用外殼的。Blender 沒有 MakeHuman 擴充（MPFB）時會自動安裝；裝不了才退回 hull 並寫明原因'
                         '（寫出 --template makehuman 時裝不了就停）。hull：剪影外殼網格＋自動權重（22 根骨頭）。'
                         'auto 和不寫一樣（舊的寫法）')
    ap.add_argument('--model', metavar='model_lock.json', help='這個人物鎖住的模型（預設找 avatar 資料夾裡的 model_lock.json）')
    ap.add_argument('--version', action='version', version=f'body3d {__version__}')
    a = ap.parse_args(argv)
    import ease as ease_
    if a.ease:                                       # one coefficient for every checker this run starts (they read the environment)
        os.environ['AVATAR_EASE'] = str(a.ease)
    global EASE
    EASE = ease_.value()

    img = os.path.abspath(a.img_dir); out = os.path.abspath(a.out_dir)
    # drawn stage by stage (next_step): the version's guides/stage.json, or the workspace's stage_log.json
    staged = any(os.path.exists(p_) for p_ in (os.path.join(os.path.dirname(img), 'guides', 'stage.json'),
                                               os.path.join(os.path.dirname(os.path.dirname(img)), 'stage_log.json')))
    photos0 = img                                    # the photos as given: what the fingerprints are of
    reused_from, nothing_to_run = None, False
    if a.reuse and a.start == 'check' and not a.only:
        prev = os.path.abspath(a.reuse)
        po = (load_checkpoint(prev) or {}).get('opts') or {}
        same = (po and not (os.path.isdir(out) and os.listdir(out))            # a new, empty output folder
                and (po.get('name'), po.get('pose'), po.get('force'), po.get('no_autofix'), float(po.get('ease') or 1))
                == (a.name, a.pose, bool(a.force), bool(a.no_autofix), EASE)   # another coefficient: every gate is measured again
                and a.template in (None, 'auto', po.get('template')))
        at = resume_point(prev, photos0) if same else 'check'
        if at != 'check':
            shutil.copytree(prev, out, dirs_exist_ok=True)
            reused_from = prev
            if at is None:
                nothing_to_run = True
            else:
                a.start = at
    if (a.start != 'check' or a.only) and a.only != 'check' and os.path.exists(os.path.join(out, 'autofix.json')):
        img = json.load(open(os.path.join(out, 'autofix.json')))['photos']     # resume with the fixed photos
    work = os.path.join(out, 'work'); os.makedirs(work, exist_ok=True)
    log = os.path.join(out, 'run_all.log')
    py = sys.executable
    S = lambda f: os.path.join(STEPS_DIR, f)
    blender = find_blender(a.blender)
    todo = [] if nothing_to_run else [a.only] if a.only else STEPS[STEPS.index(a.start):]
    made_with = dict(template='hull', mpfb=None, mpfb_install=None)      # recorded with every run (gates.json)
    if any(STEPS.index(step) >= STEPS.index('uv') for step in todo):      # the steps before 'uv' are the same for both
        a.template, why, info = pick_template(a.template, blender, work, a.start != 'check' or bool(a.only))
        if info['mpfb'] is None:                                          # resumed or the hull by name: still recorded
            info['mpfb'] = has_mpfb(blender)
        print(f'模板：{a.template}' + (f'（{why}）' if why else '')
              + f'；這台機器的 Blender {"有" if info["mpfb"] else "沒有"} MakeHuman 擴充（MPFB）')
        open(os.path.join(work, 'template.txt'), 'w').write(a.template + '\n')
        made_with = dict(template=a.template, **info)
    elif nothing_to_run:                                                  # every step reused: as the last run recorded
        try:
            pg = json.load(open(os.path.join(out, 'gates.json'), encoding='utf-8'))
        except (OSError, ValueError):
            pg = {}
        made_with = {k: pg.get(k) for k in ('template', 'mpfb', 'mpfb_install')}
        a.template = made_with['template'] or 'hull'
    else:
        a.template = 'hull'                                               # not used by these steps
        made_with['template'] = None
    glb_tex = os.path.join(work, 'textured.glb')
    lit = os.path.join(out, f'{a.name}_rigged_lit.glb'); unlit = os.path.join(out, f'{a.name}_rigged.glb')

    def need_blender():
        if not blender:
            raise RuntimeError('找不到 Blender（4.2 以上）。用 --blender 指定路徑或設定環境變數 BLENDER')
        # --python-exit-code 1: an exception in the Blender script must fail the step (Blender exits 0 otherwise)
        return [blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python']

    gates = {}                     # gate -> (FAIL, WARN, PASS) from each checker's own summary line
    fails = {}                     # gate -> its [FAIL] lines
    go_on = a.force
    packed = set()                 # stages whose result is zipped already
    diagnosis = []                 # leaves of the diagnosis tree for the FAILs (diagnose.py, docs/Diagnosis-Tree.md)

    # --- one record per step (work/checkpoint.json): its fingerprint, what it left, where the log stood -----------
    opts = dict(name=a.name, pose=a.pose, template=a.template, force=bool(a.force), no_autofix=bool(a.no_autofix), ease=EASE)
    # the model this figure is locked with (the user, 2026-12-01: "重建成品時要改用鎖住的模型"): next_step keeps it beside
    # the versions as model_lock.json ({'sliders', 'targets'}); the MakeHuman body of the result starts from it, not
    # from the sliders mh_prep.py had of its own. No such file (photos run by hand): as before
    lock = a.model or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(out))), 'model_lock.json')
    dst = os.path.join(work, 'mh_model.json')
    if os.path.isfile(lock):
        import hashlib
        shutil.copyfile(lock, dst); opts['model'] = hashlib.sha1(open(lock, 'rb').read()).hexdigest()[:12]
        print(f'模型：鎖住的那一個（{lock}，{opts["model"]}）')
    elif os.path.exists(dst):
        os.remove(dst)
    fps = step_fingerprints(photos0, opts)
    ck = load_checkpoint(out) or {}
    ck.setdefault('steps', {})

    def snapshot():
        """{file under the output folder: (size, time)}; work/ and the page are left out"""
        snap = {}
        for d, dirs, files in os.walk(out):
            if d == out:
                dirs[:] = [x for x in dirs if x not in ('work', 'client')]
            for f in files:
                rel = os.path.relpath(os.path.join(d, f), out)
                if rel not in ('progress.json', 'run_all.log'):
                    st_ = os.stat(os.path.join(d, f))
                    snap[rel] = (st_.st_size, st_.st_mtime_ns)
        return snap

    def checkpoint(step, status, before, more=False):
        """record a step; more: add what was written since to the files of a step already recorded"""
        after = snapshot()
        new = sorted(r for r, v in after.items() if before.get(r) != v)
        if more:
            if step in ck['steps']:
                ck['steps'][step]['files'] = sorted(set(ck['steps'][step]['files']) | set(new))
        else:
            # a copy: the lists go on growing in the later steps, and this is how they stood after this one
            state = json.loads(json.dumps(dict(gates={k: list(v) for k, v in gates.items()}, fails=fails,
                                               diagnosis=diagnosis, packed=sorted(packed)), ensure_ascii=False))
            ck['steps'][step] = dict(fp=fps[step], status=status, files=new, state=state,
                                     log_end=os.path.getsize(log) if os.path.exists(log) else 0)
        ck['opts'] = opts
        json.dump(ck, open(os.path.join(work, 'checkpoint.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        return after

    # taken up at a later step (--from, --reuse): the gates, the diagnosis and the log as the step before left them,
    # and nothing of what the later steps wrote last time (their packs, models and reports are not this run's)
    reused = []
    if (a.start != 'check' and not a.only) or nothing_to_run:
        before_start = STEPS if nothing_to_run else STEPS[:STEPS.index(a.start)]
        last = before_start[-1]
        rec = ck['steps'].get(last)
        if rec and rec.get('status') == 'done':
            gates.update({k: tuple(v) for k, v in rec['state']['gates'].items()})
            fails.update(rec['state']['fails']); diagnosis[:] = rec['state']['diagnosis']; packed.update(rec['state']['packed'])
            if os.path.exists(log):
                with open(log, 'r+b') as f:
                    f.truncate(rec['log_end'])
            for s in STEPS[len(before_start):]:
                for rel in (ck['steps'].pop(s, None) or {}).get('files', []):
                    if os.path.isfile(os.path.join(out, rel)):
                        os.remove(os.path.join(out, rel))
            if not nothing_to_run:
                shutil.rmtree(os.path.join(out, 'client'), ignore_errors=True)
            dj = os.path.join(out, 'diagnosis.json')
            if diagnosis:
                json.dump(diagnosis, open(dj, 'w'), ensure_ascii=False, indent=1)
            elif os.path.exists(dj):
                os.remove(dj)
            reused = [s for s in before_start if s in ck['steps']]
            print(f'沿用 {reused_from or out} 的前 {len(reused)} 步（照片和這幾步的程式都沒有變）'
                  + ('，沒有要重跑的步驟' if nothing_to_run else f'，從 {a.start} 開始'))

    def diagnose(gate):
        """walk the diagnosis tree for this gate's FAILs; print the leaves and keep them for the zip and the page"""
        try:
            import diagnose as dz
            leaves = (dz.diagnose_photo_fails(fails.get('1 照片檢查', [])) if gate == 1
                      else dz.diagnose_fit(out) if gate == 4
                      else dz.diagnose_prebake(img, work, fails.get('2 烘焙前檢查', [])))
        except Exception as error:                     # the diagnosis must never hide the gate's own result
            print(f'     診斷樹失敗：{error}')
            return
        diagnosis[:] = dz.fix_order([d for d in diagnosis if d['gate'] != gate] + [dict(d, gate=gate) for d in leaves])
        for d in diagnosis:                            # in fix order: earlier stage first, then higher confidence
            print(f"     診斷 {d['order']}［{d['stage_name']}｜{d['owner']}｜信心{d['confidence']}］{d['item']}："
                  f"{d['cause']} → {d['action']}")
        json.dump(diagnosis, open(os.path.join(out, 'diagnosis.json'), 'w'), ensure_ascii=False, indent=1)
        try:                                           # photo problems go back to the AI: the retouch request
            import ai_request
            r = ai_request.make(img, out, diagnosis)
            if r:
                print(f'     AI 修圖單：{os.path.join(r, "AI修圖單.md")}')
            c = ai_request.make_code(out, diagnosis, img)   # program problems: only when no photo comes first
            if c:
                print(f'     AI 改 code 單：{os.path.join(c, "AI改code單.md")}')
        except Exception as error:
            print(f'     AI 修圖單失敗：{error}')

    def stage_files(stage):
        """what a stage produces (whatever of it exists when it is packed)"""
        if stage == 2:
            ov = os.path.join(out, 'view_overlays')
            return {'cams33.json': os.path.join(work, 'cams33.json'), os.path.basename(mesh_ply): mesh_ply,
                    'turnaround_report_head_review.png': os.path.join(out, 'turnaround_report_head_review.png'),
                    **{f'view_overlays/{f}': os.path.join(ov, f) for f in (os.listdir(ov) if os.path.isdir(ov) else [])}}
        if stage == 3:
            return {os.path.basename(unlit): unlit, os.path.basename(lit): lit,
                    **{f: os.path.join(out, f) for f in sorted(os.listdir(out)) if f.startswith('v2_') and f.endswith('.png')}}
        cdir = os.path.join(out, 'client')
        return {'fit_report.json': os.path.join(out, 'fit_report.json'), 'gates.json': os.path.join(out, 'gates.json'),
                **({'parts_compare.jpg': os.path.join(out, 'parts_compare.jpg')}
                   if os.path.exists(os.path.join(out, 'parts_compare.jpg')) else {}),
                **({'arms_down.jpg': os.path.join(out, 'arms_down.jpg')}            # the result with its arms lowered (2.50.0)
                   if os.path.exists(os.path.join(out, 'arms_down.jpg')) else {}),
                **({'poses.jpg': os.path.join(out, 'poses.jpg')}                    # nine yoga poses (2.54.0)
                   if os.path.exists(os.path.join(out, 'poses.jpg')) else {}),
                '04_body_compare.jpg': os.path.join(cdir, '04_body_compare.jpg'),
                '05_head_compare.jpg': os.path.join(cdir, '05_head_compare.jpg')}

    def stage_zip(stage, stopped=None):
        """pack a stage's result, good or _FAIL (docs/SOP.md), with the gates of this stage and the earlier ones;
        stopped = (step, reason) when the run stopped inside this stage: whatever exists is packed, as _FAIL"""
        import deliver
        g = {k: v for k, v in gates.items() if int(k[0]) <= stage}
        dg = [d for d in diagnosis if d['gate'] <= stage]
        z, ok = deliver.pack(out, a.name, stage, stage_files(stage), g, [l for k in g for l in fails.get(k, [])],
                             extra=dict(made_with, **(dict(diagnosis=dg) if dg else {})),
                             stopped=stopped)
        packed.add(stage)
        print(f'     階段 {stage} 成果' + ('（好，可交付）：' if ok else '（不好，標 _FAIL）：') + z)

    def tally(gate):
        """read the summary line of the command run last (all checkers print the same format)"""
        import re
        if not os.path.exists(log):
            return
        txt = open(log, errors='replace').read().split('\n$ ')[-1]
        m = re.findall(r'總結: (\d+) 個 FAIL, (\d+) 個 WARN, (\d+) 個 PASS', txt)
        import deliver
        crashed = 'Traceback (most recent call last)' in txt or not m
        if crashed:
            # a checker that crashed has not checked: its exit code 1 looks like 'has a FAIL' and the counts of the
            # items it got through looked like a pass (MakeHuman run: pre-bake 0 FAIL after a crash). Always a FAIL.
            err = [l for l in txt.splitlines() if l.strip()][-1:] or ['（沒有輸出）']
            f, w, p_ = (tuple(int(x) for x in m[-1]) if m else (0, 0, 0))
            gates[gate] = (f + 1, w, p_)
            fails[gate] = deliver.fail_lines(txt) + [f'檢查程式出錯: {gate} 沒有檢查完（{err[0].strip()[:200]}）']
            print(f'     {gate}：檢查程式出錯，記為 FAIL（{err[0].strip()[:120]}）')
        else:
            gates[gate] = tuple(int(x) for x in m[-1])
            fails[gate] = deliver.fail_lines(txt)

    def gate_table():
        if not gates:
            return
        import unicodedata
        pad = lambda t, n: t + ' ' * max(0, n - sum(2 if unicodedata.east_asian_width(ch) in 'WF' else 1 for ch in t))
        print('\n' + pad('驗收總表', 22) + ' FAIL  WARN  PASS  共計')
        for g, (f, w, p_) in gates.items():
            print('  ' + pad(g, 20) + f'{f:5d}{w:6d}{p_:6d}{f + w + p_:6d}' + ('  ← FAIL' if f else ''))
        # deliverable (docs/SOP.md): all four gates ran and none has a FAIL
        all_ran = all(any(g.startswith(n) for g in gates) for n in '1234')
        deliverable = all_ran and not any(f for f, _, _ in gates.values())
        print(f'  可交付: {"是" if deliverable else "否"}' + ('' if deliverable else
              '（有 FAIL）' if any(f for f, _, _ in gates.values()) else '（沒有從頭跑完四道關卡）'))
        json.dump(dict(gates={g: dict(FAIL=f, WARN=w, PASS=p_, TOTAL=f + w + p_) for g, (f, w, p_) in gates.items()},
                       deliverable=deliverable, code=code, ease=EASE, staged=staged, **made_with),
                  open(os.path.join(out, 'gates.json'), 'w'), ensure_ascii=False, indent=1)

    def client_report(quick=False):
        """progress and pictures for the (internal) client, in Chinese, FAIL / WARN included: OUT/client/index.html.
        quick: during the run (progress and the pictures that already exist, no Blender render)"""
        try:
            import client_report as cr
            cr.main([img, out, '--name', a.name] + (['--blender', blender] if blender else [])
                    + (['--no-render'] if quick else []))
        except Exception as error:                     # the report must never hide the run's own result
            print(f'  client_report 失敗：{error}')

    progress = {}

    def save_progress():
        tmp = os.path.join(out, 'progress.json.tmp')
        json.dump(progress, open(tmp, 'w'), ensure_ascii=False, indent=1)
        os.replace(tmp, os.path.join(out, 'progress.json'))

    def photo_check():
        # photos drawn stage by stage were each measured as they were handed in (their stage log beside them): only
        # what needs the whole set is measured here (check_turnaround DROPPED / STAGED)
        rc = run([py, os.path.join(HERE, 'check_turnaround.py'), img, '--pose', a.pose,
                  '--out', os.path.join(out, 'turnaround_report.png')] + (['--staged'] if staged else []),
                 out, log, ok_codes=(0, 1))
        tally('1 照片檢查')
        return rc

    def step_check():
        nonlocal img
        status_path = os.path.join(work, 'check_status.json')
        record_path = os.path.join(out, 'autofix.json')
        for f in (status_path, record_path, os.path.join(out, 'diagnosis.json')):
            if os.path.exists(f):
                os.remove(f)
        for d in ('ai_fix_request', 'ai_code_request'):
            if os.path.isdir(os.path.join(out, d)):
                shutil.rmtree(os.path.join(out, d))
        rc = photo_check()
        # FAIL: fix what can be fixed with high confidence and check again (docs/SOP.md); stop when anything needs
        # regeneration, confidence is low, or a round does not lower the FAIL count
        record = []
        for rnd in range(1, AUTOFIX_ROUNDS + 1):
            if rc != 1 or a.no_autofix or '1 照片檢查' not in gates:
                break
            import autofix
            before = gates['1 照片檢查'][0]
            p = autofix.plan(img, fails['1 照片檢查'])
            for why in p['reasons']:
                print('     不能自動修：' + why)
            if not p['ok']:
                print('     自動修正：有項目要重新生成或信心不夠，不修，停在照片檢查')
                break
            dst = os.path.join(out, f'photos_fixed_r{rnd}')
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            record += autofix.apply(img, dst, p, rnd)
            for it in p['items']:
                print(f"     自動修正第 {rnd} 輪：{it['photo']} 平移 ({it['dx_px']:+.0f}, {it['dy_px']:+.0f}) px，"
                      f"{it['before_mm']} → {it['after_mm']} mm")
            img = dst
            rc = photo_check()
            if gates['1 照片檢查'][0] >= before:
                print('     自動修正沒有減少未通過項目，停在照片檢查')
                rc = 1
                break
        if record:
            json.dump(dict(photos=img, original=os.path.abspath(a.img_dir), fixes=record),
                      open(record_path, 'w'), ensure_ascii=False, indent=1)
        with open(status_path, 'w') as f:
            json.dump(dict(passed=rc == 0), f)
        if rc == 1:
            diagnose(1)
        if '1 照片檢查' not in gates:
            print('     照片檢查沒有印出總結，不打包階段 1 的照片')
        else:                                        # stage 1: the 33 photos, zipped even when the check fails
            import deliver, re
            txt = open(log, errors='replace').read().split('\n$ ')[-1]
            v = re.search(r'check_turnaround 版本 (\S+?)（', txt)
            z, ok = deliver.stage1(img, out, a.name, gates['1 照片檢查'], v.group(1) if v else '?',
                                   os.path.join(out, 'turnaround_report.png'), deliver.fail_lines(txt),
                                   autofix=record_path if record else None,
                                   diagnosis=[d for d in diagnosis if d['gate'] == 1])
            print('     階段 1 成果' + ('（好，可交付）：' if ok else '（有未通過，標 _FAIL）：') + z)
        if rc == 1 and not go_on:
            raise RuntimeError('照片檢查有 FAIL（見 run_all.log / turnaround_report.png）。修正照片，或加 --force 繼續做完供診斷')
        if rc == 1:
            print('     照片檢查有 FAIL，--force 繼續：之後的成果都標 _FAIL')

    def step_face():
        for angle in ('000', '045', '315'):
            f = os.path.join(img, f'head_{angle}deg.jpg')
            name = 'face_lm33.npy' if angle == '000' else f'face_lm33_{angle}.npy'
            dst = os.path.join(work, name)
            if os.path.exists(dst):
                os.remove(dst)
            if not os.path.exists(f):
                raise RuntimeError(f'缺少頭部放大圖 {f}：臉部步驟是必要的')
            # exit 2 = no face found: the photo check has already failed it, so only --force goes on (results _FAIL)
            run([py, S('face_landmarks.py'), f, dst], work, log, ok_codes=(0, 2) if go_on else (0,))

    def step_bake():
        run([py, S('facealign.py'), work], work, log)         # a close-up out of place, moved whole
        run([py, S('facematch.py'), work, img], work, log)    # the light drawn on the face, the same in every close-up
        rc = run([py, os.path.join(HERE, 'check_turnaround.py'), img, '--head-overlap-work', work,
                  '--view-overlay-dir', os.path.join(out, 'view_overlays')],
                 work, log, ok_codes=(0, 1), show_output=True)
        tally('2 烘焙前檢查')
        if rc:
            diagnose(2)
        stage_zip(2)
        if rc and not go_on:
            raise RuntimeError('烘焙前頭部檢查有 FAIL（見 run_all.log）。修正照片，或加 --force 繼續做完供診斷')
        if rc:
            print('     烘焙前頭部檢查有 FAIL，--force 繼續：之後的成果都標 _FAIL')
        run([py, S('bake33.py'), work, img], work, log)

    def step_export():
        run(need_blender() + [S('bl_export.py'), '--', work, glb_tex], work, log)
        for f in os.listdir(work):
            if f.startswith('v2_') and f.endswith('.png'):
                shutil.copy(os.path.join(work, f), os.path.join(out, f))

    def step_verify():
        bad = 0
        for g, extra in ((unlit, ['--expect-unlit']), (lit, [])):
            bad |= run([py, os.path.join(HERE, 'verify_glb.py'), g] + extra, out, log, ok_codes=(0, 1))
            tally('3 GLB 驗證' + ('（unlit）' if extra else '（lit）'))
        txt = open(log, errors='replace').read()
        for part in txt.split('\nverify_glb ')[-2:]:
            print('   verify_glb ' + '\n   '.join(l for l in part.splitlines() if 'FAIL' in l or 'WARN' in l or '總結' in l or l.endswith('.glb')))
        stage_zip(3)
        if bad and not go_on:
            raise RuntimeError('verify_glb 有 FAIL（見 run_all.log）')
        if bad:
            print('     GLB 驗證有 FAIL，--force 繼續：之後的成果都標 _FAIL')

    mh = a.template == 'makehuman'
    mesh_ply = os.path.join(work, 'body_mh.ply' if mh else 'body33s.ply')

    def step_mh_export():
        run(need_blender() + [S('mh_export.py'), '--', work, lit], work, log)
        run([py, S('skin_smooth.py'), lit], work, log)       # the weights around the shoulder joints, smoothed (2.56.0: the notch with the arms raised)
        # previews for stage 3 (the hull path gets them from bl_export): the spec cameras of the level ring
        rdir = os.path.join(work, 'previews')
        run(need_blender() + [S('bl_client_render.py'), '--', lit, rdir, '900'], work, log)
        for phi, v in (('000', 'front'), ('045', 'three_q'), ('090', 'side'), ('180', 'back')):
            src = os.path.join(rdir, f'main_{phi}.png')
            if os.path.exists(src):
                shutil.copy(src, os.path.join(out, f'v2_{v}_FLAT.png'))

    def skip(msg):
        return lambda: print('     ' + msg)

    def step_fit():
        mesh = ['--mesh', 'body_mh.ply'] if mh else []
        parts = (['--glb', unlit, '--photos', img, '--parts-picture', os.path.join(out, 'parts_compare.jpg')]
                 if os.path.exists(unlit) else [])           # part by part: the finished model beside every photo
        rc = run([py, os.path.join(HERE, 'fit_report.py'), work, '--accept', '--json', os.path.join(out, 'fit_report.json')]
                 + mesh + parts, out, log, ok_codes=(0, 1))
        tally('4 最終驗收')
        txt = open(log, errors='replace').read().split('\n$ ')[-1]
        print('   ' + '\n   '.join(l for l in txt.splitlines() if l.startswith(('[PASS]', '[WARN]', '[FAIL]', '總結', '  →'))))
        if rc:                                       # the worst views go on the AI retouch request (R54 escalated without one)
            diagnose(4)
        if rc and not go_on:
            raise RuntimeError('成品和原圖對不上（剪影或依關節分區的差異，見 fit_report.json、parts_compare.jpg）')
        if rc:
            print('     成品和原圖對不上，--force 繼續：成果標 _FAIL')

    def step_headreg():
        # register the head close-ups on the untrimmed hull, then trim the head to their outlines (headsil33)
        hull = os.path.join(work, 'body33s_hull.ply')
        if os.path.exists(hull):
            shutil.copy(hull, os.path.join(work, 'body33s.ply'))
        run([py, S('headreg33.py'), img], work, log)
        run([py, S('headsil33.py')], work, log)

    actions = {
        'check': step_check,
        'cams': lambda: run([py, S('cams33.py'), img], work, log),
        'refine': lambda: run([py, S('refine33.py')], work, log),
        'arms': lambda: run([py, S('arms33.py'), '0.20'], work, log),
        'round': lambda: run([py, S('round33.py'), 'occ33b.npy', 'occ33c.npy', '3'], work, log),
        'legs': lambda: run([py, S('legs33.py'), 'occ33c.npy', 'occ33d.npy'], work, log),
        'mesh': lambda: ([os.remove(os.path.join(work, f)) for f in ('body33s_noface.ply', 'body33s_hull.ply')
                          if os.path.exists(os.path.join(work, f))],
                         run([py, S('mesh33s.py'), 'occ33d.npy', 'body33s.ply'], work, log)),
        'headreg': step_headreg,
        'face': step_face,
        'face3d': lambda: run([py, S('face33.py'), img], work, log, ok_codes=(0, 2) if go_on else (0,)),
        'uv': lambda: run(need_blender() + [S('bl_uv33s.py'), '--', work], work, log),
        'bake': step_bake,
        'export': step_export,
        'joints': lambda: run([py, S('joints.py'), 'body33s.ply'], work, log),
        'rig': lambda: run(need_blender() + [S('rig.py'), '--', glb_tex, os.path.join(work, 'joints.json'), lit], work, log),
        'unlit': lambda: run([py, S('glb_unlit.py'), lit, unlit], work, log),
        'verify': step_verify,
        'fit': step_fit,
    }
    if mh:                                   # MakeHuman body replaces the hull mesh from the UV step on
        actions.update({
            'uv': lambda: run([py, S('mh33.py'), work, need_blender()[0], img], work, log),
            'export': step_mh_export,
            'joints': skip('MakeHuman 骨架（mh33.py 已擬合關節）'),
            'rig': skip('MakeHuman Mixamo 骨架與權重（52 根骨頭，含手指）'),
        })
    todo = [] if nothing_to_run else [a.only] if a.only else STEPS[STEPS.index(a.start):]
    print(f'body3d {__version__}  照片: {img}  輸出: {out}  Blender: {blender or "(找不到)"}')
    t0 = time.time()
    code = code_version()                            # next_step reruns an output made by older code
    progress.update(started=t0, state='running', code=code, reused_from=reused_from, reused=reused if reused_from else [],
                    steps=([dict(name=s, status='done', seconds=0.0, reused=True) for s in reused] if reused_from else [])
                    + [dict(name=s, status='pending', seconds=None) for s in todo])
    n0 = len(progress['steps']) - len(todo)
    snap = snapshot()
    try:
        for i, s in enumerate(todo):
            print(f'[{STEPS.index(s) + 1:2d}/{len(STEPS)}] {s}', flush=True)
            st = progress['steps'][n0 + i]; st['status'] = 'running'; ts = time.time()
            save_progress(); client_report(quick=True)
            before = snap
            actions[s]()
            st['status'] = 'done'; st['seconds'] = round(time.time() - ts, 1)
            save_progress()
            snap = checkpoint(s, 'done', before)
    except RuntimeError as e:
        st['status'] = 'failed'; st['seconds'] = round(time.time() - ts, 1)
        checkpoint(s, 'failed', before)
        progress.update(state='stopped', stopped_at=s, reason=str(e).split('\n')[0], finished=time.time())
        save_progress()
        gate_table()
        client_report()
        # what was made is still handed over: the stage the run stopped in is packed with whatever it has, as _FAIL
        from client_report import STAGE_OF
        here = STAGE_OF.get(s, 1)
        if s == 'bake' and gates.get('2 烘焙前檢查', (0,))[0]:  # the pre-bake check (end of stage 2) runs inside 'bake'
            here = 2
        progress['stopped_stage'] = here; save_progress()
        for n in range(2, here + 1):
            if n not in packed or n == here:
                stage_zip(n, stopped=(s, str(e).split('\n')[0]) if n == here else None)
        client_report(quick=True)                    # the page links the zips packed just now
        checkpoint(s, 'failed', before, more=True)   # the _FAIL packs and the requests belong to this step
        print(f'\n停在步驟 {s}: {e}', file=sys.stderr)
        return 1
    progress.update(state='done', finished=time.time())
    save_progress()
    gate_table()
    client_report()
    if 'fit' in todo:                                # stage 4 result: the photo / model comparison and the numbers
        stage_zip(4)
        client_report(quick=True)                    # the page links the stage 4 zip too
    if todo:
        checkpoint(todo[-1], 'done', snap, more=True)   # gates.json and the last pack belong to the last step
    print(f'\n完成（{(time.time() - t0) / 60:.1f} 分鐘）')
    if 'unlit' in todo or 'verify' in todo:
        print(f'  {unlit}\n  {lit}')
    return 1 if any(f for f, _, _ in gates.values()) else 0


if __name__ == '__main__':
    sys.exit(main())
