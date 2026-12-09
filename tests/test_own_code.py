import os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import next_step as ns


def test_each_avatar_keeps_to_its_own_program(tmp_path, monkeypatch):
    git = lambda d, *a: subprocess.run(['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@t', *a], check=True, capture_output=True)
    hub, me = tmp_path / 'hub', tmp_path / 'me'; hub.mkdir(); git(hub, 'init', '-b', 'main'); add = lambda: git(hub, 'commit', '--allow-empty', '-m', 'x')
    add(); git(hub, 'branch', 'avatar_001'); git(tmp_path, 'clone', '-q', str(hub), str(me)); monkeypatch.setattr(ns, 'REPO', str(me)); add()
    assert ns.line() == 'main' and ns.behind_main()[0] == 1 and ns.home('avatar_001') == 'avatar_001' and ns.home('avatar_002') == 'main'
    monkeypatch.delenv('NEXT_STEP_OFFLINE', raising=False)
    got = ns.decide(str(tmp_path / 'ws'), 'avatar_001', 'ChatGPT', 'x', {}); assert got['state'] == 'UPDATE' and 'git switch avatar_001' in got['steps'][0]
    git(me, 'switch', 'avatar_001'); assert ns.line() == 'avatar_001' and ns.behind_main()[0] == 0      # main moved on, it did not
    git(hub, 'switch', 'avatar_001'); add(); assert ns.behind_main()[0] == 1
    monkeypatch.setattr(ns, 'REPO', str(tmp_path / 'none')); assert ns.home('avatar_001') is None


def test_the_wrong_folder_is_refused(monkeypatch):
    monkeypatch.setattr(ns, 'REPO', '/x/ChatGPT/avatar'); assert ns.wrong_place('avatar_002', 'avatar_001') and not ns.wrong_place('avatar_001', 'avatar_001') and not ns.wrong_place('avatar_001', 'main')
    monkeypatch.setattr(ns, 'REPO', '/x/ChatGPT-avatar_002/Avatar'); assert ns.wrong_place('avatar_001', 'main') and not ns.wrong_place('avatar_002', 'main')
