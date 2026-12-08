import json, os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import release


def out(tmp_path, **code):
    (tmp_path / 'gates.json').write_text(json.dumps(dict(code=code))); return str(tmp_path)


def test_the_tag_points_at_the_commit_that_made_the_output(tmp_path):
    did = []
    git = lambda *a: (did.append(a), '')[1]
    assert release.tag_of(out(tmp_path, commit='abc', dirty=False), 'gemini', 'avatar_001', '1.1', True, git) == ('gemini-avatar_001-release-1.1', 'abc')
    assert ('tag', '-f', 'gemini-avatar_001-release-1.1', 'abc') in did


def test_uncommitted_code_and_a_taken_tag_are_refused(tmp_path):
    with pytest.raises(RuntimeError):
        release.tag_of(out(tmp_path, commit='abc', dirty=True), 'gemini', 'avatar_001', '1.1')
    with pytest.raises(RuntimeError):
        release.tag_of(out(tmp_path, commit='abc', dirty=False), 'gemini', 'avatar_001', '1.1', True, lambda *a: 'def refs/tags/x')
