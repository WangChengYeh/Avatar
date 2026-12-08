"""next_step.py (docs/Agent-Runbook.md): one next action per state; the avatar folder is
<Google Drive>/avatar/<chatgpt|gemini>/<avatar_NNN>/ with one version vNNN/{photos,output} per round"""
import json
import os

import next_step as ns


ALL33 = (['01_000deg_front', '02_045deg_front_left', '03_090deg_left', '04_135deg_back_left', '05_180deg_back',
          '06_225deg_back_right', '07_270deg_right', '08_315deg_front_right', 'top']
         + [f'{r}_{a:03d}deg' for r in ('el30', 'low20', 'head') for a in range(0, 360, 45)])


def setup_module():
    import os
    os.environ['NEXT_STEP_OFFLINE'] = '1'          # these tests do not ask GitHub
    os.environ['NEXT_STEP_ANY_PYTHON'] = '1'       # nor for another Python (tested on its own below)
    ns.code_changed_since = lambda commit: False   # the outputs here were made by this code
    ns.orders = lambda: {}                         # Claude's live orders (avatars/<agent>/<avatar>/orders.json) are not part of these tests
    ns.UPLOAD_GATE = False                         # nor is the upload gate, except in its own test
    ns.FRONT_REVIEW = False                        # the person's look at the front photo has its own test (test_next_step)


def version(ws, n, gates=None, fails=(), deliverable=False, photos=True):
    v = ws / f'v{n:03d}'; (v / 'photos').mkdir(parents=True)
    if photos:                                     # a full set: fewer than 33 means "still being drawn in stages"
        for n in ALL33:
            (v / 'photos' / f'{n}.jpg').write_bytes(b'x')
    if gates is not None:
        (v / 'output').mkdir()
        json.dump(dict(gates=gates, deliverable=deliverable, code=dict(commit='abc1234')), open(v / 'output' / 'gates.json', 'w'))
        (v / 'output' / 'run_all.log').write_text(''.join(f'  [FAIL] {f}: x\n' for f in fails), encoding='utf-8')
    return v


def avatar(tmp_path):
    ws = tmp_path / 'avatar' / 'chatgpt' / 'avatar_001'; ws.mkdir(parents=True)
    return ws


G0 = {'1 照片檢查': dict(FAIL=0, WARN=0, PASS=9)}
G1 = {'1 照片檢查': dict(FAIL=1, WARN=0, PASS=9)}


def test_states(tmp_path):
    ws = avatar(tmp_path); state = {}
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] == 'DRAW' and '階段 1.1' in r['why'] and '01_000deg_front' in r['steps'][0]   # the front photo first
    for n in ALL33:
        (ws / 'v001' / 'photos' / f'{n}.jpg').write_bytes(b'x')
    state = {}                                     # an avatar drawn the old way: 33 photos, no stages
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] == 'RUN' and 'v001/output' in r['steps'][0]
    (ws / 'v001' / 'output').mkdir()
    json.dump(dict(gates=G0, deliverable=True, code=dict(commit='abc1234')), open(ws / 'v001' / 'output' / 'gates.json', 'w'))
    assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)['state'] == 'DONE'


def test_same_fail_without_progress_escalates(tmp_path):
    """the same FAIL after two redraws with no progress (3 runs) -> escalate; after one redraw, not yet"""
    ws = avatar(tmp_path); state = {}
    version(ws, 1, G1, ['head 45° 臉部位置'])
    r1 = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r1['state'] == 'ESCALATE' and '診斷' in r1['why']                # a FAIL with no diagnosis
    version(ws, 2, G1, ['head 45° 臉部位置'])
    r2 = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert '2 輪' not in r2['why'], r2
    version(ws, 3, G1, ['head 45° 臉部位置'])
    r3 = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    issue = (ws / 'issue.md').read_text(encoding='utf-8')
    assert r3['state'] == 'ESCALATE' and '2 輪沒進步' in r3['why'] and '雲端硬碟 `avatar/chatgpt/avatar_001/v003`' in issue   # the Drive path, not a release
    # Claude answers it with a fix: the same v003 results are not escalated again (ChatGPT avatar_001 v159, 2026-12-06:
    # PR 379 merged and pulled, and the next step raised the same escalation on the same results)
    state['waiting'] = dict(kind='message', number=0, code='old')
    import unittest.mock as um
    with um.patch.object(ns, 'current_code', lambda: 'new'):
        r4 = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert not (r4['state'] == 'ESCALATE' and '2 輪沒進步' in r4['why']), r4
    assert state.get('answered_out', '').endswith('v003/output') and not state.get('waiting')


def run_(fail, reached=1):
    return dict(fail=list(fail), reached=reached)


def test_stuck_counts_only_retries_without_progress():
    """R52 (#79): ChatGPT fixed a few photos per version; each retry failed fewer items, so it keeps going"""
    assert not ns.stuck([run_('abc')])
    assert not ns.stuck([run_('abc'), run_('abc')])                      # one redraw: not yet
    assert not ns.stuck([run_('abc'), run_('abc'), run_('ab')])      # the last retry made progress
    assert ns.stuck([run_('abc'), run_('ab'), run_('ab'), run_('ab')]) == {'a', 'b'}   # then two retries without
    assert not ns.stuck([run_('a'), run_('b'), run_('c')])                 # no item in all three
    assert ns.stuck([run_('a'), run_('b'), run_('a')]) == {'a'}            # mended, and back: stuck, though in no three in a row
    assert not ns.stuck([run_('ab'), run_('ab'), run_('abx', 2)])          # got to a later gate: progress
    assert ns.stuck([run_('a'), run_('ab'), run_('abc')])                  # worse is not progress
    assert ns.stuck([run_('abc', 2), run_('ac', 1), run_('ac', 1)])         # back at an earlier gate: not progress


def test_stuck_caps_at_five_runs():
    """progress every round, but the same item in 5 runs in a row -> escalate anyway"""
    rs = [run_('abcde'), run_('abcd'), run_('abc'), run_('ab')]
    assert not ns.stuck(rs)
    assert ns.stuck(rs + [run_('a')])


def test_update_when_main_is_newer(tmp_path, monkeypatch):
    monkeypatch.delenv('NEXT_STEP_OFFLINE', raising=False)
    monkeypatch.setattr(ns, 'behind_main', lambda: (2, ['abc123 photo check 1.42', 'def456 docs']))
    ws = avatar(tmp_path); version(ws, 1, G0, deliverable=True)
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', 'hull', {})
    assert r['state'] == 'UPDATE' and 'git pull origin main' in r['steps'][0]
    # pull, then ask again: a rerun is decided after the pull (only when the code that makes results changed), so a
    # docs-only merge no longer makes every executor rerun its photos in a new version (Gemini v014 -> v015)
    assert len(r['steps']) == 2 and 'next_step.py' in r['steps'][1] and not any('v002' in s for s in r['steps'])
    monkeypatch.setattr(ns, 'behind_main', lambda: (None, 'no network'))
    st = {}
    assert ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', 'hull', st)['state'] == 'DONE' and '查不到' in st['update_check']


def test_rerun_when_code_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(ns, 'code_changed_since', lambda commit: commit == 'abc1234')
    ws = avatar(tmp_path); version(ws, 1, G0, deliverable=True)
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    assert r['state'] == 'RUN' and '舊的程式' in r['why'] and 'v002/photos' in r['steps'][0]


def test_incomplete_run_is_run_again(tmp_path):
    ws = avatar(tmp_path); version(ws, 1, {'1 照片檢查': dict(FAIL=0, WARN=2, PASS=9)})
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    assert r['state'] == 'RUN' and '沒有跑完' in r['why'] and 'v002' in r['steps'][0]


def test_agent_and_avatar_from_the_path(tmp_path):
    ws = avatar(tmp_path)
    assert ns.main(['--workspace', str(ws)]) == 0
    st = json.load(open(ws / 'avatar_state.json'))
    assert st['last']['state'] == 'DRAW' and 'next_step.py --workspace' in (ws / 'next_step.md').read_text(encoding='utf-8')


def test_code_hash_ignores_commits_follows_content(tmp_path):
    """same code = same fingerprint, committed or not; an edit changes it"""
    import run_all
    (tmp_path / 'a.py').write_text('x = 1\n'); (tmp_path / 'b.json').write_text('{}')
    h1 = run_all.code_hash(str(tmp_path))
    assert run_all.code_hash(str(tmp_path)) == h1
    (tmp_path / 'a.py').write_text('x = 2\n')
    assert run_all.code_hash(str(tmp_path)) != h1


def test_issue_points_at_the_drive(tmp_path):
    """results are exchanged on the Drive (docs/SOP.md): the issue names the version's Drive folder, and
    next_step says which files go there; nothing is uploaded to the public data repo unless asked"""
    ws = avatar(tmp_path); version(ws, 1, G1, ['x'])
    ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    issue = (ws / 'issue.md').read_text(encoding='utf-8')
    assert '雲端硬碟 `avatar/chatgpt/avatar_001/v001`' in issue and 'releases' not in issue
    where, files = ns.drive_files(str(ws))
    assert where == 'avatar/chatgpt/avatar_001/v001' and 'gates.json' in files and 'next_step.md' in files
    assert not [f for f in files if f.endswith('.glb')]                     # no model yet
    for f in ('body_rigged.glb', 'body_rigged_lit.glb'):
        (ws / 'v001' / 'output' / f).write_bytes(b'glTF')
    assert [f for f in ns.drive_files(str(ws))[1] if f.endswith('.glb')] == ['body_v001_rigged.glb']   # the unlit one,
    assert (ws / 'v001' / 'output' / 'deliver' / 'body_v001_rigged.glb').read_bytes() == b'glTF'      # named by version
    state = {}
    ns.auto_publish(str(ws), state)
    assert 'published' not in state and 'publish_error' not in state


def test_release_tag_from_the_path(tmp_path):
    import data_repo
    assert data_repo.tag_of(str(tmp_path / 'avatar' / 'Gemini' / 'avatar_002'), 7) == 'gemini-avatar_002-v007'


def test_wait_ends_when_the_fix_arrives(tmp_path, monkeypatch):
    """R33: Claude answers issue #65 with a merged fix and keeps the issue open until the executor reports; the
    executor's gh is not logged in. The wait ends once the code differs from the code it was registered under."""
    monkeypatch.setattr(ns, 'gh', lambda *a: None)                  # gh not logged in
    monkeypatch.setattr(ns, 'current_code', lambda: 'new')
    ws = avatar(tmp_path)
    version(ws, 1, G1, ['el30_000deg 斜角照是外殼形狀'])
    state = dict(waiting=dict(kind='issue', number=65, code='new'))
    assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)['state'] == 'WAITING'
    state = dict(waiting=dict(kind='issue', number=65, code='old'))
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] != 'WAITING' and state['waiting'] is None and state['report_to']['number'] == 65
    # a wait registered before the fingerprint: the code of the last run before the wait decides
    v = ws / 'v001' / 'output'
    g = json.load(open(v / 'gates.json')); g['code']['hash'] = 'old'; json.dump(g, open(v / 'gates.json', 'w'))
    state = dict(waiting=dict(kind='issue', number=65), runs=[dict(out=str(v), fail=[])])
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] != 'WAITING' and state['report_to']['number'] == 65


def test_escalate_is_a_message_on_the_drive(tmp_path, monkeypatch):
    """the user, 2026-11-30: a GitHub issue for every word is a burden; the talk about an avatar is on the Drive, in
    avatar/<agent>/<avatar>/message/NNNN_<who>/message.md. The executor posts what next_step wrote with its Drive
    connector and registers the wait; it does not stop and wait for a person"""
    monkeypatch.setattr(ns, 'gh', lambda *a: None)
    ws = avatar(tmp_path); state = {}
    version(ws, 1, G1, ['0° 全視角外殼覆蓋']); ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    version(ws, 2, G1, ['0° 全視角外殼覆蓋'])
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] == 'ESCALATE' and not r.get('stop')
    assert 'avatar/chatgpt/avatar_001/message/' in r['steps'][0] and 'NNNN_chatgpt' in r['steps'][0] and 'message.md' in r['steps'][0]
    assert not any('gh issue' in s for s in r['steps']) and any('--waiting-message' in s for s in r['steps'])
    assert (ws / 'issue.md').exists() and (ws / 'issue_title.txt').exists()
    # who did it: title prefix, label and a first line in the body
    assert (ws / 'issue_title.txt').read_text(encoding='utf-8').startswith('[ChatGPT]')
    body = (ws / 'issue.md').read_text(encoding='utf-8')
    assert body.startswith('球在：Claude') and '> 由 **ChatGPT**' in body
    # the wait on a message ends as a wait on an issue does: when the code changes
    waiting = dict(waiting=dict(kind='message', number=0, code='x'), runs=state.get('runs', []))
    assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', dict(waiting=dict(kind='message', number=0, code=ns.current_code())))['state'] == 'WAITING'


def test_repeat_counts_only_runs_of_the_same_code(tmp_path):
    """R48: the same FAIL as R47, but R48 ran on new code (with a new arm reference in the retouch request).
    Rounds of older code do not count toward 'the same FAIL 2 rounds without progress': the new SOP gets its own tries."""
    import json as _json
    ws = avatar(tmp_path); state = {}
    def ver(n, h):
        v = version(ws, n, G1, ['el30_315deg 斜角照手臂'])
        g = _json.load(open(v / 'output' / 'gates.json')); g['code']['hash'] = h
        _json.dump(g, open(v / 'output' / 'gates.json', 'w'))
    import next_step as _ns
    old = _ns.code_changed_since
    try:
        ver(1, 'old')
        _ns.code_changed_since = lambda c: False
        state['runs'] = [dict(out=str(ws / 'v001' / 'output'), fail=['el30_315deg 斜角照手臂'], code='old')]
        ver(2, 'new')
        import run_all
        orig = run_all.code_hash; run_all.code_hash = lambda *a: 'new'
        try:
            r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
            assert r['state'] != 'ESCALATE' or '2 輪' not in r['why'], r
            ver(3, 'new')
            r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
            assert '2 輪' not in r['why'], r                                  # one redraw on the new code: not yet
            ver(4, 'new')
            r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
            assert r['state'] == 'ESCALATE' and '2 輪' in r['why'], r
        finally:
            run_all.code_hash = orig
    finally:
        _ns.code_changed_since = old


def test_wait_slice_returns_when_the_fix_arrives(tmp_path):
    """--wait: one check a minute; back as soon as the state is no longer WAITING, with the heartbeat marked done"""
    now = [1000.0]; calls = []
    def check():
        calls.append(now[0])
        return dict(state='WAITING' if len(calls) < 3 else 'RUN', why='', steps=[])
    hb = str(tmp_path / 'hb.json')
    r, waited = ns.wait_slice(check, 300, hb, clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s),
                              say=lambda *a, **k: None)
    assert r['state'] == 'RUN' and len(calls) == 3 and 115 <= waited <= 125
    assert json.load(open(hb))['done'] and not json.load(open(hb))['full']


def test_wait_slice_comes_back_before_the_budget(tmp_path):
    """nothing changes: the slice ends on its own inside the budget, still WAITING (the caller runs it again)"""
    now = [0.0]
    hb = str(tmp_path / 'hb.json')
    r, waited = ns.wait_slice(lambda: dict(state='WAITING', why='', steps=[]), 300, hb, clock=lambda: now[0],
                              sleep=lambda s: now.__setitem__(0, now[0] + s), say=lambda *a, **k: None)
    h = json.load(open(hb))
    assert r['state'] == 'WAITING' and 295 <= waited <= 300 and h['done'] and h['full']
    now[0] = 0.0                                             # the shortest budget still waits (one check at its end)
    r, waited = ns.wait_slice(lambda: dict(state='WAITING', why='', steps=[]), ns.WAIT_MIN, hb, clock=lambda: now[0],
                              sleep=lambda s: now.__setitem__(0, now[0] + s), say=lambda *a, **k: None)
    assert 55 <= waited <= 60


def test_wait_budget_learns_the_sandbox_limit(tmp_path):
    """a slice that never wrote 'done' was killed: later slices take 70 % of what it survived, and stay there;
    slices that end on their own grow 1.5x up to WAIT_MAX"""
    hb = str(tmp_path / 'hb.json'); state = {}
    assert ns.wait_budget(state, hb) == ns.WAIT_FIRST                               # nothing known yet
    json.dump(dict(started=0, beat=300, budget=300, done=True, full=True), open(hb, 'w'))
    assert ns.wait_budget(state, hb) == 450                                         # ended on its own: longer
    json.dump(dict(started=0, beat=200, budget=450, done=False, full=False), open(hb, 'w'))
    assert ns.wait_budget(state, hb) == 140 and state['wait']['killed_after'] == 200   # killed at 200 s
    json.dump(dict(started=0, beat=140, budget=140, done=True, full=True), open(hb, 'w'))
    assert ns.wait_budget(state, hb) == 140                                         # a known limit: no growing back
    assert ns.wait_budget({}, str(tmp_path / 'none.json'), fixed=30) == ns.WAIT_MIN  # --wait 0.5: at least a minute
    learned = dict(wait=dict(budget=450))
    assert ns.wait_budget(learned, str(tmp_path / 'none.json'), fixed=120) == 120 and learned['wait']['budget'] == 450
    stopped = {}
    json.dump(dict(started=0, beat=3, budget=300, done=False, full=False), open(hb, 'w'))
    assert ns.wait_budget(stopped, hb) == ns.WAIT_FIRST and 'killed_after' not in stopped['wait']   # stopped by hand
    big = {}
    json.dump(dict(started=0, beat=1200, budget=1200, done=True, full=True), open(hb, 'w'))
    assert ns.wait_budget(big, hb) == ns.WAIT_MAX


def test_waiting_on_claude_says_to_keep_waiting(tmp_path, capsys):
    """WAITING on Claude prints the --wait command and does not say it is fine to stop"""
    ws = avatar(tmp_path); v = version(ws, 1, G1, ['x'])
    json.dump(dict(waiting=dict(kind='issue', number=65, code=ns.current_code()), runs=[dict(out=str(v / 'output'), fail=['x'])]),
              open(ws / 'avatar_state.json', 'w'))
    ns.main(['--workspace', str(ws)])
    text = capsys.readouterr().out
    text = text.split('## 一定要遵守')[0]                # the ten standing rules follow every answer
    assert '# 下一步：WAITING' in text and '--wait' in text and '可以停下來' not in text and '再跑一次' in text


def test_killed_rebuild_is_not_running_forever(tmp_path):
    """progress.json still says 'running' long after its last write: the sandbox killed the rebuild. RUN again in a
    new version instead of WAITING for something that is not running"""
    import os, time
    ws = avatar(tmp_path); v = version(ws, 1)
    (v / 'output').mkdir()
    p = v / 'output' / 'progress.json'
    json.dump(dict(state='running', code=dict(commit='abc1234')), open(p, 'w'))
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    assert r['state'] == 'WAITING' and '還在跑' in r['why']
    old = time.time() - ns.STALE_RUN - 60
    os.utime(p, (old, old))
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    assert r['state'] == 'RUN' and '中斷' in r['why'] and any('v002' in s for s in r['steps'])


def test_fail_items_end_at_either_colon(tmp_path):
    """#79 (R55-R61): the pre-bake lines use a full-width colon; with ':' only the label kept the measured value, no
    item was the same in two runs and nothing was ever stuck"""
    out = tmp_path
    (out / 'run_all.log').write_text(
        '  [FAIL] 頭部放大圖相鄰一致 head_090deg / head_135deg：同一塊皮膚的亮度差中位數 13.0 / 255（2519 點）\n'
        '  [FAIL] 全身／頭部一致性 045° 嘴部：中位偏移 25.9 px（全身照）\n'
        '  [FAIL] 90° 全視角外殼覆蓋: 外殼蓋住照片人物的 93.9%\n', encoding='utf-8')
    assert ns.fail_items(str(out)) == sorted(['頭部放大圖相鄰一致 head_090deg / head_135deg', '全身／頭部一致性 045° 嘴部',
                                              '90° 全視角外殼覆蓋'])
    (out / 'run_all.log').write_text('  [FAIL] 頭部放大圖相鄰一致 head_090deg / head_135deg：同一塊皮膚的亮度差中位數 14.0 / 255（2377 點）\n',
                                     encoding='utf-8')
    assert ns.fail_items(str(out)) == ['頭部放大圖相鄰一致 head_090deg / head_135deg']       # the same item, another value


def test_control_files_do_not_change_the_result_fingerprint(tmp_path):
    """a change to next_step.py / escalate.py makes no number different: no rerun. A wait on Claude still ends"""
    import shutil
    import run_all
    d = tmp_path / 'body3d'; (d / 'steps').mkdir(parents=True)
    for f in ('run_all.py', 'next_step.py', 'escalate.py'):
        (d / f).write_text('x = 1\n')
    (d / 'steps' / 'next_step.py').write_text('x = 1\n')            # only the top-level ones are control files
    h, full = run_all.code_hash(str(d)), run_all.code_hash(str(d), control=True)
    (d / 'next_step.py').write_text('x = 2\n')
    assert run_all.code_hash(str(d)) == h and run_all.code_hash(str(d), control=True) != full
    (d / 'steps' / 'next_step.py').write_text('x = 2\n')
    assert run_all.code_hash(str(d)) != h
    (d / 'run_all.py').write_text('x = 3\n')
    assert run_all.code_hash(str(d)) != h


def test_old_publish_failure_is_dropped_when_not_publishing(tmp_path, monkeypatch):
    """Gemini: 'v003 沒有上傳到資料 repo' in every next_step.md since v003, though publishing is off"""
    monkeypatch.delenv('AVATAR_DATA_PUBLISH', raising=False)
    state = dict(publish_error='v003 沒有上傳到資料 repo：HTTP 403')
    ns.auto_publish(str(avatar(tmp_path)), state)
    assert 'publish_error' not in state


def test_next_step_says_which_template_the_version_was_built_with(tmp_path):
    """every run records the template it used and whether Blender has the MakeHuman extension (gates.json, the
    result packs, the dashboard); next_step.md tells the executor. 2.36.0: MakeHuman is the default; when the
    extension was missing and could not be installed the note says so and gives the command"""
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_001'
    v = version(ws, 1, G0, deliverable=True)
    g = json.load(open(v / 'output' / 'gates.json')); g.update(template='hull', mpfb=False, mpfb_install='failed: 連不到 extensions.blender.org')
    json.dump(g, open(v / 'output' / 'gates.json', 'w'))
    ns.main(['--workspace', str(ws)])
    text = (ws / 'next_step.md').read_text(encoding='utf-8')
    assert '**模板**：外殼流程' in text and '自動安裝也沒有成功' in text and '連不到' in text and 'extension install -s -e mpfb' in text
    g.update(template='makehuman', mpfb=True, mpfb_install='installed: 已從 Blender 官方擴充庫安裝'); json.dump(g, open(v / 'output' / 'gates.json', 'w'))
    ns.main(['--workspace', str(ws)])
    text = (ws / 'next_step.md').read_text(encoding='utf-8')
    assert '**模板**：MakeHuman' in text and '這一次自動安裝的' in text and 'extension install' not in text
    assert '--template' not in ns.run_cmd('p', 'o', 'n', None) and '--template hull' in ns.run_cmd('p', 'o', 'n', 'hull')


def test_items_left_for_later_on_purpose_do_not_make_an_avatar_stuck():
    """the retouch sheet lists the photos furthest upstream only (the user, 2026-11-29): the items of the photos after
    them stay, round after round, until those are right. They are not 'the same FAIL, mended and still there'"""
    side, tilt = '主環 90° 剪影', '俯角環 90° 剪影'
    run = lambda fail, asked=None, reached=1: dict(fail=fail, asked=asked, reached=reached, code='c')
    # five rounds, the tilted photo fails in all of them while a different upstream photo is mended each time
    rounds = [run([f'主環 {a}° 剪影', tilt], [f'主環 {a}° 剪影']) for a in (0, 180, 90, 270, 45)]
    assert len(rounds) >= ns.MAX_ROUNDS and ns.stuck(rounds) == set()
    # the same upstream item in every round is stuck, and only that item is named
    same = [run([side, tilt], [side]) for _ in range(ns.MAX_ROUNDS)]
    assert ns.stuck(same) == {side}
    # runs recorded before this rule (no 'asked'): every item counts, as before
    old = [dict(fail=[side, tilt], reached=1, code='c') for _ in range(ns.MAX_ROUNDS)]
    assert ns.stuck(old) == {side, tilt}
    # which items are asked: those of the photo furthest upstream
    leaf = lambda item, photo, order: dict(item=item, owner='照片', confidence='中', cause='c', action=f'重畫 {photo}', order=order)
    diag = [leaf(tilt, 'el30_090deg', 1), leaf(side, '03_090deg_left', 2)]
    assert ns.asked_items(diag, [side, tilt, '別的']) == [side]
    assert ns.asked_items([dict(item='x', owner='程式', order=1)] + diag, [side, tilt]) is None      # a program item comes first


def test_a_version_goes_to_the_drive_as_two_packages(tmp_path):
    """the user, 2026-11-29: the 33 photos as they were drawn in one zip, everything the processing made in another.
    The acceptance's small files go beside them: the connector Claude reads the Drive with stops at 10 MB"""
    import zipfile
    ws = avatar(tmp_path); v = version(ws, 3, G1, ['x']); d = v / 'output' / 'deliver'; d.mkdir()
    def pack(name, members):
        with zipfile.ZipFile(d / name, 'w') as z:
            for k, data in members.items():
                z.writestr(k, data)
    pack('body_stage1_photos_FAIL.zip', {'photos/01_000deg_front.jpg': b'x', 'turnaround_report.png': b'report', 'manifest.json': b'{}'})
    pack('body_stage4_acceptance_FAIL.zip', {'fit_report.json': b'{"level": "FAIL"}', 'parts_compare.jpg': b'jpg', 'manifest.json': b'{}'})
    (ws / 'stage_log.json').write_text('{}')
    where, files = ns.drive_files(str(ws))
    assert where == 'avatar/chatgpt/avatar_001/v003'
    assert files[:2] == ['body_v003_photos.zip', 'body_v003_results_FAIL.zip'] and 'gates.json' in files
    assert not [f for f in files if '_stage' in f]                           # the stage packages stay where they are
    assert sorted(f for f in files if f.startswith('review/')) == ['review/fit_report.json', 'review/parts_compare.jpg']
    with zipfile.ZipFile(d / 'body_v003_photos.zip') as z:
        assert sorted(z.namelist()) == sorted(f'{n}.jpg' for n in ALL33)     # the photos, nothing else
    with zipfile.ZipFile(d / 'body_v003_results_FAIL.zip') as z:
        names = z.namelist()
        assert 'stage1_photos/turnaround_report.png' in names and 'stage4_acceptance/fit_report.json' in names
        assert 'gates.json' in names and 'stage_log.json' in names and not [m for m in names if m.endswith('.jpg') and 'photos/' in m]
    assert (d / 'review' / 'fit_report.json').read_bytes() == b'{"level": "FAIL"}'
    # the gates pass later: the results package loses its _FAIL, the old one is gone
    (d / 'body_stage1_photos_FAIL.zip').rename(d / 'body_stage1_photos.zip'); (d / 'body_stage4_acceptance_FAIL.zip').rename(d / 'body_stage4_acceptance.zip')
    import os, time
    now = time.time() + 5
    for f in ('body_stage1_photos.zip', 'body_stage4_acceptance.zip'):
        os.utime(d / f, (now, now))
    files = ns.drive_files(str(ws))[1]
    assert 'body_v003_results.zip' in files and not (d / 'body_v003_results_FAIL.zip').exists()


def test_the_way_an_avatar_went_is_recorded_and_drawn(tmp_path, capsys):
    """every decision of next_step goes into trace.json and state_machine.html: the stages it went through, what was
    measured, where it went back to (the user, 2026-11-29). The same answer twice is counted, not repeated"""
    import state_page
    ws = avatar(tmp_path)
    version(ws, 1, gates=G1, fails=['頭太小'])
    ns.main(['--workspace', str(ws)]); ns.main(['--workspace', str(ws)])
    trace = json.load(open(ws / 'trace.json'))
    assert [e['kind'] for e in trace] == ['run'] and trace[0]['again'] == 2 and trace[0]['fail'] == ['頭太小']
    assert trace[0]['gates'] == {'1': dict(PASS=9, WARN=0, FAIL=1)}
    page = (ws / 'state_machine.html').read_text(encoding='utf-8')
    assert '狀態圖' in page and '停在第 1 關' in page and '頭太小' in page
    assert 'state_machine.html' in (ws / 'next_step.md').read_text(encoding='utf-8')
    version(ws, 2, gates={**G0, '2 烘焙前檢查': dict(FAIL=0, WARN=0, PASS=3), '3 成品': dict(FAIL=0, WARN=0, PASS=3),
                          '4 驗收': dict(FAIL=0, WARN=0, PASS=3)}, deliverable=True)
    ns.main(['--workspace', str(ws)])
    trace = json.load(open(ws / 'trace.json'))
    vs = state_page.visits(trace)
    assert [v['node'] for v in vs][-5:] == ['g1', 'g2', 'g3', 'g4', 'done'] and vs[0]['node'] == 'g1' and vs[0]['ok'] is False
    assert '四道關卡全過' in (ws / 'state_machine.html').read_text(encoding='utf-8')


def test_the_way_back_is_an_edge_of_its_own():
    """階段 1.1 -> 1.2 -> 第 2 關沒過 -> 1.1: the way back is counted, and the page says where the avatar is now"""
    import state_page
    row = lambda level: dict(photo='05_180deg_back', item='翻轉的輪廓', value=4.0, limit=3, unit='%', level=level)
    draw = lambda stage, redo=(), res=(): dict(kind='draw', version=1, stage=stage, title='', draw=list(redo) or ['x'], redo=list(redo),
                                               waived=[], results=list(res), before=[], pics={}, state='DRAW', why='', at='2026-11-29T10:00:00+08:00')
    run = dict(kind='run', version=1, gates={'1': dict(PASS=9, WARN=0, FAIL=0), '2': dict(PASS=3, WARN=0, FAIL=2)}, fail=['左右偏移'],
               deliverable=False, state='RETOUCH', why='照片的問題', at='2026-11-29T11:00:00+08:00')
    trace = [draw(1), draw(2), draw(2, ['05_180deg_back'], [row('FAIL')]), run, dict(draw(1), version=2)]
    vs = state_page.visits(trace)
    assert [v['label'] for v in vs] == ['1.1', '1.2', '1.2', '1', '2', '1.1']
    e = state_page.edges(vs)
    assert e[('g2', 's1')] == 1 and e[('s1', 's2')] == 1 and ('s2', 's2') not in e
    page = state_page.page('/x/avatar/gemini/avatar_001', trace)
    assert 'class="e back"' in page and '階段 1.1' in page and '沒照著線，重畫' in page and '<b>1</b><span>次退回前面' in page
    # why it did not go on, and which photos: one row per time (the user, 2026-11-29)
    backs = state_page.go_backs(trace, vs)
    assert [(b['where'], b['to'], b['photos']) for b in backs] == [('階段 1.2', '留在階段 1.2：重畫', ['05_180deg_back']),
                                                                 ('第 2 關（重建）', '階段 1.1', [])]
    assert state_page.go_backs([run], state_page.visits([run]))[0]['to'] == '照修圖單重畫（還沒畫回來）'
    assert '沒有往前的每一次' in page and '沒有診斷指出是哪一張照片' in page
    run2 = state_page.run_event(1, dict(gates={'2 烘焙前': dict(FAIL=1)}), ['正面／斜面一致性'], 'RETOUCH', '', diagnosis=[dict(
        item='正面／斜面一致性', cause='斜面放大圖的臉和正面放大圖不一樣', owner='照片', action='重畫：head_315deg', confidence='中',
        evidence=dict(photos=['head_315deg']), stage_name='階段 1 照片', gate=2, order=1)], redo=['head_315deg'])
    run2['at'] = run['at']
    b = state_page.go_backs([run2], state_page.visits([run2]))[0]
    assert b['photos'] == ['head_315deg'] and '斜面放大圖的臉和正面放大圖不一樣' in b['why'][0][1] and b['why'][0][0] == 'head_315deg'
    page = state_page.page('/x/avatar/gemini/avatar_001', [run2])
    assert '有問題的圖' in page and 'head_315deg' in page and '重畫：head_315deg' in page


def test_state_page_is_a_control_file():
    import run_all
    assert 'state_page.py' in run_all.CONTROL_FILES     # recording the way makes no result: it forces no rerun


def test_an_avatar_stops_after_five_rounds_without_a_delivery(tmp_path):
    """the user, 2026-11-29: 5 rounds and it has to stop. Claude mends the code, it is run again, it fails again: that
    loop had no end (Gemini reached v032). After TOTAL_ROUNDS finished runs without a delivery the answer is STOP,
    for a person, whatever failed; a new order from Claude starts a new count"""
    ws = avatar(tmp_path); state = {}
    for n in range(1, ns.TOTAL_ROUNDS):
        version(ws, n, gates=G1, fails=[f'第 {n} 種毛病'])       # a different item every round: never "the same FAIL"
        assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'body', 'hull', state)['state'] != 'STOP'
    version(ws, ns.TOTAL_ROUNDS, gates=G1, fails=['又一種'])
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'body', 'hull', state)
    assert r['state'] == 'STOP' and '5 輪' in r['why'] and '/message/' in r['steps'][0] and 'NNNN_chatgpt' in r['steps'][0]
    # the user, 2026-11-30: Claude looks at a stop and says go when it is only photos that were not drawn well; no person
    assert r['claude'] and any('--wait' in x for x in r['steps']) and '不要停下來問人' in r['steps'][-1]
    note = (ws / 'stop.md').read_text(encoding='utf-8')
    assert 'state_machine.html' in note and note.startswith('球在：Claude')
    import state_page                                  # on the page: the run ends in the stop node
    x = dict(r); ns.record_way(str(ws), x, None)
    assert state_page.visits(json.load(open(ws / 'trace.json')))[-1]['node'] == 'stop'
    again = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'body', 'hull', state)
    # the stop's message is asked for until the executor registers that it is on the Drive (--posted): the program
    # cannot see the Drive, and a step printed is not a message posted
    assert again['state'] == 'STOP' and '/message/' in again['steps'][0] and '--posted' in again['steps'][1]
    state['stop_posted'] = '0007_chatgpt_停下來等Claude看'
    once = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'body', 'hull', state)
    assert once['state'] == 'STOP' and '/message/' not in once['steps'][0] and '0007_chatgpt' in once['steps'][0]
    # a delivery is never a stop; an avatar that was already far along starts counting where it is
    version(ws, ns.TOTAL_ROUNDS + 1, gates=G0, deliverable=True)
    assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'body', 'hull', state)['state'] == 'DONE'
    ws2 = tmp_path / 'avatar' / 'gemini' / 'avatar_001'; ws2.mkdir(parents=True)
    for n in range(1, 9):
        version(ws2, n, gates=G1, fails=['x'])
    s2 = {}
    assert ns.decide(str(ws2), 'avatar_001', 'Gemini', 'body', 'hull', s2)['state'] != 'STOP' and s2['rounds_from'] == 8
    # a go from the person: TOTAL_ROUNDS more rounds, counted from the next version, and then it stops again
    import shutil; shutil.rmtree(ws / f'v{ns.TOTAL_ROUNDS + 1:03d}')
    old = ns.orders
    try:
        ns.orders = lambda: {'chatgpt/avatar_001': dict(go='2026-11-30 人說 go')}
        assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'body', 'hull', state)['state'] != 'STOP'
        assert state['rounds_from'] == ns.TOTAL_ROUNDS + 1 and 'stopped' not in state
        for n in range(ns.TOTAL_ROUNDS + 1, 2 * ns.TOTAL_ROUNDS):
            version(ws, n, gates=G1, fails=[f'第 {n} 種'])
            assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'body', 'hull', state)['state'] != 'STOP'
        version(ws, 2 * ns.TOTAL_ROUNDS, gates=G1, fails=['還是'])
        assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'body', 'hull', state)['state'] == 'STOP'    # the same go is not a second go
    finally:
        ns.orders = old


def test_no_go_is_read_from_a_github_issue(monkeypatch):
    """Until 2026-12-03 the owner's comment "go" on the avatar's GitHub issue was a go, and every run asked GitHub for
    the issue's comments. The person, seeing the executor still talk to GitHub: 「為什麼它還在用 GitHub 通訊，找到它」.
    A go is the order's `go` (Claude) or the person's own words in the executor's chat (--said): GitHub is not asked"""
    monkeypatch.delenv('NEXT_STEP_OFFLINE', raising=False)
    asked = []
    monkeypatch.setattr(ns, 'gh', lambda *a: asked.append(a) or '\t'.join((ns.OWNER, '2026-11-29T05:00:00Z', 'Go，再試一次')))
    state = dict(stopped_at='2026-11-29T12:00:00+08:00', report_to=dict(kind='issue', number=84), waiting=dict(kind='issue', number=84))
    assert ns.go_given(state, dict(issue=84)) is None and not asked            # the owner's "go" on the issue: not read
    assert ns.go_given(state, dict(go='2026-12-03 Claude 看過了')) == '2026-12-03 Claude 看過了'
    said = dict(state, said=dict(text='繼續', at='2026-11-29T13:00:00+08:00'))
    assert ns.go_given(said, None).startswith('said:') and not asked
    # a state from the days of the issues: its wait is a wait for a message, and nothing is reported on an issue
    ns.no_issue(state)
    assert state['waiting']['kind'] == 'message' and 'report_to' not in state
    pr = ns.no_issue(dict(waiting=dict(kind='pr', number=7)))                   # a pull request is still on GitHub
    assert pr['waiting'] == dict(kind='pr', number=7)
    monkeypatch.setenv('NEXT_STEP_OFFLINE', '1')


def test_the_same_answer_again_and_again_stops(tmp_path, capsys):
    """a DRAW answer asked SAME_ASKS times with nothing changed (no photo put, or the same file put back) ends in STOP:
    a photo is let through after three *different* tries, so the same one never got there, and nothing else ended it"""
    import state_page
    ws = avatar(tmp_path)
    r = lambda: dict(state='DRAW', why='階段 1.2：背面', steps=['畫'])
    measured = lambda: dict(kind='draw', version=1, stage=2, title='背面', draw=['05_180deg_back'], redo=['05_180deg_back'], waived=[],
                            results=[dict(photo='05_180deg_back', item='翻轉的輪廓', value=9, limit=3, unit='%', level='FAIL')],
                            before=[], pics={})
    stopper = lambda why: ns.stop(str(ws), {}, 'ChatGPT', 'avatar_001', why, 'next_step')
    for k in range(ns.SAME_ASKS):
        x = r(); ns.record_way(str(ws), x, measured(), stopper=stopper)
        assert x['state'] == ('STOP' if k == ns.SAME_ASKS - 1 else 'DRAW')
    trace = json.load(open(ws / 'trace.json'))
    assert trace[-1]['state'] == 'STOP' and state_page.visits(trace)[-1]['node'] == 'stop'
    page = (ws / 'state_machine.html').read_text(encoding='utf-8')
    assert '要注意的' in page and f'同一個答案問了 {ns.SAME_ASKS} 次' in page and '停下來等 Claude 看' in page


def test_a_skipped_stage_is_pointed_out():
    """photos of several stages put in at once: the stage in between never had its guides made. The page says so"""
    import state_page
    stages = [['01'], ['05'], ['03', '07'], ['02']]
    d = lambda stage, have: dict(kind='draw', version=1, stage=stage, title='', draw=['x'], redo=[], waived=[], results=[], before=[],
                                 pics={}, have=have, stages=stages, state='DRAW', why='', at='2026-11-29T10:00:00+08:00')
    ok = [d(1, []), d(2, ['01']), d(3, ['01', '05'])]
    assert state_page.flags(ok) == []
    skipped = [d(1, []), d(2, ['01']), d(4, ['01', '05', '03', '07'])]          # 1.3's photos came with 1.2's
    f = state_page.flags(skipped)
    assert len(f) == 1 and f[0][0] == 2 and '跳過了階段 1.3' in f[0][1] and '03、07' in f[0][1]
    copied = [d(2, ['01', '03', '07']), d(4, ['01', '05', '03', '07'])]          # they were there before: copied, not skipped
    assert state_page.flags(copied) == []


def test_a_finished_version_is_uploaded_before_anything_else(tmp_path, capsys, monkeypatch):
    """the user, 2026-11-29: when a new round starts, the last one has to be on the Drive. A finished version that is
    not registered as uploaded gets one answer, UPLOAD; --uploaded registers it and the real next step comes. An
    avatar already under way is asked for its latest finished version only, not for all the old ones"""
    monkeypatch.setattr(ns, 'UPLOAD_GATE', True)
    ws = avatar(tmp_path)
    for n in (1, 2, 3):
        version(ws, n, gates=G1, fails=['頭太小'])
    sp = ws / 'avatar_state.json'
    ns.main(['--workspace', str(ws)])
    st = json.load(open(sp))
    assert st['last']['state'] == 'UPLOAD' and 'v003' in st['last']['why'] and st['upload_from'] == 3
    assert 'avatar/chatgpt/avatar_001/v003' in st['last']['steps'][0] and '--uploaded v003' in st['last']['steps'][-1]
    # the result is told as a message too: where the avatar is, without anybody asking
    assert '進度_跑完' in st['last']['steps'][1] and '球在：chatgpt' in (ws / 'progress.md').read_text(encoding='utf-8')
    ns.main(['--workspace', str(ws)])
    assert json.load(open(sp))['last']['state'] == 'UPLOAD'                   # asking again does not get past it
    assert ns.main(['--workspace', str(ws), '--uploaded', 'v009']) == 2       # no such finished version
    ns.main(['--workspace', str(ws), '--uploaded', 'v003'])
    st = json.load(open(sp))
    assert st['uploaded'] == [3] and st['last']['state'] not in ('UPLOAD',) and 'v003' in st['uploaded_at']
    version(ws, 4, gates=G1, fails=['頭太小'])                                 # the next round: uploaded first again
    ns.main(['--workspace', str(ws)])
    assert json.load(open(sp))['last']['state'] == 'UPLOAD' and 'v004' in json.load(open(sp))['last']['why']


def test_the_front_photo_waits_for_the_person(tmp_path, monkeypatch):
    """the user, 2026-11-30: the front photo is reviewed by a person until it is pretty, and only then the rest is drawn.
    The stage check measures it against the model; Gemini's v036 passed as another person. REVIEW: put it on the Drive,
    one message; the person's "ok" in the executor's chat (--said) lets it go on, "重畫 …" moves the photos away and
    draws the front again with the person's words; nothing written on GitHub counts; a new front photo is asked about
    again"""
    monkeypatch.setattr(ns, "ROUND_REVIEW", False)   # the review of each photo, before one review a round
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_001'; ph = ws / 'v001' / 'photos'; ph.mkdir(parents=True)
    (ph / '01_000deg_front.jpg').write_bytes(b'first'); (ws / 'v001' / ns.LOOK).write_bytes(b'look')
    state = dict(report_to=dict(kind='issue', number=84))
    go = lambda order=None: ns.front_review(str(ws), 1, str(ph), state, 'Gemini', 'avatar_001', order, 'next_step')
    r = go()
    assert r['state'] == 'REVIEW' and 'avatar/gemini/avatar_001/message/' in r['steps'][0] and 'NNNN_gemini' in r['steps'][0] and '01_000deg_front.jpg' in r['steps'][0]
    note = (ws / 'front_review.md').read_text(encoding='utf-8')
    assert note.startswith('球在：Claude') and '> 由 **Gemini**' in note and 'ok' in note and '重畫' in note      # whose turn it is, first
    again = go()
    # ChatGPT avatar_001 v116, 2026-12-03: the request never reached the Drive, the next answer said "already posted",
    # and nobody was asked to review. It is asked for until the executor registers the folder it posted (--posted)
    assert again['state'] == 'REVIEW' and '/message/' in again['steps'][0] and '--posted' in again['steps'][1]
    state['front_review']['posted'] = '0002_gemini_正面照請複核'
    again = go()
    assert again['state'] == 'REVIEW' and '/message/' not in ' '.join(again['steps']) and '0002_gemini' in again['steps'][0]     # registered: asked once
    asked = []                                                          # an "ok" on a GitHub issue is not an answer: not even asked for
    monkeypatch.setattr(ns, 'gh', lambda *a: asked.append(a) or '\t'.join((ns.OWNER, '2099-01-01T00:00:00Z', 'ok')))
    monkeypatch.delenv('NEXT_STEP_OFFLINE')
    assert go()['state'] == 'REVIEW' and not asked
    state['said'] = dict(text='ok', at='2000-01-01T00:00:00+00:00')     # said before the ask: about another photo
    assert go()['state'] == 'REVIEW'
    state['said'] = dict(text='我覺得還可以再 ok 一點', at='2099-01-01T00:00:00+00:00')      # not the first word
    assert go()['state'] == 'REVIEW'
    state['said'] = dict(text='重畫 眉毛太粗，要微笑', at='2099-01-02T00:00:00+00:00')        # the person's words in the executor's chat (--said)
    r = go()
    assert r['state'] == 'DRAW' and '眉毛太粗' in r['why'] and 'mv ' in r['steps'][0] and 'rejected_' in r['steps'][0]
    assert '眉毛太粗' in state['front_note']
    (ph / '01_000deg_front.jpg').write_bytes(b'second')                 # drawn again: a new ask, the old words are about the old photo
    r = go()
    assert r['state'] == 'REVIEW' and '/message/' in r['steps'][0]
    state['said'] = dict(text='OK，可以往下', at='2099-01-03T00:00:00+00:00')
    assert go() is None and state['front_ok'] == ns.front_digest(str(ph)) and 'front_note' not in state
    assert go() is None                                                   # passed: not asked again
    (ph / '01_000deg_front.jpg').write_bytes(b'third')
    assert go(dict(front_ok=ns.front_digest(str(ph)))) is None            # Claude wrote the person's ok into orders.json
    monkeypatch.setenv('NEXT_STEP_OFFLINE', '1')


def test_the_rules_that_may_never_be_broken_are_the_same_everywhere():
    """the user, 2026-11-30: say clearly which rules must be kept. One list (next_step.MUST), printed with every answer
    and written in the three files an executor reads"""
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(ns.__file__)))
    for f in ('docs/Agent-Runbook.md', 'AGENTS.md', 'GEMINI.md'):
        text = open(os.path.join(root, f), encoding='utf-8').read()
        for i, m in enumerate(ns.MUST, 1):
            assert f'{i}. {m}' in text, (f, i)
    assert len(ns.MUST) == 10


def test_the_person_can_say_it_in_the_chat(tmp_path, monkeypatch):
    """the user, 2026-11-30: "我直接在對話框說要可以". The executor registers the person's words with --said; they
    count as the answer to a waiting front photo, or as a go after a stop, once, and only if said after the ask"""
    monkeypatch.setattr(ns, "ROUND_REVIEW", False)   # the review of each photo, before one review a round
    ws = tmp_path / 'avatar' / 'gemini' / 'avatar_001'; ph = ws / 'v001' / 'photos'; ph.mkdir(parents=True)
    (ph / '01_000deg_front.jpg').write_bytes(b'first')
    state = {}
    go = lambda: ns.front_review(str(ws), 1, str(ph), state, 'Gemini', 'avatar_001', None, 'next_step',
                                 [dict(item='模板的五官', value=5.4, unit='mm', limit=9.0)])
    r = go()
    assert r['state'] == 'REVIEW' and '--said' in r['steps'][-1]
    note = (ws / 'front_review.md').read_text(encoding='utf-8')
    assert '模板的五官' in note and '5.4 mm' in note and '對話框' in note       # the numbers the person decides on
    state['said'] = dict(text='ok', at='2000-01-01T00:00:00+00:00')
    assert go()['state'] == 'REVIEW'                                             # said before the ask: not about this photo
    state['said'] = dict(text='重畫 要微笑', at='2099-01-01T00:00:00+00:00')
    r = go()
    assert r['state'] == 'DRAW' and '要微笑' in state['front_note']
    (ph / '01_000deg_front.jpg').write_bytes(b'second')
    assert go()['state'] == 'REVIEW'                                             # the same words are not used twice
    state['said'] = dict(text='可以', at='2099-01-02T00:00:00+00:00')
    assert go() is None and state['front_ok']
    stopped = dict(stopped_at='2026-11-29T00:00:00+00:00', said=dict(text='Go', at='2026-11-30T00:00:00+00:00'))
    assert ns.go_given(stopped, None) == 'said:2026-11-30T00:00:00+00:00' and ns.go_given(stopped, None) is None
    assert ns.go_given(dict(stopped_at='2026-11-29T00:00:00+00:00', said=dict(text='ok', at='2026-11-30T00:00:00+00:00')), None) is None


def test_claudes_double_check_lets_the_front_photo_through(tmp_path, monkeypatch):
    """the user, 2026-11-30: "改成 Claude double check 就可以放行不需要我親自 ok". Claude measures the photo again,
    compares it with the look, and writes its digest into avatars/<agent>/<avatar>/orders.json: front_ok lets it through, front_redo
    sends it back with what to change. The executor keeps asking every MESSAGE_WAIT minutes; REVIEW is no place to stop"""
    monkeypatch.setattr(ns, "ROUND_REVIEW", False)   # the review of each photo, before one review a round
    ws = tmp_path / 'avatar' / 'chatgpt' / 'avatar_001'; ph = ws / 'v001' / 'photos'; ph.mkdir(parents=True)
    (ph / '01_000deg_front.jpg').write_bytes(b'first'); d = ns.front_digest(str(ph))
    state = {}
    go = lambda order=None: ns.front_review(str(ws), 1, str(ph), state, 'ChatGPT', 'avatar_001', order, 'next_step')
    r = go()
    assert r['state'] == 'REVIEW' and r['claude'] and '--posted' in r['steps'][1] and f'--wait {ns.MESSAGE_WAIT}' in r['steps'][2] and 'Claude' in r['why']
    assert d in (ws / 'front_review.md').read_text(encoding='utf-8')          # the number Claude answers with
    assert go(dict(front_ok='another photo'))['state'] == 'REVIEW'
    r = go(dict(front_redo=dict(digest=d, note='要微笑')))
    assert r['state'] == 'DRAW' and '要微笑' in r['why'] and state['front_note'] == '要微笑'
    assert go(dict(front_ok=d)) is None and state['front_ok'] == d


def test_a_run_asked_about_many_times_does_not_stop_the_first_draw_after_it(tmp_path):
    """ChatGPT (message 0011) and Gemini, 2026-11-30: a finished version was asked about nine times while it waited
    (UPLOAD, ESCALATE, WAITING, UPDATE: one record, counted again and again); the first DRAW after it, the step that
    enlarges the photos, was taken for "the same answer nine times" and ended in STOP. Only a part of stage 1 that is
    asked for again and again counts"""
    ws = avatar(tmp_path); version(ws, 1, G1, ['0° 全視角外殼覆蓋'])
    stopper = lambda why: ns.stop(str(ws), {}, 'ChatGPT', 'avatar_001', why, 'next_step')
    for _ in range(ns.SAME_ASKS + 4):                    # the run, asked about while waiting
        ns.record_way(str(ws), dict(state='WAITING', why='等 Claude', steps=['等']), None, stopper=stopper)
    r = dict(state='DRAW', why='照片是 1254 × 1254：用程式的標準放大', steps=['photo_size.py'])
    ns.record_way(str(ws), r, None, stopper=stopper)
    assert r['state'] == 'DRAW'


def test_half_an_hour_without_a_message_asks_for_one(tmp_path):
    """the user, 2026-11-30: "SOP 要看時間，跑個半小時，就要 message 一下進度". Thirty minutes after the last message
    the next answer carries a progress message, whatever it is; an answer that posts one itself resets the clock"""
    import datetime
    ws = avatar(tmp_path); version(ws, 1, G1, ['0° 全視角外殼覆蓋'])
    t0 = datetime.datetime(2026, 11, 30, 9, 0).astimezone(); state = {}
    r = lambda: dict(state='DRAW', why='階段 1.2：背面', steps=['畫', 'next_step'])
    assert ns.half_hour(str(ws), state, r(), 'Gemini', False, t0) == [] and state['told_at']           # the clock starts
    assert ns.half_hour(str(ws), state, r(), 'Gemini', False, t0 + datetime.timedelta(minutes=29)) == []
    late = ns.half_hour(str(ws), state, r(), 'Gemini', False, t0 + datetime.timedelta(minutes=31))
    assert len(late) == 1 and '/message/' in late[0] and '進度_半小時' in late[0]
    note = (ws / 'progress.md').read_text(encoding='utf-8')
    assert note.startswith('球在：gemini（DRAW）') and '31 分鐘' in note and '階段 1.2' in note
    assert ns.half_hour(str(ws), state, r(), 'Gemini', False, t0 + datetime.timedelta(minutes=40)) == []      # said nine minutes ago
    waiting = dict(state='WAITING', why='等 Claude', steps=['等'])
    late = ns.half_hour(str(ws), state, waiting, 'Gemini', True, t0 + datetime.timedelta(minutes=70))
    assert late and (ws / 'progress.md').read_text(encoding='utf-8').startswith('球在：Claude（WAITING）')
    posting = dict(state='REVIEW', why='x', steps=['放到 avatar/gemini/avatar_001/message/ …', '等'])
    assert ns.half_hour(str(ws), state, posting, 'Gemini', True, t0 + datetime.timedelta(minutes=200)) == []  # it posts one itself


def test_a_retouch_sheet_for_a_tool_with_a_wider_canvas_holds_its_pictures_on_that_canvas(tmp_path, monkeypatch):
    """ChatGPT avatar_001 v101: its tool draws 1254 x 1254, the guides of a stage lie on that canvas, the retouch sheet
    held the 1024 photos only. The 315 deg photo redrawn from it came out 15.6 % too tall and touched the edge"""
    import os
    import cv2
    import numpy as np
    import ai_request
    leaf = dict(order=1, item='主環 45° 剪影', owner='照片', confidence='高', cause='c', action='重畫 02_045deg_front_left',
                evidence={}, stage=1, path=['照片'])
    ws = avatar(tmp_path)
    v = version(ws, 1, G1, [leaf['item']]); out = v / 'output'
    im = np.full((1024, 1024, 3), 255, np.uint8); im[100:900, 400:600] = 90
    cv2.imwrite(str(v / 'photos' / '02_045deg_front_left.jpg'), im)
    json.dump([leaf], open(out / 'diagnosis.json', 'w'), ensure_ascii=False)
    ai_request.make(str(v / 'photos'), str(out), [leaf])
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(canvas=1254)})
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    req = out / 'ai_fix_request'
    wide = cv2.imread(str(req / 'canvas_1254' / 'photos' / '02_045deg_front_left.jpg'))
    assert r['state'] == 'RETOUCH' and 'canvas_1254' in r['steps'][0]
    assert wide.shape[:2] == (1254, 1254) and (wide[:115] > 240).all() and (wide[:, :115] > 240).all()
    rows = np.flatnonzero((wide.min(2) < 160).any(1)); assert abs(rows[0] - 215) <= 2 and abs(rows[-1] - 1014) <= 2   # not scaled
    sheet = (req / 'AI修圖單.md').read_text(encoding='utf-8')
    assert sheet.count('## 交給生圖工具的圖（畫布）') == 1 and '外圍四邊各 115 px 是留白' in sheet
    ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})          # asked again: said once
    assert (req / 'AI修圖單.md').read_text(encoding='utf-8').count('## 交給生圖工具的圖（畫布）') == 1
    monkeypatch.setattr(ns, 'orders', lambda: {})                                    # no canvas in the order: the sheet as it was
    assert ns.sheet_on_canvas(str(req), None) is None


def test_an_item_of_two_photos_names_the_one_drawn_later():
    """Gemini avatar_001 v094 / v098 / v099: items that measure two photos against each other came on the retouch
    sheet as （未指定照片）; the photo just redrawn was never asked for again and the five rounds ran out"""
    import ai_request
    of = lambda item: ai_request.photos_of(dict(item=item, action='重畫差最多的那一張'))
    assert of('主環 225° / 主環 270° 表面亮度') == ['06_225deg_back_right']           # the right diagonal is drawn after the right side
    assert of('45° vs 225°') == ['06_225deg_back_right']
    # the feet of a pair: both (Gemini avatar_001 v180-v181: the 225° one named, drawn to its model, the 45° one off it)
    assert of('腳間距 45° vs 225°') == of('腳踝 45° vs 225°') == ['02_045deg_front_left', '06_225deg_back_right']
    assert of('el30 0° / 主環 0° 表面亮度') == ['el30_000deg']                        # a tilted photo is drawn from the level one
    assert of('主環 0° / 主環 45° 表面亮度') == ['02_045deg_front_left']
    assert of('腳間距 正面 vs 背面') == []                                             # no angles in it: as before


def test_photos_gate_1_passed_are_not_sent_back_by_a_stage_check(tmp_path):
    """Gemini avatar_001 (2026-12-01 / 02): a version made of the photos an earlier version passed gate 1 with had no
    output yet, so every stage was measured again at coefficient 1 and the left side photo was to be redrawn. The
    photos that are the same file as in the last version that passed gate 1 at this coefficient are settled"""
    ws = avatar(tmp_path)
    ok = {'1 照片檢查': dict(FAIL=0, WARN=3, PASS=9), '4 最終驗收': dict(FAIL=2, WARN=0, PASS=9)}
    version(ws, 1, ok); version(ws, 2, G1, ['x'])                   # v2 failed gate 1: not a reference
    v3 = version(ws, 3)
    (v3 / 'photos' / '06_225deg_back_right.jpg').write_bytes(b'redrawn')
    ns.EASE = 1.0
    same = ns.settled_photos(str(ws), 3, str(v3 / 'photos'))
    assert len(same) == 32 and '06_225deg_back_right' not in same and '03_090deg_left' in same
    ns.EASE = 2.0                                                    # passed at another coefficient: not settled at this one
    assert ns.settled_photos(str(ws), 3, str(v3 / 'photos')) == []
    ns.EASE = 1.0
    assert ns.settled_photos(str(ws), 1, str(ws / 'v001' / 'photos')) == []     # nothing before it


def test_a_staged_gate_1_settles_no_photo(tmp_path):
    """Gemini avatar_001 v194 (2026-12-06): v193 passed gate 1 run with --staged (only what needs the whole set), and its
    head_000deg, failing three stage items, was copied on as settled and never sent back"""
    import json
    ws = avatar(tmp_path)
    ok = {'1 照片檢查': dict(FAIL=0, WARN=3, PASS=9)}
    v1 = version(ws, 1, ok); version(ws, 2)
    g = v1 / 'output' / 'gates.json'
    d = json.loads(g.read_text()); ns.EASE = 1.0
    for staged, settled in ((True, False), (False, True)):          # said by run_all since 2.66.99
        g.write_text(json.dumps(dict(d, staged=staged)))
        assert bool(ns.settled_photos(str(ws), 2, str(ws / 'v002' / 'photos'))) == settled
    # older ones: staged from 2.66.92 on, when the version was drawn stage by stage
    (v1 / 'guides').mkdir(exist_ok=True); (v1 / 'guides' / 'stage.json').write_text('{}')
    for body3d, settled in (('2.66.95', False), ('2.66.91', True)):
        g.write_text(json.dumps(dict(d, code=dict(body3d=body3d))))
        assert bool(ns.settled_photos(str(ws), 2, str(ws / 'v002' / 'photos'))) == settled


def test_a_retouch_sheet_hands_the_pasted_guide_of_a_diagonal(tmp_path, monkeypatch):
    """Gemini avatar_001 v093-v096 (2026-12-02): a diagonal was to be redrawn from a sentence about the back of the top;
    what came back was worse and four more photos failed. The sheet now carries the photo's pasted guide (the level
    photos on the model, from its camera), for the diagonals, the top view and the tilted rings; not for the rest"""
    import cv2
    import numpy as np
    import guides
    req = tmp_path / 'ai_fix_request'; (req / 'photos').mkdir(parents=True)
    for n in ('06_225deg_back_right', '03_090deg_left', 'el30_045deg', 'head_045deg'):
        cv2.imwrite(str(req / 'photos' / (n + '.jpg')), np.full((64, 64, 3), 255, np.uint8))
    (req / 'AI修圖單.md').write_text('# AI 修圖單\n', encoding='utf-8')
    asked = []
    def fake(photos, name, stance=False, cache=None):
        asked.append((name, stance)); return (np.full((64, 64, 3), 200, np.uint8), 0.8) if name != 'el30_045deg' else (None, '沒有正面照')
    monkeypatch.setattr(guides, 'pasted_guide', fake)
    # the figure's own model is loaded before anything is drawn (the person, 2026-12-03: 「這個不對！」: the base of ChatGPT
    # avatar_001 v114's sheet was drawn on the default body, not on the model fitted to its front photo)
    loaded = []
    monkeypatch.setattr(guides, 'the_model', lambda model=None, cache=None, front=None: loaded.append((model, cache, list(asked))))
    mine = ns.figure_model({'follow': True, 'model': {'kg': 50.0}}, {'front_loop': {'model': 'b49f51c74872'}})
    assert mine == {'kg': 50.0, 'follow': True, 'fitted': 'b49f51c74872'}
    assert ns.figure_model({}, {}) is None and ns.figure_model({'model': {'kg': 50.0}}, {'front_loop': {'model': 'x'}}) == {'kg': 50.0}
    assert ns.figure_model({}, {'staged': {'follow': True}, 'front_loop': {'model': 'abc'}}) == {'follow': True, 'fitted': 'abc'}
    assert ns.sheet_pasted(str(req), str(tmp_path), True, model=mine, cache='the/cache') == ['06_225deg_back_right']
    assert loaded == [(mine, 'the/cache', [])]                                          # once, and before the first guide
    assert asked == [('06_225deg_back_right', True), ('el30_045deg', True)]            # the side photo and the close-up have no pasted guide
    sheet = (req / 'AI修圖單.md').read_text(encoding='utf-8')
    assert (req / 'reference' / '06_225deg_back_right_貼圖底圖.png').exists() and '## 貼圖底圖' in sheet and '交給生圖工具的話在最後一節' in sheet
    assert ns.sheet_pasted(str(req), str(tmp_path), True) == [] and (req / 'AI修圖單.md').read_text(encoding='utf-8') == sheet   # said once
    assert len(loaded) == 1                                                             # nothing to draw: no model loaded


def test_a_retouch_sheet_hands_the_images_of_the_first_drawing_never_the_photo_to_improve(tmp_path, monkeypatch):
    """the person, 2026-12-05: 「重畫就是把第三張換成現有的，要改善的圖」: a photo drawn again gets the images it was first
    drawn with, the third replaced by the photo to be improved"""
    import cv2
    import numpy as np
    import guides
    F = guides.FULL
    assert guides.retouch_second(F[0]) == guides.retouch_second(F[180]) == guides.SHEET_FILE      # the model from five sides
    assert guides.retouch_second(F[90]) == F[0] and guides.retouch_second(F[270]) == F[0]           # 「側面的23對調」
    assert [guides.retouch_second(F[a]) for a in (45, 135, 225, 315)] == [F[0], F[180], F[180], F[0]]
    assert guides.retouch_second('head_045deg') == F[45] and guides.retouch_second('head_000deg') == F[0]
    assert guides.retouch_second('top') == F[0] and guides.retouch_second('low20_270deg') == F[270] and guides.retouch_second('x') is None
    ph = tmp_path / 'photos'; ph.mkdir()
    req = tmp_path / 'ai_fix_request'; (req / 'photos').mkdir(parents=True)
    for n in (F[180], F[90], 'head_090deg'):
        cv2.imwrite(str(req / 'photos' / (n + '.jpg')), np.full((64, 64, 3), 255, np.uint8))
    for n in (F[0], F[180], F[90]):
        cv2.imwrite(str(ph / (n + '.jpg')), np.full((64, 64, 3), 128, np.uint8))
    (req / 'AI修圖單.md').write_text('# AI 修圖單\n\n## 1. 05_180deg_back.jpg\n- **問題**：腳踝\n- **怎麼修**：照底圖\n', encoding='utf-8')
    monkeypatch.setattr(guides, 'the_model', lambda *a, **k: None)
    monkeypatch.setattr(guides, 'pasted_guide', lambda *a, **k: (None, ''))
    monkeypatch.setattr(guides, 'model_head', lambda *a, **k: None)
    monkeypatch.setattr(guides, 'model_views', lambda: np.full((32, 96, 3), 90, np.uint8))
    ns.sheet_pasted(str(req), str(ph), True, look=str(ph / (F[0] + '.jpg')))
    refs = sorted(os.listdir(req / 'reference'))
    assert refs == sorted([f'{F[180]}_模型的五個方向.png', f'{F[180]}_正面照.jpg', f'{F[90]}_來源_{F[0]}.jpg',
                           f'{F[90]}_參考_{F[180]}.jpg', f'head_090deg_來源_{F[90]}.jpg']), refs
    (req / 'AI修圖單.md').write_text('# AI 修圖單\n\n## 1. 05_180deg_back.jpg\n- **問題**：腳踝\n- **怎麼修**：照底圖\n', encoding='utf-8')
    ns.sheet_words(str(req))
    text = (req / 'AI修圖單.md').read_text(encoding='utf-8')
    # the back as when first drawn: the model from five sides, then the front photo; not the photo to improve (the person,
    # 2026-12-05: 「正面背面，不能套用要改善的圖」)
    back = text.split(f'### `{F[180]}.jpg`')[1].split('### ')[0]
    assert f'`reference/{F[180]}_模型的五個方向.png`' in back and f'`reference/{F[180]}_正面照.jpg`' in back and '要改善的圖' not in back
    assert back.index('模型的五個方向') < back.index('_正面照.jpg')
    side = text.split(f'### `{F[90]}.jpg`')[1].split('### ')[0]
    assert f'`reference/{F[90]}_來源_{F[0]}.jpg`' in side and '要改善的圖' not in side
    # never the drawing to improve (the person, 2026-12-06: 「重畫改成真的完全重畫，不要給上次錯誤的」): a photo drawn before it
    assert f'`reference/{F[90]}_參考_{F[180]}.jpg`' in side
    assert guides.retouch_third(F[270]) == F[90] and guides.retouch_third('head_045deg') == 'head_000deg' and guides.retouch_third(F[0]) is None


def test_one_coefficient_makes_every_check_easier_or_harder(monkeypatch):
    """the user, 2026-12-01: "整個flow要有一個check rule 容易 or 困難的係數，1就是原來的，2就是規格放寬2倍，0.5 就是更窄一倍" """
    import ease
    import guides
    assert ease.value() == 1 and ease.le(12) == 12 and ease.ge(0.95) == 0.95
    row = lambda v: guides._r('p', 'x', v, 12.0, 'mm', '')
    assert row(20)['level'] == 'FAIL' and row(20)['limit'] == 12
    monkeypatch.setenv('AVATAR_EASE', '2')
    assert ease.le(12) == 24 and abs(ease.ge(0.95) - 0.90) < 1e-9          # twice as far off; twice as much may be missing
    assert row(20)['level'] == 'PASS' and row(20)['limit'] == 24 and row(25)['level'] == 'FAIL'
    monkeypatch.setenv('AVATAR_EASE', '0.5')
    assert row(7)['level'] == 'FAIL' and row(5)['level'] == 'PASS' and abs(ease.ge(0.95) - 0.975) < 1e-9
    monkeypatch.setenv('AVATAR_EASE', '40')
    assert ease.ge(0.95) == 0.0                                             # never below nothing


def test_every_limit_is_in_the_one_file_and_can_be_changed_there(monkeypatch):
    """the user, 2026-12-01: "每個check rule 都有一個變數名，系統有一個file 可以查，要4x 2x 1x 改file，某個測項要放寬也是改這個file" """
    import re
    import ease
    here = os.path.join(os.path.dirname(os.path.abspath(ns.__file__)))
    doc = json.load(open(os.path.join(here, 'checks.json'), encoding='utf-8')); rules = doc['rules']
    used = {}
    for f in ('guides.py', 'check_turnaround.py', 'fit_report.py', 'part_compare.py', 'feature_compare.py', 'brightness_compare.py', 'pose_view.py', 'clothes_check.py', 'garment_pictures.py'):
        for name, num in re.findall(r"ease\.rule\('([\w.]+)', ([0-9.]+)", open(os.path.join(here, f), encoding='utf-8').read()):
            used[name] = float(num)
    assert len(used) >= 100 and set(used) == set(rules), sorted(set(used) ^ set(rules))      # every rule of the code, and no other
    for name, r in rules.items():
        assert r['kind'] in ('最多', '至少') and r['unit'] and r['what'] and r['where'] and r['factor'] > 0, name
    assert isinstance(doc['ease'], (list, int, float)) and '說明' in doc
    # one rule made easier in the file, and the whole flow made easier in the file
    monkeypatch.setattr(ease, '_doc', dict(ease=[2, 1], rules={'stage.FLIP_FAIL': dict(limit=10.0, factor=1.5), 'gate1.HULL_COVER_FAIL': dict(limit=0.95, factor=1)}))
    assert ease.rule('stage.FLIP_FAIL', 10.0, scale=False) == 15.0 and ease.rule('stage.FLIP_FAIL', 10.0) == 15.0     # the rung in force: 1 (AVATAR_EASE)
    monkeypatch.delenv('AVATAR_EASE'); monkeypatch.setattr(ease, 'rungs', lambda: [2.0, 1.0])   # nothing handed on: the file's first rung
    assert ease.value() == 2 and ease.rule('stage.FLIP_FAIL', 10.0) == 30.0 and abs(ease.rule('gate1.HULL_COVER_FAIL', 0.95, kind='ge') - 0.90) < 1e-9
    assert ease.rule('a.rule.the.file.does.not.have', 7.0) == 14.0
    e = doc['ease'] if isinstance(doc['ease'], list) else [doc['ease']]        # the file as it is: its rungs end at 1 or below
    assert e[-1] <= 1 and all(x > 0 for x in e)


def test_the_page_of_rules_is_the_file(monkeypatch):
    """docs/Checks.md lists every rule for people; it is made from checks.json and may not drift from it"""
    import ease
    monkeypatch.undo()                                   # the file as it is, its own rungs
    page = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(ns.__file__))), 'docs', 'Checks.md'), encoding='utf-8').read()
    assert page.strip() == ease.table().strip(), 'docs/Checks.md 和 body3d/checks.json 不一致：python body3d/ease.py > docs/Checks.md'


def test_claude_can_hold_an_avatar(tmp_path, monkeypatch):
    """a message cannot stop an executor (it does what next_step prints): ChatGPT avatar_001 v102 drew 16 photos Claude
    had asked it to wait with. An order's "hold" makes next_step say WAITING until it is taken away"""
    ws = avatar(tmp_path); version(ws, 1, G1, ['主環 45° 剪影'])
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(hold='右邊兩張斜角的底圖在改')})
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    assert r['state'] == 'WAITING' and '右邊兩張斜角的底圖在改' in r['why'] and '--wait' in r['steps'][0]
    monkeypatch.setattr(ns, 'orders', lambda: {})
    assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})['state'] != 'WAITING'


def test_the_rungs_are_taken_one_after_the_other(tmp_path, monkeypatch):
    """... "我們可以從4倍check 過了，換2倍check，再1倍check，甚至不夠要更嚴0.8". An order's "ease": [4, 2, 1]: the run is
    started with the rung's coefficient; a result measured with another is measured again; a rung that is passed
    gives way to the next; only the last one passed is DONE"""
    ws = avatar(tmp_path)
    import ease
    monkeypatch.setattr(ease, 'rungs', lambda: [4.0, 2.0, 1.0])            # body3d/checks.json: "ease": [4, 2, 1]
    four = {'1 照片檢查': dict(FAIL=0, WARN=3, PASS=9), '2 烘焙前檢查': dict(FAIL=0, WARN=0, PASS=9),
            '3 GLB 驗證': dict(FAIL=0, WARN=0, PASS=9), '4 最終驗收': dict(FAIL=0, WARN=0, PASS=9)}
    def ran(n, ease_, deliverable=True, gates=four):
        v = version(ws, n, gates, deliverable=deliverable)
        g = json.load(open(v / 'output' / 'gates.json')); g['ease'] = ease_; json.dump(g, open(v / 'output' / 'gates.json', 'w'))
        return v
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(ease_to=1)})      # Claude has let it go all the way down
    state = {}
    ran(1, 1, deliverable=False, gates=G1)                                 # measured as written: not this rung's result
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] == 'RUN' and '--ease 4' in ' '.join(r['steps']) and '檢查係數' in r['why']
    ran(2, 4)                                                              # the first rung passed
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    said = ' '.join(r['steps'])
    assert r['state'] == 'RUN' and '--ease 2' in said and '係數4全過' in said and state['ease_i'] == 1
    assert '還不是交付' in (ws / 'ease.md').read_text(encoding='utf-8')
    assert state['rounds_from'] == 3                                       # the rounds of rung 2 are its own, from v003
    ran(3, 2)
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] == 'RUN' and '--ease 1 ' in ' '.join(r['steps']) + ' ' and state['ease_i'] == 2    # 1 is written too: run_all's own default is the first rung
    ran(4, 1)
    assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)['state'] == 'DONE'
    # one rung, 1: as it was before there were rungs
    monkeypatch.setattr(ease, 'rungs', lambda: [1.0])
    ws2 = avatar(tmp_path / 'b'); version(ws2, 1, four, deliverable=True)
    assert ns.decide(str(ws2), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})['state'] == 'DONE'


def test_every_gate_passed_at_a_loose_coefficient_is_not_called_a_delivery(monkeypatch):
    """2026-12-01: both executors' progress messages said 可以交付 when every gate passed at coefficient 4, and the
    result's page and the state page said the same. Only the ladder's last rung is a delivery"""
    import ease, state_page
    monkeypatch.setattr(ease, 'rungs', lambda: [4.0, 2.0, 1.0])
    said = ns.passed_words(dict(deliverable=True, ease=4), [4.0, 2.0, 1.0])
    assert '可以交付' not in said and '還不是交付' in said and '係數 4' in said and '係數 1' in said
    assert ns.passed_words(dict(deliverable=True, ease=1), [4.0, 2.0, 1.0]) == '。**可以交付**'
    assert ns.passed_words(dict(deliverable=True), [1.0]) == '。**可以交付**'            # a result from before there were rungs
    assert ns.passed_words(dict(deliverable=False, ease=4), [4.0, 2.0, 1.0]) == '。還不能交付'
    four = {str(k): dict(PASS=9, WARN=0, FAIL=0) for k in (1, 2, 3, 4)}
    gates = lambda k: dict(gates={f'{n} x': v for n, v in four.items()}, deliverable=True, ease=k)
    loose = state_page.run_event(1, gates(4), [], 'RUN', '')
    page = state_page.page('/x/avatar/gemini/avatar_001', [dict(loose, at='2026-12-01T10:00:00+08:00')])
    assert '係數 4 四道關卡全過，還不是交付' in page and '全過，可以交付' not in page
    page = state_page.page('/x/avatar/gemini/avatar_001', [dict(state_page.run_event(1, gates(1), [], 'DONE', ''), at='2026-12-01T10:00:00+08:00')])
    assert '四道關卡全過，可以交付' in page


def test_a_passed_rung_waits_for_claude_before_the_next(tmp_path, monkeypatch):
    """the user, 2026-12-02: "x4 完成的時候Claude 就應該判斷這些問題是不是x2 x1 修的掉，修不掉不能進x2 x1". A rung that
    is passed is not followed by the next one by itself: the avatar says so once and waits, until orders.json says how
    far down it may go"""
    ws = avatar(tmp_path)
    import ease
    monkeypatch.setattr(ease, 'rungs', lambda: [4.0, 2.0, 1.0])
    four = {'1 照片檢查': dict(FAIL=0, WARN=3, PASS=9), '2 烘焙前檢查': dict(FAIL=0, WARN=0, PASS=9),
            '3 GLB 驗證': dict(FAIL=0, WARN=0, PASS=9), '4 最終驗收': dict(FAIL=0, WARN=0, PASS=9)}
    v = version(ws, 1, four, deliverable=True)
    g = json.load(open(v / 'output' / 'gates.json')); g['ease'] = 4; json.dump(g, open(v / 'output' / 'gates.json', 'w'))
    monkeypatch.setattr(ns, 'orders', lambda: {})
    state = {}
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    said = ' '.join(r['steps'])
    assert r['state'] == 'WAITING' and '等Claude看成品' in said and '--wait' in said and state.get('ease_i', 0) == 0
    assert (ws / 'ease.md').read_text(encoding='utf-8').startswith('球在：Claude')
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)          # asked again: the message is not put twice
    assert r['state'] == 'WAITING' and '等Claude看成品' not in ' '.join(r['steps'])
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(ease_to=2)})   # Claude: as far as 2
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] == 'RUN' and '--ease 2' in ' '.join(r['steps']) and state['ease_i'] == 1
    v2 = version(ws, 2, four, deliverable=True)
    g = json.load(open(v2 / 'output' / 'gates.json')); g['ease'] = 2; json.dump(g, open(v2 / 'output' / 'gates.json', 'w'))
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)          # 2 passed: 1 was not allowed
    assert r['state'] == 'WAITING' and state['ease_i'] == 1


def test_a_passed_rung_can_go_straight_to_the_last(tmp_path, monkeypatch):
    """the person, 2026-12-04 (Gemini avatar_001 passed x4 at v135): 「X4 會誤差很大，是不是用X1」「之前不錯的是x1，就用x1」.
    "ease_straight" with "ease_to": 1: the next run is measured at 1, not at 2 first"""
    ws = avatar(tmp_path)
    import ease
    monkeypatch.setattr(ease, 'rungs', lambda: [4.0, 2.0, 1.0])
    four = {'1 照片檢查': dict(FAIL=0, WARN=3, PASS=9), '2 烘焙前檢查': dict(FAIL=0, WARN=0, PASS=9),
            '3 GLB 驗證': dict(FAIL=0, WARN=0, PASS=9), '4 最終驗收': dict(FAIL=0, WARN=0, PASS=9)}
    v = version(ws, 1, four, deliverable=True)
    g = json.load(open(v / 'output' / 'gates.json')); g['ease'] = 4; json.dump(g, open(v / 'output' / 'gates.json', 'w'))
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(ease_to=1, ease_straight=True)})
    state = {}
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    said = ' '.join(r['steps'])
    assert r['state'] == 'RUN' and '--ease 1 ' in said + ' ' and '係數4全過' in said and state['ease_i'] == 2
    assert '通過了檢查係數 4' in r['why']
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(ease_to=1)})     # without it: one rung at a time
    state = {}
    assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)['state'] == 'RUN' and state['ease_i'] == 1


def test_once_a_stopped_run_is_run_to_the_end_for_the_whole_picture(tmp_path, monkeypatch):
    """the user, 2026-12-01: "放寬之後，整個可以跑完，我們可以有全局，知道整個問題是卡在哪裡". A run that stopped at gate 1
    says nothing of the three gates after it. An order's "through": the same photos again with --force, into their own
    folder; its four gates go to Claude; then the work goes on as it would have"""
    ws = avatar(tmp_path); v = version(ws, 1, G1, ['主環 45° 剪影'])
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(through='2026-12-01')})
    state = {}
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] == 'RUN' and '--force' in r['steps'][0] and 'output_through' in r['steps'][0] and '全局' in r['why']
    whole = v / 'output_through'; whole.mkdir()
    four = dict(G1, **{'2 烘焙前檢查': dict(FAIL=3, WARN=1, PASS=20), '3 GLB 驗證': dict(FAIL=0, WARN=2, PASS=30), '4 最終驗收': dict(FAIL=2, WARN=0, PASS=7)})
    json.dump(dict(gates=four, deliverable=False), open(whole / 'gates.json', 'w'))
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    note = (ws / 'through.md').read_text(encoding='utf-8')
    assert r['state'] == 'UPLOAD' and '全局_跑到最後' in r['steps'][1] and state['through'] == '2026-12-01'
    assert '| 4 最終驗收 | 2 | 0 | 7 |' in note and note.startswith('球在：')
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)      # said once: the work goes on
    assert r['state'] not in ('RUN', 'UPLOAD') or 'output_through' not in ' '.join(r['steps'])
    monkeypatch.setattr(ns, 'orders', lambda: {})                                     # no such order: nothing of it
    r = ns.decide(str(avatar(tmp_path / 'b')), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    assert 'output_through' not in ' '.join(r['steps'])


def test_a_released_front_photo_is_never_on_the_retouch_sheet(tmp_path):
    """Gemini v041, 2026-11-30: the run failed gate 1, the retouch sheet mends the photo furthest upstream, and that
    was the released front photo: rule 4 says it may not be changed, so nothing could be done. A released photo is
    the one that is right: the sheet names the photos after it. Only the released photo is wrong: a message to
    Claude, not a redraw"""
    import os
    import ai_request
    leaf = lambda o, item, photo: dict(order=o, item=item, owner='照片', confidence='高', cause='c', action=f'重畫 {photo}',
                                       evidence={}, stage=1, path=['照片'])
    def made(n, leaves):
        v = version(ws, n, G1, [d['item'] for d in leaves]); out = v / 'output'
        json.dump(leaves, open(out / 'diagnosis.json', 'w'), ensure_ascii=False)
        ai_request.make(str(v / 'photos'), str(out), leaves)              # as run_all writes it: it does not know
        return v, out
    ws = avatar(tmp_path)
    both = [leaf(1, '主環 45° 剪影', '02_045deg_front_left'), leaf(2, '主環 0° 剪影', '01_000deg_front')]
    v, out = made(1, both)
    assert sorted(os.listdir(out / 'ai_fix_request' / 'photos')) == ['01_000deg_front.jpg', 'head_000deg.jpg']   # its close-up follows (2.66.10)
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})   # not released: the front photo is mended first
    assert r['state'] == 'RETOUCH' and '01_000deg_front.jpg' in r['steps'][0]
    state = dict(front_ok=ns.front_digest(str(v / 'photos')))
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    sheet = (out / 'ai_fix_request' / 'AI修圖單.md').read_text(encoding='utf-8')
    assert r['state'] == 'RETOUCH' and '照單重畫：02_045deg_front_left.jpg' in r['steps'][0]
    assert '不可以改的照片**：`01_000deg_front.jpg`' in sheet and '## 1. 02_045deg_front_left.jpg' in sheet
    assert state['runs'][-1]['asked'] == ['主環 45° 剪影']                # what was asked: not the released photo's item
    # nothing but the released photo: Claude is asked
    ws = avatar(tmp_path / 'b'); v, out = made(1, both[1:])
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', dict(front_ok=ns.front_digest(str(v / 'photos'))))
    assert r['state'] == 'ESCALATE' and '第 4 條' in r['why'] and not os.path.exists(out / 'ai_fix_request')


def test_a_new_front_photo_is_never_taken_for_the_released_one(tmp_path, monkeypatch):
    """ChatGPT avatar_001 v097: a new front photo, 22 mm off the model at the mouth, was taken for the released one
    of v095 ("the same picture at another size": two front photos of one avatar on white differ by less than that
    test allowed), so nothing measured it and Claude never saw it. Only the same file is the released photo; and a
    photo that is on record as released by that mistake is sent back by Claude's front_redo"""
    monkeypatch.setattr(ns, "ROUND_REVIEW", False)   # the review of each photo, before one review a round
    import cv2, numpy as np
    ws = tmp_path / 'avatar' / 'chatgpt' / 'avatar_001'; old = ws / 'v001' / 'photos'; new = ws / 'v002' / 'photos'
    old.mkdir(parents=True); new.mkdir(parents=True)
    im = np.full((256, 256, 3), 255, np.uint8); im[40:220, 100:156] = 90
    cv2.imwrite(str(old / '01_000deg_front.jpg'), im)
    im[60:70, 120:136] = 200                                   # the same figure, another face
    cv2.imwrite(str(new / '01_000deg_front.jpg'), im)
    d0, d1 = ns.front_digest(str(old)), ns.front_digest(str(new))
    state = dict(front_ok=d0)
    assert d0 != d1 and ns.front_released(str(ws), 1, str(old), state) and not ns.front_released(str(ws), 2, str(new), state)
    go = lambda order=None: ns.front_review(str(ws), 2, str(new), state, 'ChatGPT', 'avatar_001', order, 'next_step')
    assert go()['state'] == 'REVIEW'                           # the new photo is looked at
    state = dict(front_ok=d1, front_ok_by='order')             # what the mistake left on record
    r = go(dict(front_redo=dict(digest=d1, note='五官差 22 mm')))
    assert r['state'] == 'DRAW' and '五官差 22 mm' in r['why'] and 'front_ok' not in state



def test_an_old_python_is_told_to_make_the_new_environment(tmp_path, monkeypatch):
    """the person, 2026-12-02: "Python 使用uv and Python 3.14". A pull brings the program, not the Python: next_step says
    so itself (an executor does what it prints, not what a message says), with the command, and nothing is drawn or
    run before that"""
    monkeypatch.delenv('NEXT_STEP_ANY_PYTHON', raising=False)
    monkeypatch.setattr(ns, 'PYTHON', (99, 0))
    ws = avatar(tmp_path); version(ws, 1, G0, deliverable=True)
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', 'hull', {})
    assert r['state'] == 'UPDATE' and 'uv sync --python 99.0' in r['steps'][0] and '.venv/bin/python' in r['steps'][1]
    monkeypatch.setattr(ns, 'PYTHON', (3, 0))
    assert ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', 'hull', {})['state'] != 'UPDATE'


def test_claude_asks_for_the_garment_pictures_even_under_a_hold(tmp_path, monkeypatch):
    """the person, 2026-12-03: 「要 AI 根據正背面圖，畫出衣服正背圖」. An order with "garments" has the image tool draw her
    clothes alone from the front and the back photo; the pictures are checked against the photos; with both good the
    hold is back in force"""
    import cv2
    import numpy as np
    import garment_pictures as gp
    ws = tmp_path / 'ws'; ph = ws / 'v001' / 'photos'; ph.mkdir(parents=True)
    photo = np.full((400, 400, 3), 255, np.uint8); photo[60:360, 150:250] = (150, 170, 220)      # a figure (skin)
    photo[120:180, 150:250] = (140, 130, 220); photo[200:340, 150:250] = (60, 60, 60)             # a top, trousers
    for n in ('01_000deg_front', '05_180deg_back'):
        cv2.imwrite(str(ph / (n + '.jpg')), photo, [cv2.IMWRITE_JPEG_QUALITY, 95])
    monkeypatch.setattr(ns, 'orders', lambda: {'gemini/avatar_001': dict(do='staged', id='g1', garments='v001', hold='等 Claude')})
    monkeypatch.setattr(ns, 'self_update', lambda *a, **k: None, raising=False)
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, {})
    assert r['state'] == 'DRAW' and '衣服圖' in r['why'] and '正面（還沒畫）' in r['why'] and '背面（還沒畫）' in r['why']
    sheet = ws / 'garments' / gp.SHEET
    assert sheet.exists() and (ws / 'garments' / 'source_front.jpg').exists() and '只留下她穿的衣服' in sheet.read_text(encoding='utf-8')
    good = np.full_like(photo, 255); good[120:180, 150:250] = (140, 130, 220); good[200:340, 150:250] = (60, 60, 60)
    assert gp.check(good, photo) == []
    assert '人還在圖裡' in ' '.join(gp.check(photo, photo))                       # the whole figure left in
    moved = np.roll(good, 60, axis=1); assert '人物外面' in ' '.join(gp.check(moved, photo))
    assert '大小' in gp.check(good[:200], photo)[0] and '沒有畫出來' in gp.check(np.full_like(photo, 255), photo)[0]
    cv2.imwrite(str(ws / 'garments' / 'garment_front.jpg'), good, [cv2.IMWRITE_JPEG_QUALITY, 95])
    cv2.imwrite(str(ws / 'garments' / 'garment_back.jpg'), moved, [cv2.IMWRITE_JPEG_QUALITY, 95])
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, {})
    assert r['state'] == 'DRAW' and '正面' not in r['why'].split('要畫的：')[1].split('。')[0] and '背面（要重畫' in r['why']
    assert '上一張要改的地方' in sheet.read_text(encoding='utf-8')
    cv2.imwrite(str(ws / 'garments' / 'garment_back.jpg'), good, [cv2.IMWRITE_JPEG_QUALITY, 95])
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, {})
    assert r['state'] == 'WAITING' and '等 Claude' in r['why']
    # the side and the top photo too (the person: 「衣服的點要正面背面左側右側的點」「還要俯視」), once they are there
    cv2.imwrite(str(ph / '03_090deg_left.jpg'), photo, [cv2.IMWRITE_JPEG_QUALITY, 95])
    r = ns.decide(str(ws), 'avatar_001', 'Gemini', 'avatar_001', None, {})
    assert r['state'] == 'DRAW' and '左側面（還沒畫）' in r['why'] and '正面（' not in r['why'] and (ws / 'garments' / 'source_left.jpg').exists()
    small = np.full_like(photo, 255); small[120:130, 150:250] = (140, 130, 220)          # from above: little garment is enough
    assert '沒有畫出來' in gp.check(small, photo)[0] and gp.check(small, photo, least=gp.TOP_AREA_MIN) == []


def test_an_order_that_dresses_the_model_lifts_the_lock_of_the_bare_one(tmp_path):
    """ChatGPT avatar_001, 2026-12-03: its model was fitted and locked to a front photo drawn on the bald, bare model
    (the head as large as her head and hair together). The order that gives her the model's hair and clothes must not
    put that hair on that head: the lock is lifted, the front loop starts over, the old lock is kept beside it"""
    wear = dict(hair='rehmanpolanski_hair_bun_brown', top='punkduck_sport_bra', bottom='yoga_leggings')
    bare = dict(cup='F', kg=45.0, cm=165.0)

    def figure(name):
        ws = tmp_path / name / 'chatgpt' / 'avatar_001'; ws.mkdir(parents=True)
        version(ws, 1, gates=G1, fails=('x',))
        json.dump(dict(sliders={}, targets={'head/head-scale-vert-incr': 1.0}, build=bare, fitted_to='aaaaaaaaaaaa'), open(ws / 'model_lock.json', 'w'))
        state = dict(front_loop=dict(model='aaaaaaaaaaaa', guide='aaaaaaaaaaaa', seen={'aaaaaaaaaaaa': None}, matched='bbbbbbbbbbbb'),
                     model_fit='aaaaaaaaaaaa', front_ok='bbbbbbbbbbbb', front_ok_by='order', front_review=dict(digest='bbbbbbbbbbbb'))
        return ws, state

    was = ns.orders
    try:
        ws, state = figure('dressed')
        ns.orders = lambda: {'chatgpt/avatar_001': dict(do='staged', id='dress-her', stance=True, follow=True, keep=[], model=dict(bare, **wear, colours=dict(hair='#5a3523')))}
        r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
        assert r['state'] == 'DRAW' and state['staged']['order'] == 'dress-her'
        assert not any(k in state for k in ('front_loop', 'model_fit', 'front_ok', 'front_ok_by', 'front_review'))
        assert not (ws / 'model_lock.json').exists() and json.load(open(ws / 'model_lock_before_v002.json'))['fitted_to'] == 'aaaaaaaaaaaa'
        assert ns.figure_model(ns.orders()['chatgpt/avatar_001'], state) == dict(bare, **wear, colours=dict(hair='#5a3523'), follow=True)   # no 'fitted': her build's model
        # an order that changes nothing she wears leaves the lock alone: the released front photo and its model stay
        ws, state = figure('same')
        ns.orders = lambda: {'chatgpt/avatar_001': dict(do='staged', id='again', stance=True, follow=True, keep=[], model=dict(bare))}
        ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
        assert state['model_fit'] == 'aaaaaaaaaaaa' and state['front_loop']['model'] == 'aaaaaaaaaaaa' and (ws / 'model_lock.json').exists()
        ws, state = figure('no_model_key')
        ns.orders = lambda: {'chatgpt/avatar_001': dict(do='staged', id='again2', stance=True, follow=True, keep=[])}
        ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
        assert state['model_fit'] == 'aaaaaaaaaaaa' and (ws / 'model_lock.json').exists()
    finally:
        ns.orders = was


def test_a_message_claude_must_see_is_registered_once_it_is_on_the_drive(tmp_path, capsys):
    """--posted takes the name of the folder the executor made on the Drive: four digits and its own name. It marks the
    review request (or the stop) that is waiting as posted; anything else is refused"""
    ws = tmp_path / 'avatar' / 'chatgpt' / 'avatar_001'; ph = ws / 'v001' / 'photos'; ph.mkdir(parents=True)
    (ph / '01_000deg_front.jpg').write_bytes(b'first')
    json.dump(dict(front_review=dict(digest='x', version=1, asked_at='2026-12-03T19:44:11+08:00')), open(ws / 'avatar_state.json', 'w'))
    assert ns.main(['--workspace', str(ws), '--posted', '0163_claude_正面照請複核']) == 2          # not its own name
    assert ns.main(['--workspace', str(ws), '--posted', '正面照請複核']) == 2
    assert 'posted' not in json.load(open(ws / 'avatar_state.json'))['front_review']
    capsys.readouterr()
    ns.main(['--workspace', str(ws), '--posted', '0163_chatgpt_正面照請複核'])
    st = json.load(open(ws / 'avatar_state.json'))
    assert st['posted_log'][-1]['name'] == '0163_chatgpt_正面照請複核'


def test_all_33_drawn_again_starts_on_the_first_rung(tmp_path, monkeypatch):
    """the person, 2026-12-04: 「整個重畫的時候，就要回到最初的狀態」. Gemini avatar_001 passed x4 and x2 on its old
    photos; all 33 were drawn again on the dressed model and the new set's first run was measured at x1"""
    ws = avatar(tmp_path)
    import ease
    monkeypatch.setattr(ease, 'rungs', lambda: [4.0, 2.0, 1.0])
    version(ws, 1, G1, deliverable=False)
    for order, rung in ((dict(do='staged', id='redraw-all', stance=True, keep=[]), 0),
                        (dict(do='staged', id='copy-and-measure', stance=True, ladder='new-set'), 0),
                        (dict(do='staged', id='only-some', stance=True, keep=['01_000deg_front']), 2),
                        (dict(do='staged', id='copy', stance=True), 2)):
        monkeypatch.setattr(ns, 'orders', lambda order=order: {'chatgpt/avatar_001': order})
        state = dict(ease_for=[4.0, 2.0, 1.0], ease_i=2)
        r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
        assert r['state'] == 'DRAW' and state['ease_i'] == rung, order['id']
    # the word is used once: the rung it climbs to afterwards stays
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(ladder='new-set')})
    state = dict(ease_for=[4.0, 2.0, 1.0], ease_i=2)
    assert ns.ease_now(ns.orders()['chatgpt/avatar_001'], state)[0] == 4.0
    state['ease_i'] = 1
    assert ns.ease_now(ns.orders()['chatgpt/avatar_001'], state)[0] == 2.0


def test_the_road_page_shows_the_photos_the_avatar_has_now():
    """the person, 2026-12-04, on Gemini avatar_001's page (313 entries from v001 on, 3.7 MB): 「這個弄太複雜了，包含太多之前」.
    All 33 drawn again is another set of photos: the page begins there, the record keeps everything"""
    import state_page
    run = lambda n: dict(state_page.run_event(n, {'1 照片檢查': dict(FAIL=0, WARN=0, PASS=9)}, [], 'RUN', ''), at='2026-12-01T10:00:00+08:00')
    draw = lambda n, st, have=(): dict(kind='draw', version=n, stage=st, title='', draw=['x'], redo=[], waived=[], results=[], before=[], pics={},
                                       have=list(have), state='DRAW', why='', at='2026-12-03T10:00:00+08:00')
    old = [run(1), run(2), run(3)]
    # an order that draws all 33 again says so in its answer
    trace = old + [dict(kind='note', version=4, state='DRAW', why=state_page.FRESH + '：換了模型', at='2026-12-03T09:00:00+08:00'), draw(4, 1), draw(4, 2), run(4)]
    cur, before = state_page.this_set(trace)
    assert before == 3 and [e.get('version') for e in cur] == [4, 4, 4, 4]
    page = state_page.page('/x/avatar/gemini/avatar_001', trace)
    assert '只畫現在這一組照片走過的路（從 v004 整組重畫開始）' in page and '之前的 3 筆' in page and 'v001' not in page
    # ... and so does a version that begins at the front photo, with no note of its own (ChatGPT avatar_001 v116)
    cur, before = state_page.this_set(old + [draw(5, 1), draw(5, 2)])
    assert before == 3 and len(cur) == 2
    # a front photo drawn again inside a version, and a version that copies its photos, are the same set
    assert state_page.this_set([draw(1, 1), draw(1, 1), draw(1, 2, ['a']), run(1), draw(2, 4, ['a', 'b']), run(2)])[1] == 0
    # ... and so is a version that goes back to the front photo after a failed run: its photos were copied
    assert state_page.this_set([draw(1, 1), run(1), draw(2, 1, ['a', 'b'])])[1] == 0
    assert '只畫現在這一組' not in state_page.page('/x/avatar/gemini/avatar_001', old)
    assert 'state_page.FRESH' in open(ns.__file__, encoding='utf-8').read()       # next_step's answer begins with the same words


def test_front_drawn_again_with_the_rest_kept_gets_her_look(tmp_path, monkeypatch):
    """the person, 2026-12-04: 「應該是標準的1.1 到1.5」: the front photo is drawn again and the top and tilted photos
    are kept. The image tool gets her look as a figure drawn again from nothing does (her old front photo and her old
    enlarged heads); without it it had the model's five sides alone (Gemini's v036 front photo was another person)"""
    ws = avatar(tmp_path)
    v1 = version(ws, 1, G1); (v1 / ns.LOOK).write_bytes(b'pretty'); (v1 / ns.LOOK_HEADS).mkdir()
    (v1 / ns.LOOK_HEADS / 'head_000deg.jpg').write_bytes(b'h')
    version(ws, 2, G1)
    kept = [n for n in ns.ALL33 if n == 'top' or n.startswith(('el30_', 'low20_'))]
    for keep, again in ((kept, True), (['01_000deg_front'] + kept, False)):
        monkeypatch.setattr(ns, 'orders', lambda keep=keep: {'chatgpt/avatar_001': dict(do='staged', id='r' + str(len(keep)), stance=True, keep=keep)})
        r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
        assert r['state'] == 'DRAW' and len(kept) == 17
        step = r['steps'][0]
        assert (str(v1 / ns.LOOK) in step and ns.LOOK_HEADS in step and '長相的參考' in r['why']) == again, step
        assert '01_000deg_front.jpg' in step if not again else '01_000deg_front.jpg' not in step.split(' && ')[1]
    # the person, the same day: 「正面照帶她原本的長相圖，後面衍生的圖都有模型的影像，不能用」: the order names her original
    # look; it alone goes in, no old close-ups (every photo drawn since carries the model)
    (ws / 'look_original.jpg').write_bytes(b'her')
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(do='staged', id='her-look', stance=True, keep=kept, look='look_original.jpg')})
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', {})
    step = r['steps'][0]
    assert str(ws / 'look_original.jpg') in step and str(v1 / ns.LOOK) not in step and ns.LOOK_HEADS not in step and '原本的長相圖' in r['why'], step


def test_an_order_can_start_its_set_at_a_later_rung(tmp_path, monkeypatch):
    """the person, 2026-12-04 (decision 16, ChatGPT avatar_001 v121): 「直接用係數 1」. "ease_start": 1 makes the first run
    of the order's set use coefficient 1, once per order id: after that the ladder goes on as it would"""
    import ease
    monkeypatch.setattr(ease, 'rungs', lambda: [4.0, 2.0, 1.0])
    state = {}
    e, _ = ns.ease_now(dict(id='a', ease_start=1), state)
    assert e == 1.0 and state['ease_i'] == 2
    state['ease_i'] = 0                                   # moved since (a new set of the same order): not set again
    assert ns.ease_now(dict(id='a', ease_start=1), state)[0] == 4.0
    assert ns.ease_now(dict(id='b', ease_start=2), state)[0] == 2.0        # another order: its own start
    assert ns.ease_now(dict(id='c'), {})[0] == 4.0                          # none given: the first rung


def test_a_sheet_that_hands_back_a_close_up_drawn_the_wrong_way_round_is_written_again(tmp_path, monkeypatch):
    """ChatGPT avatar_001 v121-v125: the sheet of v125 was written before 2.66.14 and still holds head_270deg drawn
    facing left as its base. next_step.stale_reversed finds it, so the sheet is written again by the program that
    puts the spec head there; once written again it is not found any more"""
    import cv2
    import numpy as np
    import ai_request

    def side(flip=False):
        im = np.full((512, 512, 3), 255, np.uint8)
        cv2.ellipse(im, (256, 200), (70, 90), 0, 0, 360, (60, 50, 40), -1)
        cv2.circle(im, (345, 140), 42, (60, 50, 40), -1)
        cv2.ellipse(im, (186, 215), (22, 12), 0, 0, 360, (150, 170, 200), -1)
        cv2.rectangle(im, (225, 280), (285, 380), (150, 170, 200), -1)
        cv2.rectangle(im, (60, 380), (452, 511), (120, 110, 160), -1)
        return im[:, ::-1].copy() if flip else im
    monkeypatch.setattr(ai_request, 'closeup_reference', lambda photos, angle: side())
    sheet = tmp_path / 'ai_fix_request' / 'photos'; sheet.mkdir(parents=True)
    assert not ns.stale_reversed(str(tmp_path), str(sheet))                         # nothing on it
    cv2.imwrite(str(sheet / 'head_270deg.jpg'), side(True))
    assert ns.stale_reversed(str(tmp_path), str(sheet))
    cv2.imwrite(str(sheet / 'head_270deg.jpg'), side())                             # the base is the spec head now
    assert not ns.stale_reversed(str(tmp_path), str(sheet))


def test_keep_locks_and_force_takes_the_lock_off(monkeypatch):
    """the person, 2026-12-05: 「Keep 是要鎖住，需要一個 force 強制更新」: what an order keeps is never sent back by a stage
    check; "force" (names, or true for all) takes the lock off; the released front photo stays locked"""
    monkeypatch.setattr(ns, 'settled_photos', lambda ws, n, photos: ['top', 'el30_000deg'])
    monkeypatch.setattr(ns, 'front_released', lambda ws, n, photos, state: True)
    lock = lambda order: ns.locked_photos('ws', 3, 'photos', {}, order)
    assert lock(None) == sorted(['01_000deg_front', 'top', 'el30_000deg'])
    assert set(lock(dict(keep=['01_000deg_front', '05_180deg_back']))) == {'01_000deg_front', '05_180deg_back', 'top', 'el30_000deg'}
    assert set(lock(dict(keep=['05_180deg_back'], redraw=['05_180deg_back', 'top']))) == {'01_000deg_front', 'el30_000deg'}
    assert lock(dict(keep=['05_180deg_back'], redraw=True)) == ['01_000deg_front']     # the front photo has front_redo
    monkeypatch.setattr(ns, 'front_released', lambda ws, n, photos, state: False)
    assert '01_000deg_front' not in lock(dict(keep=['05_180deg_back']))


def test_force_draws_again_what_it_names(tmp_path, monkeypatch):
    """the person, 2026-12-05: 「這裡的 force 就是強制重畫」: a new order's forced photos are not copied (kept or not)"""
    assert ns.forced(dict(redraw=['top', '01_000deg_front'])) == {'top'}          # never the front photo (front_redo)
    assert ns.forced(dict(redraw=True)) == set(ns.ALL33[1:]) and ns.forced({}) == set()
    src = open(ns.__file__, encoding='utf-8').read()
    assert "for k in kept)" in src and "rm -f {drop}" in src                    # the copy steps leave them out


def test_a_retouch_sheet_gives_the_image_tool_one_text_per_photo_with_the_scene_and_each_image(tmp_path):
    """the person, 2026-12-05: 「模型圖是燈光位置？就是它的規格」, 「給AI 生圖的文字要交代場景、每張參考圖怎麼用，重寫一次」.
    A retouch sheet was handed whole for every photo: what to mend for all eight, a base never named as the base, "the
    same light source direction". Now each photo has its own text: the scene with the studio's light, each image it is
    handed and how to use it (at most three), what to mend in words for the tool, what not to do; once"""
    import guides
    req = tmp_path / 'ai_fix_request'; (req / 'photos').mkdir(parents=True); (req / 'reference').mkdir()
    for n in ('head_045deg', 'el30_090deg'):
        (req / 'photos' / (n + '.jpg')).write_bytes(b'\xff\xd8\xff')
    for r in ('head_045deg_應該的樣子.jpg', 'head_045deg_模型的頭.png', 'head_045deg_來源_02_045deg_front_left.jpg', 'el30_090deg_模型底圖.png',
              'el30_090deg_來源_03_090deg_left.jpg', 'el30_090deg_輪廓上限.jpg'):
        (req / 'reference' / r).write_bytes(b'\xff\xd8\xff')
    (req / 'AI修圖單.md').write_text(
        '# AI 修圖單\n\n## 1. el30_090deg.jpg\n- **問題**：外殼切割（信心高）\n- **怎麼修**：照底圖重畫\n\n'
        '## 2. head_045deg.jpg\n- **問題**：相鄰不一致（頭部放大圖相鄰一致，信心高）\n'
        '- **怎麼修**：重畫：head_000deg、head_045deg。整圈放大圖彼此都對不上（不是一兩張的問題）：不要一張張補，整組 8 張一次重畫：'
        '同一個人、同一個光源方向（固定在人身上，不跟著鏡頭轉）、同一個膚色與曝光；以 head_000deg 為準，臉頰一致\n', encoding='utf-8')
    assert ns.sheet_words(str(req)) == ['el30_090deg', 'head_045deg']
    sheet = (req / 'AI修圖單.md').read_text(encoding='utf-8')
    assert '同一個光源方向' not in sheet and '照場景第 2 條：從四周每個方向均勻地照' in sheet
    assert '光和亮度照場景第 2、3 條' in sheet                                                       # what to mend, as drawing words
    head = sheet.split('### `head_045deg.jpg`')[1]
    assert '從每個方向均勻地照' in head and '不照全身照上畫出來的光' in head and '模型圖的光' not in head
    # as when it was first drawn, never the drawing to improve (2026-12-06: 「重畫改成真的完全重畫，不要給上次錯誤的」)
    assert '1. 第一張（灰色皮膚的人體模型' in head and '底圖 `reference/head_045deg_模型的頭.png`' in head and '2. 第二張（她的真人全身照片）`reference/head_045deg_來源_02_045deg_front_left.jpg`：同角度的全身照' in head
    assert 'attached in this order' in head and 'The second image (a real full-body photo of her)' in head      # 「如何知道誰是圖1，誰是圖2？」
    assert '要改善的圖' not in head and '應該的樣子' not in head
    assert '重畫：head_000deg' not in head and '整組 8 張' not in head and '信心' not in head and 'close-up' not in head
    tilt = sheet.split('### `el30_090deg.jpg`')[1].split('### ')[0]
    assert '底圖 `reference/el30_090deg_模型底圖.png`' in tilt and '照模型' in tilt and '青色' not in tilt
    assert '2. 第二張（她的真人全身照片）`reference/el30_090deg_來源_03_090deg_left.jpg`' in tilt and '要改善的圖' not in tilt
    assert '輪廓上限' not in tilt.split('**中文翻譯')[0] and '標記圖' not in tilt                     # marks are for review (「不需要再給它點點的這些圖」)
    en_head = head.split('**中文翻譯')[0]
    assert 'even from every direction' in en_head
    assert "Base image `reference/head_045deg_模型的頭.png`" in en_head and 'the full-body photo of the same angle' in en_head
    assert 'The photo to improve' not in en_head
    assert ns.sheet_words(str(req)) == [] and (req / 'AI修圖單.md').read_text(encoding='utf-8') == sheet      # said once
    t = guides.SAY['whole_prompt']
    assert '光線照底圖（模型圖）的光' in t and '光線照參考照片' not in t and 'Light as in the base image (the model picture)' in t


def test_a_retouched_photo_that_still_fails_is_kept_with_its_words_inputs_and_reasons(tmp_path, monkeypatch):
    """the person, 2026-12-05: 「整個input text, input photo, output photo, 如果check fail, 就要打包傳回來review」. A photo
    redrawn from a retouch sheet that still fails in the next version is kept in that version's fails/: its words for
    the image tool, the images they hand over, the photo drawn, why it failed; then put on the Drive with the version"""
    ws = tmp_path / 'avatar_001'
    req = ws / 'v001' / 'output' / 'ai_fix_request'; (req / 'photos').mkdir(parents=True); (req / 'reference').mkdir()
    for v in ('v001', 'v002'):
        (ws / v / 'photos').mkdir(parents=True, exist_ok=True)
    for n in ('head_045deg', 'head_090deg'):
        for d in (ws / 'v001' / 'photos', req / 'photos'):
            (d / (n + '.jpg')).write_bytes(b'old ' + n.encode())
        (req / 'reference' / (n + '_應該的樣子.jpg')).write_bytes(b'base')
    (ws / 'v002' / 'photos' / 'head_045deg.jpg').write_bytes(b'new 045')          # drawn again, still failing
    (ws / 'v002' / 'photos' / 'head_090deg.jpg').write_bytes(b'new 090')          # drawn again, passing
    (ws / 'v002' / 'photos' / 'head_000deg.jpg').write_bytes(b'new 000')
    (req / 'AI修圖單.md').write_text('# AI 修圖單\n\n## 1. head_045deg.jpg\n- **問題**：不一致\n- **怎麼修**：照底圖\n\n'
                                     '## 2. head_090deg.jpg\n- **問題**：不一致\n- **怎麼修**：照底圖\n', encoding='utf-8')
    assert ns.sheet_words(str(req)) == ['head_045deg', 'head_090deg']
    (ws / 'v002' / 'output').mkdir()
    (ws / 'v002' / 'output' / 'diagnosis.json').write_text(json.dumps([{
        'item': '頭部放大圖相鄰一致', 'action': '重畫：head_045deg', 'cause': '臉頰不一樣',
        'path': ['關卡 2 烘焙前檢查', '不一致的組：000°/045°']}], ensure_ascii=False), encoding='utf-8')
    made = ns.round_fails(str(ws), 2)
    assert len(made) == 1 and os.path.basename(made[0]).startswith('head_045deg_')
    files = sorted(os.listdir(made[0]))
    # no model's head on this sheet, and never the drawing to improve (2026-12-06: 「不要給上次錯誤的」)
    assert files == ['README.md', 'input_1_head_045deg_應該的樣子.jpg', 'output_head_045deg.jpg'], files
    readme = open(os.path.join(made[0], 'README.md'), encoding='utf-8').read()
    assert '頭部放大圖相鄰一致' in readme and '不一致的組：000°/045°' in readme and '場景：' in readme and '交給你的圖' in readme
    assert ns.round_fails(str(ws), 2) == []                                                      # kept once
    up = ns.fail_uploads(str(ws), 2)
    assert len(up) == 1 and 'fails/head_045deg_' in up[0] and '.uploaded' in up[0]


def test_a_version_that_ran_with_a_photo_to_draw_again_draws_it_first(tmp_path, monkeypatch):
    """the person, 2026-12-05, decision 29: 「照現在的規則：前面改了，後面全部跟著重畫」. Gemini avatar_001 v177 was told
    to draw the left side again (the back it was drawn from had changed), ran run_all instead, and the next step read
    the gates and sent it to retouch close-ups; a retouch round runs run_all with no check. With depend on, a version
    that ran is checked in stages first: a photo to draw again is drawn before the gates are read"""
    ws = avatar(tmp_path)
    version(ws, 1, G1, ['頭部放大圖相鄰一致 head_000deg / head_045deg'])
    asked = []
    def draw(*a, **k):
        asked.append(a[1]); return dict(state='DRAW', why='階段 1.3：左側面。', steps=['畫 03_090deg_left'])
    monkeypatch.setattr(ns, 'draw_step', draw)
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict(depend=True)})
    state = dict(staged=dict(order=None, version=1, stance=True))
    r = ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert r['state'] == 'DRAW' and asked == [1] and r['why'].startswith('v1 跑過了，但有照片還要先重畫') and '左側面' in r['why']
    # the stages passed: on to the gates as before
    monkeypatch.setattr(ns, 'draw_step', lambda *a, **k: None)
    assert ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)['state'] != 'DRAW'
    # depend off: the gates, no check in stages
    monkeypatch.setattr(ns, 'draw_step', draw); asked.clear()
    monkeypatch.setattr(ns, 'orders', lambda: {'chatgpt/avatar_001': dict()})
    ns.decide(str(ws), 'avatar_001', 'ChatGPT', 'avatar_001', 'hull', state)
    assert asked == []


def test_front_photos_set_aside_are_not_the_same_answer(tmp_path):
    """ChatGPT avatar_001 v160, 2026-12-06: five different front photos, each moved to front_tries/, were counted as
    "the same answer asked five times, the photos not changed" and stopped it a second time"""
    import state_page
    ws = tmp_path / 'ws'; ws.mkdir()
    (ws / state_page.TRACE).write_text('[]', encoding='utf-8')
    r = dict(state='DRAW', why='階段 1.1')
    for i in range(3):
        t = state_page.record(str(ws), r, dict(kind='draw', stage=1, version=160, front_tries=[f'{10 + j:02d}_x.jpg' for j in range(i + 1)]))
    assert t[-1].get('again', 1) == 1 and len([e for e in t if e['kind'] == 'draw']) == 3
    t = state_page.record(str(ws), r, dict(kind='draw', stage=1, version=160, front_tries=['10_x.jpg', '11_x.jpg', '12_x.jpg']))
    assert t[-1].get('again', 1) == 2                   # nothing new set aside: the same answer


def test_the_back_photo_waits_for_a_review(tmp_path, monkeypatch):
    """the person, 2026-12-06: 「背面照完成也要review」"""
    monkeypatch.setattr(ns, "ROUND_REVIEW", False)   # the review of each photo, before one review a round
    ws = tmp_path / 'ws'; ph = ws / 'v160' / 'photos'; ph.mkdir(parents=True)
    (ph / (ns.ALL33[4] + '.jpg')).write_bytes(b'back'); (ph / (ns.ALL33[0] + '.jpg')).write_bytes(b'front')
    d = ns.front_digest(str(ph), ns.ALL33[4]); state = {}
    r = ns.back_review(str(ws), 160, str(ph), state, 'ChatGPT', 'avatar_001', {}, 'me')
    assert r['state'] == 'REVIEW' and '背面照' in r['why'] and state['back_review']['digest'] == d
    assert any('背面照請複核' in x for x in r['steps'])
    assert ns.back_review(str(ws), 160, str(ph), state, 'ChatGPT', 'avatar_001', {'back_ok': d}, 'me') is None
    assert state['back_ok'] == d
    state2 = {}
    r = ns.back_review(str(ws), 160, str(ph), state2, 'ChatGPT', 'avatar_001', {'back_redo': {'digest': d, 'note': '髮髻太小'}}, 'me')
    assert r['state'] == 'DRAW' and '髮髻太小' in r['why'] and 'rejected_05_180deg_back' in r['steps'][0]
    state3 = {'back_ok': d}                                   # released, then sent back: the release is void
    r = ns.back_review(str(ws), 160, str(ph), state3, 'Gemini', 'avatar_001', {'back_ok': d, 'back_redo': {'digest': d, 'note': '衣服位置'}}, 'me')
    assert r['state'] == 'DRAW' and '衣服位置' in r['why'] and 'back_ok' not in state3


def test_the_reviewed_photos_are_locked_once_the_sides_are_released(tmp_path, monkeypatch):
    """the person, 2026-12-06: 「側面review放行之後正面背面側面模型都要鎖定」"""
    monkeypatch.setattr(ns, "ROUND_REVIEW", False)   # the review of each photo, before one review a round
    ph = tmp_path / 'photos'; ph.mkdir()
    for i in (0, 2, 4, 6):
        (ph / (ns.ALL33[i] + '.jpg')).write_bytes(ns.ALL33[i].encode())
    d = lambda i: ns.front_digest(str(ph), ns.ALL33[i])
    state = dict(front_ok=d(0), back_ok=d(4))
    assert ns.reviewed_photos(str(ph), state) == [ns.ALL33[0], ns.ALL33[4]]   # each locked once released
    state['sides_ok'] = f'{d(2)},{d(6)}'
    assert set(ns.reviewed_photos(str(ph), state)) == {ns.ALL33[i] for i in (0, 2, 4, 6)}
    (ph / (ns.ALL33[6] + '.jpg')).write_bytes(b'drawn again')                 # another picture is not the released one
    assert ns.reviewed_photos(str(ph), state) == [ns.ALL33[0], ns.ALL33[4]]


def test_one_round_is_reviewed_once(tmp_path, monkeypatch):
    """the person, 2026-12-06: 「應該是正面、背面、側面、改模型、review、不行就再一次」"""
    monkeypatch.setattr(ns, 'ROUND_REVIEW', True)
    ws = tmp_path / 'ws'; ph = ws / 'v160' / 'photos'; ph.mkdir(parents=True)
    for i in (0, 2, 4, 6):
        (ph / (ns.ALL33[i] + '.jpg')).write_bytes(ns.ALL33[i].encode())
    digs = ','.join(ns.front_digest(str(ph), ns.ALL33[i]) for i in (0, 4, 2, 6)); state = {}
    r = ns.back_review(str(ws), 160, str(ph), state, 'Gemini', 'avatar_001', {}, 'me', key='round')
    assert r['state'] == 'REVIEW' and '正面、背面、兩張側面照' in r['why'] and any('請複核' in x for x in r['steps'])
    assert ns.reviewed_photos(str(ph), state) == []
    assert ns.back_review(str(ws), 160, str(ph), state, 'Gemini', 'avatar_001', {'round_ok': digs}, 'me', key='round') is None
    assert set(ns.reviewed_photos(str(ph), state)) == {ns.ALL33[i] for i in (0, 2, 4, 6)}       # all four locked
    state2 = {'front_ok': ns.front_digest(str(ph))}
    r = ns.back_review(str(ws), 160, str(ph), state2, 'Gemini', 'avatar_001', {'round_redo': {'digest': digs, 'note': '衣服'}}, 'me', key='round')
    assert r['state'] == 'DRAW' and sum('rejected_' in x for x in r['steps']) == 4 and 'front_ok' not in state2   # the round again
    state3 = {}
    r = ns.back_review(str(ws), 160, str(ph), state3, 'Gemini', 'avatar_001',
                       {'round_redo': {'digest': digs, 'note': '髮色', 'photos': [ns.ALL33[2], ns.ALL33[6]]}}, 'me', key='round')
    assert sum('rejected_' in x for x in r['steps']) == 2 and ns.ALL33[0] not in ' '.join(r['steps'][:2])   # only the sides


def test_a_released_round_that_was_replaced_is_put_back_and_kept_off_the_retouch_sheet(tmp_path):
    # ChatGPT avatar_001 v161, 2026-12-06: the retouch sheet had the released back and left side drawn again, the
    # round no longer matched, and the stage checks sent the released right side back too
    names = ns.REVIEWS['round'][0]
    old, new = tmp_path / 'v160' / 'photos', tmp_path / 'v161' / 'photos'
    for d in (old, new):
        d.mkdir(parents=True)
    for x in names:
        (old / (x + '.jpg')).write_bytes(b'released ' + x.encode())
        (new / (x + '.jpg')).write_bytes(b'released ' + x.encode())
    (new / (names[2] + '.jpg')).write_bytes(b'drawn again')
    state = dict(round_ok=','.join(ns.front_digest(str(old), x) for x in names))
    vs = [(160, str(tmp_path / 'v160')), (161, str(tmp_path / 'v161'))]
    assert ns.restore_round(vs, str(new), state) == [(names[2], str(old / (names[2] + '.jpg')))]
    assert ns.reviewed_photos(str(old), state) == list(names)
    # Claude's round_redo opens the round: nothing is put back
    assert ns.restore_round(vs, str(new), state, dict(round_redo=dict(digest=state['round_ok']))) == []
    # no released round: nothing to put back
    assert ns.restore_round(vs, str(new), {}) == []
