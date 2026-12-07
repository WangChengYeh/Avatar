#!/usr/bin/env python3
"""
fit_report.py — 把重建的網格投影回每張照片，比對剪影（判斷是「照片的問題」還是「腳本的問題」）

用法:
    python fit_report.py WORK_DIR [--mesh body33s.ply] [--region legs|body] [--max-extra 600]

對每個身體視角（主環、俯角、仰角）算:
    extra    模型超出照片剪影 > 3 px 的像素數（多出來的幾何 = 重建殘留，例如兩腿之間的外殼）
    missing  照片有、模型沒有 > 3 px 的像素數（被削掉太多）
    xor      兩個剪影不一致的面積 / 照片面積
判讀:
    - 只有少數視角 extra 大、其他視角乾淨 → 腳本（外殼投票或相機）問題，照片沒問題
    - 某一張 missing 大、其他都乾淨 → 那張照片的形狀和其他張不一致（照片問題）
結束碼: 主環平均 extra > --max-extra 時為 1。
"""
import argparse, json, os, sys
import cv2
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ease

__version__ = '1.1.0'


sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'steps'))
import camera


def project(P, c):
    return np.c_[camera.project(P, c)]


def silhouette(V, F, c, shape):
    sil = np.zeros(shape, np.uint8)
    for t in (project(V, c)[F] * 4).astype(np.int32):
        cv2.fillConvexPoly(sil, t, 1, shift=2)
    return sil > 0


def fit(work, mesh='body33s.ply', region='legs'):
    import trimesh
    m = trimesh.load(os.path.join(work, mesh))
    cams = json.load(open(os.path.join(work, 'cams33.json')))
    rows = []
    for n in sorted(cams):
        c = cams[n]
        if c.get('kind') == 'head' or n == 'top':
            continue
        M = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0) > 0
        S = silhouette(m.vertices, m.faces, c, M.shape)
        h = c['cv'] - np.arange(M.shape[0])[:, None]                # height above the feet in pixels
        zone = (h > c['s'] * 0.05) & (h < c['s'] * 0.72) if region == 'legs' else np.ones_like(M)
        k = np.ones((7, 7), np.uint8)
        extra = S & (cv2.dilate(M.astype(np.uint8), k) == 0) & zone
        missing = M & (cv2.dilate(S.astype(np.uint8), k) == 0) & zone
        xor = ((S ^ M) & zone).sum() / max(1, (M & zone).sum())
        rows.append(dict(view=n, kind=c.get('kind'), extra=int(extra.sum()), missing=int(missing.sum()), xor=float(xor)))
    return rows


# final acceptance (run_all step 18, --accept): the finished mesh projected with the final cameras onto every
# full-body photo, region body. Calibrated on perfect synthetic photos (cameras known): mean 5.6–6.6 %, worst view
# 9.3 %; v1220 (photos failing the check): mean 15.5 %, worst 29.8 %.
ACCEPT_PASS, ACCEPT_FAIL, VIEW_WARN = ease.rule('gate4.ACCEPT_PASS', 0.08), ease.rule('gate4.ACCEPT_FAIL', 0.10), ease.rule('gate4.VIEW_WARN', 0.12)


def arm_thickness(work, mesh):
    """the arms of the model (mh_prep.npz) and of the result against the front photo's outline, % thicker: the result's fail the
    gate when they are more than ARM_FAIL thinner; the model's only warn here (next_step stops a model like that before it is
    drawn on), and say why the result is thin"""
    import trimesh
    import model_build
    import shape_guide
    n = '01_000deg_front'; c = json.load(open(os.path.join(work, 'cams33.json'))).get(n); f = os.path.join(work, f'mask_{n}.png'); out = []
    if c is None or not os.path.exists(f):
        return out
    photo = cv2.imread(f, 0) > 0; m = trimesh.load(os.path.join(work, mesh)); bodies = [('成品', np.asarray(m.vertices), np.asarray(m.faces))]
    prep = os.path.join(work, 'mh_prep.npz')
    if os.path.exists(prep):
        d = np.load(prep); P = d['posed'].astype(float); q = shape_guide.template_faces(d)
        bodies.append(('模型', np.c_[P[:, 0], P[:, 2], -P[:, 1]], np.vstack([q[:, :3], q[:, [0, 2, 3]]]) if q.shape[1] == 4 else q))
    for who, V, F in bodies:
        for x in model_build.arm_check(photo, silhouette(V, F, c, photo.shape)):
            v = x['value']; piece = x['item'][3:-2]
            level = 'PASS' if abs(v) <= ARM_WARN or (who == '成品' and v > 0) else 'FAIL' if who == '成品' and v < -ARM_FAIL else 'WARN'
            out.append(dict(who=who, piece=piece, value=v, level=level, line=f'[{level}] {who}的{piece}粗細: 比正面照{"粗" if v > 0 else "細"} {abs(v):.0f}%（應 ≤ {ARM_WARN:g}%'
                            + (f'，細 > {ARM_FAIL:g}% 判 FAIL' if who == '成品' else '：模型沒有照照片調') + '）'))
    return out


ARM_WARN, ARM_FAIL = 5.0, 8.0


def acceptance(rows):
    """(level, mean xor, [(view, xor) over VIEW_WARN]) for the body-region rows"""
    x = np.array([r['xor'] for r in rows]) if rows else np.zeros(1)
    worst = [(r['view'], r['xor']) for r in sorted(rows, key=lambda r: -r['xor']) if r['xor'] > VIEW_WARN]
    mean = float(x.mean())
    level = 'FAIL' if mean > ACCEPT_FAIL else 'WARN' if mean > ACCEPT_PASS or worst else 'PASS'
    return level, mean, worst


def main():
    ap = argparse.ArgumentParser(description=f'fit_report {__version__}')
    ap.add_argument('work'); ap.add_argument('--mesh', default='body33s.ply')
    ap.add_argument('--region', choices=['legs', 'body'], default='legs')
    ap.add_argument('--max-extra', type=float, default=600)
    ap.add_argument('--accept', action='store_true',
                    help='最終驗收：全身剪影平均不一致 ≤ 8%% PASS、> 10%% FAIL（結束碼 1），單張 > 12%% WARN')
    ap.add_argument('--json', help='另存每張結果與驗收結論')
    ap.add_argument('--glb', help='成品 GLB（無光照）：和 --photos 一起給，驗收時加做「全身差異依關節分區」（part_compare.py）')
    ap.add_argument('--photos', help='原始照片的資料夾')
    ap.add_argument('--parts-picture', help='差異對照圖（最差的幾個角度）存到這裡')
    a = ap.parse_args()
    if a.accept:
        a.region = 'body'
    rows = fit(a.work, a.mesh, a.region)
    print(f'{"視角":24s}{"extra":>8s}{"missing":>9s}{"xor":>8s}')
    for r in rows:
        print(f'{r["view"]:24s}{r["extra"]:8d}{r["missing"]:9d}{100 * r["xor"]:7.1f}%')
    main_ = [r for r in rows if r['kind'] == 'main']
    me = np.mean([r['extra'] for r in main_]); mx = np.mean([r['xor'] for r in main_])
    print(f'\n主環平均: extra {me:.0f} px, xor {100 * mx:.1f}%（{a.region}）')
    if a.accept:
        level, mean, worst = acceptance(rows)
        print(f'[{level}] 成品與原圖剪影: {len(rows)} 張全身圖平均不一致 {100 * mean:.1f}%'
              f'（應 ≤ {100 * ACCEPT_PASS:.0f}%，> {100 * ACCEPT_FAIL:.0f}% 判 FAIL；完美照片 5.6–6.6%）')
        for v, x in worst:
            print(f'[WARN] {v}: 不一致 {100 * x:.1f}%（單張應 ≤ {100 * VIEW_WARN:.0f}%）→ 先看這張照片的第 10 / 10d / 10e 項')
        nf, nw = int(level == 'FAIL'), int(level == 'WARN') + len(worst)
        npass = int(level == 'PASS') + len(rows) - len(worst)          # every full-body view counted as one item
        parts = None
        if a.glb and a.photos:                       # the same model, part by part: hair, skin, each garment
            import part_compare
            print('\n成品與原圖的差異，依關節分區（先對整個人物做差異，再看差異落在頭、軀幹、上臂、前臂、手、大腿、小腿、腳的哪一區）')
            try:
                parts = part_compare.compare(a.work, a.photos, a.glb, a.parts_picture)
            except Exception as error:               # a model the comparison cannot read is a finding, not a pass
                print(f'[WARN] 分區差異: 沒有做成（{error}）')
                nw += 1
            else:
                for line in part_compare.lines(parts):
                    print(line)
                if parts.get('first'):               # not everything at once: the few that differ most
                    print('  → 這一輪先修（差最多的幾個）：' + '、'.join(parts['first']) + '；修完重跑，再看其餘的')
                nf += sum(r['level'] == 'FAIL' for r in parts['views']); nw += sum(r['level'] == 'WARN' for r in parts['views'])
                npass += sum(r['level'] == 'PASS' for r in parts['views'])
                if parts.get('garments'):            # each garment's edge against the photo's (2.41.0)
                    print('\n成品的衣物邊界和照片比（8 張水平全身圖：每件衣物的邊界離照片裡的邊界平均多遠）')
                    for line in part_compare.garment_lines(parts):
                        print(line)
                    nf += sum(g['level'] == 'FAIL' for g in parts['garments']); nw += sum(g['level'] == 'WARN' for g in parts['garments'])
                    npass += sum(g['level'] == 'PASS' for g in parts['garments'])
        feats = None
        if a.glb and a.photos:                       # the features of the face, one by one (2.41.0)
            print('\n成品的五官和照片比（正面、左前、右前放大圖：每個五官的位置與形狀；左右側面放大圖：側臉的線）')
            try:
                import feature_compare
                feats = feature_compare.compare(a.work, a.photos, a.glb)
            except Exception as error:               # no mediapipe, a model that cannot be read: a finding, not a pass
                print(f'[WARN] 五官: 沒有做成（{error}）')
                nw += 1
            else:
                for line in feature_compare.lines(feats):
                    print(line)
                nf += sum(r['level'] == 'FAIL' for r in feats['views']); nw += sum(r['level'] == 'WARN' for r in feats['views'])
                npass += sum(r['level'] == 'PASS' for r in feats['views'])
        bright = None
        if a.glb and a.photos:                       # as bright as the photos, and the bake's factors (2.49.0)
            print('\n成品和照片的亮度（每張照片的相機看成品，和那張照片比；以及烘焙給每張照片的亮度係數）')
            try:
                import brightness_compare
                fac = brightness_compare.factors(a.work); bright = brightness_compare.compare(a.work, a.photos, a.glb); bright['factors'] = fac
            except Exception as error:
                print(f'[WARN] 亮度: 沒有做成（{error}）')
                nw += 1
            else:
                items = ([fac] if fac else []) + bright['rings']
                for it in items:
                    print(it['line'])
                nf += sum(it['level'] == 'FAIL' for it in items); nw += sum(it['level'] == 'WARN' for it in items)
                npass += sum(it['level'] == 'PASS' for it in items)
        try:                                         # the arms of the model and of the result against the front photo's (2.66.146)
            thin = arm_thickness(a.work, a.mesh)
        except Exception as error:
            print(f'[WARN] 手臂粗細: 沒有做成（{error}）'); nw += 1
        else:
            if thin:
                print('\n手臂的粗細（正面照、模型、成品各量一次：上臂、手肘、前臂）')
            for it in thin:
                print(it['line']); nf += it['level'] == 'FAIL'; nw += it['level'] == 'WARN'; npass += it['level'] == 'PASS'
        arms = None
        if a.glb:                                    # the result with its arms down (2.50.0)
            print('\n手放下來的樣子（成品的骨架把兩隻手臂放下來；T 字站姿朝上的那一面是放下來以後的手臂外側）')
            try:
                import pose_view
                arms = pose_view.arms(a.glb) + pose_view.thickness(a.glb)
                picture = os.path.join(os.path.dirname(os.path.abspath(a.glb)), 'arms_down.jpg')
                print('圖：' + pose_view.pictures(a.glb, json.load(open(os.path.join(a.work, 'cams33.json'))), picture))
            except Exception as error:
                print(f'[WARN] 手放下來的樣子: 沒有做成（{error}）')
                nw += 1
            else:
                for it in arms:
                    print(it['line'])
                nf += sum(it['level'] == 'FAIL' for it in arms); nw += sum(it['level'] == 'WARN' for it in arms)
                npass += sum(it['level'] == 'PASS' for it in arms)
        poses = None
        if a.glb:                                    # nine yoga poses: does anything tear (2.54.0)
            print('\n各種姿勢（成品的骨架擺九個瑜伽姿勢，再握拳；有頂點沒跟著骨架就會被拉成一條，就是破圖）')
            try:
                import pose_view
                poses = pose_view.tears(a.glb)
                print('圖：' + pose_view.pose_sheet(a.glb, os.path.join(os.path.dirname(os.path.abspath(a.glb)), 'poses.jpg')))
            except Exception as error:
                print(f'[WARN] 各種姿勢: 沒有做成（{error}）')
                nw += 1
            else:
                for it in poses:
                    print(it['line'])
                nf += sum(it['level'] == 'FAIL' for it in poses); nw += sum(it['level'] == 'WARN' for it in poses)
                npass += sum(it['level'] == 'PASS' for it in poses)
        clothes = None
        if a.glb:                                    # the hems and the inside of the thighs (2.51.0)
            print('\n衣服：褲腳的邊、兩腿之間（只看成品，不用照片）')
            try:
                import clothes_check
                clothes = clothes_check.hems(a.glb) + [it for it in [clothes_check.between_legs(a.glb)] if it]
            except Exception as error:
                print(f'[WARN] 衣服: 沒有做成（{error}）')
                nw += 1
            else:
                for it in clothes:
                    print(it['line'])
                nf += sum(it['level'] == 'FAIL' for it in clothes); nw += sum(it['level'] == 'WARN' for it in clothes)
                npass += sum(it['level'] == 'PASS' for it in clothes)
        print(f'\n總結: {nf} 個 FAIL, {nw} 個 WARN, {npass} 個 PASS，共 {nf + nw + npass} 項')
        if a.json:
            json.dump(dict(level=level, mean=mean, rows=rows, parts=parts, features=feats, brightness=bright, arms=arms, clothes=clothes, poses=poses), open(a.json, 'w'), indent=1, ensure_ascii=False)
        sys.exit(1 if nf else 0)
    if a.json:
        json.dump(dict(rows=rows), open(a.json, 'w'), indent=1)
    sys.exit(1 if me > a.max_extra else 0)


if __name__ == '__main__':
    main()
