import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import release as R


def test_a_release_from_1_0_up_answers_the_whole_list(tmp_path):
    f = tmp_path / 'r.md'; text = ''.join(f'## {p}\n\n' + '說明' * 40 + '\n\n' for p in R.REVIEW_PARTS); f.write_text(text, encoding='utf-8')
    ids = R.must_check()
    assert len(ids) > 10 and R.review_gaps(str(f), '0.14') == [] and R.review_gaps(str(f), '1.2')
    f.write_text(text + '## 1.0 檢查表\n\n' + ''.join(f'| {k} | 過 | 看過 |\n' for k in ids), encoding='utf-8')
    assert R.review_gaps(str(f), '1.2') == []
