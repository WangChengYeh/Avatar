#!/usr/bin/env python3
"""next_step.py — 執行者（ChatGPT／Gemini）每做完一步就跑這個：它只回答「下一步做什麼」（docs/Agent-Runbook.md）

    python body3d/next_step.py --workspace ~/avatar/chatgpt/avatar_001

WS 是這個 avatar 的資料夾：…/avatar/<chatgpt|gemini>/<avatar_NNN>/（agent 與 avatar 名稱從路徑來）。
每一輪是一個版本 vNNN/：vNNN/photos（17 張照片）、vNNN/output（run_all 的輸出）；狀態檔 avatar_state.json 在 WS。
重畫或重跑都開下一個版本（複製上一版的照片），不覆蓋舊的版本。
next_step 看最新的版本，讀它的驗收結果、診斷、工作單與過去每一輪的記錄，給出**一個**狀態與要照做的指令：

    UPDATE    GitHub 上的 main 有新的 SOP／程式（Claude 合併了）：git pull，用目前的照片從頭重跑
    DRAW      分段畫（先給輪廓再畫，body3d/guides.py）：這一段要畫哪幾張、照哪幾張輪廓圖，寫在 vNNN/guides/guides.md；
              畫完放進 vNNN/photos 再跑 next_step：它量這一段有沒有照著線，沒照著的點名重畫，照著了就給下一段的輪廓圖。
              七段都畫完才是 RUN。新的 avatar 一律分段畫；已經在做的 avatar 由 Claude 在 avatars/<agent>/<avatar>/orders.json 指定
    START     （不再使用：新的 avatar 從 DRAW 階段 1.1 開始）
    RUN       照片有了、還沒跑；或最新的結果是舊的程式跑的（body3d/ 之後改過）：跑 run_all.py
    RETOUCH   照片的問題：照 AI 修圖單重畫 → 下一個版本 v(N+1)/photos → 跑 run_all.py
    CODE      程式的問題：照 AI 改 code 單改程式 → 開 PR 給 Claude → 等合併
    ESCALATE  處理不掉：在雲端硬碟的 message/ 放一則求救訊息給 Claude（內文已寫好）→ 等
    WAITING   等 Claude 回覆訊息、或等 PR 合併：Claude 合併了修正（程式變了）就繼續，跑完放一則訊息回報
              也用在 Claude 請這個 avatar 先停（orders.json 的 "hold"）：等到 Claude 拿掉
    STOP      停下來等 Claude 看（2026-11-30 起不找人；Claude 在 orders.json 寫 go）：跑完 TOTAL_ROUNDS（5）輪還沒交付，或同一個 DRAW 的答案連問 SAME_ASKS（5）次都沒有變。
              照它寫的放一則訊息，然後等；不要再重畫、不要再跑。有 go 才會再動，而且每一次 go 最多再跑 5 輪：
              avatars/<agent>/<avatar>/orders.json 有新的 go（Claude 寫的），或人直接在執行者的對話框說 go（或「繼續」）、執行者用 --said 登記。
              GitHub 的 issue 不讀也不寫（2026-12-03）：往來都在雲端硬碟的 message/，GitHub 只放程式、訂單和 PR
    UPLOAD    有一版跑完了、還沒登記放到雲端硬碟：先照它列的放上去，再跑 next_step.py … --uploaded vNNN 登記。
              登記了才會給重畫、重跑、停下來的指示（程式看不到雲端硬碟，所以要你登記）
    DONE      四包都是好的：做交付檢查

每個有結果的版本，執行者用 Google Drive 連結器放到雲端硬碟 avatar/<agent>/<avatar>/vNNN/（next_step.md 會寫要放哪些檔、
放到哪裡），訊息裡寫雲端硬碟的路徑。GitHub repo 是公開的：照片不上傳到 GitHub（資料 repo 的 Release 只在
AVATAR_DATA_PUBLISH=1 時上傳）。
檢查有多嚴由 body3d/checks.json 的 "ease" 決定（1 是原來的門檻；[4, 2, 1] 是階梯）：run_all 的指令帶 --ease K；
一級四道關卡全過就換下一級、同一組照片再量，只有最後一級全過才是 DONE。
只有 DONE 可以停下來（WAITING、REVIEW、STOP 是等 Claude，照印的再問）。其他狀態照指令做完，再跑一次 next_step，不要問人要不要繼續。
結果也寫在 WS/next_step.md 與 WS/avatar_state.json。
"""
import argparse
import datetime
import json
import os
import re
import shlex
import time
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
# --wait: the program waits for Claude's fix itself, in slices the sandbox does not kill. No executor documents how
# long one command may run (Codex cloud: none published, users report whole tasks cut at about 25 min; one rebuild
# command has run 7 min there and 13 min in Gemini's Antigravity), so the slice is learned on the spot: every slice
# leaves a heartbeat; a slice that never wrote "done" was killed, and the next ones stay at 70 % of what it survived.
# A slice that ends on its own makes the next one 1.5x longer, up to WAIT_MAX.
WAIT_FIRST, WAIT_MAX, WAIT_MIN, WAIT_POLL = 300, 1200, 60, 60     # seconds
STALE_RUN = 1800                       # progress.json says "running" and has not changed for this long: it was killed
STALL_ROUNDS = 2                       # this many retries in a row without progress, a FAIL item still there -> escalate
MAX_ROUNDS = 5                         # a FAIL item in this many runs in a row, progress or not -> escalate
TOTAL_ROUNDS = 5                       # this many finished runs of an avatar without a delivery: STOP, Claude looks and decides
                                       # (the user, 2026-11-29: "5 輪就該停"). Counted from the avatar's rounds_from
UPLOAD_GATE = True                     # a finished version goes to the Drive, and is registered, before anything else
PYTHON = (3, 14)                       # the Python the environment is made with (pyproject.toml, uv sync)
OWNER = 'WangChengYeh'                 # the person: only this GitHub account's "go" lets a stopped avatar go on
GO_WORDS = ('go', '繼續')              # the first word of the person's comment on the avatar's issue
PROGRESS_EVERY = 30                    # minutes: this long without a message, the next answer asks for one (the user,
                                       # 2026-11-30: "跑個半小時，就要 message 一下進度")
MESSAGE_WAIT = 10                      # minutes between two looks at the Drive for a message (the user: 10, both sides; each look costs)
FRONT_TRIES = 5                        # the front photo drawn this many times and still not on the model: STOP, Claude looks and decides
FRONT_REVIEW = True                    # the front photo is looked at by the person before anything is drawn from it
OK_WORDS = ('ok', '可以', '通過')       # the first word of the person's comment: the front photo is good, go on
REDO_WORDS = ('重畫', 'redo', '不行')  # ... or: draw it again (the rest of the comment says what to change)
SAME_ASKS = 5                          # the same DRAW answer this many times in a row, nothing changed: STOP


# the rules an executor may never break, printed with every answer (the user, 2026-11-30: "哪些是一定要遵守，務必講清楚").
# Gemini changed an approved-looking front photo, pasted heads between photos and flattened the shading with its own
# script: none of it was asked for, and none of it was forbidden in so many words. The same ten lines are in
# docs/Agent-Runbook.md, AGENTS.md and GEMINI.md (tests/test_next_step.py keeps them the same)
MUST = (
    '**只照 `next_step` 印的做，做完一步再跑一次。** 它印的和訊息、文件、你自己的判斷不一樣時，照它印的做，並把它印的那幾行寫成一則訊息放到雲端硬碟的 `message/`。',
    '**只有 DONE 可以停。** REVIEW、WAITING、STOP 都是等 Claude：照它印的每 10 分鐘再問一次，不要停下來問人。其他答案都要接著做。',
    '**Claude 複核放行才往下畫（REVIEW），有兩次：** 正面、背面、兩張側面畫好之後；八張頭部放大圖畫好之後。放行之前（或人親自說可以之前），後面的照片一張都不畫。',
    '**放行的照片，和照它們配合出來的模型，都不可以再改。** 後面的照片照它們畫；不可以反過來拿別張照片去改它們，也不可以自己重做模型。',
    '**人的回答只有人可以給**（ok、重畫、go、繼續）：人直接在對話框對你說。用 `--said "<原話>"` 登記，一字不改；人沒說的不可以登記。你放的訊息只能放在 `NNNN_你的名字` 的子資料夾，不可以用別人的名字。',
    '**照片要是生圖 AI 直接畫出來的樣子。** 不可以用自己的程式後製：不去陰影、不改膚色、不合成、不把一張照片的頭或身體貼到另一張。大小也一樣：每一張都是 1024 × 1024，生圖工具直接輸出的大小；不可以自己放大或縮小。交給生圖工具的圖（底圖和參考圖）照 `next_step` 列的那幾張交。生圖工具畫出來不是 1024 × 1024 時，照 `next_step` 印的用 `body3d/photo_size.py` 改回 1024（只有這支程式可以）：一般是把外圍裁掉；指令有 `tool_size` 的（ChatGPT），交出去的圖是程式放大過的，畫好由它整張縮回 1024。畫好交回來的照片，`next_step` 量之前會由程式把細微的位置和大小誤差校準回來（上下左右最多 30 mm、大小最多 3%；人說的：「最後要用程式把細微的誤差校準回來」；原圖留在 `photos_before_align/`），更大的誤差照修圖單重畫。這是程式做的，你不要自己改。',
    '**只畫這一步列出的那幾張。** 沒有列出的照片不要動，後面幾段的照片不要先畫、不要一起放進來。',
    '**交給生圖 AI 的只有兩樣：那一張的「交給生圖工具的話」英文那段（一字不改），和那一段列的圖（最多 3 張，照列的順序：第 1 張是模型圖；重畫時交的圖和第一次畫時一樣，不交上一次畫的那張；每張圖的像素和要畫的大小都寫在英文那段裡）。** 第一次畫在 `guides.md`，重畫在修圖單最後一節。中文翻譯是給人看的，不要交；有點的 `*_guide.png`、標記圖、整份修圖單都不要交。不要自己裁切、換成別張或多給。',
    '**不可以改 SOP、門檻或檢查來讓自己過關。** 過不了就照 `next_step` 重畫；它叫你求救（ESCALATE）就照它印的放一則訊息到雲端硬碟的 `message/`，不要自己想辦法繞過。',
    '**每一版跑完先放上雲端硬碟並登記（UPLOAD）。** 照片、縮圖、雲端硬碟的連結都不可以放到 GitHub，只寫路徑。',
)


def load(p, default=None):
    try:
        return json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        return default


def versions(ws):
    """[(n, path)] of WS/v001, v002 … in order"""
    out = []
    for f in os.listdir(ws) if os.path.isdir(ws) else []:
        m = re.fullmatch(r'v(\d{3,})', f)
        if m and os.path.isdir(os.path.join(ws, f)):
            out.append((int(m.group(1)), os.path.join(ws, f)))
    return sorted(out)


def vdir(ws, n):
    return os.path.join(ws, f'v{n:03d}')


def has_photos(d):
    return os.path.isdir(d) and any(f.lower().endswith('.jpg') for f in os.listdir(d))


def fail_items(out):
    """the labels of the FAIL lines of the last run (what 'the same FAIL' compares)"""
    log = os.path.join(out, 'run_all.log')
    if not os.path.exists(log):
        return []
    text = open(log, encoding='utf-8', errors='replace').read()
    # the label ends at the first colon, ASCII or full-width: the pre-bake lines use '：' (R55-R61, #79: with ':' only
    # the "label" kept the measured value, no item was ever the same in two runs, and nothing was ever stuck)
    return sorted({re.split(r'[:：]', m, maxsplit=1)[0].strip() for m in re.findall(r'^\s*\[FAIL\]\s*(.*)$', text, re.M)})


def reached(gates):
    """the last gate a run got to (gates.json keys '1 照片檢查' …), None if unknown"""
    ns = [int(m.group()) for k in (gates or {}).get('gates', {}) for m in [re.match(r'\d+', str(k))] if m]
    return max(ns) if ns else None


def progressed(a, b):
    """run b made progress over run a: a later gate, or the same gate with fewer FAIL items. Stopping at an earlier
    gate is not progress, however few items fail there (gate 2 with 3 FAILs -> gate 1 with 1)"""
    ra, rb = a.get('reached'), b.get('reached')
    if ra is not None and rb is not None and ra != rb:
        return rb > ra
    return len(b.get('fail', [])) < len(a.get('fail', []))


def stuck(runs):
    """runs (oldest first, one code) -> the FAIL items that are stuck (empty: none): in every run of the last
    MAX_ROUNDS, or in every run of the last STALL_ROUNDS retries, none of which made progress"""
    def asked(r):
        # what the executor was asked to mend in that run: the retouch sheet lists the photos furthest upstream only
        # (ai_request.make), the items of the photos after them stay on purpose until those are right. Counting
        # them made every avatar "stuck" after MAX_ROUNDS rounds of mending the photos before them
        return set(r['asked']) if r.get('asked') is not None else set(r.get('fail', []))

    def common(rs):
        s = asked(rs[0])
        for r in rs[1:]:
            s &= asked(r)
        return s
    if len(runs) >= MAX_ROUNDS and common(runs[-MAX_ROUNDS:]):
        return common(runs[-MAX_ROUNDS:])
    last = runs[-(STALL_ROUNDS + 1):]
    if len(last) == STALL_ROUNDS + 1 and not any(progressed(a, b) for a, b in zip(last, last[1:])):
        # an item that was mended and is back is stuck too: A fails, then B, then A again never had one item in
        # every run, was never "stuck", and was sent to redraw for ever. A different item every round is not (the
        # retouch sheet mends the photos furthest upstream first, one after the other); TOTAL_ROUNDS ends that
        back = asked(last[-1]) & set().union(*[asked(r) for r in last[:-1]])
        return common(last) or back
    return set()


def asked_items(diagnosis, items, released=()):
    """of the FAIL items of a run, the ones the retouch sheet asks to mend now: those of the photos furthest
    upstream (ai_request.upstream_rank). None when the first thing to mend is not a photo (then every item counts)"""
    photo = [d for d in diagnosis or [] if d.get('owner') == '照片']
    first = sorted(diagnosis, key=lambda d: d.get('order', 99))[0] if diagnosis else None
    if not photo or not first or first.get('owner') != '照片':
        return None
    try:
        sys.path.insert(0, HERE)
        import ai_request
    except Exception:
        return None
    # a released photo is not on the sheet (ai_request.make): its items are not asked for
    left = lambda d: [p for p in ai_request.photos_of(d) if p not in released]
    photo = [d for d in photo if left(d) or not ai_request.photos_of(d)]
    if not photo:
        return None
    rank = lambda d: min([ai_request.upstream_rank(p) for p in left(d)] or [9.0])
    top = min(rank(d) for d in photo)
    names = {d['item'] for d in photo if rank(d) == top}
    return sorted(i for i in items if any(i == n or i.startswith(n) or n.startswith(i) for n in names))


def gh(*args):
    try:
        r = subprocess.run(['gh', *args], capture_output=True, text=True, timeout=60, cwd=REPO)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def line():
    """the branch this checkout takes its program from: a finished avatar's own (avatar_NNN), or main, where the next one is developed
    (the person, 2026-12-09: 「GitHub tag & branch avatar_001, 繼續專門給001 用, main 要給_002 開發」)"""
    try:
        b = subprocess.run(['git', '-C', REPO, 'symbolic-ref', '--short', '-q', 'HEAD'], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        b = ''
    return b if re.fullmatch(r'avatar_\d+', b) else 'main'


def home(avatar):
    """the branch an avatar is made with: its own when GitHub has one, else main; None when GitHub cannot be asked"""
    try:
        r = subprocess.run(['git', '-C', REPO, 'ls-remote', '--heads', 'origin', f'refs/heads/{avatar}'], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return None if r.returncode else avatar if r.stdout.strip() else 'main'


def wrong_place(avatar, on):
    """why this checkout must not touch this avatar, or None"""
    base = re.findall(r'avatar_\d+', os.path.basename(os.path.dirname(os.path.abspath(REPO))))
    own = on if on != 'main' else base[-1] if base else None
    return f'這一份程式是 {own} 專用的，不能拿來做 {avatar}' if own and re.fullmatch(r'avatar_\d+', avatar) and own != avatar else None


def behind_main():
    """(commits the local checkout is behind its branch on GitHub (line), the new commits' subjects) after a git fetch;
    (None, error) when GitHub cannot be reached — next_step then goes on with what it has"""
    on = line()
    try:
        f = subprocess.run(['git', '-C', REPO, 'fetch', '--quiet', 'origin', f'+refs/heads/{on}:refs/remotes/origin/{on}'], capture_output=True, text=True,
                           timeout=120)
        if f.returncode != 0:
            return None, (f.stderr or 'git fetch 失敗').strip().splitlines()[-1]
        n = subprocess.run(['git', '-C', REPO, 'rev-list', '--count', f'HEAD..origin/{on}'], capture_output=True,
                           text=True).stdout.strip()
        log = subprocess.run(['git', '-C', REPO, 'log', '--format=%h %s', f'HEAD..origin/{on}', '-n', '8'],
                             capture_output=True, text=True).stdout.strip().splitlines()
        return int(n or 0), log
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return None, str(error)


def code_changed_since(commit):
    """True when body3d/ differs between the commit that made an output and this checkout (code updated since);
    None when that cannot be told (no commit recorded, commit unknown here)"""
    if not commit:
        return None
    try:
        r = subprocess.run(['git', '-C', REPO, 'diff', '--quiet', commit, '--', 'body3d'], capture_output=True,
                           timeout=60)
        return {0: False, 1: True}.get(r.returncode)
    except (OSError, subprocess.SubprocessError):
        return None


ALL33 = (['01_000deg_front', '02_045deg_front_left', '03_090deg_left', '04_135deg_back_left', '05_180deg_back',
          '06_225deg_back_right', '07_270deg_right', '08_315deg_front_right', 'top']
         + [f'head_{a:03d}deg' for a in range(0, 360, 45)])    # = guides.ALL, without cv2: 17 photos (photoset.py)


AVATARS = os.path.join(os.path.dirname(HERE), 'avatars')      # one folder per avatar: its orders and its model


def orders():
    """what Claude tells an avatar to do, by 'agent/avatar' (avatars/<agent>/<avatar>/orders.json, read after every pull;
    each avatar's data is in a folder of its own, apart from the program: the person, 2026-12-08). The executors
    act on next_step only, not on messages or comments (docs/Handoff.md), so an instruction for one avatar goes here.
    {"do": "staged", "id": ..., "why": ...}: redraw in stages, keeping every photo that follows its
    lines (guides.py finds the first stage that does not).
    "keep": [photo names]: only these are copied into the new version, and locked: the stage checks never send them
    back (the person, 2026-12-05: 「Keep 是要鎖住」); the rest is drawn again on the guides;
    "redraw": [photo names] or true (every photo but the front one): drawn again, whatever they measure (the person,
    2026-12-05: 「需要一個 force 強制更新」「這裡的 force 就是強制重畫」「changed force to redraw」): not copied into the
    new version when the order starts (a new id), kept or not, their tries set aside, and never locked. Not the front
    photo (front_redo);
    "depend": true: a photo whose sources (guides.references) or model changed after it passed is drawn again, and so
    is every photo drawn from it, all the way down, kept or not (「再加一個 depend，就是前面的有改就要更新」「depend 的
    depend 也要自動加入」); a list of photo names: targets, as in a makefile: they and every photo they are drawn from,
    up to the source, are looked after the same way, and no other photo (「depend 填45度放大圖，它會把用到的 check，其它
    不加」「規格改成 depend: ["head_045deg"] 就一路檢查有沒有需要更新到源頭」);
    "keep": []: none is copied, all 33 are drawn again from the front photo (the old one is kept as LOOK).
    "stance": true: drawn on the template (the left side photo is measured against the template's side outline)
    "model": {"cup": "F", "kg": 45, "cm": 165, "hair": ..., "top": ..., "bottom": ..., "colours": {...}}: the build of
    the model this figure is drawn on (model_build.py) and what it wears (model_wear.py: the names of a hair, a top and
    a bottom in body3d/data/wear, and their colours in the model picture). Every figure's model wears all three
    "model"."person": {"zh", "en"}: who she is, in words: face, hair, clothes, expression; in every photo's text (guides.PERSON)
    "follow": true: the front photo and the model follow each other (draw_step): a front photo on the model of the
    build, the model fitted to it, the next photo on the fitted model, Claude's review, both locked
    "freeze_model": true: the front photo is drawn again but the model stays as it is (the person, 2026-12-04: 「這時候
    要開正面照，但是模型要freeze」): a front photo that does not match it is set aside and drawn again on the same model,
    the model is never fitted to it
    "look": "<file in the workspace>": her original look for a front photo drawn again (the person, 2026-12-04: 「正面照帶她
    原本的長相圖，後面衍生的圖都有模型的影像，不能用」): that file is the look, and no old close-ups go with it
    "front_ok": "<digest>" (+ "front_ok_why"): Claude releases that front photo; "front_redo": {"digest", "note"}:
    Claude sends that front photo back with what to change
    "round_ok": "<digests of front, back, left, right>" / "round_redo": {"digest", "note", "photos": [names, default
    all four]}: one review of the round (ROUND_REVIEW, the person 2026-12-06: 「正面、背面、側面、改模型、review、不行就再一次」)
    "heads_ok": "<digests of head_000, 045, 090, 270, 315>" / "heads_redo": {"digest", "note", "photos"}: the five head close-ups
    released after Claude tuned the model's face to them (face + relink) or sent back (HEADS_REVIEW, the person 2026-12-07:
    「放大圖做完要模型用微整型微調」); the executor waits after stage 1.5 until then
    "back_ok": "<digest>" / "back_redo": {"digest", "note"}: the same for the back photo (the person, 2026-12-06:
    「背面照完成也要review」): it waits in REVIEW after its stage passes, before the sides are drawn from it
    "canvas": N: the image tool draws on an N x N canvas (guides and reference photos are laid on it)
    "tool_size": N: the image tool draws only N x N: every image handed to it is enlarged to N, what it draws is reduced
        to 1024 by photo_size.py --scale, and the words say no size (the person, 2026-12-06)
    "keep": [] also takes the avatar back to the first rung of the ladder of check coefficients (another set of photos
        starts where a new avatar starts); "ladder": "<any word>" does the same once per word
    "ease_to": K: the avatar may go down the ladder of check coefficients as far as K (2026-12-02; without it a passed
        rung waits for Claude, who looks at the result beside the photos first)
    "ease_straight": true (with "ease_to"): a passed rung goes straight to K, not to the next rung first (2026-12-04)
    "ease_start": K: the order's set starts at rung K instead of the first one, once per order id (2026-12-04)
    "garments": "vNNN" (not developed further, 2026-12-03: a model that wears its clothes needs none): the image tool
    draws the two garment pictures (her clothes alone, from the front and the back
    photo of that version; garment_pictures.py) into <workspace>/garments/. Asked for even under a hold; the 33 photos
    are not touched. Once both are there and pass their check, this asks for nothing more
    "align": false: the program does not calibrate the photos handed in (guides.align_stage; on by default, the person,
        2026-12-06: 「最後要用程式把細微的誤差校準回來」)
    "relink": "<any word>": once per word, a small tweak of the model (微整型: an expression, a few targets) keeps the
        photos: the dependency records of the photos are re-linked to the model and the guides of now, and nothing is
        drawn again for that change (guides.stale_photos; the person, 2026-12-07: 「微整型的時候，不重畫照片，只修正照片的依賴」)
    "hair_set": "<any word>": once per word, the order's model.hair_fit replaces the hair tuned to the photos (decision 51)
    "hold": "<why>": the avatar waits (WAITING, asking again every few minutes) until Claude takes this away
    "through": "<any word>": once per word, a run that stopped at a gate is run again with --force to the end, into
    <version>/output_through, and its four gates are sent to Claude (the whole picture); then the work goes on"""
    out = {}
    for agent in (sorted(os.listdir(AVATARS)) if os.path.isdir(AVATARS) else []):
        for avatar in sorted(os.listdir(os.path.join(AVATARS, agent))) if os.path.isdir(os.path.join(AVATARS, agent)) else []:
            got = load(os.path.join(AVATARS, agent, avatar, 'orders.json'), None)
            if got:
                out[f'{agent}/{avatar}'] = got
    return out


LOOK_HEADS = 'look_heads'             # ... and its eight old head close-ups: the face at full size, for the look and the rendering
LOOK = 'look_reference.jpg'          # in a version's folder: the old front photo, for the look of a figure drawn again


def rounds_done(ws, state):
    """the versions that count as rounds of this avatar: run to the end (gates.json, not still running), not
    deliverable, from state['rounds_from'] on. Read from the folders: a version rerun under new code is a round too
    (Claude mends the code, it is run again, it fails again: that loop had no end, Gemini reached v032)"""
    out = []
    for n, d in versions(ws):
        o = os.path.join(d, 'output')
        g = load(os.path.join(o, 'gates.json'), None)
        if n < state.get('rounds_from', 1) or g is None or g.get('deliverable'):
            continue
        if (load(os.path.join(o, 'progress.json'), {}) or {}).get('state') == 'running':
            continue
        out.append(n)
    return out


def said(state, since, words):
    """what the person told the executor in its own chat, registered with --said "<their words>" (the user, 2026-11-30:
    "我直接在對話框說要可以"): (id, text) when it was registered after `since`, starts with one of `words` and was not used
    yet. The program cannot see the chat: the executor may register only what the person typed, word for word (MUST)"""
    x = state.get('said') or {}
    if not x.get('text') or not since or x.get('at') in (state.get('said_used') or []):
        return None
    try:
        if datetime.datetime.fromisoformat(x['at']) <= datetime.datetime.fromisoformat(since):
            return None
    except ValueError:
        return None
    word = re.split(r'[\s，,。.!！:：]', x['text'].strip(), maxsplit=1)[0].lower()
    return ('said:' + x['at'], x['text'].strip()[:400]) if word in words else None


def no_issue(state):
    """a state written while the avatars talked on GitHub issues: its wait is a wait for a message, and nothing is
    reported on an issue. A wait on a pull request stays: the code is on GitHub"""
    w = state.get('waiting')
    if w and w.get('kind') == 'issue':
        state['waiting'] = dict(w, kind='message')
    if (state.get('report_to') or {}).get('kind') == 'issue':
        state.pop('report_to')
    return state


def go_given(state, order):
    """the id of a go given since this avatar stopped, or None. A go lets it run TOTAL_ROUNDS more rounds, no more (the
    user, 2026-11-29: "每次 go 最多加 5 輪"). It is given two ways: the avatar's entry in avatars/<agent>/<avatar>/orders.json gets a new
    `go` (any text that was not there before; Claude writes it), or the person says "go" or "繼續" to the executor in
    its own chat and the executor registers the words with --said.
    Until 2026-12-03 a comment of the repo's owner on the avatar's GitHub issue counted too, and every run asked
    GitHub for that issue's comments. The person, on seeing it: 「為什麼它還在用 GitHub 通訊，找到它」. The talk about an
    avatar has been on the Drive since 2026-11-30; the issues are closed"""
    if (order or {}).get('go') and str(order['go']) != str(state.get('go')):
        return str(order['go'])
    told = said(state, state.get('stopped_at'), GO_WORDS)
    if told:
        state.setdefault('said_used', []).append(told[0][5:])
        return told[0]
    return None


def front_digest(photos, name=None):
    import hashlib
    f = os.path.join(photos, (name or ALL33[0]) + '.jpg')
    return hashlib.sha1(open(f, 'rb').read()).hexdigest()[:12] if os.path.isfile(f) else None


def gate1_whole(ws, d, g):
    """did gate 1 of version d measure every photo in full? Since body3d 2.66.92 (PR 427) a version drawn stage by stage
    runs gate 1 with --staged: it measures only what needs the whole set, and each photo's own items are left to the
    stage checks. Such a pass does not settle a photo. Gemini avatar_001 v194, 2026-12-06: head_000deg, redrawn in v193 on a
    retouch sheet, failed three stage items (its head 51 mm too high, 10 % off the level photo's head, the face 7.9 mm off
    the model), and was copied on unmeasured as "settled" because v193 passed its staged gate 1; the other close-ups were
    then drawn on it as their third image. gates.json says it since 2.66.99 ("staged"); older ones: 2.66.92 on, with the
    stage files there"""
    if 'staged' in g:
        return not g['staged']
    try:
        v = tuple(int(x) for x in str((g.get('code') or {}).get('body3d') or '0').split('.'))
    except ValueError:
        v = (0,)
    staged = any(os.path.exists(p_) for p_ in (os.path.join(d, 'guides', 'stage.json'), os.path.join(ws, 'stage_log.json')))
    return not (v >= (2, 66, 92) and staged)


def settled_photos(ws, n, photos):
    """the photos of version n that are, byte for byte, the ones an earlier version passed gate 1 with at the
    coefficient of now: the stage checks do not send them back. Gate 1 measured them with all 33 beside them; a stage
    check measures one photo against the few before it and, at coefficient 1, is the stricter of the two in places
    (the left side's outline against the model: 11.8 mm, limit 8). Gemini avatar_001, 2026-12-01 / 02: a workspace
    moved without its last output, and a version put together from an earlier one's photos, were both sent to redraw
    the left side photo that 30 versions had been built on"""
    for m, d in reversed([v for v in versions(ws) if v[0] < n]):
        g = load(os.path.join(d, 'output', 'gates.json'), None) or {}
        g1 = next((v for k, v in (g.get('gates') or {}).items() if str(k).startswith('1')), None)
        if not g1 or g1.get('FAIL') or abs(float(g.get('ease', 1) or 1) - EASE) > 1e-9 or not gate1_whole(ws, d, g):
            continue
        same = []
        for name in ALL33:
            a, b = os.path.join(photos, name + '.jpg'), os.path.join(d, 'photos', name + '.jpg')
            try:
                if os.path.getsize(a) == os.path.getsize(b) and open(a, 'rb').read() == open(b, 'rb').read():
                    same.append(name)
            except OSError:
                pass
        return same
    return []


def forced(order):
    """the photos an order draws again whatever they measure (the person, 2026-12-05: 「Keep 是要鎖住，需要一個 force
    強制更新」「這裡的 force 就是強制重畫」「changed force to redraw」): its "redraw", a list of photo names or true for
    every photo but the front one (a released front photo has its own way back, front_redo)"""
    f = (order or {}).get('redraw')
    return (set(ALL33[1:]) if f is True else set(f or [])) - {ALL33[0]}


def reviewed_photos(photos, state):
    """the photos Claude reviewed and released, as they are now: the front, and once the sides are released the back and
    the two sides with them. The person, 2026-12-06: 「側面review放行之後正面背面側面模型都要鎖定」: from then on they and
    the model are locked; the model is not tuned again (hair_tune stops at the sides) and no check sends them back"""
    state = state or {}
    out = []
    if ROUND_REVIEW:
        names_ = REVIEWS['round'][0]
        d_ = ','.join(front_digest(photos, x) or '' for x in names_)
        waiting = (state.get('hair_tuned') or {}).get('round') == d_     # the model changed after the round was drawn: held as it is for the review
        return list(names_) if (state.get('round_ok') and state['round_ok'] == d_) or waiting else []
    if state.get('front_ok') and front_digest(photos) == state['front_ok']:
        out.append(ALL33[0])
    # each as soon as it is released: ChatGPT avatar_001 v160, 2026-12-06: its released back photo was drawn again twice
    # after the hair was tuned to the sides (its guide had changed with the hair)
    names = REVIEWS['sides'][0] + REVIEWS['back'][0]
    digs = {x: front_digest(photos, x) for x in names}
    if digs[ALL33[4]] and state.get('back_ok') == digs[ALL33[4]]:
        out.append(ALL33[4])
    sides = ','.join(digs[x] or '' for x in REVIEWS['sides'][0])
    if state.get('sides_ok') and state['sides_ok'] == sides:
        out += list(REVIEWS['sides'][0])
    return out


def restore_round(vs, photos, state, order=None):
    """the photos of a released round (round_ok) that were replaced in the newest version, with the released file to
    put back: [(name, path)]. A round Claude released is locked with the model (the person, 2026-12-06: 「側面review放行之後
    正面背面側面模型都要鎖定」), but ChatGPT avatar_001 v161's retouch sheet had the back and the left side drawn again
    for a gate-1 item, the round no longer matched, and the stage checks sent the released right side back too. Only
    Claude's round_redo opens a released round (it drops round_ok)"""
    state = state or {}
    rel = str(state.get('round_ok') or '')
    if not ROUND_REVIEW or not rel or not photos or str(((order or {}).get('round_redo') or {}).get('digest') or '') == rel:
        return []
    names = REVIEWS['round'][0]
    want = dict(zip(names, rel.split(',')))
    out = []
    for x in names:
        if not want.get(x) or front_digest(photos, x) == want[x]:
            continue
        src = next((os.path.join(d, 'photos', x + '.jpg') for _, d in reversed(vs)
                    if os.path.join(d, 'photos') != photos and front_digest(os.path.join(d, 'photos'), x) == want[x]), None)
        if src is None:
            return []                              # the released file is nowhere: nothing to put back, Claude decides
        out.append((x, src))
    return out


def locked_photos(ws, n, photos, state, order=None):
    """the photos of version n that the stage checks measure but never send back: the released front photo, the
    photos an earlier version passed gate 1 with (settled_photos), and the photos the order keeps. The person,
    2026-12-05: 「Keep 是要鎖住，需要一個 force 強制更新」: an order's "keep" locks what it copies; what it forces is not
    copied at all (drawn again when the order starts) and never locked"""
    order = order or {}
    locked = set(settled_photos(ws, n, photos)) | set(order.get('keep') or [])
    locked -= forced(order)
    if front_released(ws, n, photos, state):
        locked.add(ALL33[0])
    return sorted(locked)


def front_released(ws, n, photos, state):
    """is the front photo that is there the one that was released (by the person or by Claude's double check)? Only
    the same file is. "The same picture at another size" (32 x 32 grey, mean difference under 3) was taken for it
    too while photos were enlarged: ChatGPT avatar_001 v097 drew a new front photo, 22 mm off the model at the mouth,
    and it differed from the released one by 1.5, so it went through unmeasured and unseen. Two different front
    photos of one avatar stand alike on a white ground: measured on the photos at hand they differ by 0.2 to 2.8.
    Photos are not rescaled any more, so nothing but the file itself has to be known again"""
    digest = front_digest(photos)
    return bool(digest and state and state.get('front_ok') == digest)


def review_answer(state, order, digest):
    """what was said about the front photo that is waiting: ('ok', id), ('redo', id, the words) or None. The avatar's
    entry in avatars/<agent>/<avatar>/orders.json gets `front_ok: "<digest>"` or `front_redo` (Claude's double check, or the person told
    Claude); or the person says ok or 「重畫 …」 to the executor in its own chat, registered with --said. No GitHub
    issue is read (see go_given)"""
    if str((order or {}).get('front_ok') or '') == digest:
        return ('ok', 'order')                         # Claude's double check passed it (or the person told Claude)
    redo = (order or {}).get('front_redo') or {}
    if str(redo.get('digest') or '') == digest:        # Claude's double check sends it back, with what to change
        return ('redo', 'order', str(redo.get('note') or '')[:400])
    fr = state.get('front_review') or {}
    told = said(state, fr.get('asked_at'), OK_WORDS + REDO_WORDS)
    if told:                                           # said in the executor's chat, registered with --said
        state.setdefault('said_used', []).append(told[0][5:])
        word = re.split(r'[\s，,。.!！:：]', told[1], maxsplit=1)[0].lower()
        return ('ok', told[0]) if word in OK_WORDS else ('redo', told[0], told[1])
    return None


def front_review(ws, n, photos, state, agent, avatar, order, me, measured=()):
    """the REVIEW state, or None when the person has passed this front photo. The user, 2026-11-30: "正面照要人工
    review 到漂亮才開始往下做". The checks measure the front photo against the model (pose, build, where the features
    sit); none of them sees whether it is pretty or still the same person, and Gemini's v036 passed all of them as
    somebody else. Every later photo is drawn from this one, so it waits here"""
    q = shlex.quote
    digest = front_digest(photos)
    if digest and str(((order or {}).get('front_redo') or {}).get('digest') or '') == digest and state.get('front_ok') == digest:
        # Claude sends back a photo that is on record as released (it was let through by mistake): the release is void
        for k in ('front_ok', 'front_ok_by', 'front_ok_small'):
            state.pop(k, None)
    if not digest or front_released(ws, n, photos, state):
        return None
    fr = state.get('front_review') or {}
    first = fr.get('digest') != digest
    if first:
        fr = dict(digest=digest, version=n, asked_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
        state['front_review'] = fr
    said = review_answer(state, order, digest)
    if said and said[0] == 'ok':
        state['front_ok'] = digest; state['front_ok_by'] = said[1]; state.pop('front_note', None)
        return None
    if ROUND_REVIEW and not said:
        # one review for the round (front, back, sides, the tuned model), after the sides: the front goes on to the back
        state['front_ok'] = digest; state['front_ok_by'] = 'round'
        return None
    v = vdir(ws, n)
    if said and said[0] == 'redo':
        state['front_note'] = said[2]
        away = os.path.join(v, 'rejected_' + digest)
        return dict(state='DRAW', why=f'正面照複核後要重畫：「{said[2]}」。後面的照片都是照它畫的，所以這一版的照片整組移開，從正面照重新開始',
                    steps=[f'mkdir -p {q(away)} && mv {q(photos)}/*.jpg {q(away)}/   # 不是刪掉：移到旁邊留著', me])
    front = os.path.join(photos, ALL33[0] + '.jpg'); look = os.path.join(v, LOOK); sheet_ = os.path.join(v, 'look_sheet.jpg')
    note = os.path.join(ws, 'front_review.md')
    open(note, 'w', encoding='utf-8').write(
        f'球在：Claude（複核正面照，放行或退回）\n\n> 由 **{agent}** 回報（執行者，{avatar}）\n\n**正面照畫好了，請 Claude 複核。** `{os.path.basename(v)}` 的正面照已經量過'
        f'（姿勢、身材、五官的位置都照模型），但漂不漂亮、像不像這個人，程式量不到。後面 16 張都照這一張畫，所以先停在這裡。\n\n'
        + (('量到的（都在門檻內才會送到這裡）：\n\n| 項目 | 量到 | 門檻 |\n| --- | --- | --- |\n'
            + ''.join(f'| {x["item"]} | {x["value"]:.1f} {x["unit"]} | {x["limit"]:g} |\n' for x in measured) + '\n') if measured else '')
        + 
        f'照片和這一則訊息放在一起：`{ALL33[0]}.jpg`' + ('、`look_sheet.jpg`（原本的長相）' if os.path.isfile(sheet_) else '')
        + f'（這一張的編號 {digest}）\n\nClaude 複核（自己再量一次、對照原本的長相）之後放行或退回，不需要人親自說 ok；'
        f'人要的話也可以直接在對話框對 {agent} 說 ok 或「重畫＋要改什麼」。\n')
    files = [front] + ([sheet_] if os.path.isfile(sheet_) else [])
    return dict(state='REVIEW', why='正面照量過了，等 Claude 複核：漂不漂亮、像不像這個人，程式量不到。放行之前不畫後面的照片', claude=True,
                steps=posted_steps(fr.get('posted'), message_step(ws, agent, note, files, '正面照請複核'), me)
                + [f'{me} --wait {MESSAGE_WAIT}   # 等 {MESSAGE_WAIT} 分鐘再問一次。Claude 每 {MESSAGE_WAIT} 分鐘看一次訊息，複核後從 GitHub 放行或退回：'
                   '這個指令印 UPDATE 就照做（git pull），再跑一次就會拿到下一步',
                   '還是 REVIEW：回到上一步繼續等。不要畫後面的照片。人直接在對話框對你說 ok 或「重畫 …」也算：'
                   f'用 {me} --said "<人的原話，一字不改>" 登記；人沒說的不可以登記'])


BACK_REVIEW = True                     # the back photo is looked at too before the sides are drawn from it
# one round, one review (the person, 2026-12-06: 「應該是正面、背面、側面、改模型、review、不行就再一次」): the front, the
# back and the two sides are drawn, the model's hair is tuned to all four, and Claude reviews them together; sent back,
# the round is drawn again. Instead of a review after each photo
ROUND_REVIEW = True


def tune_hair(ws, n, photos, state, model, key, digest):
    """the model's hair tuned to the photos of this step (hair_tune.STAGES[key]); kept in state['hair_fit'], which
    goes with the model from here on. A line for the review message, or '' when nothing could be tuned.
    Hair set by an order (hair_set: locked, decision 51) stays at the head close-ups: 'heads' starts from the asset's bun
    (hair_tune.HEADS_START) and would put it over the locked one"""
    if key == 'heads' and state.get('hair_set') and state.get('hair_fit'):
        state.setdefault('hair_tuned', {})[key] = digest
        return ''
    try:
        sys.path.insert(0, HERE)
        import guides, hair_tune, shape_guide
        guides.the_model(dict(model or {}, **({'hair_fit': state['hair_fit']} if state.get('hair_fit') else {})), os.path.join(ws, 'model'))
        angles, keys = hair_tune.STAGES[key]
        start = dict(shape_guide.HAIR_FIT or {}, **(hair_tune.HEADS_START if key == 'heads' else {}))
        fit_, after, before = hair_tune.fit(guides.Photos(photos), angles, keys, start)
        state.setdefault('hair_tuned', {})[key] = digest
        state['hair_fit'] = fit_
        state.setdefault('hair_log', []).append(dict(key=key, version=n, digest=digest, before=round(before, 4), after=round(after, 4),
                                                    fit=fit_, at=datetime.datetime.now().astimezone().isoformat(timespec='seconds')))
        what = {'back': '頭髮的大小和高度', 'sides': '髮髻的大小和位置'}.get(key, '頭髮的大小、高度和髮髻')
        return (f'模型的{what}照這幾張照片微調了（人，決定 33）：頭部輪廓重疊 {before:.3f} → {after:.3f}'
                f'（{", ".join(f"{k} {hair_tune.get(start, k):g} → {hair_tune.get(fit_, k):g}" for k in keys)}）。')
    except Exception as error:
        print(f'（頭髮沒有微調：{type(error).__name__}: {error}）', file=sys.stderr)
        return ''


REVIEWS = {'round': ((ALL33[0], ALL33[4], ALL33[2], ALL33[6]), '正面、背面、兩張側面照', '斜角、放大圖和後面的照片'),
           'back': ((ALL33[4],), '背面照', '兩張側面和後面的照片'),
           'sides': ((ALL33[2], ALL33[6]), '兩張側面照', '斜角、放大圖和後面的照片'),
           # the five head close-ups the model's face is tuned to (the person, 2026-12-07: 「放大圖做完要模型用微整型微調」
           # 「SOP 要改：ChatGPT 還在畫俯仰角、還沒重建」「整個頭，用微整型，包含頭髮」): the executor waits here; the hair is tuned
    # to the eight level photos (hair_tune 'heads'), Claude tunes the face (model_face.py),
           # writes it in the order with a relink word and releases the close-ups (heads_ok)
           'heads': (('head_000deg', 'head_045deg', 'head_090deg', 'head_270deg', 'head_315deg'), '五張頭部放大圖', '俯視和俯仰角')}
HEADS_REVIEW = True


def back_review(ws, n, photos, state, agent, avatar, order, me, measured=(), key='back', tuned='', arms=()):
    """the REVIEW state for the back photo (key 'back') or the two side photos ('sides'), or None when released. The
    person, 2026-12-06: 「背面照完成也要review」; decision 33 A: the sides too, after the bun is tuned to them. Claude
    releases them in the order (back_ok / sides_ok: the digests, comma between) or sends them back (back_redo /
    sides_redo: {digest, note}); the person may say ok or 「重畫 …」 to the executor"""
    q = shlex.quote
    names, label, after = REVIEWS[key]
    digs = [front_digest(photos, x) for x in names]
    if not all(digs) or state is None:
        return None
    digest = ','.join(digs); name = names[0]
    order = order or {}
    if str((order.get(f'{key}_redo') or {}).get('digest') or '') == digest and state.get(f'{key}_ok') == digest:
        # Claude sends back a photo already released (the person, 2026-12-06, on Gemini's back photo let through: 「衣服
        # 位置差很多！」): the release is void
        state.pop(f'{key}_ok', None)
    thin = [x for x in arms or () if x.get('level') == 'FAIL']       # the model's arms against the front photo's: no release on a model like that
    if (state.get(f'{key}_ok') == digest or (str(order.get(f'{key}_ok') or '') == digest and not thin)) \
            and str((order.get(f'{key}_redo') or {}).get('digest') or '') != digest:
        state[f'{key}_ok'] = digest
        return None
    br = state.get(f'{key}_review') or {}
    if br.get('digest') != digest:
        br = dict(digest=digest, version=n, asked_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
        state[f'{key}_review'] = br
    told = said(state, br.get('asked_at'), OK_WORDS + REDO_WORDS)
    word = re.split(r'[\s，,。.!！:：]', told[1], maxsplit=1)[0].lower() if told else ''
    if told and word in OK_WORDS:
        state.setdefault('said_used', []).append(told[0][5:])
        state[f'{key}_ok'] = digest
        return None
    redo = order.get(f'{key}_redo') or {}
    note_ = str(redo.get('note') or '')[:400] if str(redo.get('digest') or '') == digest else (told[1] if told else '')
    if str(redo.get('digest') or '') == digest or told:
        if told:
            state.setdefault('said_used', []).append(told[0][5:])
        only = [x for x in (redo.get('photos') or []) if x in names] if str(redo.get('digest') or '') == digest else []
        moves = [f'mv {q(os.path.join(photos, x + ".jpg"))} {q(os.path.join(vdir(ws, n), f"rejected_{x}_{d_}.jpg"))}   # 不是刪掉：移到旁邊留著'
                 for x, d_ in zip(names, digs) if not only or x in only]
        if ALL33[0] in (only or names):                          # the round again from the front photo: its release and the model fitted to it go
            for k_ in ('front_ok', 'front_ok_by', 'model_fit', 'front_review'):
                state.pop(k_, None)
        return dict(state='DRAW', why=f'{label}複核後要重畫：「{note_}」。照片移到旁邊留著，照輪廓圖重新畫', steps=moves + [me])
    v = vdir(ws, n)
    pics = [os.path.join(photos, x + '.jpg') for x in names]; front = os.path.join(photos, ALL33[0] + '.jpg')
    note = os.path.join(ws, f'{key}_review.md')
    open(note, 'w', encoding='utf-8').write(
        f'球在：Claude（複核{label}，放行或退回）\n\n> 由 **{agent}** 回報（執行者，{avatar}）\n\n**{label}畫好了，請 Claude 複核。** `{os.path.basename(v)}` 的{label}已經量過，'
        + (f'模型的整個頭（臉和頭髮）要照它們調（微整型：照片不重畫，只改依賴），{after}照調好的頭畫，所以先停在這裡。頭髮程式已經照八張平視照調了（下面），臉由 Claude 照五張頭部放大圖調。\n\n' if key == 'heads' else
           f'但和正面照是不是同一個人、頭髮和衣服對不對、漂不漂亮，程式量不到。{after}都照它畫，所以先停在這裡。\n\n')
        + (f'{tuned}\n\n' if tuned else '')
        + ('**模型的手臂和正面照不一樣，模型要先調，放行不算**：' + '、'.join(f'{x["item"]} {x["value"]:+.0f}%（應在 ±{x["limit"]:g}% 內）' for x in thin) + '\n\n' if thin else '')
        + (('量到的（都在門檻內才會送到這裡）：\n\n| 照片 | 項目 | 量到 | 門檻 |\n| --- | --- | --- | --- |\n'
            + ''.join(f'| {x.get("photo", "")} | {x["item"]} | {x["value"]:.1f} {x["unit"]} | {x["limit"]:g} |\n' for x in measured) + '\n') if measured else '')
        + '照片和這一則訊息放在一起：' + '、'.join(f'`{x}.jpg`' for x in names) + f'、`{ALL33[0]}.jpg`（正面照）（編號 {digest}）\n\n'
        f'Claude 複核之後放行或退回，不需要人親自說 ok；人要的話也可以直接在對話框對 {agent} 說 ok 或「重畫＋要改什麼」。\n')
    why_ = (f'{label}量過了，等 Claude 照它們調模型的整個頭（臉和頭髮，微整型：照片不重畫，人：「頭部放大圖畫完之後：整個頭，用微整型，包含頭髮」）。放行之前不畫{after}'
            if key == 'heads' else f'{label}量過了，等 Claude 複核（人：「背面照完成也要review」，決定 33）。放行之前不畫後面的照片')
    return dict(state='REVIEW', why=why_, claude=True,
                steps=posted_steps(br.get('posted'), message_step(ws, agent, note, pics + [front], f'{label}請複核'), me)
                + [f'{me} --wait {MESSAGE_WAIT}   # 等 {MESSAGE_WAIT} 分鐘再問一次。Claude 複核後從 GitHub 放行或退回：'
                   '這個指令印 UPDATE 就照做（git pull），再跑一次就會拿到下一步',
                   '還是 REVIEW：回到上一步繼續等。不要畫後面的照片。人直接在對話框對你說 ok 或「重畫 …」也算：'
                   f'用 {me} --said "<人的原話，一字不改>" 登記；人沒說的不可以登記'])


def posted_steps(posted, post, me):
    """the steps of a message Claude has to see (a front photo to review, a stop): post it and register its folder's
    name with --posted, on every answer until it is registered. The program cannot see the Drive. Until 2026-12-03 it
    printed the step once and took the message for posted: ChatGPT avatar_001 v116 never put its 「正面照請複核」 on
    the Drive, was told 「已經放過訊息：不用再放」 at its next run, and waited for a review nobody had been asked for
    (Claude found the photo in its work folder 20 minutes later, looking for something else). The person: 「趕快把
    bug 修掉，go next 到 Google drive」"""
    if posted:
        return [f'（訊息 `{posted}` 已經登記放上雲端硬碟：不用再放）']
    return [post, f'{me} --posted "<你剛才開的子資料夾名稱，例如 0163_chatgpt_正面照請複核>"   # 放好了才登記；沒登記，下一次還會叫你放。'
                  '連結器放不上去：不要登記，把錯誤訊息原文告訴人']


def stop(ws, state, agent, avatar, why, me, kind='rounds'):
    """the STOP state: one message for Claude, then a wait on Claude's go or new order"""
    q = shlex.quote
    vs = versions(ws); cn = vs[-1][0] if vs else 0
    note = os.path.join(ws, 'stop.md')
    open(note, 'w', encoding='utf-8').write(
        f'球在：Claude（看過之後決定：繼續，或改做法）\n\n> 由 **{agent}** 回報（執行者，{avatar}）\n\n**停下來了，等 Claude 看。** {why}\n\n'
        f'走過的路（每一站量到的數字、為什麼沒有往前、是哪幾張圖）：雲端硬碟 `{drive_dir(ws, cn)}/state_machine.html`\n\n'
        f'Claude 看過：真的都是照片沒畫好，就從 GitHub 說 go，再跑最多 {TOTAL_ROUNDS} 輪；是程式或規則的問題，就改了再說。不需要人親自說 go'
        f'（人要的話也可以直接在對話框對 {agent} 說 go）。\n')
    post = message_step(ws, agent, note, [os.path.join(ws, 'state_machine.html')], '停下來等Claude看')
    first = state.get('stopped') != why
    state['stopped'] = why; state['stopped_kind'] = kind
    if first:
        state['stopped_at'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
        state.pop('stop_posted', None)                 # a new stop: its message is not on the Drive yet
    # the user, 2026-11-30: "5 輪停下來，Claude 看一下狀況，真的都是畫沒畫好，就繼續要他 go，不要找人". The stop is a
    # wait on Claude now: Claude writes `go` into the avatar's entry in avatars/<agent>/<avatar>/orders.json (go_given)
    return dict(state='STOP', why=why, claude=True, steps=posted_steps(state.get('stop_posted'), post, me)
        + ['先不要重畫、不要再跑 run_all',
           f'{me} --wait {MESSAGE_WAIT}   # 等 {MESSAGE_WAIT} 分鐘再問一次。Claude 每 {MESSAGE_WAIT} 分鐘看一次訊息，看過後從 GitHub 說 go 或改做法：'
           f'這個指令印 UPDATE 就照做（git pull），再跑一次就會拿到下一步（go 之後最多再 {TOTAL_ROUNDS} 輪）',
           f'還是 STOP：回到上一步繼續等，不要停下來問人。人直接在對話框對你說 go 或「繼續」也算：用 {me} --said "<人的原話，一字不改>" 登記；人沒說的不可以登記'])


def front_frame(guides, P):
    """the front photo in the frame of the spec, before the model is fitted to it. Its height is held to the model picture
    it was drawn on, when there is one: Gemini avatar_001 v182, 2026-12-06: five front photos at 88.0 % of the frame on a
    model picture of 87.6 % were all "too tall" for the spec's 85 ± 3, the model was never fitted to them, and they
    failed against the old model instead (width -8.8 %) until it stopped"""
    res = guides.check_stage(P, 'front', False)
    try:
        import shape_guide
        pl = shape_guide.PLACE
        if pl and pl.get('floor') is not None and pl.get('top') is not None:
            mh = 100 * (pl['floor'] - pl['top'])
            for r in res:
                if r['item'] == '人物高度' and r['level'] == 'FAIL' and abs(r['value'] - mh) <= r['limit']:
                    r['level'] = 'PASS'
    except Exception:
        pass
    return res


def hair_from_order(state, order_):
    """an order's "hair_set": "<word>": once per word, the hair Claude tuned and the person locked (the order's
    model.hair_fit) replaces the hair the program tuned to the photos (state['hair_fit'], hair_tune); decision 51,
    2026-12-07: the bun moved onto the back of the head. Without it the state's hair always won over the order"""
    word = (order_ or {}).get('hair_set')
    fit_ = ((order_ or {}).get('model') or {}).get('hair_fit')
    if state is not None and word and fit_ and state.get('hair_set') != word:
        state['hair_fit'] = dict(fit_); state['hair_set'] = word


def draw_step(ws, n, photos, me, stance=False, model=None, state=None, agent=None, avatar=None):
    """the DRAW state for version n, or None when its six parts (階段 1.1-1.6) are drawn and measured"""
    sys.path.insert(0, HERE)
    import guides
    # the face Claude tuned on the close-ups (an order's "face") goes with the model to the guides. 2.66.0 handed it over
    # only where the pasted sheet is made: Gemini avatar_001 v126 drew its 8 photos on guides of the old face
    face_ = (orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('face')
    if face_:
        model = dict(model or {}, face=face_)
    hair_from_order(state, orders().get(f'{(agent or "").lower()}/{avatar}'))
    if state is not None and state.get('hair_fit'):    # the hair tuned to the photos drawn so far (hair_tune, decision 33)
        model = dict(model or {}, hair_fit_base=(model or {}).get('hair_fit'), hair_fit=state['hair_fit'])
    gdir = os.path.join(vdir(ws, n), 'guides')
    look = os.path.join(vdir(ws, n), LOOK)
    old_heads = os.path.join(vdir(ws, n), LOOK_HEADS)
    sheet = os.path.join(vdir(ws, n), guides.LOOK_SHEET)
    # the user, 2026-11-30: "改 flow：有一張漂亮的正面圖，要調模型配合，配合之後就正面跟模型都不能改". An order with
    # `follow` (and every figure begun after that day): the front photo is drawn in the frame of the spec without a
    # model; once it is released the model is fitted to it, once, here; the fitted model is kept under the photo's
    # digest, so a released photo and its model stay as they are
    order_ = orders().get(f'{(agent or "").lower()}/{avatar}') or {}
    follow = bool(order_.get('follow') or ((state or {}).get('staged') or {}).get('follow'))
    fit_note = None; loop = {}; loop_say = ''; frozen = False
    guides.FRONT_SPEC = bool(ROUND_REVIEW and follow)  # one round: the model is not fitted to the front photo until the round is drawn
    if follow:
        # stage 1.1 is a loop (the user, 2026-11-30): "生正面照，之後改模型，再生正面照，之後改模型，每一個動作都要看有沒有
        # match，ok 就把正面照跟模型 freeze。所以生正面照要用最新的模型". Three small steps at least: the 1st front photo
        # without a model picture; the model fitted to it; the 2nd front photo on the new model picture. Then: a photo
        # drawn on a model that matches the newest model goes to Claude and is locked with it; one that does not has
        # the model fitted to it, and if that does not match either the next photo is drawn on that newest model
        model = dict(model or {}, follow=True)
        loop = state.setdefault('front_loop', {}) if state is not None else {}
        if loop.get('model'):
            model['fitted'] = loop['model']
        # the person, 2026-12-04: 「這時候要開正面照，但是模型要freeze」: the front photo is drawn again on the model as it is
        frozen = bool(order_.get('freeze_model') and loop.get('model'))
        front = os.path.join(photos, ALL33[0] + '.jpg'); cache = os.path.join(ws, 'model'); fd = front_digest(photos)
        if state is not None and fd and not front_released(ws, n, photos, state) and not ROUND_REVIEW:
            P_ = guides.Photos(photos); guides.the_model(model, cache)
            if not any(x['level'] == 'FAIL' for x in front_frame(guides, P_)):       # in the frame of the spec
                # the model its guide showed; None: no fitted model. The person, 2026-12-03: 「先有漂亮的正面照、模型去配合、
                # 正面照再去配合、最後兩個都鎖住」「讓模型跟圖更吻合，不只臉」. A model that wears a hair or clothes is under the
                # first front photo too (her hair and clothes are the model's), but it is the model of her build, not yet
                # fitted: that photo is the pretty one the model is fitted to, whole, and the next is drawn on the fitted
                # model. ('build': a photo seen while the model followed the face alone, guides 1.12.0: fitted again)
                seen = loop.setdefault('seen', {}); on = seen.setdefault(fd, loop.get('guide'))
                if frozen:                             # drawn on the frozen model, whatever the last guide showed
                    on = seen[fd] = loop['model']
                if on == 'build':
                    on = seen[fd] = None; loop.pop('matched', None)
                    if loop.get('model') == fd:
                        loop.pop('model'); model.pop('fitted', None); guides.the_model(model, cache)
                left = lambda: [x for x in guides.check_front(P_, True) if x['item'].startswith('模板')]
                try:
                    import model_build
                    def fit_to():
                        _, rec = model_build.fit(front, {k: v for k, v in model.items() if k not in ('follow', 'fitted', 'face')} or None, cache, say=lambda *_: None)
                        loop['model'] = model['fitted'] = fd; guides.the_model(model, cache)
                        return rec
                    if not frozen and (not loop.get('model') or (on is None and loop['model'] != fd)):
                        # no model yet; or a photo not drawn on a fitted model while an older photo's model is still on
                        # record (that photo was sent back): this photo is the one the model follows
                        fit_note = fit_to()
                    res = left(); ok = not any(x['level'] == 'FAIL' for x in res)
                    if not frozen and on is not None and not ok and loop['model'] != fd:
                        fit_note = fit_to(); res = left(); ok = not any(x['level'] == 'FAIL' for x in res)
                except Exception:
                    import traceback
                    agent_ = agent or 'executor'; issue = os.path.join(ws, 'issue.md')
                    open(issue, 'w', encoding='utf-8').write(
                        f'球在：Claude（模型配合正面照的程式出錯）\n\n> 由 **{agent_}** 發（執行者，{avatar or os.path.basename(ws)}）\n\n'
                        f'`model_build.fit` 在照 `{os.path.basename(vdir(ws, n))}` 的正面照（編號 {fd}）調模型時出錯。'
                        '不是照片的問題，不要重畫。\n\n```\n' + traceback.format_exc()[-3000:] + '```\n')
                    return dict(state='ESCALATE', why='模型配合正面照的程式出錯：這是程式的問題，不要重畫，放一則訊息給 Claude', steps=[
                        message_step(ws, agent_, issue, title='求救_模型配合出錯'),
                        f'{me} --waiting-message   # 登記等待；Claude 修好後 next_step 會叫你 pull、繼續'])
                loop['left'] = [dict(item=x['item'], value=x['value'], limit=x['limit'], unit=x['unit'], level=x['level']) for x in res]
                numbers = '；'.join(f'{x["item"]} {x["value"]:.1f} {x["unit"]}（門檻 {x["limit"]:g}）' for x in res)
                if on is None or not ok:
                    tries_ = os.path.join(vdir(ws, n), 'front_tries')
                    # a frozen model: the tries of this version count (the photos drawn before, on another model, do not)
                    tried = len(os.listdir(tries_)) + 1 if frozen and os.path.isdir(tries_) else 1 if frozen else len(seen)
                    if not ok and on is not None and tried >= FRONT_TRIES and not go_given(state, order_):
                        return stop(ws, state, agent or '', avatar or os.path.basename(ws),
                                    f'正面照畫了 {tried} 張，' + ('模型凍結沒有動' if frozen else '模型也跟著調了') + f'，照片和最新的模型還是對不上（{numbers}）。', me, kind='front')
                    # this photo is set aside (kept, not deleted) and the next one is drawn on the newest model
                    os.makedirs(tries_, exist_ok=True)
                    if not os.path.isfile(look) or (on is None and guides.wears()):
                        # the 1st front photo is how she looks: the next ones are drawn like her. Drawn on the dressed
                        # model, it is the pretty one the model was just fitted to: it replaces an older look
                        shutil.copyfile(front, look)
                        if os.path.isfile(sheet):
                            os.remove(sheet)
                    if not ok:                         # a fail pack, like every drawing a check sends back (guides.record_fails)
                        try:
                            guides.record_front_fail(gdir, front, fd, res)
                        except Exception:
                            pass
                    os.replace(front, os.path.join(tries_, f'{len(seen):02d}_{fd}.jpg'))
                    loop['guide'] = loop['model']
                    loop_say = (f'這一版第 {tried} 張正面照和模型沒有對上（{numbers}）。模型凍結，不照它調：下一張正面照照同一張模型圖重畫；'
                                '這一張留在 front_tries/，沒有刪。') if frozen else \
                               (f'第 {len(seen)} 張正面照（{"照還沒配合的模型畫的" if guides.wears() else "沒有模型圖畫的"}）收下了，'
                                f'模型整個照它調好了（{numbers}）。' if on is None else
                                f'第 {len(seen)} 張正面照和模型沒有對上，模型又照它調了一次，還是差（{numbers}）。') \
                        + '下一張正面照拿最新的模型圖當底圖畫；這一張留在 front_tries/，沒有刪。'
                else:
                    loop['matched'] = fd
                    loop_say = f'第 {len(seen)} 張正面照和最新的模型對上了（{numbers}）。'
    given_ = (orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('look')
    original = os.path.join(ws, given_) if given_ else None   # the person's own input picture (order 'look'): 原圖
    try:
        # a front photo drawn again in the same version (a round sent back: round_redo) has no LOOK there when the version
        # was begun without one: the front was then drawn without her look sheet. ChatGPT avatar_001 v173 (2026-12-07):
        # the round sent back for "not her look" was drawn again on the model alone, and ChatGPT copied the file in by
        # hand. The order's look (her original input) goes in, while the front is not released
        if (not os.path.isfile(look) and original and os.path.isfile(original) and photos
                and ALL33[0] not in reviewed_photos(photos, state)):
            shutil.copyfile(original, look)
        if os.path.isfile(look) and not os.path.isfile(sheet):
            guides.look_sheet(look, sheet)             # the look as pieces: the whole old photo gets copied (guides.look_sheet)
        # the program calibrates the small errors of the photos just handed in, before they are measured (guides.align_stage;
        # the person, 2026-12-06: 「最後要用程式把細微的誤差校準回來」). An order's "align": false turns it off
        guides.ALIGN = (orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('align', True) is not False
        # the front photo, the back and the sides drawn again (not released by the round review): the model's place goes
        # back to 0, hair and all in the middle (shape_guide.frame_place; the person, 2026-12-06: 「所以如果33張圖要重畫，
        # 就把這個位置自動調回0，已經match 的都不能動」). A released round keeps its place, and what was drawn on it
        import shape_guide
        shape_guide.ZERO = ALL33[0] not in reviewed_photos(photos, state)
        relink_ = (orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('relink')
        relink_now = bool(relink_) and state is not None and state.get('relink') != relink_
        st = guides.make(photos, gdir, log_path=os.path.join(ws, 'stage_log.json'), stance=stance,    # one log for the avatar
                         model=model, cache=os.path.join(ws, 'model'),
                         look=dict(sheet=sheet if os.path.isfile(sheet) else None,
                                   heads=old_heads if os.path.isdir(old_heads) else None,
                                   original=original if original and os.path.isfile(original) else None),
                         released=locked_photos(ws, n, photos, state, orders().get(f'{(agent or "").lower()}/{avatar}')),
                         frozen=reviewed_photos(photos, state),
                         canvas=(orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('canvas'),
                         scale_to=(orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('tool_size'),
                         depend=(orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('depend'),
                         relink=relink_now)
        if relink_now:
            state['relink'] = relink_                  # once per word: the next model change counts again
    except Exception:                                  # the measuring broke: say so, do not leave a traceback and no step
        import traceback
        agent = {'chatgpt': 'ChatGPT', 'gemini': 'Gemini'}.get(os.path.basename(os.path.dirname(ws)).lower(), 'executor')
        issue, q = os.path.join(ws, 'issue.md'), shlex.quote
        title = f'[{agent}] [SOP] {os.path.basename(ws)}：分段畫的檢查程式出錯'
        open(issue, 'w', encoding='utf-8').write(
            f'球在：Claude（檢查程式出錯）\n\n> 由 **{agent}** 發（執行者，{os.path.basename(ws)}）\n\n`guides.py` 在量 `{os.path.basename(vdir(ws, n))}/photos` 時出錯，'
            '不是照片沒照著線，是程式停了。資料夾裡的照片：' + '、'.join(sorted(os.listdir(photos))) + '\n\n```\n' + traceback.format_exc() + '```\n')
        open(os.path.join(ws, 'issue_title.txt'), 'w', encoding='utf-8').write(title)
        return dict(state='ESCALATE', why='分段畫的檢查程式出錯：這是程式的問題，不要重畫，發 issue 給 Claude', steps=[
            message_step(ws, agent, issue, title='求救_檢查程式出錯'),
            f'{me} --waiting-message   # 登記等待；Claude 修好後 next_step 會叫你 pull、繼續'])
    # the model this figure is drawn on, kept beside the versions for the reconstruction (run_all reads it): the body
    # of the result is built from the same model the photos were drawn on. Written once the front photo is released
    # (a figure whose model follows its front photo: once the model is locked with it)
    if stance and state is not None and st.get('model') and front_released(ws, n, photos, state) and (not follow or state.get('model_fit')):
        rec_ = st['model']
        if not follow or rec_.get('fitted_to') == state.get('model_fit'):
            used = dict(rec_.get('sliders') or {})
            if rec_.get('fitted_to'):                  # a fitted model is built with the FIXED sliders, whatever its build's record says
                import model_build
                used.update(model_build.FIXED)
            lock_ = dict(sliders=used, targets=rec_.get('targets') or {}, build=rec_.get('build'), fitted_to=rec_.get('fitted_to'))
            if rec_.get('face'):
                lock_['face'] = rec_['face']
            path_ = os.path.join(ws, 'model_lock.json')
            if load(path_) != lock_:
                json.dump(lock_, open(path_, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if FRONT_REVIEW and state is not None and (not st['stage'] or st['stage'] > 1):
        # the front photo follows the model: now the person looks at it, before anything is drawn from it
        measured = [x for b in st.get('before') or [] if b.get('stage') == 1 for x in b['results']]
        r = front_review(ws, n, photos, state, agent or '', avatar or os.path.basename(ws),
                         orders().get(f'{(agent or "").lower()}/{avatar}'), me, measured)
        if r:
            return r
        if follow and loop.get('model') and state.get('model_fit') != loop['model'] and front_released(ws, n, photos, state):
            state['model_fit'] = loop['model']         # released: this front photo and this model are locked from here on
            loop_say = f'正面照（編號 {front_digest(photos)}）放行了：它和模型（照 {loop["model"]} 調的）從現在起都不可以再改。'
    if BACK_REVIEW and state is not None and front_released(ws, n, photos, state):
        # only in the version drawn stage by stage: not in one run already, nor in a fix sheet's copy (Gemini v196)
        ran_ = os.path.isfile(os.path.join(vdir(ws, n), 'output', 'gates.json')) or ((state.get('staged') or {}).get('version') != n)
        for key_, stage_ in ((('round', 3),) if ROUND_REVIEW else (('back', 2), ('sides', 3))) + ((('heads', 5),) if HEADS_REVIEW and not ran_ else ()):
            if st['stage'] and st['stage'] <= stage_:
                break
            names_ = REVIEWS[key_][0]
            if not all(os.path.isfile(os.path.join(photos, x + '.jpg')) for x in names_):
                break
            digest_ = ','.join(front_digest(photos, x) for x in names_)
            tuned_ = ''
            if follow and (state.get('hair_tuned') or {}).get(key_) != digest_ and state.get(f'{key_}_ok') != digest_:
                if key_ == 'round':
                    # the round is drawn: now the model changes, once (「中間也不要調模型」): its body and face fitted to the
                    # front photo of the round, then its hair to all four
                    fd_ = front_digest(photos)
                    if loop.get('model') != fd_:
                        try:
                            import model_build
                            model_build.fit(os.path.join(photos, ALL33[0] + '.jpg'),
                                            {k: v for k, v in model.items() if k not in ('follow', 'fitted', 'face', 'hair_fit_base')} or None,
                                            os.path.join(ws, 'model'), say=lambda *_: None)
                            loop['model'] = model['fitted'] = fd_; guides.the_model(model, os.path.join(ws, 'model'))
                        except Exception as error:
                            print(f'（模型沒有照正面照調：{type(error).__name__}: {error}）', file=sys.stderr)
                tuned_ = tune_hair(ws, n, photos, state, model, key_, digest_)
            measured = [x for b in st.get('before') or [] if b.get('stage') == stage_ for x in b['results'] if x.get('photo') in names_]
            r = back_review(ws, n, photos, state, agent or '', avatar or os.path.basename(ws),
                            orders().get(f'{(agent or "").lower()}/{avatar}'), me, measured, key=key_, tuned=tuned_,
                            arms=(load(os.path.join(ws, 'model', f'fitted_{loop.get("model")}', 'model.json')) or {}).get('arms') if key_ == 'round' else ())
            if r:
                return r
    if not st['stage']:
        return None
    tries = len((load(os.path.join(ws, 'stage_log.json'), {}) or {}).get(ALL33[0], []))
    if state is not None and state.get('stopped_kind') == 'front' and not (st['stage'] == 1 and st['redo']):
        for k in ('stopped', 'stopped_at', 'stopped_kind'):     # the front photo follows the model now: that stop is over
            state.pop(k, None)
    if st['stage'] == 1 and st['redo'] and tries >= FRONT_TRIES and state is not None and state.get('stopped_kind') == 'front':
        # the person said go after this stop (ChatGPT, v095: the go was registered and the answer stayed STOP: go_given
        # was asked only at the round limit): FRONT_TRIES more tries, the old ones set aside in the log
        go = go_given(state, orders().get(f'{(agent or "").lower()}/{avatar}'))
        if go:
            log_ = os.path.join(ws, 'stage_log.json'); kept = load(log_, {}) or {}
            kept.setdefault('_before_go', []).append({ALL33[0]: kept.pop(ALL33[0], [])[:-1]})
            json.dump(kept, open(log_, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            state['go'] = go; state.pop('stopped', None); state.pop('stopped_at', None); state.pop('stopped_kind', None)
            tries = 0                                  # the photo that is there counts again when it is measured next
    if st['stage'] == 1 and st['redo'] and tries >= FRONT_TRIES and state is not None:
        # the front photo is never let through (the model has to be met), so its tries need an end of their own
        return stop(ws, state, agent or '', avatar or os.path.basename(ws),
                    f'正面照畫了 {tries} 次都沒有照著模型（' + '；'.join(f'{x["item"]} {x["value"]:.1f} {x["unit"]}，門檻 {x["limit"]:g}'
                                                            for x in st['results'] if x['level'] == 'FAIL') + '）。正面照不放行，所以停下來。', me, kind='front')
    fit_step = []
    if follow and loop_say:
        note = os.path.join(ws, 'model_fit.md')
        open(note, 'w', encoding='utf-8').write(
            f'球在：{(agent or "executor").lower()}（照 next_step 的下一步做）\n\n> 由 **{agent}** 回報（執行者，{avatar}）\n\n**階段 1.1：{loop_say}**\n\n'
            + ('| 項目 | 照片和模型差 | 門檻 | |\n| --- | --- | --- | --- |\n'
               + ''.join(f'| {x["item"]} | {x["value"]:.1f} {x["unit"]} | {x["limit"]:g} | {x["level"]} |\n' for x in loop.get('left') or []) + '\n')
            + (f'這一次模型調了：身體 {json.dumps(fit_note["weights"]["body"], ensure_ascii=False)}；臉 {json.dumps(fit_note["weights"]["face"], ensure_ascii=False)}\n'
               if fit_note else ''))
        fit_step = [message_step(ws, agent or 'executor', note, title='進度_階段1.1_正面照與模型')]
    trace = None
    try:                                               # what was measured, for the page of the way this avatar went
        import state_page
        trace = state_page.draw_trace(ws, n, st, photos, gdir)
        # the front photos set aside in this version: each try moves one out of photos/, which is then the same every
        # time, and record_way counted five different front photos as "the same answer, the photos not changed"
        # (ChatGPT avatar_001 v160, 2026-12-06: a second STOP beside the real one)
        tries_ = os.path.join(vdir(ws, n), 'front_tries')
        if trace is not None and os.path.isdir(tries_):
            trace['front_tries'] = sorted(os.listdir(tries_))
    except Exception:
        pass
    redo = st['redo']
    bad = {}
    for r in st['results']:
        if r['level'] == 'FAIL' and r['photo'] in redo:
            bad.setdefault(r['photo'], []).append(r['item'])
    why = f'{guides.stage_name(st["stage"])}（階段 1 照片分 1.1–1.{len(guides.STAGES)} 畫）：{st["title"]}' + (('。' + loop_say) if loop_say else '')
    if redo:
        why += '。沒有照著線、要重畫的：' + '；'.join(f'{k}（{"、".join(v)}）' for k, v in sorted(bad.items()))
    if st['misnamed']:
        why += '。檔名不對（改檔名就好，不用重畫）：' + '、'.join(f'{f} → {k}.jpg' for k, f in sorted(st['misnamed'].items()))
    # what goes to the image AI is listed per photo in guides.md, three images at most (guides.MAX_IMAGES): Gemini's tool
    # takes no more, and four were asked for. The user, 2026-11-30: what is not needed is left out; the model picture is
    give = (f'照 {st["guides"]} 畫：每一張照片底下列了要交給生圖 AI 的圖（最多 {guides.MAX_IMAGES} 張：它的輪廓圖，'
            f'加上長相的參考；模型的五個方向 {guides.SHEET_FILE} 只在畫正面照和背面照時給），**照清單給，不多不少，不要裁切、不要換成別張**。'
            if st['files'] else f'照 {st["guides"]} ')
    if len(st.get('hand') or {}) == 1:                 # one photo: say the three here as well
        give += '這一張要交的是：' + '、'.join(next(iter(st['hand'].values()))) + '。'
    if st.get('model'):
        import model_build
        give += f'這個人物的模型身材：{model_build.words(st["model"])}；把這一句也告訴生圖 AI，身材照它。'
    if st['stage'] > 1 and (state or {}).get('front_ok'):
        # Gemini, v033-v036: the front photo was close to the look at 階段 1.1; then the enlarged heads were drawn with
        # another haircut and pasted back into the front photo, and the person drifted away with every stage
        give += ('**正面照已經複核放行了：不要再改它。** 後面的照片照它畫（放大圖的臉、髮型、髮色要和它一樣），'
                 '不可以反過來把放大圖或別張照片合成回正面照；正面照一變，就會再停下來請人看。')
    if st.get('key') == 'heads':
        give += ('底圖（全身照的頭放大 4 倍，模糊）只定頭的位置、大小和方向，不要照它的模糊去猜五官；也不要換髮型。'
                 '這 8 張只是把頭放大，不是另一種照片：對生圖 AI 不要說「特寫」「close-up」「portrait」（會帶來另一種畫風），'
                 '要說「把全身照的頭放大 4 倍，畫清楚，其他都不變」。')
    give += ('照片要是生圖 AI 直接畫出來的樣子：不要用自己的程式後製（去陰影、把膚色拉成固定的數值、把頭貼到別張照片）來讓檢查通過；'
             '某一項怎麼畫都過不了，照 next_step 求救，那是程式或門檻的問題。')
    if st['stage'] == 1 and os.path.isfile(sheet):     # an avatar that is drawn again from its front photo: the same person
        give += ('**模型一定要符合**：身材、站姿、手腳的位置、頭的大小、五官的位置都照模型圖，畫完四項都會量，沒過就重畫（正面照不放行）。'
                 '**長相照長相表**：模型沒有眉毛、沒有頭髮、沒有表情，這些不是模型定的：眉毛的粗細和形狀、表情、'
                 '髮色和髮型、膚色、衣服的款式照長相表。不要把整張舊的正面照交給生圖 AI：它會照抄舊照片，不照模型。')
    if st['stage'] == 1 and (state or {}).get('front_note'):
        give += f'**人上一次看過之後說的（照這個改）：「{state["front_note"]}」**'
    if st['stage'] == 1:
        give += '（正面照量過之後會停下來等人看，人說 ok 才畫後面的。）'
    told = []
    if st['stage'] > 1 and not redo:
        # one part is drawn and measured: its photos go to the Drive now, and a message says where the avatar is
        last = [b for b in st.get('before') or [] if b.get('stage') == st['stage'] - 1]
        rows = ['| 照片 | 量什麼 | 量到 | 門檻 | 結果 |', '| --- | --- | --- | --- | --- |'] + [
            f'| {x["photo"]} | {x["item"]} | {x["value"]:.1f} {x["unit"]} | {x["limit"]:g} | {("過（這一項放寬到 " + format(x["grown"], "g") + " 倍）" if x.get("grown") else "過") if x["level"] == "PASS" else "沒過"} |'
            for b in last for x in b['results']]
        done_names = list(guides.STAGES[st['stage'] - 2][2])
        told = progress_steps(
            ws, n, agent or '', state, f'v{n}:{st["stage"]}', f'{guides.stage_name(st["stage"] - 1)} 完成',
            [f'{guides.stage_name(st["stage"] - 1)}（{guides.STAGES[st["stage"] - 2][1]}）畫好、量過了。接著是 {guides.stage_name(st["stage"])}（{st["title"]}）。', ''] + rows,
            [os.path.join(photos, x + '.jpg') for x in done_names] + [os.path.join(ws, 'state_machine.html'), os.path.join(ws, 'next_step.md')],
            f'接著畫 {guides.stage_name(st["stage"])}')
    # every drawing a check sent back goes to the Drive with what it was drawn from (guides.record_fails; the person,
    # 2026-12-05: 「…fail input 圖，文字描述，輸出圖，fail 的原因，都保存在 Google drive 那版的新目錄」)
    up = fail_uploads(ws, n)
    return dict(state='DRAW', why=why, trace=trace, steps=fit_step + up + [
        give + f'畫這 {len(st["draw"])} 張：{"、".join(st["draw"])}',
        f'把畫好的照片（檔名 <名稱>.jpg，照片上不能留下輪廓圖的線）放進 {photos}' + ('（覆蓋沒照著線的那幾張）' if redo else '')]
        + told + [me])


def fail_uploads(ws, n):
    """the steps that put version n's kept failed drawings (guides.record_fails) on the Drive, one folder each, each
    marked .uploaded once it is there"""
    root = os.path.join(vdir(ws, n), 'fails'); q = shlex.quote; out = []
    for d in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        f = os.path.join(root, d)
        if os.path.isdir(f) and not os.path.exists(os.path.join(f, '.uploaded')):
            files = sorted(x for x in os.listdir(f) if not x.startswith('.'))
            out.append(f'用 Google Drive 連結器把 `{f}` 裡的 {len(files)} 個檔（{"、".join(files)}）放到雲端硬碟 '
                       f'`{drive_dir(ws, n)}/fails/{d}/`（這一張沒過檢查：輸入的圖、說明、畫出來的圖、沒過的原因），放好跑 '
                       f'`touch {q(os.path.join(f, ".uploaded"))}`')
    return out


def round_fails(ws, n):
    """every photo redrawn on version n-1's retouch sheet that still fails in version n, kept in version n's fails/
    with what it was drawn from: its words for the image tool (sheet_words), the images those words hand over, the
    photo drawn, and why it failed (version n's diagnosis). The person, 2026-12-05: 「整個input text, input photo,
    output photo, 如果check fail, 就要打包傳回來review」 (guides.record_fails keeps the drawings a part check sent
    back; a retouch round was measured only by the gates and kept nothing). The folders written"""
    import hashlib
    prev = os.path.join(vdir(ws, n - 1), 'output', 'ai_fix_request'); here = vdir(ws, n)
    sheet = os.path.join(prev, 'AI修圖單.md'); diag = load(os.path.join(here, 'output', 'diagnosis.json'), None)
    if n < 2 or not os.path.isfile(sheet) or not isinstance(diag, list) or not os.path.isdir(os.path.join(prev, 'photos')):
        return []
    sys.path.insert(0, HERE)
    import ai_request
    text = open(sheet, encoding='utf-8').read(); made = []
    digest = lambda f: hashlib.sha1(open(f, 'rb').read()).hexdigest()[:12] if os.path.isfile(f) else None
    for f in sorted(os.listdir(os.path.join(prev, 'photos'))):
        p = os.path.splitext(f)[0]; drawn = os.path.join(here, 'photos', f)
        if not f.endswith('.jpg') or digest(drawn) in (None, digest(os.path.join(prev, 'photos', f))):
            continue                                   # not drawn again: nothing of this round's to keep
        why = [d for d in diag if p in ai_request.photos_of(d)]
        if not why:
            continue                                   # drawn again and passed
        d_ = os.path.join(here, 'fails', f'{p}_{digest(drawn)}')
        if os.path.isdir(d_):
            continue
        os.makedirs(d_)
        shutil.copy2(drawn, os.path.join(d_, f'output_{f}'))
        block = re.search(rf'^### `{re.escape(f)}`\n\n(.*?)(?=^### |\Z)', text, re.M | re.S)
        words = block.group(1).strip() if block else '（這張修圖單沒有一張一段的話：整份修圖單交給生圖工具）'
        ins = []
        for i, ref in enumerate(dict.fromkeys(re.findall(r'`((?:reference|photos)/[^`]+|[\w.]+\.jpg)`', words.split('**中文翻譯')[0])) if block else [], 1):
            src = os.path.join(prev, ref) if '/' in ref else os.path.join(here, 'photos', ref)
            if os.path.isfile(src):
                dst = f'input_{i}_{os.path.basename(ref)}'; shutil.copy2(src, os.path.join(d_, dst)); ins.append(dst)
        rows = ['| 沒過的項目 | 原因 | 量到的 | 在哪一關 |', '| --- | --- | --- | --- |'] + [
            f'| {d["item"]} | {d.get("cause", "")} | {"；".join((d.get("path") or [""])[1:])} | {(d.get("path") or [""])[0]} |' for d in why]
        open(os.path.join(d_, 'README.md'), 'w', encoding='utf-8').write('\n'.join([
            f'# {f}：v{n:03d} 重畫後還是沒過', '',
            f'照 v{n - 1:03d} 的修圖單重畫，v{n:03d} 量了還是沒過。', '', '## 沒過的原因', ''] + rows + [
            '', '## 輸入的圖', ''] + [f'- `{x}`' for x in ins] + ['', '## 輸出的圖', '', f'- `output_{f}`', '',
            '## 交給生圖工具的話', '', words, '']))
        made.append(d_)
    return made


EASE = 1.0                            # this avatar's coefficient now (set by decide)


def run_cmd(photos, out, name, reuse=None):
    q = shlex.quote
    # the same photos under changed code: the steps of the last version whose code did not change are reused
    r = f' --reuse {q(reuse)}' if reuse and os.path.exists(os.path.join(reuse, 'work', 'checkpoint.json')) else ''
    # the coefficient of every check (ease.py). Always written: without it run_all takes the first rung of checks.json
    # (Gemini v080, 2026-12-01: coefficient 2 passed, the run meant for 1 was measured at 4 and "passed")
    e = f' --ease {EASE:g}'
    return f'{q(sys.executable)} {q(os.path.join(REPO, "body3d", "run_all.py"))} {q(photos)} {q(out)} --name {q(name)}{r}{e}'


def next_version_steps(ws, n, photos, name, why='', reuse=None):
    """copy this round's photos into a new version v(n) and run it there (a rerun never overwrites a version).
    reuse: the output folder of the version these photos were run in last"""
    new = vdir(ws, n)
    q = shlex.quote                                    # paths may have spaces
    return [f'mkdir -p {q(new + "/photos")} && cp {q(photos)}/*.jpg {q(new + "/photos")}/' + (f'   # {why}' if why else ''),
            run_cmd(f'{new}/photos', f'{new}/output', name, reuse)]


def auto_publish(ws, state):
    """upload the latest version with results to the data repo (once per change of its results); the release URL
    goes into the state and the issue body. Never blocks the next step: a failure is recorded and shown."""
    # opt-in only: the data repo is public and the photos are of a person; results are exchanged on the Drive
    if (state.get('offline') or os.environ.get('NEXT_STEP_OFFLINE') or os.environ.get('NEXT_STEP_NO_PUBLISH')
            or os.environ.get('AVATAR_DATA_PUBLISH') != '1'):
        state.pop('publish_error', None)               # not publishing: an old failure is not news (Gemini: "v003 沒有上傳"
        return                                         # in every next_step.md since v003)
    vs = versions(ws)
    if not vs:
        return
    n, cur = vs[-1]
    out = os.path.join(cur, 'output')
    g = os.path.join(out, 'gates.json')
    prog = load(os.path.join(out, 'progress.json'), {}) or {}
    if not os.path.exists(g) or prog.get('state') == 'running':
        return
    d = os.path.join(out, 'deliver')
    sig = [os.path.getmtime(g)] + sorted(os.listdir(d)) if os.path.isdir(d) else [os.path.getmtime(g)]
    pub = state.setdefault('published', {})
    key = os.path.basename(cur)
    if pub.get(key, {}).get('sig') == sig:
        return
    try:
        import data_repo
        pub[key] = dict(url=data_repo.publish(ws, n), sig=sig)
        state.pop('publish_error', None)
    except Exception as error:                         # no gh / no permission / offline: say so, go on
        state['publish_error'] = f'{key} 沒有上傳到資料 repo：{error}'


def wait_budget(state, hb_path, fixed=None):
    """seconds this wait slice may take, from what the earlier slices did (state['wait'], the heartbeat file)"""
    w = state.setdefault('wait', {})
    hb = load(hb_path, None)
    if hb and not hb.get('done'):                      # the last slice was killed: the sandbox's limit, measured
        survived = max(0.0, hb.get('beat', hb['started']) - hb['started'])
        if survived >= WAIT_MIN:                       # sooner than that is a person stopping it, not a time limit
            w['killed_after'] = round(min(survived, w.get('killed_after', survived)), 1)
    elif hb and hb.get('full') and not w.get('killed_after') and not fixed:
        w['budget'] = min(WAIT_MAX, round(1.5 * hb.get('budget', WAIT_FIRST)))
    budget = fixed if fixed else w.get('budget', WAIT_FIRST)
    if w.get('killed_after') is not None:
        budget = min(budget, 0.7 * w['killed_after'])
    budget = int(max(WAIT_MIN, min(WAIT_MAX, budget)))
    if not fixed:                                      # --wait N is for this call: what was learned stays
        w['budget'] = budget
    return budget


def wait_slice(check, budget, hb_path, poll=WAIT_POLL, clock=time.time, sleep=time.sleep, say=print):
    """call check() every `poll` seconds until it no longer says WAITING or `budget` seconds are over; returns
    (the last result, seconds waited). The heartbeat file says how far this slice got if the sandbox kills it"""
    t0 = clock()
    hb = dict(started=t0, beat=t0, budget=budget, done=False, full=False)

    def beat(**kw):
        hb.update(beat=clock(), **kw)
        tmp = hb_path + '.tmp'
        json.dump(hb, open(tmp, 'w')); os.replace(tmp, hb_path)
    beat()
    r = check()
    while r['state'] in ('WAITING', 'REVIEW') and budget - (clock() - t0) >= 5:     # both wait on Claude
        end = clock() + min(poll, budget - (clock() - t0))
        while clock() < end:
            sleep(min(10, max(0.0, end - clock()))); beat()
        say(f'（等了 {round((clock() - t0) / 60, 1)} 分鐘，再檢查一次 GitHub…）', flush=True)
        r = check()
    beat(done=True, full=r['state'] == 'WAITING')
    return r, clock() - t0


def current_code():
    """the fingerprint of all of body3d/, next_step itself included: a wait on Claude ends when any of it changes"""
    sys.path.insert(0, HERE)
    import run_all
    import hashlib
    return run_all.code_hash(control=True) + '-' + hashlib.sha1(json.dumps(orders(), sort_keys=True).encode()).hexdigest()[:8]     # the orders too


def wait_answered(w, state):
    """Claude answers an escalation by merging a fix; the issue itself stays open until the executor reports the
    rerun (docs/Project-Loop.md). So a wait is over once the code here differs from the code it was registered
    under, whatever GitHub says (R33: issue #65 open by design, gh not logged in -> WAITING forever).
    Waits registered before this rule carry no fingerprint: use the code of the last run before the wait."""
    since = w.get('code')
    if not since and state.get('runs'):
        since = (load(os.path.join(state['runs'][-1]['out'], 'gates.json'), {}) or {}).get('code', {}).get('hash')
    return bool(since) and since != current_code()


def message_dir(ws):
    """where the people and the three agents talk about this avatar, on the Drive: avatar/<agent>/<avatar>/message
    (the user, 2026-11-30: a GitHub issue for every word is a burden, and the photos may not go there anyway). One
    message is one sub-folder, a running number and who speaks: 0001_claude, 0002_gemini; its text is message.md,
    its pictures lie beside it"""
    return os.path.dirname(drive_dir(ws, 1)) + '/message'


def message_step(ws, agent, note, files=(), title='訊息'):
    """the step that posts a message: the program cannot reach the Drive, the executor's connector can"""
    more = ('，把 ' + '、'.join(files) + ' 也放進同一個子資料夾') if files else ''
    return (f'用 Google Drive 連結器在雲端硬碟 `{message_dir(ws)}/` 新增一則訊息：開子資料夾 `NNNN_{agent.lower()}_{title}`'
            f'（NNNN 是那裡最大的編號加一，四位數，從 0001 起；後面的短標題讓人在資料夾清單就看得出這一則在講什麼），'
            f'把 {note} 存成裡面的 `message.md`{more}。'
            '不用發 GitHub issue；照片只放雲端硬碟')


def progress_steps(ws, n, agent, state, key, title, lines, files, next_is):
    """the steps that say where this avatar is: the files of the part just done go to the Drive, and a message says
    so (the user, 2026-11-30: "SOP 要 message 更新狀態，都不知道跑到哪裡？stage 的 file 也要更新上 Google drive").
    Once per `key`; [] when it was said already"""
    if state is None or state.get('told') == key:
        return []
    state['told'] = key
    note = os.path.join(ws, 'progress.md')
    open(note, 'w', encoding='utf-8').write(
        f'球在：{agent.lower()}（{next_is}）\n\n> 由 **{agent}** 回報進度（執行者，{os.path.basename(ws)}）\n\n'
        f'**{os.path.basename(vdir(ws, n))}：{title}**\n\n' + '\n'.join(lines) + '\n')
    where = drive_dir(ws, n)
    return ([f'用 Google Drive 連結器把這一段的檔放到雲端硬碟 `{where}/`（已經在上面的就覆蓋）：{"、".join(files)}'] if files else []) \
        + [message_step(ws, agent, note, title='進度_' + title.replace(' ', ''))]


def half_hour(ws, state, r, agent, on_claude, now=None):
    """the steps of a progress message when PROGRESS_EVERY minutes have passed without one, else []. Whatever the
    answer is (drawing a part again and again, waiting on Claude, a long run): the people look at message/ and see
    nothing for hours otherwise. state['told_at'] is when a message was last asked for"""
    now = now or datetime.datetime.now().astimezone()
    posts = any('/message/' in x for x in r['steps'])
    last = state.get('told_at')
    if posts or not last:
        state['told_at'] = now.isoformat(timespec='seconds')
        return []
    try:
        minutes = (now - datetime.datetime.fromisoformat(last)).total_seconds() / 60
    except ValueError:
        minutes = PROGRESS_EVERY
    if minutes < PROGRESS_EVERY or r['state'] in ('DONE', 'STOP'):
        return []
    state['told_at'] = now.isoformat(timespec='seconds')
    vs = versions(ws); cn = vs[-1][0] if vs else 0
    note = os.path.join(ws, 'progress.md')
    who = 'Claude' if on_claude else agent.lower()
    open(note, 'w', encoding='utf-8').write(
        f'球在：{who}（{r["state"]}）\n\n> 由 **{agent}** 回報進度（執行者，{os.path.basename(ws)}）\n\n'
        f'**距離上一則訊息 {int(minutes)} 分鐘。現在：v{cn:03d}，`next_step` 的答案是 {r["state"]}。**\n\n{r["why"]}\n')
    return [message_step(ws, agent, note, title='進度_半小時')]


def agent_label(agent):
    """the GitHub label that says which agent did it (docs/Project-Loop.md#誰做的)"""
    return 'agent:' + agent.lower()


def drive_dir(ws, n):
    """where this version's results go on the Drive: avatar/<agent>/<avatar>/vNNN (docs/SOP.md)"""
    ws = os.path.abspath(ws)
    return f'avatar/{os.path.basename(os.path.dirname(ws)).lower()}/{os.path.basename(ws)}/v{n:03d}'


REVIEW = ('fit_report.json', 'parts_compare.jpg', '04_body_compare.jpg', '05_head_compare.jpg')


def two_packages(ws, n, cur, out, d):
    """the two files a version puts on the Drive (the user, 2026-11-29): <name>_vNNN_photos.zip, the 33 photos as
    they were drawn and nothing else, and <name>_vNNN_results.zip (_results_FAIL when a gate failed), everything the
    processing made: what the stage packages hold, without the photos, plus gates.json and the stage log. The stage
    packages stay in output/deliver; these two are made from them. A few small files of the acceptance are copied
    to deliver/review/ as well: Claude reads the Drive through a connector that cannot download a file over 10 MB,
    and the results package is larger. Returns the names to upload"""
    import zipfile
    stage = sorted(f for f in os.listdir(d) if '_stage' in f and f.endswith('.zip')) if os.path.isdir(d) else []
    if not stage:
        return []
    name = stage[0].split('_stage')[0]
    bad = any(f.endswith('_FAIL.zip') for f in stage)
    pz = f'{name}_v{n:03d}_photos.zip'
    rz = f'{name}_v{n:03d}_results{"_FAIL" if bad else ""}.zip'
    newest = max(os.path.getmtime(os.path.join(d, f)) for f in stage)
    for old in os.listdir(d):                          # never an outdated result beside the new one
        if old.startswith(f'{name}_v{n:03d}_results') and old != rz:
            os.remove(os.path.join(d, old))
    photos = os.path.join(cur, 'photos')
    pics = sorted(f for f in os.listdir(photos) if f.lower().endswith('.jpg')) if os.path.isdir(photos) else []
    dst = os.path.join(d, pz)
    if pics and (not os.path.exists(dst) or os.path.getmtime(dst) < max(os.path.getmtime(os.path.join(photos, f)) for f in pics)):
        with zipfile.ZipFile(dst + '.tmp', 'w', zipfile.ZIP_STORED) as z:
            for f in pics:
                z.write(os.path.join(photos, f), f)
        os.replace(dst + '.tmp', dst)
    dst = os.path.join(d, rz)
    if not os.path.exists(dst) or os.path.getmtime(dst) < newest:
        rd = os.path.join(d, 'review')
        shutil.rmtree(rd, ignore_errors=True); os.makedirs(rd)
        with zipfile.ZipFile(dst + '.tmp', 'w', zipfile.ZIP_DEFLATED) as z:
            for f in stage:
                folder = f[len(name) + 1:].replace('_FAIL.zip', '').replace('.zip', '')      # stage1_photos ...
                with zipfile.ZipFile(os.path.join(d, f)) as src:
                    for m in src.namelist():
                        if m.startswith('photos/') or m.endswith('/'):
                            continue                   # the photos are the other package
                        data = src.read(m)
                        z.writestr(f'{folder}/{m}', data, compress_type=zipfile.ZIP_STORED
                                   if m.lower().endswith(('.jpg', '.png', '.glb')) else zipfile.ZIP_DEFLATED)
                        if m in REVIEW:
                            open(os.path.join(rd, m), 'wb').write(data)
            for extra in (os.path.join(out, 'gates.json'), os.path.join(ws, 'stage_log.json'),
                          os.path.join(cur, 'guides', 'guides.md')):
                if os.path.exists(extra):
                    z.write(extra, os.path.basename(extra))
        os.replace(dst + '.tmp', dst)
    return ([pz] if pics else []) + [rz]


def not_uploaded(ws, state):
    """the finished versions (gates.json there, not still running) from state['upload_from'] on that are not
    registered as put on the Drive (`--uploaded vNNN`), oldest first"""
    out = []
    for n, d in versions(ws):
        o = os.path.join(d, 'output')
        if n < state.get('upload_from', 1) or n in state.get('uploaded', []) or not os.path.exists(os.path.join(o, 'gates.json')):
            continue
        if (load(os.path.join(o, 'progress.json'), {}) or {}).get('state') == 'running':
            continue
        out.append(n)
    return out


def drive_files(ws, n=None):
    """a version's files to put on the Drive, and where (the latest version when n is None)"""
    vs = versions(ws)
    if not vs:
        return None
    n, cur = vs[-1] if n is None else (n, vdir(ws, n))
    out = os.path.join(cur, 'output')
    if not os.path.exists(os.path.join(out, 'gates.json')):
        return None
    d = os.path.join(out, 'deliver')
    files = two_packages(ws, n, cur, out, d)
    # the unlit GLB on its own too, so anyone can download a version's model from the Drive without unpacking the
    # 10-28 MB stage 3 pack. Its name carries the version: every version of an avatar makes the same
    # <name>_rigged.glb, and downloaded side by side they could not be told apart. A copy named
    # <name>_vNNN_rigged.glb is made next to the packs (output/deliver) for the upload.
    glb = []
    for f in sorted(f for f in os.listdir(out) if f.endswith('_rigged.glb')):
        named = f'{f[:-len("_rigged.glb")]}_v{n:03d}_rigged.glb'
        src, dst = os.path.join(out, f), os.path.join(d, named)
        os.makedirs(d, exist_ok=True)
        if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
            shutil.copy2(src, dst)
        glb.append(named)
    review = []                                        # small enough for Claude to read through the Drive connector
    rd = os.path.join(d, 'review')
    if os.path.isdir(rd):
        review = ['review/' + f for f in sorted(os.listdir(rd))]
    return drive_dir(ws, n), files + glb + ['gates.json', 'next_step.md'] + review


def ease_now(order, state):
    """(the coefficient of the checks for this avatar now, the rungs): body3d/checks.json has the rungs to take one
    after the other, each when the one before is passed ("ease": [4, 2, 1], or one number; ease.py). One file for
    every avatar; where an avatar is on the ladder is its own (state)"""
    sys.path.insert(0, HERE)
    import ease
    rungs = ease.rungs()
    if state.get('ease_for') != rungs:                 # another ladder: from its first rung
        state['ease_for'] = rungs; state['ease_i'] = 0
    # all 33 drawn again is another set of photos: it starts where a new avatar starts, on the first rung (the person,
    # 2026-12-04: 「整個重畫的時候，就要回到最初的狀態」). Gemini avatar_001 passed x4 at v073 and x2 at v079 on its old
    # photos; all 33 were drawn again on the dressed model (2026-12-03, v116-v118) and the new set's first run was
    # measured at x1, the rung the old set had reached. "ladder": "<word>" does the same once per word, for a set
    # that was drawn again before this was so
    order = order or {}
    again = order.get('do') == 'staged' and order.get('keep') is not None and not order.get('keep') \
        and (state.get('staged') or {}).get('order') != order.get('id')
    word = order.get('ladder')
    if again or (word and state.get('ladder') != word):
        state['ease_i'] = 0
    if word:
        state['ladder'] = word
    # "ease_start": K - this order's set starts at rung K, once per order id (the person, 2026-12-04, decision 16 for
    # ChatGPT avatar_001 v121: 「直接用係數 1，加『跑到最後』看成品」; Gemini's v135 passed x4 and x1 then sent back 32
    # photo checks, so a first run at x4 only costs time)
    start = order.get('ease_start')
    if start is not None and state.get('ease_start_for') != order.get('id'):
        at = [i for i, x in enumerate(rungs) if x >= float(start) - 1e-9]
        state['ease_i'] = at[-1] if at else 0
        state['ease_start_for'] = order.get('id')
    return rungs[min(state.get('ease_i', 0), len(rungs) - 1)], rungs


def passed_words(gates, rungs):
    """the end of the progress message of a finished run. Every gate passed at a coefficient that is not the ladder's
    last is not a delivery: the same photos are measured again at the next one (2026-12-01: both executors' messages
    said 可以交付 at coefficient 4)"""
    if not gates.get('deliverable'):
        return '。還不能交付'
    k, last = float(gates.get('ease', 1) or 1), rungs[-1]
    if abs(k - last) > 1e-9:
        return f'。係數 {k:g} 四道關卡全過；**還不是交付**（要到係數 {last:g} 全過）'
    return '。**可以交付**'


def decide(ws, avatar, agent, name, state):
    no_issue(state)                                # nothing waits on a GitHub issue any more
    global EASE
    EASE, rungs = ease_now(orders().get(f'{(agent or "").lower()}/{avatar}'), state)
    os.environ['AVATAR_EASE'] = str(EASE)              # the stage checks of this call (guides.py) and the runs it starts
    vs = versions(ws)
    cn, cur = vs[-1] if vs else (0, None)
    photos = os.path.join(cur, 'photos') if cur and has_photos(os.path.join(cur, 'photos')) else None
    out = os.path.join(cur, 'output') if cur and os.path.isdir(os.path.join(cur, 'output')) else None
    q = shlex.quote
    me = f'{q(sys.executable)} {q(os.path.join(REPO, "body3d", "next_step.py"))} --workspace {q(ws)}'   # the same Python, with the packages
    # a newer SOP / program on GitHub (Claude merged something): pull it first, then run again under it
    if not state.get('offline') and not os.environ.get('NEXT_STEP_OFFLINE'):
        to = home(avatar) if re.fullmatch(r'avatar_\d+', avatar or '') else None
        if to not in (None, 'main') and line() == 'main':
            return dict(state='UPDATE', why=f'{avatar} 現在有自己的程式分支 {to}（main 給下一個 avatar 開發）：先換過去，再跑一次 next_step。照片和結果都不動',
                        steps=[f'cd {q(REPO)} && git fetch origin +refs/heads/{to}:refs/remotes/origin/{to} && (git switch {to} || git switch -c {to} origin/{to})', me])
        n_behind, info = behind_main()
        if n_behind is None:
            state['update_check'] = f'查不到 GitHub 上的 main（{info}）：先用本機的版本繼續'
        elif n_behind > 0:
            w = state.get('waiting')
            if w and w['kind'] != 'message' and gh(w['kind'], 'view', str(w['number']), '--json', 'state', '--jq', '.state') in ('CLOSED', 'MERGED'):
                state['waiting'] = None                    # Claude's fix is in this update: one rerun covers both
            # pull, then ask again: whether the photos must be rerun is decided after the pull, from the code that
            # makes the results (run_all.code_hash). Every merge used to force a rerun in a new version, docs and
            # next_step-only changes included (Gemini v014 -> v015, ChatGPT v061 -> v062: the same photos, the same
            # numbers).
            steps = [f'cd {shlex.quote(REPO)} && git pull origin {line()}   # {n_behind} 個新的 commit：' + '；'.join(info[:3]), me]
            return dict(state='UPDATE', why=f'GitHub 上的 {line()} 比本機新 {n_behind} 個 commit（Claude 合併了新的 SOP／程式）：'
                                            '先 pull，再跑一次 next_step；重建或檢查的程式有變才需要重跑',
                        steps=steps)
    # the environment the program is written for (2.47.0; the person, 2026-12-02: "Python 使用uv and Python 3.14"). A pull
    # brings the new program but not the new Python and packages: the executor is told to make them, here, and not by
    # a message (rule 1: it does what next_step prints). The old environment still runs (facemesh.py knows both
    # mediapipe 0.10 and 1.x), so this is asked once the code is up to date and before anything else is done
    if sys.version_info < PYTHON and not os.environ.get('NEXT_STEP_ANY_PYTHON'):
        want = '.'.join(map(str, PYTHON)); venv = os.path.join(REPO, '.venv', 'bin', 'python')
        return dict(state='UPDATE', why=f'這個 Python 是 {sys.version.split()[0]}，程式要 {want} 以上（用 uv 建環境）：先建好新的環境，'
                                        '再用新環境的 Python 跑 next_step。照片和結果都不動',
                    steps=[f'cd {q(REPO)} && uv sync --python {want}   # 沒有 uv：先 brew install uv（或 pip install uv）',
                           f'{q(venv)} {q(os.path.join(REPO, "body3d", "next_step.py"))} --workspace {q(ws)}'])
    # Claude holds this avatar (orders.json "hold": the reason). A message cannot stop an executor: it does what
    # next_step prints (rule 1), so a request to wait before a part went unheard (ChatGPT avatar_001 v102 drew its 16
    # tilted photos on two diagonals that were about to be drawn again). After the update above, so that taking the
    # hold away reaches it
    order_ = orders().get(f'{(agent or "").lower()}/{avatar}') or {}
    hold = order_.get('hold')
    # Claude asks for the garment pictures (orders.json "garments": the version whose front and back photo they are
    # drawn from): her clothes alone, drawn by the image tool. Asked for even while the avatar is held: they are not
    # among the 33 photos and change none of them
    if order_.get('garments'):
        import garment_pictures
        src = os.path.join(ws, str(order_['garments']), 'photos')
        st_ = garment_pictures.status(ws, src) if os.path.isdir(src) else {}
        todo = {k: v for k, v in st_.items() if v is None or v}
        if todo:
            sheet_ = garment_pictures.request(ws, src, wrong=todo)
            what = '、'.join(garment_pictures.NAMES[k][2] + ('（還沒畫）' if v is None else '（要重畫：' + '；'.join(v) + '）') for k, v in todo.items())
            return dict(state='DRAW', why=f'Claude 請影像工具畫「衣服圖」：只留下衣服、人去掉，根據 {order_["garments"]} 的正面、背面、左側面、右側面、俯視照各一張（已經畫好、檢查過的不用再畫）。要畫的：{what}。'
                                          '這幾張不是 17 張照片，17 張都不要動',
                        steps=[f'讀 {q(sheet_)}，照它把圖交給影像工具，畫好存到它寫的檔名', me])
    if hold:
        return dict(state='WAITING', why=f'Claude 請這個 avatar 先停在這裡：{hold}。不要畫、不要跑；Claude 改好之後會從 GitHub 解除',
                    steps=[f'{me} --wait {MESSAGE_WAIT}   # 等 {MESSAGE_WAIT} 分鐘再問一次；解除之後它會印下一步'])
    # a finished version is on the Drive before anything else is done (the user, 2026-11-29): a new round used to be
    # started with the last one never uploaded, and the reminder (the latest version's files) was gone with the new
    # version. The program cannot see the Drive: the executor registers the upload with --uploaded
    if 'upload_from' not in state:                     # an avatar already under way: from its latest finished version on
        fin = [n for n, d in vs if os.path.exists(os.path.join(d, 'output', 'gates.json'))]
        state['upload_from'] = fin[-1] if fin else 1
    todo = not_uploaded(ws, state) if UPLOAD_GATE else []
    if todo:
        n_ = todo[0]
        where, files = drive_files(ws, n_)
        round_fails(ws, n_)                             # the drawings of a retouch round that still fail, kept for review
        d_ = os.path.join(vdir(ws, n_), 'output', 'deliver')
        return dict(state='UPLOAD', why=f'v{n_:03d} 跑完了，還沒有登記放到雲端硬碟。先放上去，再做別的（重畫、重跑、停下來都一樣）：'
                                        '下一輪開始之後，這一版的照片和結果就沒有人會再提醒你放',
                    steps=[f'用 Google Drive 連結器把 v{n_:03d} 的這些檔放到雲端硬碟 `{where}/`：{"、".join(files)}'
                           f'（壓縮檔、GLB、review/ 在 {d_}；gates.json 在 {os.path.dirname(d_)}；next_step.md、state_machine.html 在 {ws}）',
                           ] + progress_steps(
                               ws, n_, agent, state, f'v{n_}:done', '跑完',
                               ['`run_all` 跑完了：' + '；'.join(f'{k} 沒過 {v.get("FAIL", 0)}' for k, v in
                                                         ((load(os.path.join(vdir(ws, n_), 'output', 'gates.json'), {}) or {}).get('gates') or {}).items())
                                + passed_words(load(os.path.join(vdir(ws, n_), 'output', 'gates.json'), {}) or {}, rungs),
                                f'結果在雲端硬碟 `{where}/`。'], [], '照 next_step 的下一步做') + fail_uploads(ws, n_) + [
                           f'{me} --uploaded v{n_:03d}   # 放好了才登記：登記之後才會給下一步'])
    back_ = restore_round(vs, photos, state, order_)
    if back_:
        return dict(state='DRAW', why='Claude 一輪放行（round_ok）的照片被換掉了：' + '、'.join(x for x, _ in back_)
                                      + '。放行的正面、背面、兩張側面和模型一起鎖住，修圖單和檢查都不可以換它們；先把放行的那一張放回來',
                    steps=[f'cp {q(src)} {q(os.path.join(photos, x + ".jpg"))}   # 放行的那一張（換掉的不用留）' for x, src in back_] + [me])
    if photos:
        # the size of the photos: the flow is 1024 square. A tool that cannot give it (ChatGPT's gives 1254 and nothing
        # else) has its photos reduced by the program (photo_size.py), nobody else does (the user, 2026-11-30)
        sys.path.insert(0, HERE)
        import photo_size
        other, cannot = photo_size.wrong(photos)
        scale_ = bool((order_ or {}).get('tool_size'))
        tool = f'{q(sys.executable)} {q(os.path.join(HERE, "photo_size.py"))}' + (' --scale' if scale_ else '')
        if other and not cannot:
            was = '、'.join(sorted({f'{w} × {h}' for w, h in other.values()}))
            why_ = (f'{os.path.basename(cur)} 有 {len(other)} 張照片是 {was}，規格是 {photo_size.SIZE} × {photo_size.SIZE}。'
                    + ('交給生圖工具的圖是放大過的，所以由程式把整張縮回來（原圖留著）；不要自己用別的方法改。' if scale_ else
                       '生圖工具出不了這個大小時，由程式把外圍裁掉、留中間的那一塊（不縮放，原圖留著）；不要自己用別的方法改。'
                       '（所以底圖是放在大畫布正中間、外圍留白的：人物要照底圖的位置和大小畫，不可以畫大去填滿畫面。）'))
            if out and os.path.exists(os.path.join(out, 'gates.json')):
                new = vdir(ws, cn + 1)                 # this version was run on them: the reduced copies are a new one
                extra = ''.join(f' && cp -R {q(os.path.join(cur, x))} {q(new)}/' for x in (LOOK, 'look_sheet.jpg', LOOK_HEADS)
                                if os.path.exists(os.path.join(cur, x)))
                return dict(state='DRAW', why=why_ + f'。{os.path.basename(cur)} 已經跑過，所以改好的照片放到新的 {os.path.basename(new)}',
                            steps=[f'mkdir -p {q(new)} && {tool} --photos {q(photos)} --to {q(os.path.join(new, "photos"))}{extra}', me])
            return dict(state='DRAW', why=why_, steps=[f'{tool} --photos {q(photos)}', me])
    if not photos:
        target = cur if cur and not out else vdir(ws, cn + 1)
        tn = int(os.path.basename(target)[1:])
        # an empty newest version of an avatar that has photos (the copy into it did not happen): copy them, never
        # start over. Starting over would ask for a new front photo, and the front photo is who this person is
        prev = [d for _, d in vs[:-1] if has_photos(os.path.join(d, 'photos'))] if cur and not out else []
        if prev and os.path.isfile(os.path.join(target, LOOK)):
            prev = []                                  # Claude's order: this version is drawn again from the front photo
        if prev:
            return dict(state='DRAW', why=f'{os.path.basename(target)} 還沒有照片：先把 {os.path.basename(prev[-1])} 的照片複製過來'
                                          '（不要重畫正面照：它是這個人物的定義）',
                        steps=[f'mkdir -p {q(target + "/photos")} && cp {q(prev[-1] + "/photos")}/*.jpg {q(target + "/photos")}/', me])
        # a new avatar is drawn in stages (guides.py): the front photo first, every later photo from the ones before
        # a new avatar is drawn on the template from the first photo (2026-11-29): its outlines are binding
        old = state.get('staged') or {}
        state['staged'] = dict(order=old.get('order'), version=tn, stance=old.get('stance', True),
                               follow=old.get('follow', not old))        # a figure begun now: its model follows its front photo
        os.makedirs(os.path.join(target, 'photos'), exist_ok=True)
        return draw_step(ws, tn, os.path.join(target, 'photos'), me, stance=state['staged']['stance'],
                      model=(orders().get(f'{agent.lower()}/{avatar}') or {}).get('model'), state=state, agent=agent, avatar=avatar)
    # Claude's order for this avatar: redraw in stages. A new version with every photo copied; guides.py then names
    # the first stage whose photos do not follow their lines
    order = orders().get(f'{agent.lower()}/{avatar}')
    sg = state.get('staged') or {}
    if order and order.get('do') == 'staged' and (sg.get('order') != order['id'] or sg.get('version', 0) > cn):
        new = vdir(ws, cn + 1)
        state['staged'] = dict(order=order['id'], version=cn + 1, stance=bool(order.get('stance')), follow=bool(order.get('follow')))
        unlock_for_wear(ws, state, order, cn + 1)       # another hair or other clothes: the model fitted before is not this figure's
        force_ = forced(order)
        if order.get('keep') is not None or force_:     # none kept, only the photos that define her, or some forced: drawn anew
            # drawn again from the front photo: the tries of the photos drawn before are not this set's (Gemini's v038
            # front photo was let through on its first try: three tries were left in the log from v033)
            # ... but the photos that are kept are the same photos: what was tried on them stays. Set aside with the
            # rest, each new order sent the kept back and side photos round three more tries on an item they miss by
            # a little (ChatGPT avatar_001 v102: the kept right side, 8.5 % against 3 %, drawn three times again), and
            # the photos that define her were changed by an order that said to keep them
            log_ = os.path.join(ws, 'stage_log.json')
            if os.path.exists(log_):
                old_ = load(log_, {}) or {}
                shutil.copyfile(log_, os.path.join(ws, f'stage_log_before_v{cn + 1:03d}.json'))
                if order.get('keep') is not None:
                    keep_ = [k for k in order.get('keep') or [] if k not in force_]
                    stays = lambda k: k in keep_
                else:                                  # everything copied but what is forced
                    stays = lambda k: k not in force_
                new_ = {k: v for k, v in old_.items() if k != '#items' and stays(k)}
                if isinstance(old_.get('#items'), dict):          # per item, what each kept photo missed (guides.ITEMS)
                    new_['#items'] = {k: v for k, v in old_['#items'].items() if stays(k)}
                json.dump(new_, open(log_, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        state['rounds_from'] = cn + 1                  # a new order from Claude: its rounds are counted from here
        state['waiting'] = None                        # a new order is Claude's answer to whatever the avatar waited for
        if (state.get('report_to') or {}).get('kind') == 'issue':
            state.pop('report_to')                     # the issues are closed: reports go to the Drive's message/
        keep = order.get('keep')
        kept = [k for k in (keep or []) if k not in force_]     # what is copied: the kept photos that are not forced
        given_look = os.path.join(ws, order['look']) if order.get('look') else None
        if keep is not None and not keep:              # nothing is kept: all 33 are drawn again, the front photo first
            import state_page
            return dict(state='DRAW', why=state_page.FRESH + '：' + order.get('why', '')
                                          + f' {os.path.basename(new)} 不複製任何照片；舊的正面照和 8 張舊的頭部放大圖只留一份當長相的參考（不是輪廓，不要照它的站姿）',
                        steps=[f'mkdir -p {q(new + "/photos")} && ' + look_copy(vs, photos, new, given_look), me])
        if keep:                                       # only the photos that define the figure; the rest is drawn again
            copy = ' '.join(q(os.path.join(photos, k + '.jpg')) for k in kept)
            # the front photo drawn again with the rest kept (the person, 2026-12-04: 「應該是標準的1.1 到1.5」): it gets
            # her look the way a figure drawn again from nothing does. Without it the image tool had the model's five
            # sides alone to draw her from
            front_again = ALL33[0] not in kept
            return dict(state='DRAW', why='Claude 要這個 avatar 照新的輪廓圖重畫：' + order.get('why', '')
                                          + (f' 只把 {"、".join(kept)} 複製到 {os.path.basename(new)}（它們是這個人物的定義，不要重畫），' if kept else
                                             f' {os.path.basename(new)} 不複製任何照片（要留的都列在強制重畫裡），')
                                          + '其餘的照片下一步起一段一段照輪廓圖畫'
                                          + (('；她原本的長相圖留一份當長相的參考（不是輪廓，不要照它的站姿）' if given_look else
                                              '；舊的正面照和舊的頭部放大圖只留一份當長相的參考（不是輪廓，不要照它的站姿）') if front_again else ''),
                        steps=[f'mkdir -p {q(new + "/photos")}' + (f' && cp {copy} {q(new + "/photos")}/' if kept else '')
                               + (' && ' + look_copy(vs, photos, new, given_look) if front_again else ''), me])
        src = photos
        if order.get('from') and has_photos(os.path.join(vdir(ws, int(order['from'])), 'photos')):
            # Claude names the version to go on from (Gemini: v039, its 33 photos as the image tool gave them; the
            # later versions hold enlarged copies that do not count)
            src = os.path.join(vdir(ws, int(order['from'])), 'photos')
        drop = ' '.join(q(os.path.join(new, 'photos', k + '.jpg')) for k in sorted(force_))
        return dict(state='DRAW', why='Claude 的指令：' + order.get('why', '')
                                      + f' 先把 {os.path.basename(os.path.dirname(src))} 的照片複製到 {os.path.basename(new)}'
                                      + (f'（強制重畫的 {"、".join(sorted(force_))} 不留）' if force_ else '') + '，下一步會告訴你哪幾張要照輪廓圖重畫',
                    steps=[f'mkdir -p {q(new + "/photos")} && cp {q(src)}/*.jpg {q(new + "/photos")}/' + (f' && rm -f {drop}' if drop else ''), me])
    # the avatar's rounds: TOTAL_ROUNDS finished runs without a delivery and it stops for a person, whatever failed and
    # whoever was to mend it. Old avatars start counting at the version they are at; a new order starts a new count
    state.setdefault('rounds_from', cn or 1)           # an avatar already under way: the version it is at is round 1
    limit = TOTAL_ROUNDS
    done = rounds_done(ws, state)
    if out and cn in done and len(done) >= limit:
        go = go_given(state, order)
        if go:                                         # the person said go: TOTAL_ROUNDS more, counted from the next version
            state['go'] = go; state['rounds_from'] = cn + 1; done = []
            state.pop('stopped', None); state.pop('stopped_at', None)
    if out and cn in done and len(done) >= limit:
        return stop(ws, state, agent, avatar, f'從 v{state["rounds_from"]:03d} 起已經跑完 {len(done)} 輪（{"、".join(f"v{n:03d}" for n in done)}），'
                                              f'還沒有可以交付的結果；上限是 {limit} 輪。再重畫或再改程式之前，要 Claude 看過、決定怎麼走。', me)
    if state.get('stopped_kind') != 'front':
        state.pop('stopped', None)                     # the front photo's stop is ended in draw_step, by a go or a photo that fits
    # waiting on Claude: an issue or a PR
    w = state.get('waiting')
    if w:
        kind, num = w['kind'], w['number']
        st = gh(kind, 'view', str(num), '--json', 'state', '--jq', '.state') if kind != 'message' else None
        if st not in ('CLOSED', 'MERGED') and wait_answered(w, state):
            state['waiting'] = None                    # the fix is here: go on under it, report on the issue
            state['report_to'] = dict(kind=kind, number=num)
            state['answered_out'] = out                # this run's escalation is answered: it is not raised again
            w = None
    if w:
        if st in ('CLOSED', 'MERGED'):
            state['waiting'] = None
            return dict(state='RUN', why=f'{kind} #{num} 已解決（{st}）：拿新的 SOP／程式從頭重跑', steps=[
                f'cd {shlex.quote(REPO)} && git pull origin {line()}'] + next_version_steps(ws, cn + 1, photos, name, reuse=out) + [me])
        if kind == 'message':
            # the user, 2026-11-30: then the SOP can look at the Drive every minute. The program cannot reach the Drive
            # (the executor's connector can), so one minute of waiting on GitHub, then the executor looks, and again
            return dict(state='WAITING', why=f'等 Claude 讀雲端硬碟 `{message_dir(ws)}/` 的訊息並回覆', claude=True, steps=[
                f'{me} --wait {MESSAGE_WAIT}   # 等 {MESSAGE_WAIT} 分鐘（程式同時每分鐘看 GitHub 上 Claude 有沒有改程式；有改就會直接給下一步）',
                f'用 Google Drive 連結器看 `{message_dir(ws)}/` 有沒有比你最後一則更新的 `NNNN_claude…`：有就讀它的 `message.md`，'
                '照它說的做（它說程式改了，就照 next_step 新印的做）',
                f'沒有新的訊息、程式也沒有變：回到第 1 步。每 {MESSAGE_WAIT} 分鐘看一次（Claude 那邊也是每 {MESSAGE_WAIT} 分鐘看一次訊息），不要停下來問人'])
        return dict(state='WAITING', why=f'等 Claude 處理 {kind} #{num}（目前 {st or "查不到狀態：檢查 gh 是否登入"}）', claude=True, steps=[
            f'{me} --wait   # 程式自己等：每分鐘檢查一次 GitHub，Claude 的修正一合併就回來告訴你下一步；'
            '等不到也會在沙盒逾時之前回來，再跑一次同一個指令繼續等'])
    if not out or not (os.path.exists(os.path.join(out, 'gates.json')) or os.path.exists(os.path.join(out, 'progress.json'))):
        # drawn in stages: this version is run only when the six parts of stage 1 are drawn and follow their lines
        n_spec = sum(os.path.isfile(os.path.join(photos, n_ + '.jpg')) for n_ in ALL33)   # the 17 of the spec, by name (photoset)
        if state.get('staged') or n_spec < len(ALL33):
            state.setdefault('staged', dict(order=None, version=cn))
            d = draw_step(ws, cn, photos, me, stance=bool((state.get('staged') or {}).get('stance')),
                      model=(orders().get(f'{agent.lower()}/{avatar}') or {}).get('model'), state=state, agent=agent, avatar=avatar)
            if d:
                return d
        told = progress_steps(ws, cn, agent, state, f'v{cn}:run', '17 張畫完 開始跑',
                              ['17 張都畫好、量過了，`run_all` 開始跑了（重建、模型、驗收，約 45 分鐘）。'],
                              [os.path.join(photos, '*.jpg'), os.path.join(ws, 'state_machine.html'), os.path.join(ws, 'next_step.md')],
                              '跑 run_all，跑完回報結果')
        return dict(state='RUN', why=f'{os.path.basename(cur)} 的照片還沒跑過', steps=[
            run_cmd(photos, os.path.join(cur, 'output'), name)
            + f'   # 約 45 分鐘。跑的時候每 {PROGRESS_EVERY} 分鐘看一次 {os.path.join(cur, "output", "progress.json")}，'
              '放一則「進度」訊息（跑到哪一步、過了幾分鐘）'] + told + [me])
    order_d = orders().get(f'{agent.lower()}/{avatar}') or {}
    if order_d.get('depend') and state.get('staged') and os.path.exists(os.path.join(out, 'gates.json')):
        # a version that ran with a photo still to be drawn again because what it was drawn from changed: the photos come
        # first, then the gates (the person, 2026-12-05, decision 29: 「照現在的規則：前面改了，後面全部跟著重畫」). Gemini
        # avatar_001 v177: told to draw the left side again (the back had changed), it ran run_all, and the next step read
        # the gates and sent it to retouch close-ups, the side never drawn; a retouch round runs run_all without a check
        d = draw_step(ws, cn, photos, me, stance=bool((state.get('staged') or {}).get('stance')),
                      model=order_d.get('model'), state=state, agent=agent, avatar=avatar)
        if d and d.get('state') == 'DRAW':
            d['why'] = f'v{cn} 跑過了，但有照片還要先重畫（依賴：前面的照片改了，後面的跟著重畫）。' + d.get('why', '')
            return d
    gates = load(os.path.join(out, 'gates.json'), {})
    progress = load(os.path.join(out, 'progress.json'), {})
    diagnosis = load(os.path.join(out, 'diagnosis.json'), []) or []
    if progress.get('state') == 'running':
        # run_all saves progress.json at the start and end of every step (the longest takes a few minutes). One that
        # still says "running" long after was killed with its sandbox: nothing is running, and waiting never ends
        idle = time.time() - os.path.getmtime(os.path.join(out, 'progress.json'))
        if idle > STALE_RUN:
            return dict(state='RUN', why=f'{os.path.basename(cur)} 的重建被中斷了（progress.json 已經 {round(idle / 60)} 分鐘沒有更新，'
                                         '沒有東西在跑）：用同一組照片在新的版本從頭重跑',
                        steps=next_version_steps(ws, cn + 1, photos, name, reuse=out) + [me])
        return dict(state='WAITING', why=f'{os.path.basename(cur)} 還在跑', steps=[f'等它跑完，再跑：{me}'])
    # results made by older code are not results: rerun the same photos with the code of this checkout
    made_by = (gates.get('code') or progress.get('code') or {})
    if made_by.get('hash'):                            # the code's own fingerprint: uncommitted edits count as they are
        sys.path.insert(0, HERE)
        import run_all
        changed = made_by['hash'] != run_all.code_hash()
        # code changed, but not in any step this run got to (it stopped at gate 1 and the change is in the bake; or
        # only a file no step runs): the result stands, nothing is rerun (run_all.step_fingerprints)
        if changed and run_all.still_valid(out, photos):
            changed = False
    else:
        changed = code_changed_since(made_by.get('commit'))
    if changed or not (made_by.get('hash') or made_by.get('commit')):
        why = (f'{os.path.basename(cur)} 是舊的程式跑的（commit {str(made_by.get("commit"))[:7]}，之後 body3d/ 改過）'
               if changed else f'{os.path.basename(cur)} 沒有記錄是哪一版程式跑的')
        return dict(state='RUN', why=why + '：用目前的程式、同一組照片重跑（程式沒有變的步驟會沿用上一版的，從第一個有變的步驟開始）',
                    steps=next_version_steps(ws, cn + 1, photos, name, reuse=out) + [me])
    if abs(float(gates.get('ease') or 1) - EASE) > 1e-9:
        return dict(state='RUN', why=f'{os.path.basename(cur)} 是用檢查係數 {float(gates.get("ease") or 1):g} 量的，現在是 {EASE:g}'
                                      '（1 是原來的門檻，2 放寬兩倍）：同一組照片用現在的係數重量、重跑',
                    steps=next_version_steps(ws, cn + 1, photos, name, reuse=out) + [me])
    if gates.get('deliverable') and state.get('ease_i', 0) < len(rungs) - 1:
        # this rung is passed. The next, harder one is not taken by itself (the user, 2026-12-02: "x4 完成的時候Claude
        # 就應該判斷這些問題是不是x2 x1 修的掉，修不掉不能進x2 x1"): Gemini avatar_001 went from 4 to 2 to 1 in some thirty
        # versions and its head was as unlike the photos at 2 as at 4; every defect the person listed was the
        # program's, none a photo's to redraw. Claude looks at the result beside the photos and writes, in orders.json,
        # how far down this avatar may go ("ease_to": 2, or 1). Until then the avatar waits
        allowed = (orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('ease_to')
        if allowed is None or rungs[state.get('ease_i', 0) + 1] < float(allowed) - 1e-9:
            note = os.path.join(ws, 'ease.md')
            open(note, 'w', encoding='utf-8').write(
                f'球在：Claude（把成品和照片並排看：剩下的毛病收緊檢查修不修得掉；修得掉才在 orders.json 寫 ease_to）\n\n'
                f'> 由 **{agent}** 回報（執行者，{avatar}）\n\n'
                f'**{os.path.basename(cur)}：檢查係數 {EASE:g} 的四道關卡全部 0 FAIL。** 下一級是係數 {rungs[state.get("ease_i", 0) + 1]:g}'
                f'（階梯：{"、".join(f"{x:g}" for x in rungs)}；1 是原來的門檻），要 Claude 看過成品才往下收。\n\n'
                f'這一版的成品在雲端硬碟 `{drive_dir(ws, cn)}/`：它是放寬 {EASE:g} 倍通過的，還不是交付。\n')
            told = state.get('rung_told') == cn; state['rung_told'] = cn
            return dict(state='WAITING', why=f'{os.path.basename(cur)} 通過了檢查係數 {EASE:g}。要不要收到下一級由 Claude 看過成品決定（不是自動往下）：'
                                             '成品剩下的毛病如果不是照片畫得更準就能好的，收緊只是白畫',
                        steps=([] if told else [message_step(ws, agent, note, [os.path.join(out, 'gates.json')], title=f'係數{EASE:g}全過_等Claude看成品')])
                        + [f'{me} --wait {MESSAGE_WAIT}   # 等 {MESSAGE_WAIT} 分鐘再問一次；Claude 決定之後它會印下一步'])
        # allowed: the next rung, with the same photos (the user, 2026-12-01: "從4倍check 過了，換2倍check，再1倍check").
        # What it makes at this rung stays in its version, to be looked at
        passed = EASE
        step_to = state.get('ease_i', 0) + 1
        if (orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('ease_straight'):
            # straight to the rung "ease_to" names, not one by one (the person, 2026-12-04, Gemini avatar_001 passed
            # x4 at v135: 「X4 會誤差很大，是不是用X1」「之前不錯的是x1，就用x1」): the photos x1 sends back would
            # be sent back at x2 first, and drawn twice
            step_to = max(step_to, max(i for i, x in enumerate(rungs) if x >= float(allowed) - 1e-9))
        state['ease_i'] = step_to
        nxt = rungs[state['ease_i']]
        note = os.path.join(ws, 'ease.md')
        open(note, 'w', encoding='utf-8').write(
            f'球在：{agent}（照 next_step 的下一步做）\n\n> 由 **{agent}** 回報（執行者，{avatar}）\n\n'
            f'**{os.path.basename(cur)}：檢查係數 {EASE:g} 的四道關卡全部 0 FAIL。** 接著用係數 {nxt:g} 再量同一組照片'
            f'（階梯：{"、".join(f"{x:g}" for x in rungs)}；1 是原來的門檻）。\n\n'
            f'這一版的成品在雲端硬碟 `{drive_dir(ws, cn)}/`：它是放寬 {EASE:g} 倍通過的，還不是交付。\n')
        os.environ['AVATAR_EASE'] = str(nxt); EASE = nxt
        # a passed rung is not a round that failed: the next rung's rounds are its own (Gemini v074, 2026-12-01: the first
        # run at coefficient 2 was stopped as "5 rounds without a result", four of them from before coefficient 4 passed)
        state['rounds_from'] = cn + 1
        return dict(state='RUN', why=f'{os.path.basename(cur)} 通過了檢查係數 {passed:g}：換下一級 {nxt:g}，同一組照片再量',
                    steps=[message_step(ws, agent, note, [os.path.join(out, 'gates.json')], title=f'係數{passed:g}全過')]
                    + next_version_steps(ws, cn + 1, photos, name, reuse=out) + [me])
    if gates.get('deliverable'):
        return dict(state='DONE', why=f'{os.path.basename(cur)}：四道關卡全部 0 FAIL，四包都是好的', steps=[
            '照 docs/SOP.md#可以交付了嗎 做交付檢查：逐項看需複核（WARN）記在 Issue；在 Yoga2 匯入 GLB 截圖（站姿、抬手）',
            f'交付：{os.path.join(out, "deliver")} 四包 + {os.path.join(out, "client")}'])
    # once, to the end (the user, 2026-12-01: "放寬之後，整個可以跑完，我們可以有全局，知道整個問題是卡在哪裡，這裡的問題可能不是
    # 在這裡解，要系統解"): a run that stopped at a gate is run again with --force into its own folder, all four gates,
    # the GLB and the fit report, and Claude is sent what they say. Which of the photo items show in the result, and
    # which defects of the result no photo item names, cannot be seen from gate 1 alone. Then the work goes on as before
    through = (orders().get(f'{(agent or "").lower()}/{avatar}') or {}).get('through')
    stopped_early = any(v['FAIL'] for v in gates.get('gates', {}).values()) and not any(k.startswith('4') for k in gates.get('gates', {}))
    if through and state.get('through') != through and stopped_early:
        whole = os.path.join(cur, 'output_through'); qq = shlex.quote
        if not os.path.exists(os.path.join(whole, 'gates.json')):
            return dict(state='RUN', why=f'Claude 要看全局：{os.path.basename(cur)} 停在關卡，用同一組照片加 --force 跑到最後'
                                          '（四道關卡、GLB、成品和原圖的比對都做出來；照片不用改，結果另外放，不影響原本的結果）',
                        steps=[run_cmd(photos, whole, name, reuse=out) + ' --force', me])
        state['through'] = through
        note = os.path.join(ws, 'through.md')
        gt = (load(os.path.join(whole, 'gates.json'), {}) or {}).get('gates', {})
        open(note, 'w', encoding='utf-8').write(
            f'球在：{agent}（照 next_step 的下一步做）\n\n> 由 **{agent}** 回報（執行者，{avatar}）\n\n'
            f'**{os.path.basename(cur)}：加 --force 跑到最後了（全局）**\n\n'
            '| 關卡 | FAIL | WARN | PASS |\n| --- | --- | --- | --- |\n'
            + ''.join(f'| {k} | {v.get("FAIL")} | {v.get("WARN")} | {v.get("PASS")} |\n' for k, v in gt.items())
            + f'\n結果在雲端硬碟 `{drive_dir(ws, cn)}/output_through/`。這一份是診斷用的，不是交付。\n')
        files = [os.path.join(whole, f) for f in ('gates.json', 'fit_report.json', 'diagnosis.json') + REVIEW[1:]
                 if os.path.exists(os.path.join(whole, f))]
        return dict(state='UPLOAD', why='全局的結果跑出來了：放上雲端硬碟，發一則訊息給 Claude，再照原本的下一步繼續', steps=[
            f'把 {whole} 整個資料夾（不含 work/）放到雲端硬碟 `{drive_dir(ws, cn)}/output_through/`',
            message_step(ws, agent, note, files + [f'{whole}/run_all.log 裡 [FAIL] 開頭的行（存成 fails_through.txt）'], title='全局_跑到最後'),
            me])
    g_ = gates.get('gates', {})
    if not any(v['FAIL'] for v in g_.values()) and progress.get('state') != 'stopped':
        # nothing failed but not deliverable: the four gates did not all run (e.g. --only / --from): run it all
        return dict(state='RUN', why=f'{os.path.basename(cur)} 沒有跑完四道關卡（沒有 FAIL，但也還不能交付）：從頭完整跑',
                    steps=next_version_steps(ws, cn + 1, photos, name, reuse=out) + [me])
    # the same FAIL item, no progress -> escalate (the executor does not decide this). A retry makes progress when it
    # fails fewer items or gets to a later gate: a small redraw that fixes some photos keeps going (R52: ChatGPT
    # escalated after fixing 5 of 7). Only runs of the same code count: after an update the new SOP gets its own
    # tries (R48: the same photos rerun on new code, with a new arm reference, escalated before anyone redrew with it)
    import escalate
    kept = [ALL33[0]] if front_released(ws, cn, photos, state) else []      # rule 4: the released front photo stays
    # ... and so do the back and the two sides of a released round (ChatGPT avatar_001 v161: the sheet had them drawn again)
    kept += [x for x in reviewed_photos(photos, state) if x not in kept]
    history = state.setdefault('runs', [])
    items = fail_items(out)
    code = made_by.get('hash') or made_by.get('commit')
    if not history or history[-1].get('out') != out:
        history.append(dict(out=out, photos=photos, fail=items, asked=asked_items(diagnosis, items, kept), code=code, reached=reached(gates),
                            at=datetime.datetime.now().astimezone().isoformat(timespec='seconds')))
    # a run whose escalation Claude answered with a fix is not escalated again on the same results: the fix is tried
    # first (ChatGPT avatar_001 v159, 2026-12-06: PR 379 merged, pulled, and the next step raised the same "stuck"
    # escalation on the same v159 results, so the new retouch sheet was never drawn)
    repeated = [] if state.get('answered_out') == out else stuck([r for r in history if r.get('code') == code])
    reason = escalate.REASONS[1] if repeated else None
    reason = reason or escalate.auto_reason(diagnosis, progress, gates)
    first = sorted(diagnosis, key=lambda d: d.get('order', 99))[0] if diagnosis else None
    sheet = os.path.join(out, 'ai_fix_request', 'photos')
    if kept and first and first['owner'] == '照片' and any(os.path.exists(os.path.join(sheet, k + '.jpg')) for k in kept):
        # run_all wrote the sheet without knowing which photo was released: write it again without that photo.
        # Nothing left on it: the answer below is a message to Claude, not a redraw of the released photo
        sys.path.insert(0, HERE)
        import ai_request
        if ai_request.make(photos, out, diagnosis, released=kept) is None:
            reason = reason or '沒過的只剩放行的照片（正面照，或一輪放行的正面、背面、兩張側面）：它們不可以改（一定要遵守的第 4 條），要 Claude 看是檢查的問題還是要重新複核'
    if not reason and first and first['owner'] == '照片' and stale_reversed(photos, sheet):
        # a sheet written before 2.66.13 hands a close-up drawn the wrong way round back as its base (ChatGPT
        # avatar_001 v121-v125): write it again, so the base is the spec head and the sheet says so
        sys.path.insert(0, HERE)
        import ai_request
        ai_request.make(photos, out, diagnosis, released=kept)
    if not reason and first and first['owner'] == '照片' and os.path.exists(os.path.join(out, 'ai_fix_request', 'AI修圖單.md')):
        new = vdir(ws, cn + 1)
        req = os.path.join(out, 'ai_fix_request')
        redo = sorted(os.listdir(os.path.join(req, 'photos')))
        order_ = orders().get(f'{(agent or "").lower()}/{avatar}') or {}
        sheet_pasted(req, photos, bool(order_.get('stance')), model=figure_model(order_, state), cache=os.path.join(ws, 'model'),
                     look=os.path.join(vdir(ws, cn), guides_look_sheet()))
        sheet_words(req, (order_.get('model') or {}).get('person'))
        wide = sheet_on_canvas(req, order_.get('canvas'), order_.get('tool_size'))
        return dict(state='RETOUCH', why=f'照片的問題（{first["item"]}，信心{first["confidence"]}）', steps=[
            f'照 {os.path.join(req, "AI修圖單.md")} 最後一節「交給生圖工具的話」，一張一張交給生圖 AI：那一張的那一段話加上它列的圖，照單重畫：{"、".join(redo)}'
            + ((f'。**交給生圖工具的圖用 {wide} 裡同檔名的那一張**（已經整張放大成生圖工具出的大小；修圖單最後一節有說明）'
                if os.path.basename(wide).startswith('tool_') else
                f'。**交給生圖工具的圖用 {wide} 裡同檔名的那一張**（已經放在 {os.path.basename(wide).split("_")[-1]} 的畫布上，'
                '人物的大小和位置才會和畫出來的一致；修圖單最後一節有說明）') if wide else ''),
            f'mkdir -p {q(new + "/photos")} && cp {q(photos)}/*.jpg {q(new + "/photos")}/   # 先複製整組，再用重畫好的覆蓋那 {len(redo)} 張',
            f'把重畫好的照片（同檔名）放進 {new}/photos',
            run_cmd(f'{new}/photos', f'{new}/output', name), me])
    if not reason and first and first['owner'] != '照片' and os.path.exists(os.path.join(out, 'ai_code_request', 'AI改code單.md')):
        return dict(state='CODE', why=f'程式的問題（{first["item"]}，信心{first["confidence"]}）', steps=[
            f'照 {os.path.join(out, "ai_code_request", "AI改code單.md")} 在 {REPO} 開分支、補檢查、改程式、驗收（兩組完美照片全部通過）',
            '開 PR 給 Claude review（用 .github/pull_request_template.md），記下 PR 編號 N',
            f'{me} --waiting-pr N   # 登記等待；合併後 next_step 會叫你 pull、重跑'])
    # escalate: write the issue body
    reason = reason or escalate.REASONS[0]
    tried = '；'.join(f'{os.path.basename(os.path.dirname(r["out"]))}：{len(r.get("fail", []))} 項 FAIL' for r in history[-4:])
    body = escalate.body(out, agent, avatar, tried=f'最近幾輪：{tried}。重複出現的 FAIL：{"、".join(sorted(repeated)) or "無"}',
                         reason=reason)
    body = (f'球在：Claude（求救）\n\n> 由 **{agent}** 發（執行者，{avatar}）\n\n'
            f'**資料**：雲端硬碟 `{drive_dir(ws, cn)}`（照片與結果包，用 Google Drive 連結器讀）\n\n' + body)
    issue = os.path.join(ws, 'issue.md')
    open(issue, 'w', encoding='utf-8').write(body)
    title = f'[{agent}] [SOP] {avatar}：{reason}'       # who did it, visible in every list (docs/Project-Loop.md#誰做的)
    # everyone has GitHub (docs/Project-Loop.md#三個角色怎麼操作): the executor posts it itself, with gh or its
    # GitHub connector (R33-R47: no gh, the step could not run, the issue waited for a person)
    open(os.path.join(ws, 'issue_title.txt'), 'w', encoding='utf-8').write(title)
    return dict(state='ESCALATE', why=reason, steps=[
        message_step(ws, agent, issue, title='求救'),
        f'確認這一版的結果包已在雲端硬碟 {drive_dir(ws, cn)}',
        f'{me} --waiting-message   # 登記等待；Claude 改好程式後 next_step 會叫你 pull、重跑'])


def look_copy(vs, photos, new, given=None):
    """the shell command that puts her look into version folder `new`, for a front photo drawn again: her old front
    photo as LOOK and her old enlarged heads in LOOK_HEADS (vs: the versions so far, photos: the newest photos). An
    order's `look` (given) is her original look: it alone, no old close-ups (every photo drawn since carries the model)"""
    q = shlex.quote
    look = os.path.join(new, LOOK)                     # (the user, 2026-11-29: the front photo has to match its guide too)
    if given:
        return f'cp {q(given)} {q(look)}'
    # drawn again once already: the look is the first one (kept in the version that redraw began in), not the
    # redraw. Gemini's v036 front photo passed every check and was another person (the user, 2026-11-30)
    kept = [os.path.join(d, LOOK) for _, d in reversed(vs) if os.path.isfile(os.path.join(d, LOOK))]
    src = kept[0] if kept else os.path.join(photos, ALL33[0] + '.jpg')
    # the old close-ups too (Gemini, 2026-11-30: the close-ups were drawn from the small face of the new
    # full-body photo, four generations of image-to-image, and the look and the rendering drifted): from the
    # photos the first look came from
    first = [n_ for n_, d in vs if os.path.isfile(os.path.join(d, LOOK))]
    heads = [os.path.join(d, LOOK_HEADS) for _, d in reversed(vs) if os.path.isdir(os.path.join(d, LOOK_HEADS))]
    if not heads:
        older = [os.path.join(d, 'photos') for n_, d in vs if (not first or n_ < first[0]) and has_photos(os.path.join(d, 'photos'))]
        heads = [older[-1] if older else photos]
    return (f'mkdir -p {q(os.path.join(new, LOOK_HEADS))} && cp {q(src)} {q(look)} && '
            f'cp {q(heads[0])}/head_*.jpg {q(os.path.join(new, LOOK_HEADS))}/')


def unlock_for_wear(ws, state, order, n):
    """True when an order gives the figure another hair or other clothes than the model on record wears, and that
    model's lock is lifted: the front loop starts over on the model of the order's build, and the model is fitted,
    whole, to the first front photo drawn on it. A locked model is the model of what it wore when it was fitted.
    ChatGPT avatar_001, 2026-12-03 (the person: 「Trigger ChatGPT restart」; tried on a copy of its folder before the
    order was merged): its model was fitted on 2026-11-30 to a front photo drawn on the bald, bare model, with the head
    made as large as her head and hair together (head-v 1.0, head-h 0.74). The order that gave her the model's hair and
    clothes drew its first guide on that model: the hair on a head that already had the size of her hair. Gemini's
    figure had no fitted model when its order came, so nothing showed there"""
    lock_path = os.path.join(ws, 'model_lock.json'); lock = load(lock_path) or {}
    fitted = (state.get('front_loop') or {}).get('model') or state.get('model_fit')
    if not lock and not fitted:
        return False
    had = lock.get('build') if lock else (load(os.path.join(ws, 'model', f'fitted_{fitted}', 'model.json')) or {}).get('build')
    wear = lambda b: tuple((b or {}).get(k) for k in ('hair', 'top', 'bottom'))
    if wear(order.get('model')) == wear(had):
        return False
    for k in ('front_loop', 'model_fit', 'front_ok', 'front_ok_by', 'front_review'):
        state.pop(k, None)
    if os.path.isfile(lock_path):                      # kept, not deleted: what the older versions were built on
        os.replace(lock_path, os.path.join(ws, f'model_lock_before_v{n:03d}.json'))
    return True


def figure_model(order_, state):
    """the model of this figure, as guides.the_model takes it: the build of its order, and for a figure whose model
    follows its front photo the model fitted to that photo (the digest kept in the state's front_loop)"""
    order_ = order_ or {}; state = state or {}
    model = dict(order_.get('model') or {})
    if order_.get('follow') or (state.get('staged') or {}).get('follow'):
        model['follow'] = True
        fitted = (state.get('front_loop') or {}).get('model')
        if fitted:
            model['fitted'] = fitted
    if order_.get('face'):                              # the face Claude tuned on the close-ups: the guides are drawn on the model that carries it
        model['face'] = order_['face']
    hair_from_order(state, order_)
    if state.get('hair_fit'):                           # the hair tuned to the photos drawn so far (hair_tune, decision 33)
        model['hair_fit_base'] = model.get('hair_fit'); model['hair_fit'] = state['hair_fit']
    return model or None


# what each image on a retouch sheet is, and how the image tool is to use it: the base it draws on, the photo it drew
# before, a mark to read and not to draw
BASES_EN = {'應該的樣子': ('the full-body photo of the same angle with its head enlarged 4 times (so it is blurred)',
                       'draw on it in place: the size, place and direction of the head, the outline of the hair, and where the '
                       'eyes, nose, mouth and ears are stay as they are; only make the details sharp'),
            '模型底圖': ("the body model wearing its hair and clothes, as this photo's camera sees it; its skin and face are grey",
                     "draw on it in place: the outline of the person, the shape of the hair and the edges of the clothes as the model's; "
                     "place, size and pose unchanged. Replace the grey skin and face with this "
                     "person's face and skin; leave no point, no grey and no model surface"),
            '貼圖底圖': ("the photos already drawn, laid on the model and seen from this photo's camera; grey is where no photo gave colour",
                     'draw on it in place: place, size, pose and the edges of the clothes unchanged; replace the grey, the seams '
                     'and the specks with clean skin or cloth')}
MARKS_EN = {'輪廓上限': 'the green line is the hull carved from the level photos, an upper bound: the whole person inside it and '
                    'thinner than it. Read the line only; do not draw the green line, and do not draw the person in its shape',
            '手臂位置': 'orange is where the arms are and which way they point: draw the arms on it. Read it only; do not draw the orange',
            '腳的位置': 'where the feet are: draw the feet there. Read it only; do not draw the mark',
            '應該的身形': 'the outline the body should have: its widths as here. Read it only; do not draw it'}
BASES = {'應該的樣子': ('同一個角度的全身照，頭的部分放大 4 倍（所以模糊）',
                    '在它上面原地畫：頭的大小、位置、朝向、頭髮的外形，眼睛、鼻子、嘴巴、耳朵的位置都不動，只把細節畫清楚'),
         '模型底圖': ('人體模型戴著頭髮、穿著衣服，從這張照片的相機看到的樣子；皮膚和臉是灰色',
                  '在它上面原地畫：人物的外輪廓、頭髮的外形、衣服的邊都照模型；位置、大小、姿勢都不變。'
                  '灰色的皮膚和臉換成這個人的臉和膚色，成品上不留任何點、灰色或模型的表面'),
         '貼圖底圖': ('已經畫好的照片貼到模型上，從這張照片的相機看到的樣子；灰色是沒有顏色的地方',
                  '在它上面原地畫：位置、大小、姿勢、衣服的邊都不變；灰色、接縫和雜點換成乾淨的皮膚或衣服')}
MARKS = {'輪廓上限': '綠線是從水平的照片雕出來的外殼，是上限：人物整個在綠線以內、比綠線瘦。只看線，不要把綠線畫進照片，也不要把人畫成綠線的形狀',
         '手臂位置': '橘色是手臂應該在的位置和方向：手臂照它畫。只看位置，不要把橘色畫進照片',
         '腳的位置': '腳應該在的位置：腳照它畫。只看位置，不要把標記畫進照片',
         '應該的身形': '身體應該的外形：身體的寬窄照它。只看外形，不要把它畫進照片'}
LIGHT_SOURCE = ('同一個光源方向（固定在人身上，不跟著鏡頭轉）',
                '同樣的光（照場景第 2 條：從四周每個方向均勻地照，固定在人身上，不跟著鏡頭轉；臉的左右一樣亮，沒有影子也沒有反光）')


def sheet_words(req, person=None):
    """the words for the image tool, photo by photo, written on a retouch sheet once: what to do, the scene
    (guides.scene_words: the studio, its light, this photo's camera), each image it is handed and how to use it (the
    base it draws on, the photo it drew before, a mark to read and not to draw: at most three), what to mend, what not
    to do. The person, 2026-12-05: 「給AI 生圖的文字要交代場景、每張參考圖怎麼用，重寫一次」. Before this a sheet was
    handed whole for every photo: what to mend for all eight, a base it never named as the base, and "the same light
    source direction", a lamp on one side (Gemini avatar_001 v174-v176: the close-ups 12-23 / 255 apart, the light on
    one side of each face). The photos it was written for"""
    md = os.path.join(req, 'AI修圖單.md'); mark = '## 交給生圖工具的話（一張一段）'
    try:
        if not os.path.isfile(md):
            return []
        text = open(md, encoding='utf-8').read()
        if mark in text:
            return []
        text = text.replace(*LIGHT_SOURCE)
        names = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(req, 'photos')) if f.endswith('.jpg'))
        if not names:
            return []
        sys.path.insert(0, HERE)
        import guides
        guides.PERSON = person or guides.PERSON_PLAIN
        refs = sorted(os.listdir(os.path.join(req, 'reference'))) if os.path.isdir(os.path.join(req, 'reference')) else []
        out = [mark, '',
               '**每一張分開交給生圖工具**：它那一段話（一字不改），加上那一段列的圖（最多 3 張，照列的順序），不多不少。'
               '整份修圖單是給你（執行者）看的，不要整份交給生圖工具。三張都是第一次畫這一張時的圖：上一次畫的那張不交給生圖工具（重畫就是照底圖重新畫一張）。', '']
        for n in names:
            sec = re.search(rf'^## \d+\. {re.escape(n)}\.jpg\n(.*?)(?=^## |\Z)', text, re.M | re.S)
            whats = re.findall(r'\*\*問題\*\*：(.*)', sec.group(1)) if sec else []
            hows = re.findall(r'\*\*怎麼修\*\*：(.*)', sec.group(1)) if sec else []
            mine = [r for r in refs if r.startswith(n + '_')]
            base = next(((r, k) for r in mine for k in BASES if r.startswith(f'{n}_{k}')), None)
            marks = [(r, k) for r in mine for k in MARKS if r.startswith(f'{n}_{k}')]
            # the first image is the model, matching to the pixel; then the drawings nearest it, nearest first (the person,
            # 2026-12-05: 「第一張就是可以100% match 的模型圖（放大也是4倍解析的模型圖）」, 「第二張是最接近的第一張之前產生的圖，
            # 第三張是最接近的第二張之前產生的圖」)
            imgs, en = [], []
            head_model = f'{n}_模型的頭.png' if f'{n}_模型的頭.png' in mine else None
            if head_model:
                imgs.append((f'底圖 `reference/{head_model}`', '模型的頭，同一個角度、和這張放大圖完全一樣的框，用 4 倍解析度直接畫的。在它上面原地畫：'
                             '頭的大小、位置、朝向、臉型和下巴、耳朵、髮型和髮髻都照它；灰色的皮膚和臉換成這個人的臉和膚色，成品上不留灰色。'))
                en.append((f'Base image `reference/{head_model}`', "the model's head from the same angle, in exactly this picture's frame, drawn "
                           'at 4 times the resolution. Draw on it in place: the size, place and direction of the head, the shape of the face '
                           "and chin, the ears, the hair style and the bun all as in it; replace the grey skin and face with this person's "
                           'face and skin, leaving no grey.'))
            elif base:
                imgs.append((f'底圖 `reference/{base[0]}`', f'{BASES[base[1]][0]}。{BASES[base[1]][1]}。'))
                en.append((f'Base image `reference/{base[0]}`', f'{BASES_EN[base[1]][0]}. {BASES_EN[base[1]][1][:1].upper()}{BASES_EN[base[1]][1][1:]}.'))
            views = f'{n}_模型的五個方向.png' if f'{n}_模型的五個方向.png' in mine else None
            src_ = next((r for r in mine if r.startswith(f'{n}_來源_')), None)
            if views:
                imgs.append((f'`reference/{views}`', '模型的五個方向：只當參考，讓它知道身體從別的方向看有多厚（胸、臀、腰照模型）；不要照著它畫成一張圖。'))
                en.append((f'`reference/{views}`', 'the model from five sides: a reference only, so you know how deep the body is (chest, '
                           'hips and waist as in the model); do not draw it as a picture.'))
            elif src_ and n.startswith('head_'):
                imgs.append((f'`reference/{src_}`', '同角度的全身照：這個人在這個角度的臉、膚色、髮色和髮絲照它；構圖、頭的大小和位置不照它，照底圖。'))
                en.append((f'`reference/{src_}`', "the full-body photo of the same angle: this person's face, skin, hair colour and "
                           'strands at this angle as in it; not its framing, nor the size and place of the head: those follow the base image.'))
            elif src_:
                imgs.append((f'`reference/{src_}`', '這一張第一次畫時照的那張照片：這個人的臉、膚色、髮色、衣服的顏色和布料照它；'
                             '它的角度、位置和大小不要照，照底圖。'))
                en.append((f'`reference/{src_}`', 'the photo this one was first drawn from: this person\'s face, skin, hair colour, the '
                           'colour and fabric of the clothes as in it; not its angle, place or size: those follow the base image.'))
            # the third: the photo to be improved, as it is now (the person, 2026-12-05: 「重畫就是把第三張換成現有的，要改善的圖」);
            # the front and the back as when first drawn (「正面背面，不能套用要改善的圖」)
            if n in (guides.FULL[0], guides.FULL[180]):
                look_ = f'{n}_長相表.jpg' if f'{n}_長相表.jpg' in mine else None
                front_ = f'{n}_正面照.jpg' if f'{n}_正面照.jpg' in mine else None
                if look_:
                    zh_ = ('長相表：這個人原本的樣子，裁成三塊（放大的頭、上衣、褲子）。臉、表情、眉毛、髮型髮色、膚色、'
                           '衣服的款式和顏色照它；**身材、姿勢、頭的大小、五官的位置不要照它，照模型圖**')
                    imgs.append((f'`reference/{look_}`', zh_))
                    en.append((f'`reference/{look_}`', guides.use_en(zh_)))
                if front_:
                    imgs.append((f'`reference/{front_}`', '正面照：**這是同一個人**，臉、髮型、膚色、衣服的款式和顏色要和它一模一樣；'
                                 '它是從前面看的：角度、姿勢、位置和大小不要照它，照底圖'))
                    en.append((f'`reference/{front_}`', 'the front photo: the same person; face, hair style, skin, the cut and colour of the '
                               'clothes exactly as in it. It is seen from the front: not its angle, pose, place or size, those follow the base image.'))
            else:
                # a photo drawn before it, never the drawing to improve (the person, 2026-12-06: 「重畫改成真的完全重畫，不要給上次
                # 錯誤的」: the image tool handed that drawing back unchanged, Gemini avatar_001 v182)
                third_ = next((r for r in mine if r.startswith(f'{n}_參考_')), None)
                if third_:
                    imgs.append((f'`reference/{third_}`', '之前畫好的照片：這是同一個人，臉、膚色、髮色和髮絲、衣服的顏色和布料照它；'
                                 '它是從別的角度拍的：人朝的方向、頭的角度、構圖、頭髮和身體的形狀不照它，照底圖。'))
                    en.append((f'`reference/{third_}`', "a photo drawn before: the same person; face, skin, hair colour and strands, the "
                               'colour and fabric of the clothes as in it. It is taken from another angle: not the way the person faces, '
                               'the angle of the head, the framing, nor the shape of the hair or body: those follow the base image.'))
            # the mark images (the hull's green line, the arms, the feet) are for review, not for the tool (2026-12-05:
            # 「不需要再給它點點的這些圖」)
            key = {'模型底圖': 'whole_prompt', '貼圖底圖': 'pasted_prompt'}.get(base[1]) if base else None
            items = [re.sub(r'（[^（）]*信心[^（）]*）$', '', w.strip()) for w in whats]
            problem = '；'.join(dict.fromkeys(items))
            said = items + [h.replace(*LIGHT_SOURCE) for h in hows]
            out += [f'### `{n}.jpg`', '', guides.tool_words(
                n, f'重畫這一張照片（{n}）。', imgs, guides.prompt_body(key) if key else None, guides.fix_words(said), problem,
                dict(task=f'Draw this photo again ({n}). {guides.AGAIN_EN}', images=en, how=guides.prompt_body(key, True) if key else None,
                     fixes=guides.fix_words(said, True))), '']
        open(md, 'w', encoding='utf-8').write(text.rstrip('\n') + '\n\n' + '\n'.join(out))
        return names
    except Exception:
        return []


def guides_look_sheet():
    """the file name of a version's look sheet (guides.LOOK_SHEET), without importing guides at the top"""
    sys.path.insert(0, HERE)
    import guides
    return guides.LOOK_SHEET


def sheet_pasted(req, photos, stance=False, model=None, cache=None, look=None):
    """the pasted guide of every photo on a retouch sheet that was drawn from one (the diagonals, the top view, the
    tilted rings) into its reference folder, and what to do with it written on the sheet; the photos it was made
    for. A sheet used to say in words what to change, and the image tool drew something else (Gemini avatar_001
    v096: the back of the top). The guide shows it: the level photos on the model, from this photo's camera"""
    done = []
    try:
        sys.path.insert(0, HERE)
        import cv2
        import guides
        md = os.path.join(req, 'AI修圖單.md'); mark = '## 貼圖底圖'
        if not os.path.isfile(md) or any(m_ in open(md, encoding='utf-8').read() for m_ in (mark, '## 模型底圖')):
            return done
        # the figure's own model, before anything is drawn on it. The person, 2026-12-03, on a guide Claude had made with the
        # default body: 「這個不對！」. This sheet had the same fault: guides.pasted_guide draws on whatever model the process
        # holds, and nothing here had loaded this figure's (ChatGPT avatar_001 v114: the base handed to the image tool was
        # the default body's to the pixel, 1.9 % of the figure off the fitted model's)
        guides.the_model(model, cache)
        base_ = '模型底圖' if guides.model_only() else '貼圖底圖'       # what the file is called is what it is
        for f in sorted(os.listdir(os.path.join(req, 'photos'))):
            n = os.path.splitext(f)[0]
            if not (n == 'top' or n.split('_')[0] in ('el30', 'low20') or (n in guides.FULL.values() and (int(n[3:6]) % 90 or guides.model_only()))):
                continue
            with guides.plain():                       # the model's picture alone: the points are for review
                pic, share = guides.pasted_guide(photos, n, stance, os.path.join(req, 'shape_cache'))
            if pic is None:
                continue
            os.makedirs(os.path.join(req, 'reference'), exist_ok=True)
            cv2.imwrite(os.path.join(req, 'reference', f'{n}_{base_}.png'), pic); done.append(n)
        P_ = guides.Photos(photos); on_sheet = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(req, 'photos'))}
        for n in sorted(on_sheet):
            # the second image, as when the photo was first drawn (guides.retouch_second): the model from five sides for
            # the front and the back, else the photo it is drawn from, as it is now (the person, 2026-12-05: 「重畫就是把
            # 第三張換成現有的，要改善的圖」: the third is the photo to be improved)
            try:
                second = guides.retouch_second(n)
                if second == guides.SHEET_FILE:
                    os.makedirs(os.path.join(req, 'reference'), exist_ok=True)
                    cv2.imwrite(os.path.join(req, 'reference', f'{n}_模型的五個方向.png'), guides.model_views())
                elif second and os.path.isfile(os.path.join(photos, second + '.jpg')):
                    os.makedirs(os.path.join(req, 'reference'), exist_ok=True)
                    shutil.copy2(os.path.join(photos, second + '.jpg'), os.path.join(req, 'reference', f'{n}_來源_{second}.jpg'))
                # the front and the back photo are drawn again with all three as at first, not the photo to improve (the
                # person, 2026-12-05: 「正面背面，不能套用要改善的圖」): the front with her look sheet, the back with the front photo
                if n == guides.FULL[0] and look and os.path.isfile(look):
                    shutil.copy2(look, os.path.join(req, 'reference', f'{n}_長相表.jpg'))
                if n == guides.FULL[180] and os.path.isfile(os.path.join(photos, guides.FULL[0] + '.jpg')):
                    shutil.copy2(os.path.join(photos, guides.FULL[0] + '.jpg'), os.path.join(req, 'reference', f'{n}_正面照.jpg'))
                third = guides.retouch_third(n)    # never the drawing to improve (2026-12-06: 「不要給上次錯誤的」)
                if third and os.path.isfile(os.path.join(photos, third + '.jpg')):
                    os.makedirs(os.path.join(req, 'reference'), exist_ok=True)
                    shutil.copy2(os.path.join(photos, third + '.jpg'), os.path.join(req, 'reference', f'{n}_參考_{third}.jpg'))
            except Exception:
                pass
        for f in sorted(os.listdir(os.path.join(req, 'photos'))):
            n = os.path.splitext(f)[0]
            if n.startswith('head_') and n[5:8].isdigit():  # the model's head at the close-up's framing (2026-12-05: 「一定要有模型圖」)
                try:
                    mh = guides.model_head(guides.Photos(photos), int(n[5:8]))
                    if mh is not None:
                        os.makedirs(os.path.join(req, 'reference'), exist_ok=True)
                        cv2.imwrite(os.path.join(req, 'reference', f'{n}_模型的頭.png'), guides.hair_seen(mh, int(n[5:8])))
                except Exception:
                    pass
        if done and guides.model_only():
            # a model that wears everything: no photo is laid on it (the person, 2026-12-03: 「輪廓圖不要照片了」)
            open(md, 'a', encoding='utf-8').write(
                f'\n\n## 模型底圖\n\n' + '、'.join(f'`reference/{n}_模型底圖.png`' for n in done) + '：'
                '模型（戴著頭髮、穿著衣服）從這張照片的相機看到的樣子，和畫這張照片時的輪廓圖一樣，上面沒有照片。**重畫時把它當底圖交給生圖工具**，'
                '連同上一次畫的這張：身體的大小和位置、頭髮的外形、衣服的邊都照底圖；「怎麼修」那幾句是在說底圖和上一次畫的差在哪裡。'
                '交給生圖工具的話在最後一節「交給生圖工具的話（一張一段）」。\n')
        elif done:
            open(md, 'a', encoding='utf-8').write(
                f'\n\n{mark}\n\n' + '、'.join(f'`reference/{n}_貼圖底圖.png`' for n in done) + '：'
                '已經畫好的水平照貼到模型上、從這張照片的相機看到的樣子（灰色是照片沒有顏色的地方）。**重畫時把它當底圖交給生圖工具**，'
                '連同上一次畫的這張：身體的大小和位置、衣服的邊、皮膚露出的範圍都照底圖；「怎麼修」那幾句是在說底圖和上一次畫的差在哪裡。'
                '交給生圖工具的話在最後一節「交給生圖工具的話（一張一段）」。\n')
    except Exception:
        pass
    return done


def stale_reversed(photos, sheet):
    """a close-up on the sheet (its photos/ folder) that is still the photo drawn the wrong way round
    (ai_request.facing_reversed against the spec head): the sheet was written by a program that handed it back"""
    if not os.path.isdir(sheet):
        return False
    try:
        sys.path.insert(0, HERE)
        import cv2
        import ai_request
    except ImportError:
        return False
    for f in sorted(os.listdir(sheet)):
        m = re.match(r'head_(\d{3})deg\.jpg$', f)
        if m and int(m.group(1)) in ai_request.FULL:
            ref = ai_request.closeup_reference(photos, int(m.group(1)))
            if ai_request.facing_reversed(cv2.imread(os.path.join(sheet, f)), ref):
                return True
    return False


def sheet_on_canvas(req, canvas, scale_to=None):
    """the photos and the references of a retouch sheet on the canvas of an image tool that cannot give the frame of
    the flow, as the guides of a stage are (guides.on_canvas); the folder they are in, or None when there is nothing
    to do. ChatGPT avatar_001 v101: the sheet held the 1024 photos only, the tool drew on 1254, the redrawn 315 deg
    photo came out 15.6 % too tall and touched the edge, and a dozen items of gate 1 followed it"""
    if scale_to:
        return sheet_scaled(req, int(scale_to))
    if not canvas:
        return None
    try:
        sys.path.insert(0, HERE)
        import cv2
        import guides
        dst = os.path.join(req, f'canvas_{int(canvas)}'); n = 0; size = None
        for sub in ('photos', 'reference'):
            for f in sorted(os.listdir(os.path.join(req, sub))) if os.path.isdir(os.path.join(req, sub)) else []:
                im = cv2.imread(os.path.join(req, sub, f))
                if im is None or im.shape[0] != im.shape[1] or im.shape[0] >= canvas:
                    continue                       # a composite picture to look at, or already as large: as it is
                os.makedirs(os.path.join(dst, sub), exist_ok=True); size = im.shape[0]
                cv2.imwrite(os.path.join(dst, sub, f), guides.on_canvas(im, int(canvas)), [cv2.IMWRITE_JPEG_QUALITY, 95]); n += 1
        if not n:
            return None
        for sub in ('photos', 'reference'):           # both there, empty or not: the sheet names both (ChatGPT 0258)
            os.makedirs(os.path.join(dst, sub), exist_ok=True)
        md = os.path.join(req, 'AI修圖單.md'); text = open(md, encoding='utf-8').read(); mark = '## 交給生圖工具的圖（畫布）'
        if mark not in text:
            m = (int(canvas) - size) // 2
            open(md, 'w', encoding='utf-8').write(text.rstrip('\n') + f'\n\n{mark}\n\n'
                f'你的生圖工具只出 {int(canvas)} × {int(canvas)}，照片是 {size} × {size}。直接把 {size} 的照片交給它，'
                f'它會把人物畫大去填滿畫面（ChatGPT avatar_001 v101：重畫的那張高了 15.6%、碰到邊）。\n\n'
                f'- **交給生圖工具的圖，用 `{os.path.basename(dst)}/photos/` 和 `{os.path.basename(dst)}/reference/` 裡同檔名的那一張**：'
                f'它們已經放在 {int(canvas)} 的畫布正中間，外圍四邊各 {m} px 是留白。\n'
                f'- 畫的時候人物的位置和大小完全照那張圖，外圍那一圈保持白色，不要把人物畫大去填滿畫面。\n'
                f'- 畫好後程式會把外圍裁掉（不縮放），留下中間的 {size} × {size}。人物畫到外圍的部分會被裁掉。\n')
        return dst
    except Exception:                              # a sheet without its canvas copies is still a sheet
        return None


def sheet_scaled(req, size):
    """the photos and references of a retouch sheet enlarged to the only size the image tool draws (orders.json
    tool_size): the folder they are in, or None. What it draws is reduced back by photo_size.py --scale"""
    try:
        sys.path.insert(0, HERE)
        import cv2
        dst = os.path.join(req, f'tool_{size}'); n = 0
        for sub in ('photos', 'reference'):
            os.makedirs(os.path.join(dst, sub), exist_ok=True)
            for f in sorted(os.listdir(os.path.join(req, sub))) if os.path.isdir(os.path.join(req, sub)) else []:
                im = cv2.imread(os.path.join(req, sub, f))
                if im is None or im.shape[0] != im.shape[1] or im.shape[0] == size:
                    continue
                cv2.imwrite(os.path.join(dst, sub, f), cv2.resize(im, (size, size), interpolation=cv2.INTER_CUBIC),
                            [cv2.IMWRITE_JPEG_QUALITY, 95]); n += 1
        if not n:
            return None
        md = os.path.join(req, 'AI修圖單.md'); text = open(md, encoding='utf-8').read(); mark = '## 交給生圖工具的圖（放大過的）'
        if mark not in text:
            open(md, 'w', encoding='utf-8').write(text.rstrip('\n') + f'\n\n{mark}\n\n'
                f'- **交給生圖工具的圖，用 `{os.path.basename(dst)}/photos/` 和 `{os.path.basename(dst)}/reference/` 裡同檔名的那一張**：'
                '它們已經整張放大成你的生圖工具出的大小。\n'
                '- 畫好後程式會把整張縮回來（photo_size.py），不用自己改大小。\n')
        return dst
    except Exception:                              # a sheet without its copies is still a sheet
        return None


def record_way(ws, r, measured, stopper=None):
    """this decision into WS/trace.json and the page of the way the avatar went, WS/state_machine.html
    (state_page.py); the page's path, or None when it could not be written (a page never stops the work)"""
    try:
        sys.path.insert(0, HERE)
        import state_page
        vs = versions(ws)
        cn, cur = vs[-1] if vs else (0, None)
        if measured is None and cur:
            out = os.path.join(cur, 'output')
            running = (load(os.path.join(out, 'progress.json'), {}) or {}).get('state') == 'running'
            if os.path.exists(os.path.join(out, 'gates.json')) and not running:
                ph = os.path.join(cur, 'photos')
                measured = state_page.run_trace(ws, cn, out, ph if os.path.isdir(ph) else None,
                                                load(os.path.join(out, 'gates.json'), {}), fail_items(out))
        measured = measured or dict(version=cn or None)
        trace = state_page.record(ws, r, measured)
        if r['state'] == 'DRAW' and trace[-1].get('kind') == 'draw' and trace[-1].get('state') == 'DRAW' \
                and trace[-1].get('again', 1) >= SAME_ASKS and stopper:
            # (only a part of stage 1 asked for again: ChatGPT and Gemini, 2026-11-30, were stopped by the count of a
            # finished run that had been asked about nine times while it waited, on the first DRAW after it)
            # the same answer SAME_ASKS times, the photos not changed in between (the same file put back, or none
            # put at all): asking again changes nothing, and nothing else ever ended it
            asked = trace[-1]['again']
            r.clear(); r.update(stopper(f'同一個答案已經問了 {asked} 次，照片都沒有變（要畫的沒有放進來，或放回去的是同一張）。'
                                        '再問一次也是同樣的答案，所以停下來。'))
            trace = state_page.record(ws, r, dict(version=cn or None))
        return state_page.write(ws, trace)
    except Exception as error:
        print(f'（走過的路沒有記到：{type(error).__name__}: {error}）', file=sys.stderr)
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description='下一步做什麼')
    ap.add_argument('--workspace', required=True, help='這個 avatar 的資料夾：…/avatar/<chatgpt|gemini>/<avatar_NNN>')
    ap.add_argument('--avatar', help='預設：資料夾名稱（avatar_NNN）')
    ap.add_argument('--agent', help='預設：上一層資料夾名稱（chatgpt／gemini）')
    ap.add_argument('--name', help='GLB 名稱，預設：avatar 名稱')
    ap.add_argument('--waiting-issue', type=int, help='不再使用（2026-12-03）：求救放雲端硬碟的 message/，用 --waiting-message'); ap.add_argument('--waiting-pr', type=int)
    ap.add_argument('--waiting-message', action='store_true', help='登記：求救的訊息已經放到雲端硬碟 message/，等 Claude')
    ap.add_argument('--said', metavar='人的原話', help='人直接在對話框對你說的話（ok／可以／重畫 …／go／繼續），一字不改地登記；人沒說的不可以登記')
    ap.add_argument('--review-issue', type=int, help='不再使用（2026-12-03）：正面照的複核走雲端硬碟的 message/')
    ap.add_argument('--posted', metavar='NNNN_名字_標題', help='登記：這一則訊息已經放到雲端硬碟的 message/（正面照請複核、停下來等 Claude 看）。'
                    '放好了才登記')
    ap.add_argument('--uploaded', metavar='vNNN', help='登記這一版已經放到雲端硬碟（放好了才登記）')
    ap.add_argument('--wait', type=float, nargs='?', const=0, default=None, metavar='分鐘',
                    help='WAITING（等 Claude）時不馬上結束：每分鐘檢查一次，最多等這麼久就回來；不給數字就自己學沙盒的時限')
    a = ap.parse_args(argv)
    ws = os.path.abspath(a.workspace)
    a.avatar = a.avatar or os.path.basename(ws)
    a.agent = a.agent or {'chatgpt': 'ChatGPT', 'gemini': 'Gemini'}.get(os.path.basename(os.path.dirname(ws)).lower(),
                                                                       os.path.basename(os.path.dirname(ws)))
    why_not = wrong_place(a.avatar, line())
    if why_not:
        print(why_not + '。換到那個 avatar 自己的資料夾再跑（docs/Agent-Runbook.md「一個 avatar 一個環境」）。'); return 2
    a.name = a.name or a.avatar
    os.makedirs(ws, exist_ok=True); sp = os.path.join(ws, 'avatar_state.json')
    state = load(sp, {}) or {}
    if a.waiting_issue or a.waiting_pr or a.waiting_message:
        state['waiting'] = dict(kind='pr' if a.waiting_pr else 'message', number=a.waiting_pr or 0,     # --waiting-issue: a message now
                                code=current_code())   # the wait is over once the code changes (wait_answered)
        state.pop('report_to', None)
    if a.posted:
        name_ = a.posted.strip().strip('/')
        if not re.fullmatch(rf'\d{{4}}_{re.escape(a.agent.lower())}(_.*)?', name_):
            print(f'--posted {a.posted}：要寫你放到雲端硬碟的那個子資料夾的名稱（四位數編號＋你的名字，例如 0163_{a.agent.lower()}_正面照請複核）'); return 2
        at_ = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
        state.setdefault('posted_log', []).append(dict(name=name_, at=at_))
        if state.get('front_review') and not state['front_review'].get('posted'):
            state['front_review']['posted'] = name_
        else:
            for k_ in ('round', 'back', 'sides', 'heads'):
                rv_ = state.get(f'{k_}_review')
                if rv_ and not rv_.get('posted') and state.get(f'{k_}_ok') != rv_.get('digest'):
                    rv_['posted'] = name_
                    break
        if state.get('stopped') and not state.get('stop_posted'):
            state['stop_posted'] = name_
    if a.said:
        state['said'] = dict(text=a.said, at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
        state.setdefault('said_log', []).append(state['said'])      # kept: what was registered as the person's words, and when
    if a.uploaded:
        m = re.fullmatch(r'v?0*(\d+)', a.uploaded.strip())
        if not m or not os.path.exists(os.path.join(vdir(ws, int(m.group(1))), 'output', 'gates.json')):
            print(f'--uploaded {a.uploaded}：沒有這個跑完的版本（寫成 v033 這樣）'); return 2
        n_up = int(m.group(1))
        if n_up not in state.setdefault('uploaded', []):
            state['uploaded'].append(n_up)
            state.setdefault('uploaded_at', {})[f'v{n_up:03d}'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    auto_publish(ws, state)
    waited = None
    if a.wait is not None:
        hb_path = os.path.join(ws, 'wait_heartbeat.json')
        budget = wait_budget(state, hb_path, fixed=60 * a.wait if a.wait else None)
        json.dump(state, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        r, waited = wait_slice(lambda: decide(ws, a.avatar, a.agent, a.name, state), budget, hb_path)
    else:
        r = decide(ws, a.avatar, a.agent, a.name, state)
    on_claude = bool(r.pop('claude', False))
    late = half_hour(ws, state, r, a.agent, on_claude)
    if late:
        r['steps'] = r['steps'][:-1] + late + r['steps'][-1:]      # before the step that asks again
    q_me = f'{shlex.quote(sys.executable)} {shlex.quote(os.path.join(REPO, "body3d", "next_step.py"))} --workspace {shlex.quote(ws)}'
    page = record_way(ws, r, r.pop('trace', None), stopper=lambda why: stop(ws, state, a.agent, a.avatar, why, q_me))
    on_claude = bool(r.pop('claude', on_claude))        # the stop for the same answer again and again waits on Claude too
    state['last'] = dict(r, at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
    rt = state.get('report_to')                         # still shown on DONE (the last report), then cleared
    if rt and r['state'] == 'DONE':
        state.pop('report_to', None)
    json.dump(state, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    may_stop = r['state'] in ('DONE', 'WAITING', 'STOP') and not on_claude
    text = [f'# 下一步：{r["state"]}', '', f'原因：{r["why"]}', ''] + [f'{i}. `{s}`' if s.startswith(('python', 'gh ', 'mkdir', 'cd ', '/', "'"))
                                                                   else f'{i}. {s}' for i, s in enumerate(r['steps'], 1)]
    text += ['', f'**訊息**：雲端硬碟 `{message_dir(ws)}/`（一則一個子資料夾，流水編號＋發言者，例如 `0001_claude`、`0002_{a.agent.lower()}`；'
                 '文字是裡面的 `message.md`，圖片放在旁邊；編號和名字後面可以加短標題，例如 `0003_claude_正面照的回覆`）。'
                 '**開工先讀編號最大的 `NNNN_claude…`**；要回報結果、回覆 Claude，或 Claude 要的數字，'
                 f'就新增一則 `NNNN_{a.agent.lower()}_<短標題>`：**回覆也是一則訊息**。**每一則的第一行寫「球在：誰（要做什麼）」**，'
                 '誰是 Claude、人，或你自己；最新一則的第一行就是現在輪到誰。Claude 每一則都會回。不用 GitHub issue。']
    vs_ = versions(ws)
    made = (load(os.path.join(vs_[-1][1], 'output', 'gates.json'), {}) or {}) if vs_ else {}
    if str(made.get('mpfb_install') or '').startswith('installed'):
        text += ['', '**模型**：MakeHuman 擴充是這一次自動安裝的']
    df = drive_files(ws)
    if page:
        text += ['', f'**走過的路**：`{page}`（狀態圖：階段 1.1 → 1.2 → … → 四道關卡，哪一關沒過退回哪裡、每一站量到的數字和照片的小圖；'
                     '每跑一次 next_step 更新。裡面有照片的小圖：只放雲端硬碟，不要放到公開的 GitHub）']
    if df:
        if page:
            df = (df[0], df[1] + [os.path.basename(page) + '（在 avatar 的資料夾，每一版都放最新的）'])
        up = (state.get('uploaded_at') or {}).get(os.path.basename(df[0]))
        text += ['', f'**雲端硬碟**：用 Google Drive 連結器把這一版的 {"、".join(df[1])} 放到 `{df[0]}/`'
                     + (f'（你在 {up[:16].replace("T", " ")} 登記放過了；state_machine.html、next_step.md 之後有變，放最新的）' if up else '（已經放過就略過）')]
        text += ['（兩個壓縮檔：`…_photos.zip` 只有 17 張原圖；`…_results….zip` 是處理產生的全部東西。`review/` 是驗收的幾個小檔，'
                 'Claude 透過連結器只讀得到 10 MB 以下的檔案，靠它看結果。都在 `output/deliver/`。）']
    pub = state.get('published', {})
    if pub:
        last = sorted(pub)[-1]
        text += ['', f'資料：{last} 已上傳 {pub[last]["url"]}']
    if state.get('publish_error'):
        text += ['', f'注意：{state["publish_error"]}（下次跑 next_step 會再試；一直失敗就照 ESCALATE 發 issue）']
    if on_claude:
        if waited is not None:
            text += ['', f'這次等了 {round(waited / 60, 1)} 分鐘，GitHub 上還沒有 Claude 的修正。']
        text += ['', '**再跑一次上面的指令繼續等（不要停下來問人）。**沒有任何東西會主動通知你：只有再跑一次才會再檢查 GitHub。']
    else:
        text += ['', '可以停下來。' if may_stop else '**照上面做完，再跑一次 next_step。不要停下來問人。**']
    text += ['', '## 一定要遵守（每一條都是，沒有例外）', ''] + [f'{i}. {m}' for i, m in enumerate(MUST, 1)]
    open(os.path.join(ws, 'next_step.md'), 'w', encoding='utf-8').write('\n'.join(text))
    print('\n'.join(text))
    return 0


if __name__ == '__main__':
    sys.exit(main())
