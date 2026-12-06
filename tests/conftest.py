import os, shutil, subprocess, sys
import pytest

# the tests measure with the limits as they are written: body3d/checks.json may stand on an easier rung, and the
# checkers read their limits when they are imported (before any fixture runs)
os.environ['AVATAR_EASE'] = '1'

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(os.path.dirname(HERE), 'body3d')
sys.path.insert(0, PKG)


@pytest.fixture(autouse=True)
def _checks_as_written(monkeypatch):
    """every test starts with the checks as they are written: the coefficient of the flow (body3d/ease.py) is read
    from the environment, and next_step.decide sets it from an avatar's order"""
    monkeypatch.setenv('AVATAR_EASE', '1')          # body3d/checks.json may stand on an easier rung
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'body3d'))
    import ease
    monkeypatch.setattr(ease, 'rungs', lambda: [1.0])   # ... and next_step takes its rungs from that file
    # next_step turns these on for the avatar it runs (calibration, the model's place zeroed); they are module state,
    # and a test that calls guides.status itself starts with them off, as a fresh process does
    import guides, shape_guide
    monkeypatch.setattr(guides, 'ALIGN', False); monkeypatch.setattr(shape_guide, 'ZERO', False)
    yield


def find_blender():
    for c in [os.environ.get('BLENDER'), shutil.which('blender'), '/opt/homebrew/bin/blender',
              '/Applications/Blender.app/Contents/MacOS/Blender']:
        if c and os.path.exists(c):
            return c
    return None


@pytest.fixture(scope='session')
def blender():
    b = find_blender()
    if not b:
        pytest.skip('找不到 Blender')
    return b


@pytest.fixture(scope='session')
def model_glb():
    p = os.environ.get('BODY3D_GLB', os.path.join(HERE, 'data', 'luna-v1.glb'))
    if not os.path.exists(p):
        pytest.skip(f'沒有測試模型 {p}')
    return p


@pytest.fixture(scope='session')
def rigged_glb():
    """a GLB produced by this pipeline (bone names, unlit material, head texture) for the GLB validator tests;
    the perfect photos use the Yoga2 model (model_glb)"""
    p = os.path.join(HERE, 'data', 'body_rigged.glb')
    if not os.path.exists(p):
        pytest.skip(f'沒有流程輸出模型 {p}')
    return p


@pytest.fixture(scope='session')
def synth_set(blender, model_glb, tmp_path_factory):
    """33 張乾淨的合成照片（由測試模型在 Blender 正交渲染），整個測試只渲染一次"""
    out = tmp_path_factory.mktemp('synth') / 'set'
    subprocess.run([blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python', os.path.join(HERE, 'render_synth.py'), '--',
                    model_glb, str(out)], check=True, capture_output=True)
    assert len(os.listdir(out)) == 33
    return out


@pytest.fixture(scope='session')
def persp_set(blender, model_glb, tmp_path_factory):
    """同一個模型，但用距離 4 m 的透視相機渲染（違反「正交 / 長焦距」規範）"""
    out = tmp_path_factory.mktemp('persp') / 'set'
    subprocess.run([blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python', os.path.join(HERE, 'render_synth.py'), '--',
                    model_glb, str(out), '4.0'], check=True, capture_output=True)
    assert len(os.listdir(out)) == 33
    return out


def run_py(script, *args, cwd=None, timeout=1800):
    """run a package script with this interpreter; returns (exit code, stdout+stderr)"""
    p = subprocess.run([sys.executable, os.path.join(PKG, script), *map(str, args)], cwd=cwd,
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def lines(out, level):
    return [l for l in out.splitlines() if l.strip().startswith(f'[{level}]')]
