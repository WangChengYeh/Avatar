import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import next_step as ns


def test_each_avatar_keeps_to_its_own_program(tmp_path, monkeypatch):
    git = lambda d, *a: subprocess.run(['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@t', *a], check=True, capture_output=True)
    hub, me = tmp_path / 'hub', tmp_path / 'me'; hub.mkdir(); git(hub, 'init', '-b', 'main'); add = lambda: git(hub, 'commit', '--allow-empty', '-m', 'x')
    add(); git(hub, 'branch', 'avatar/chatgpt/avatar_002'); git(tmp_path, 'clone', '-q', str(hub), str(me)); monkeypatch.setattr(ns, 'REPO', str(me)); add()
    assert ns.line() == 'main' and ns.behind_main()[0] == 1
    git(me, 'switch', 'avatar/chatgpt/avatar_002'); assert ns.line() == 'avatar/chatgpt/avatar_002' and ns.behind_main()[0] == 0     # main moved on, it did not
    git(hub, 'switch', 'avatar/chatgpt/avatar_002'); add(); assert ns.behind_main()[0] == 1


def test_the_wrong_folder_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(ns, 'AVATARS', str(tmp_path)); d = tmp_path / 'chatgpt' / 'avatar_002'; d.mkdir(parents=True); (d / 'orders.json').write_text(json.dumps({'own_code': True}))
    assert ns.wrong_place('chatgpt', 'avatar_002', 'main') and ns.wrong_place('chatgpt', 'avatar_001', 'avatar/chatgpt/avatar_002')
    assert ns.wrong_place('chatgpt', 'avatar_002', 'avatar/chatgpt/avatar_002') is None and ns.wrong_place('chatgpt', 'avatar_001', 'main') is None
