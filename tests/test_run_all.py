"""run_all.py 的流程控制；完整端到端測試需要 --photos（或環境變數 BODY3D_PHOTOS）"""
import os
import sys
import numpy as np
import pytest
import verify_glb as vg
from conftest import PKG, run_py


def test_version():
    rc, out = run_py('run_all.py', '--version')
    assert rc == 0 and 'body3d 2.' in out


def test_stops_when_photos_fail_check(synth_set, tmp_path):
    import shutil
    d = tmp_path / 'photos'; shutil.copytree(synth_set, d); (d / 'top.jpg').unlink()
    rc, out = run_py('run_all.py', d, tmp_path / 'out', '--only', 'check')
    assert rc == 1 and '--force' in out


@pytest.mark.slow
def test_end_to_end(request, tmp_path):
    photos = request.config.getoption('--photos')
    if not photos:
        pytest.skip('沒有給 --photos（33 張照片資料夾）')
    out = tmp_path / 'e2e'
    rc, log = run_py('run_all.py', photos, out, '--force', '--name', 'body', timeout=7200)
    assert rc == 0, log[-3000:]
    import fit_report
    rows = [r for r in fit_report.fit(str(out / 'work')) if r['kind'] == 'main']
    assert np.mean([r['extra'] for r in rows]) < 600, '腿部超出照片剪影（兩腿之間的外殼殘留）'
    # 審查第 2 項：預設 4K 烘焙的峰值記憶體要記錄下來，而且在 9.7 GiB 的環境也跑得完
    import re
    peaks = [float(x) for x in re.findall(r'STEP bake33\.py \(.*?peak memory ([\d.]+) GiB', open(out / 'run_all.log').read())]
    assert peaks and max(peaks) < 5.0, peaks
    for f in ('body_rigged.glb', 'body_rigged_lit.glb'):
        assert vg.verify(str(out / f), expect_unlit=f == 'body_rigged.glb', validator=False).count('FAIL') == 0


def _bench(photos, out, *extra):
    import json
    rc, log = run_py('camera_benchmark.py', photos, out, *extra, timeout=3600)
    assert rc == 0, log[-2000:]
    return json.load(open(out / 'camera_benchmark.json'))


def test_camera_benchmark_orthographic(synth_set, tmp_path):
    """審查第 4 項：已知相機（正交、俯角 30°、仰角 −20°）的合成照片。照片檢查通過時角度鎖在 ±3°；
    16 張俯角 / 仰角圖最多 1 張被誤判成透視"""
    r = _bench(synth_set, tmp_path / 'o')
    assert r['check_passed']
    for ring in ('el30', 'low20'):
        assert r['rings'][ring]['dphi_max'] <= 3.01 and r['rings'][ring]['dth_max'] <= 3.01, r
    assert r['rings']['el30']['n_perspective'] + r['rings']['low20']['n_perspective'] <= 1, r


def test_camera_benchmark_perspective(persp_set, tmp_path):
    """審查第 4 項：相機在 4 m 的透視照片，俯角環 8 張至少 7 張判成透視，距離誤差平均 ≤ 1 m"""
    r = _bench(persp_set, tmp_path / 'p', '--true-distance', '4.0')
    e = r['rings']['el30']
    assert e['n_perspective'] >= 7 and e['dist_err_mean'] is not None and e['dist_err_mean'] <= 1.0, r


def test_blender_script_error_fails_the_step(synth_set, tmp_path):
    """審查第 1 項：全新輸出資料夾只跑 uv（沒有網格）→ Blender 腳本出錯，CLI 要回傳非零並指出步驟"""
    rc, out = run_py('run_all.py', synth_set, tmp_path / 'fresh', '--only', 'uv')
    assert rc != 0 and '停在步驟 uv' in out


def test_face_step_aligns_closeups(synth_set, tmp_path):
    """face33：用臉部特徵點對齊 3/4 頭部放大圖；對齊後特徵點誤差中位數 < 2 mm，且不比對齊前差"""
    import re
    out = tmp_path / 'f'
    for step in ('cams', 'refine', 'headreg', 'face', 'face3d'):
        rc, log = run_py('run_all.py', synth_set, out, '--only', step, timeout=3600)
        assert rc == 0, log[-2000:]
    txt = open(out / 'run_all.log').read()
    m = re.search(r'landmark misalignment median ([\d.]+) mm -> ([\d.]+) mm', txt)
    assert m, txt[-1500:]
    before, after = float(m.group(1)), float(m.group(2))
    import json
    assert after < 2.0 and after <= before + 0.1
    # running the face step again must not apply the correction twice
    load = lambda: json.load(open(out / 'work' / 'cams33.json'))['head_045deg']
    one = load()
    rc, log = run_py('run_all.py', synth_set, out, '--only', 'face3d')
    two = load()
    assert rc == 0 and abs(one['phi'] - two['phi']) < 0.3 and abs(one['cu'] - two['cu']) < 3 and abs(one['cv'] - two['cv']) < 3


@pytest.mark.parametrize(('rc', 'passed'), [(0, True), (1, False)])
def test_camera_lock_follows_check_result(monkeypatch, tmp_path, rc, passed):
    """0 FAIL locks the angles (warnings included); a FAIL run with --force uses the wide search"""
    import json
    import run_all

    def checker_run(command, cwd, log, ok_codes):
        assert '--camera-check' not in command and 3 not in ok_codes
        return rc

    status_path = tmp_path / 'out' / 'work' / 'check_status.json'
    status_path.parent.mkdir(parents=True)
    status_path.write_text('{"passed": true}')
    monkeypatch.setattr(run_all, 'run', checker_run)
    assert run_all.main([str(tmp_path), str(tmp_path / 'out'), '--only', 'check', '--force']) == 0
    assert json.loads(status_path.read_text()) == {'passed': passed}


def test_final_acceptance_thresholds():
    """#26: run_all's last step (fit) compares the finished mesh with every full-body photo"""
    import fit_report
    rows = [dict(view=f'v{i}', xor=0.056) for i in range(24)]
    assert fit_report.acceptance(rows)[0] == 'PASS'
    rows[3]['xor'] = 0.20                                  # one view off: listed, mean still fine
    level, mean, worst = fit_report.acceptance(rows)
    assert level == 'WARN' and [v for v, _ in worst] == ['v3']
    assert fit_report.acceptance([dict(view='v', xor=0.155)] * 24)[0] == 'FAIL'     # v1220 level


def test_fit_step_is_last():
    import run_all
    assert run_all.STEPS[-2:] == ['verify', 'fit']


@pytest.mark.slow
def test_synthetic_end_to_end_needs_no_force(synth_set, tmp_path, monkeypatch):
    """#28: perfect photos run through all the steps without --force: the photo check, the pre-bake head check
    (spec angles, thresholds calibrated on perfect photos) and the final fit all pass"""
    out = tmp_path / 'e2e'
    rc, log = run_py('run_all.py', synth_set, out, '--name', 'body', timeout=7200)
    assert rc == 0, log[-3000:]
    text = open(out / 'run_all.log', errors='replace').read()
    prebake = text.split('--head-overlap-work', 1)[1].split('bake33.py', 1)[0]
    assert '[FAIL]' not in prebake, [l for l in prebake.splitlines() if '[FAIL]' in l]
    # --- 2.38.0: the same photos under changed code reuse the steps whose code did not change (docs/SOP.md) ---
    import json
    import run_all
    load = lambda d, f: json.load(open(d / f, encoding='utf-8'))
    # nothing changed: a new version runs no step and is the same result
    again = tmp_path / 'again'
    rc, log2 = run_py('run_all.py', synth_set, again, '--name', 'body', '--reuse', out)
    assert rc == 0 and '沒有要重跑的步驟' in log2, log2[-2000:]
    assert load(again, 'gates.json')['gates'] == load(out, 'gates.json')['gates'] and load(again, 'gates.json')['deliverable']
    assert load(again, 'fit_report.json') == load(out, 'fit_report.json')
    # 2.41.0: the acceptance also compares the features of the face; perfect photos pass all five close-ups
    feats = load(out, 'fit_report.json')['features']
    assert len(feats['views']) == 5 and feats['level'] == 'PASS', feats
    garments = load(out, 'fit_report.json')['parts']['garments']
    assert len(garments) == 8 and all(g['level'] == 'PASS' for g in garments), garments
    assert open(again / 'body_rigged.glb', 'rb').read() == open(out / 'body_rigged.glb', 'rb').read()
    # the last step's code changed: only that step runs, the three gates before it stand, the result is the same
    ck = load(out / 'work', 'checkpoint.json'); ck['steps']['fit']['fp'] = 'made by other code'
    json.dump(ck, open(out / 'work' / 'checkpoint.json', 'w', encoding='utf-8'))
    fit_only = tmp_path / 'fit_only'
    assert run_all.main([str(synth_set), str(fit_only), '--name', 'body', '--reuse', str(out)]) == 0
    prog = load(fit_only, 'progress.json')
    assert [s['name'] for s in prog['steps'] if not s.get('reused')] == ['fit'] and len(prog['reused']) == len(run_all.STEPS) - 1
    assert load(fit_only, 'gates.json')['gates'] == load(out, 'gates.json')['gates'] and load(fit_only, 'gates.json')['deliverable']
    assert load(fit_only, 'fit_report.json') == load(out, 'fit_report.json')
    assert sorted(os.listdir(fit_only / 'deliver')) == sorted(os.listdir(out / 'deliver'))


def test_install_asks_blender_for_the_extension(tmp_path):
    """install_mpfb runs Blender's own extension command, online, and believes only what the probe then finds. A
    stand-in Blender: it 'installs' by leaving a note, and reports the extension once the note is there"""
    sys.path.insert(0, PKG)
    import run_all
    note = tmp_path / 'installed'; calls = tmp_path / 'calls'
    fake = tmp_path / 'blender'
    fake.write_text(f"""#!/bin/sh
echo "$@" >> {calls}
case "$*" in
  *"extension install"*) [ -z "$FAKE_OFFLINE" ] && touch {note}; [ -n "$FAKE_OFFLINE" ] && echo "Error: no network" >&2 && exit 1; exit 0;;
  *) [ -f {note} ] && echo MPFB_FOUND || echo MPFB_MISSING;;
esac
""")
    fake.chmod(0o755)
    assert run_all.has_mpfb(str(fake)) is False
    os.environ['FAKE_OFFLINE'] = '1'
    try:
        ok, what = run_all.install_mpfb(str(fake))
        assert ok is False and '結束碼 1' in what and 'no network' in what
    finally:
        del os.environ['FAKE_OFFLINE']
    ok, what = run_all.install_mpfb(str(fake))
    assert ok is True and run_all.has_mpfb(str(fake)) is True
    assert '--online-mode --command extension install -s -e mpfb' in calls.read_text()
    assert run_all.install_mpfb(None)[0] is False


def test_the_head_step_stops_without_a_face(tmp_path):
    """headfuse.py: the template's head is fitted by the landmarks of the frontal close-up. No landmarks, no fit:
    the run stops and says so"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body3d', 'steps'))
    import headfuse
    with pytest.raises(SystemExit):
        headfuse.fuse(str(tmp_path), str(tmp_path), say=lambda *_: None)


def test_the_model_needs_blenders_extension_which_is_installed_when_missing(monkeypatch):
    import run_all
    yes, no = (lambda blender: True), (lambda blender: False)
    never = lambda blender: (_ for _ in ()).throw(AssertionError('no install wanted here'))
    assert run_all.need_model('blender', yes, never) == dict(template='makehuman', mpfb=True, mpfb_install=None)
    assert run_all.need_model('blender', no, lambda b: (True, '已安裝'))['mpfb_install'] == 'installed: 已安裝'
    with pytest.raises(RuntimeError, match='extension install -s -e mpfb'):
        run_all.need_model('blender', no, lambda b: (False, '連不到'))
    monkeypatch.setenv('BODY3D_NO_INSTALL', '1')
    with pytest.raises(RuntimeError, match='BODY3D_NO_INSTALL'):
        run_all.need_model('blender', no, never)
