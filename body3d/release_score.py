"""The quality of a release, out of 100 (the person, 2026-12-02: "每一個release 都要有release quality, 滿分100分，
0.1 至少60分，0.2 70分, 0.3 80分"; and: "60分70分就是可能會破圖，80分就不允許":
a release of 80 points or more also has nothing torn in any of the nine yoga poses of gate 4, whatever its points).

70 points are measured, from what a run leaves behind (gates.json, fit_report.json); 30 are what is seen in the result,
judged by looking at it beside the photos and written down by whoever looked (a release's seen.json). The measured
part cannot be talked up; the seen part is there because the four gates passing is not the person accepting it.

Measured (70). A run under a looser coefficient earns less of what the coefficient loosens (x 1 at coefficient 1,
x 0.75 at 2, x 0.5 at 4):
  photos       10  gate 1 without a FAIL, x the coefficient's share
  build        10  gate 2 without a FAIL (5); gate 3, unlit and lit, without a FAIL (5)
  outline      10  the mean difference of the outline against the photos: 10 at 5% or less, 0 at 12% or more
  parts        20  gate 4's views (PASS 1, WARN 0.5, FAIL 0), x the coefficient's share
  garments      5  the garments' edges, likewise
  features     10  the features of the face, likewise
  brightness    5  no brightness factor at the end of its range (3); the rings of views as bright as their photos (2)
Seen (30), each from 0 to its most: hair and hairline 6, the shape of the face 6, neck and chin 5, ears and behind
them 4, arms, shoulders and armpits with the arms lowered as well 4, seams in the texture 5.

usage: python release_score.py OUTPUT_DIR [seen.json]      seen.json: {"by": who looked, "hair": 0-6, "face": 0-6,
"neck": 0-5, "ears": 0-4, "arms": 0-4, "seams": 0-5, "notes": {...}}"""
import json
import os
import sys

BAR = {'0.1': 60, '0.2': 70, '0.3': 80}                # what a release of that number has to reach at least
SKIN_CM2 = 120.0                                        # cm² added by triangles grown to 3 times their area in a pose: a skin pulled open (gate4.POSE_SKIN_FAIL; 0.6 warrior II 222)
FIST_CM = 2.0                                           # cm a closed hand may reach beyond the open one (pose_view.FIST_CM)
TEAR_CM = 15.0                                          # an edge of a triangle drawn out by more than this in a pose is torn (gate4.POSE_TEAR_FAIL)
NO_TEAR_FROM = 80                                       # from this many points on, nothing may tear in a pose (the person, 2026-12-02:
                                                        # "60分70分就是可能會破圖，80分就不允許")
SHARE = {1.0: 1.0, 2.0: 0.75, 4.0: 0.5}
SEEN = (('hair', 6, '頭髮和髮際線'), ('face', 6, '臉型'), ('neck', 5, '脖子和下巴'), ('ears', 4, '耳朵和耳後'),
        ('arms', 4, '手臂、肩膀、腋下（含手放下）'), ('seams', 5, '貼圖的接縫'))
OUTLINE = (0.05, 0.12)


def bar_of(release):
    """the points a release of this number has to reach: 0.2.1 is a 0.2 (a newer build of the same level)"""
    r = str(release or '')
    return BAR.get(r, BAR.get('.'.join(r.split('.')[:2])))


def _share(rows):
    rows = rows or []
    return (sum(r['level'] == 'PASS' for r in rows) + 0.5 * sum(r['level'] == 'WARN' for r in rows)) / len(rows) if rows else 0.0


def measured(out):
    """[(name, points, most, how)] from a run's output folder"""
    g = json.load(open(os.path.join(out, 'gates.json'))); f = json.load(open(os.path.join(out, 'fit_report.json')))
    k = SHARE.get(float(g.get('ease') or 4.0), 0.5); gates = g['gates']
    fail = lambda name: sum(v['FAIL'] for n, v in gates.items() if n.startswith(name))
    rows = [('照片', 10 * k if fail('1') == 0 else 0.0, 10, f'第 1 關 {fail("1")} FAIL，檢查係數 {g.get("ease"):g}'),
            ('建模與檔案', (5 if fail('2') == 0 else 0) + (5 if fail('3') == 0 else 0), 10, f'第 2 關 {fail("2")} FAIL，第 3 關 {fail("3")} FAIL')]
    mean = float(f.get('mean') or 1.0)
    rows.append(('輪廓', 10 * min(1.0, max(0.0, (OUTLINE[1] - mean) / (OUTLINE[1] - OUTLINE[0]))), 10, f'輪廓平均差 {100 * mean:.1f}%'))
    parts = f.get('parts') or {}; feats = f.get('features') or {}; br = f.get('brightness') or {}
    count = lambda rows_: '、'.join(f'{sum(r["level"] == l for r in rows_ or [])} {l}' for l in ('PASS', 'WARN', 'FAIL'))
    rows.append(('分區', 20 * k * _share(parts.get('views')), 20, count(parts.get('views'))))
    rows.append(('衣物', 5 * k * _share(parts.get('garments')), 5, count(parts.get('garments'))))
    rows.append(('五官', 10 * k * _share(feats.get('views')), 10, count(feats.get('views'))))
    fac = br.get('factors') or {}
    rows.append(('亮度', (3 if fac.get('level') == 'PASS' else 0) + 2 * _share(br.get('rings')), 5,
                 ('係數 ' + fac.get('level', '沒量') + '；' + count(br.get('rings'))) if br else '這一版沒有量'))
    return rows


def tears(out):
    """('none' | 'torn' | 'unknown', what was found) from a run's output folder: the nine yoga poses of gate 4
    (pose_view.tears). A run from before 2.54.0 has no poses: unknown, which is not 'none'"""
    f = json.load(open(os.path.join(out, 'fit_report.json'))); poses = f.get('poses')
    if not poses:
        return 'unknown', '這一版沒有擺姿勢量過（body3d 2.54.0 以前）'
    torn = [p for p in poses if p['grew'] > TEAR_CM or p.get('skin', 0) > SKIN_CM2 or p.get('fist', 0) > FIST_CM]   # by the centimetres, not by the level a looser coefficient gave
    if torn:
        return 'torn', '、'.join(f'{p["pose"]}（' + ('、'.join(x for x in (f'邊被拉長 {p["grew"]:.0f} 公分' if p['grew'] > TEAR_CM else '',
                                                                    f'一層皮被拉開，多出 {p["skin"]:.0f} 平方公分' if p.get('skin', 0) > SKIN_CM2 else '',
                                                                    f'手指被拉長 {p["fist"]:.0f} 公分' if p.get('fist', 0) > FIST_CM else '') if x)) + '）' for p in torn)
    return 'none', f'{len(poses)} 個姿勢，邊最多被拉長 {max(p["grew"] for p in poses):.1f} 公分'


def reaches(res, bar):
    """does this result reach `bar` points: the points, and from NO_TEAR_FROM on, nothing torn in any pose"""
    return res['total'] >= bar and (bar < NO_TEAR_FROM or res['tear'][0] == 'none')


def seen(doc):
    return [(label, float(min(most, max(0, doc.get(key, 0)))), most, (doc.get('notes') or {}).get(key, '')) for key, most, label in SEEN]


def score(out, seen_doc=None):
    m = measured(out); s = seen(seen_doc or {})
    return dict(measured=m, seen=s, by=(seen_doc or {}).get('by'), tear=tears(out), total=sum(r[1] for r in m) + sum(r[1] for r in s),
                of_measured=sum(r[1] for r in m), of_seen=sum(r[1] for r in s))


def page(res, release=None, who=''):
    bar = bar_of(release)
    lines = [f'# Release {release or ""} 的品質：{who}', '',
             f'**{res["total"]:.0f} 分**（滿分 100；量出來的 {res["of_measured"]:.1f}／70，看出來的 {res["of_seen"]:.1f}／30）'
             + ('' if bar is None else f'。這一號的門檻是 {bar} 分：{"達到" if reaches(res, bar) else "**沒有達到**"}。'), '',
             '破圖（擺九個瑜伽姿勢）：' + {'none': '沒有', 'torn': '**有**', 'unknown': '**不知道**'}[res['tear'][0]] + f'（{res["tear"][1]}）。'
             + f'{NO_TEAR_FROM} 分以上的 Release 不允許破圖'
             + ('' if bar is None or bar < NO_TEAR_FROM or res['tear'][0] == 'none' else '：**這一項沒過，分數夠也不算達到**') + '。', '',
             '| 量出來的 | 分數 | 滿分 | 依據 |', '| --- | --- | --- | --- |']
    lines += [f'| {n} | {p:.1f} | {most} | {how} |' for n, p, most, how in res['measured']]
    lines += ['', f'| 看出來的（{res["by"] or "還沒有人看"}） | 分數 | 滿分 | 看到什麼 |', '| --- | --- | --- | --- |']
    lines += [f'| {n} | {p:g} | {most} | {how} |' for n, p, most, how in res['seen']]
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    doc = json.load(open(sys.argv[2], encoding='utf-8')) if len(sys.argv) > 2 else None
    r = score(sys.argv[1], doc)
    print(page(r, release=(doc or {}).get('release'), who=(doc or {}).get('who', '')))
