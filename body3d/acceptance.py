"""The register of what a result is accepted by (the person, 2026-12-09: 「建立測試標準：程式 check -> 比較圖 靠AI，要列管 check 有多少item,
比較圖有多少, 比的是哪裡？」): first every check the programs make, then every comparison picture the AI judges.

  python body3d/acceptance.py > docs/Acceptance.md       the register as a page (a test keeps the two the same)
  python body3d/acceptance.py RUN_OUTPUT PHOTOS          hold a run against it: checks missing or not registered, what failed, and the
                                                         table of pictures to judge"""
import json, os, re, sys

GATES = ('1 照片檢查', '2 烘焙前檢查', '3 GLB 驗證（unlit）', '3 GLB 驗證（lit）', '4 最終驗收')
WHERE = ('輸入的 33 張照片', '照片之間、照片和 3D 對不對得上', '成品檔（原色版）', '成品檔（打光版）', '成品和照片像不像')
GLB = (('格式|數值|尺寸', 3, '檔案格式、數值、身高'), ('骨頭名稱|骨頭階層|根骨|手指的關節|手臂的比例', 5, '骨架：名稱、階層、手指、手臂比例'),
       ('蒙皮網格|蒙皮網格為根節點|綁定矩陣|骨骼索引|權重加總|頂點都跟著骨架', 6, '皮膚跟著骨架'), ('腳在地面|直立|T-pose 與左右|面向 \\+Z', 4, '站姿：腳著地、直立、左右、朝前'),
       ('材質 / 貼圖|頭部貼圖條紋', 2, '貼圖、頭上的條紋'), ('貼圖總量', 1, '貼圖的總量，Yoga2 收得下'), ('擺姿勢|只有手臂動|擺姿勢網格連續性', 3, '擺姿勢時不破'))
# (gate, the name in the log, how many, what is compared). The name is matched whole, up to its colon
CHECKS = [
    (0, r'[A-E] .*', 6, '33 張照片齊不齊：水平 8、俯視 1、俯角 8、仰角 8、頭 8'),
    (0, r'(主環|el30|low20) \d+° 剪影', 24, '全身照的人形輪廓，正面和背面、左右對不對得起來'),
    (0, r'.* 全視角外殼覆蓋', 8, '人形在每個角度都一致'), (0, r'.* 外殼切割', 16, '俯角、仰角照和水平照的人形一致'),
    (0, r'.* 斜角照手臂', 16, '手臂的高低和長短'), (0, r'.* 腳的位置', 24, '兩隻腳的位置'),
    (0, r'.* / .* 表面亮度', 24, '相鄰兩張照片一樣亮'), (0, r'光線跟著相機轉', 1, '光線固定在人身上'),
    (1, r'頭部相機角度 .*', 10, '頭部放大圖的拍攝角度'), (1, r'頭部放大圖環對準點', 1, '八張頭部放大圖繞同一個中心'), (1, r'網格落地', 1, '腳在地面'),
    (1, r'頭部放大圖相鄰一致 .*', 8, '相鄰兩張頭部放大圖的皮膚一樣亮'), (1, r'全身／頭部一致性 .*(眼部|鼻部|嘴部)', 9, '全身照和頭部放大圖的眼、鼻、嘴位置'),
    (1, r'全身／頭部一致性 (?!.*(眼部|鼻部|嘴部)).*', 8, '全身照和頭部放大圖的頭部輪廓'), (1, r'[左右]臉頰 .*', 2, '左右臉頰的顏色'),
    (1, r'五官投影 .*', 6, '正面的眼、鼻、嘴轉到 45°、315° 對不對得上'), (1, r'正面／斜面一致性 .*', 2, '正面和 45°、315° 畫的是不是同一張臉'),
    *[(g, n, k, w) for g in (2, 3) for n, k, w in GLB], (2, '無光照材質', 1, '原色版沒有打光'),
    (4, r'成品與原圖剪影', 1, '24 張全身的輪廓，平均差多少'), (4, None, 24, '24 張全身的輪廓，一張一張看（記錄檔只印總數）'),
    (4, r'.* 分區差異', 32, '頭、軀幹、上臂、前臂、手、大腿、小腿、腳：32 個角度的形狀和顏色'), (4, r'.* 衣物的邊界', 8, '衣服的邊：水平 8 個角度'),
    (4, r'.* 五官', 5, '正面、45°、315° 的眼、眉、鼻、嘴位置和形狀；兩張側面的臉部輪廓線'), (4, r'照片的亮度係數|成品和照片的亮度 .*', 6, '成品和照片一樣亮'),
    (4, r'(成品|模型)的(上臂|手肘|前臂)粗細', 6, '手臂粗細'), (4, r'手放下來的手臂.*', 8, '手放下來：手臂外側的顏色、粗細'),
    (4, r'姿勢 .*', 10, '九個瑜伽姿勢和握拳：有沒有破圖'), (4, r'兩腿之間的顏色', 1, '大腿內側的顏色')]
# (name, program, how many tiles, where, not passed when, which of the six seen scores of release_score.py)
PICTURES = [
    ('臉部關鍵點', 'face_sheet.py', 5, '正面、45°、315°、兩側面，最多 99 點：眉、眼、鼻、嘴、下巴、輪廓', '有紅點（差 > 5 mm）', '臉型'),
    ('臉部輪廓', 'face_sheet.py', 5, '同樣五個角度：額頭、眉眼、鼻、嘴、下巴的邊', '任何一段平均 > 5 mm', '臉型'),
    ('頭的輪廓', 'head_sheet.py', 8, '頭一圈八個角度：頭頂、髮髻、後腦、耳朵、脖子', '平均 > 5 mm，或看得出凹凸', '頭髮'),
    ('五官放大', 'compare.py result --area eyes,nose,mouth --angles 0,45,315', 9, '眼、鼻、嘴 × 正面、45°、315°', '變形、破洞、糊掉、髒', '臉型'),
    ('耳朵和脖子放大', 'compare.py result --area ear-l,ear-r,neck --angles 0,90,180,270', 12, '左右耳、脖子 × 四面', '耳朵變形、脖子有接縫或顏色不同', '耳朵、脖子'),
    ('頭部對照', 'client_report.py（重建自動）', 8, '頭一圈八個角度：像不像同一個人、髮際線', '看起來不像她', '臉型、頭髮'),
    ('全身對照', 'client_report.py（重建自動）', 8, '全身一圈八個角度：身材、衣服、膚色', '身材或衣服和照片不同', '接縫'),
    ('分區差異', 'part_compare.py（重建自動）', 6, '差最多的六個角度，紅色是差的地方', '紅色集中成一塊', '接縫'),
    ('手放下來', 'pose_view.py（重建自動）', 6, '六個角度：肩膀、腋下、手臂', '手臂塌、腋下破、顏色不同', '手臂'),
    ('九個姿勢', 'pose_view.py（重建自動）', 10, '九個瑜伽姿勢和握拳：關節', '拉成一條、破洞、手指變形', '手臂')]


# what each row of CHECKS accepts, by its words: (passes, fails). {rule} and {rule%} are read from checks.json, so they cannot go stale; what
# has no number is yes or no
RANGES = {
    '33 張照片齊不齊：水平 8、俯視 1、俯角 8、仰角 8、頭 8': ('都有', '缺一張就不過'),
    '全身照的人形輪廓，正面和背面、左右對不對得起來': ('≤ {gate1.BLUE_PASS%}', '> {gate1.BLUE_WARN%}（側面 {gate1.BLUE_SIDE_WARN%}、俯仰角 {gate1.BLUE_TILTED_WARN%}）'),
    '人形在每個角度都一致': ('≥ {gate1.HULL_COVER_PASS%}', '< {gate1.HULL_COVER_FAIL%}'), '俯角、仰角照和水平照的人形一致': ('≤ {gate1.HULL_CUT_PASS%}', '> {gate1.HULL_CUT_FAIL%}'),
    '手臂的高低和長短': ('沒畫到 ≤ {gate1.ARM_MISS_PASS%}', '> {gate1.ARM_MISS_FAIL%}'), '兩隻腳的位置': ('缺 ≤ {gate1.FOOT_CUT_WARN%}、超出 ≤ {gate1.FOOT_OUT_WARN%}', '不會，只提醒'),
    '相鄰兩張照片一樣亮': ('≤ {gate1.SURF_MED_PASS}／255', '> {gate1.SURF_MED_FAIL}／255'), '光線固定在人身上': ('≤ {gate1.LIGHT_TURN_WARN}／255', '不會，只提醒'),
    '頭部放大圖的拍攝角度': ('±10°', '超過'), '八張頭部放大圖繞同一個中心': ('≤ 3 mm', '> 5 mm'), '腳在地面': ('±1.5 公分', '±3 公分'),
    '相鄰兩張頭部放大圖的皮膚一樣亮': ('≤ {gate2.HEAD_PAIR_PASS}／255', '> {gate2.HEAD_PAIR_FAIL}／255'), '全身照和頭部放大圖的眼、鼻、嘴位置': ('≤ 6.4 mm', '> 9.9 mm'),
    '全身照和頭部放大圖的頭部輪廓': ('重疊 ≥ 80%、亮度差 ≤ {gate2.BODY_HEAD_LUMA_PASS}／255', '重疊 < 60%'), '左右臉頰的顏色': ('≤ {gate2.PROJECTED_LUMA_PASS}／255', '不會，只提醒'),
    '正面的眼、鼻、嘴轉到 45°、315° 對不對得上': ('≤ 6.4 mm（先整體對齊再量）', '> 9.9 mm'), '正面和 45°、315° 畫的是不是同一張臉': ('≤ 6.4 mm', '> 9.9 mm'),
    '貼圖的總量，Yoga2 收得下': ('≤ 33,554,432 像素', '超過'),
    '貼圖、頭上的條紋': ('暗線 ≤ 60 點', '> 200 點'),
    '24 張全身的輪廓，平均差多少': ('≤ {gate4.ACCEPT_PASS%}', '> {gate4.ACCEPT_FAIL%}'), '24 張全身的輪廓，一張一張看（記錄檔只印總數）': ('≤ {gate4.VIEW_WARN%}', '不會，只提醒'),
    '頭、軀幹、上臂、前臂、手、大腿、小腿、腳：32 個角度的形狀和顏色': ('頭 ≤ {gate4.HEAD_PASS%}、水平 ≤ {gate4.LEVEL_PASS%}、俯仰角 ≤ {gate4.TILT_PASS%}', '頭 > {gate4.HEAD_FAIL%}、水平 > {gate4.LEVEL_FAIL%}、俯仰角 > {gate4.TILT_FAIL%}'),
    '衣服的邊：水平 8 個角度': ('≤ {gate4.GARMENT_PASS} mm', '> {gate4.GARMENT_FAIL} mm'),
    '正面、45°、315° 的眼、眉、鼻、嘴位置和形狀；兩張側面的臉部輪廓線': ('位置 ≤ {gate4.PLACE_PASS}、形狀 ≤ {gate4.SHAPE_PASS}、側臉 ≤ {gate4.LINE_PASS} mm', '位置 > {gate4.PLACE_FAIL}、形狀 > {gate4.SHAPE_FAIL}、側臉 > {gate4.LINE_FAIL} mm'),
    '成品和照片一樣亮': ('≤ {gate4.BRIGHT_OFF_WARN}／255', '不會，只提醒'), '手臂粗細': ('差 ≤ 5%', '成品細 > 8%'),
    '手放下來：手臂外側的顏色、粗細': ('顏色 ≤ {gate4.ARM_SIDE_PASS}／255、細 ≤ 8%', '顏色 > {gate4.ARM_SIDE_FAIL}／255、細 > 12%'),
    '九個瑜伽姿勢和握拳：有沒有破圖': ('拉長 ≤ {gate4.POSE_TEAR_PASS} 公分', '> {gate4.POSE_TEAR_FAIL} 公分'), '大腿內側的顏色': ('≤ {gate4.INNER_LEG_PASS}／255', '> {gate4.INNER_LEG_FAIL}／255')}


def accepted(what):
    rules = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'checks.json'), encoding='utf-8'))['rules']; v = lambda k: rules[k]['limit'] * rules[k].get('factor', 1)
    say = lambda m: f'{100 * v(m[1]):g}%' if m[2] else f'{v(m[1]):g}'
    return [re.sub(r'\{([\w.]+)(%?)\}', say, t) for t in RANGES.get(what, ('是', '否'))]


def total(gate=None):
    return sum(c[2] for c in CHECKS if gate in (None, c[0]))


def page():
    L = ['# 驗收標準', '', '[返回 README](../README.md) · [檢查的門檻](Checks.md) · [比較圖的指令](Compare-Pictures.md) · [文件清單](File-List.md)', '',
         '這一頁由 `python body3d/acceptance.py > docs/Acceptance.md` 產生，不要手改。', '',
         f'兩關，照順序：**先程式檢查（{total()} 項，加臉的 {FACE_POINTS} 個關鍵點），再由 AI 看比較圖（{len(PICTURES)} 張、{sum(p[2] for p in PICTURES)} 格）**。', '',
         '| 關 | 誰判 | 過的條件 |', '| --- | --- | --- |', '| 一 | 程式 | 沒有 FAIL，臉的關鍵點也一樣。WARN 可以過，但要寫出來 |', '| 二 | AI 看圖 | 每一張都寫「過」或「不過」和原因；全過才算過 |', '',
         '拿一次重建的結果來對：', '', '```sh', 'python body3d/acceptance.py <輸出資料夾> <照片>', '```', '',
         '會說：哪一項沒跑到、哪一項沒登記、哪一項沒過，並列出要看的圖。加新檢查或新比較圖，要先登記在 `acceptance.py`。', '', f'## 第一關：程式檢查（{total()} 項）', '']
    for g, (name, where) in enumerate(zip(GATES, WHERE)):
        L += [f'### {name}：{total(g)} 項', '', f'看的是：{where}。', '', '| 項數 | 比的是哪裡 | 可接受（PASS） | 不過（FAIL） |', '| --- | --- | --- | --- |'] + [f'| {n} | {w} | ' + ' | '.join(accepted(w)) + ' |' for k, _, n, w in CHECKS if k == g] + ['']
    L += ['33 張照片都齊時是這個數字。介於兩欄之間是 WARN：算過，但要寫出來。', '', '### 程式檢查抓不到的', '',
          '第一關全過不代表像。臉的部分，程式檢查抓不到這些：', '',
          '- **五官的範圍寬**：位置差 {:g} mm 以內算過，{:g} mm 才不過。因為量法本身會差 5 mm，連完美照片都有 5.4 mm。'.format(*(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'checks.json'), encoding='utf-8'))['rules'][k]['limit'] for k in ('gate4.PLACE_PASS', 'gate4.PLACE_FAIL'))),
          '- **先挪再量**：第 2 關把 45° 整體移到對齊才量，整個偏掉看不出來。', '- **取平均**：整張嘴算一個數字，一邊嘴角差 9 mm 會被其他地方拉低。', '- **沒有量**：側面的眼睛、嘴角、眉尾，45° 的眼尖和輪廓。', '',
          f'### 臉的關鍵點：{FACE_POINTS} 點', '', '上面抓不到的由這一段補：一點一點量，不取平均，側面也量。', '', '| 量什麼 | 過（PASS） | 提醒（WARN） | 不過（FAIL） |', '| --- | --- | --- | --- |',
          f'| 正面 21 點、45° 和 315° 各 25 點、兩側面各 14 點 | ≤ {NEAR:g} mm | {NEAR:g}–{OFF:g} mm，或量不準 | > {OFF:g} mm |', f'| 五個角度的臉部輪廓，每一段的平均 | ≤ {NEAR:g} mm | {NEAR:g}–{OFF:g} mm | > {OFF:g} mm |',
          f'| 45°、315°、兩側面的照片，相機實際的角度 | ≤ {TURN:g}° | > {TURN:g}°，或算不準 | > 10°：畫的時候就退回重畫 |', '',
          '只算 Claude 的驗收，不在四道關卡裡：關卡不過會叫執行者重畫照片，這裡不過多半是模型要調。', '', f'## 第二關：AI 看比較圖（{len(PICTURES)} 張）', '', '| # | 圖 | 幾格 | 比的是哪裡 | 不過的條件 | 記到哪一項分數 | 程式 |', '| --- | --- | --- | --- | --- | --- | --- |']
    L += [f'| {i} | {n} | {k} | {w} | {bad} | {s} | `{p}` |' for i, (n, p, k, w, bad, s) in enumerate(PICTURES, 1)]
    L += ['', '### 前兩張怎麼看', '', '```sh', 'python body3d/face_sheet.py <輸出資料夾> <照片> 關鍵點.jpg 輪廓.jpg', '```', '',
          '- 關鍵點：左邊照片、右邊成品。綠圈是照片的位置，實心點是成品的位置，中間的線就是跑掉的方向。綠 ≤ 3 mm，橘 3–5 mm，紅 > 5 mm。',
          '- 輪廓：綠線照片、紅線成品，數字是差幾 mm，＋是成品凸出。', '- 先算照片的相機真正在幾度（`photo_angle.py`：拿只貼正面照片的模型去對），再把相機移到那裡看模型；模型和照片都不動。照片是 40°，就在 40° 量。角度在照片畫好時量一次、記下來，之後都用那個角度（[SOP](SOP.md#照片的角度)）。算不準、或差超過 10° 的照檔名的角度。', '- 正面、45°、315° 的點是拿照片的那一小塊到成品上找的，來回找得到同一點才算；灰色是量不準的，不算跑掉。', '- 45° 和 315° 往外、側面往前都差，是模型的深淺不對；只有一張差，才懷疑那張照片。', '']
    return '\n'.join(L)


def lines(log):
    """[[(level, name)] of each gate] in a run's log"""
    got = []
    for part in log.split('\n$ '):
        if '總結: ' in part:
            got.append([(m[1], re.split('[:：]', m[2])[0].strip(), m[2]) for m in re.finditer(r'^\s*\[(PASS|WARN|FAIL)\] (.*)', part, re.M)])
    return got


def audit(log):
    """(what differs from the register, [(gate, name, count, registered)], [the lines that are not PASS])"""
    wrong, bad, got = [], [], lines(log)
    if len(got) != len(GATES): wrong.append(f'跑了 {len(got)} 關，應該 {len(GATES)} 關')
    for g, rows in enumerate(got[:len(GATES)]):
        left = list(rows); bad += [(GATES[g], lv, t) for lv, _, t in rows if lv != 'PASS']
        for k, pat, n, what in CHECKS:
            if k != g or pat is None: continue
            hit = [r for r in left if re.fullmatch(pat, r[1])]; left = [r for r in left if r not in hit]
            if len(hit) != n: wrong.append(f'{GATES[g]}「{what}」：登記 {n} 項，跑了 {len(hit)} 項')
        wrong += [f'{GATES[g]}：沒有登記的檢查「{r[1]}」' for r in left]
    return wrong, bad


FACE_POINTS = 99                                        # the key points of five close-ups: 21 + 25 + 25 + 14 + 14
NEAR, OFF = 3.0, 5.0                                    # mm: passes, fails (face_sheet's colours; a test keeps them the same). The person, 2026-12-09: 「收緊」

TURN = 3.0                                              # deg: a close-up drawn from farther off than this is said


def face(said):
    """[(level, what)] of face_sheet's figures: each key point, and each part of the face's outline. A point that could not be measured is a
    WARN: nobody has seen that it is right. They decide Claude's acceptance, not gate 4: a FAIL there has the executors draw
    photos again, and what is off here is mostly the model's"""
    rows = []
    for a, v in said.items():
        at = f'{int(a):03d}°'
        for n, mm in [*v['points'], *((k + '的輪廓（平均）', x) for k, x in v['outline'].items())]:
            rows.append(('WARN', f'{at} {n}：量不準') if mm is None else ('FAIL' if mm > OFF else 'WARN' if mm > NEAR else 'PASS', f'{at} {n}：{mm:.1f} mm'))
        if int(a):                                      # where the photo's camera stood: the model is measured from there, so it is no fault of the model's
            t = v.get('turn'); rows.append(('WARN', f'{at} 照片的相機角度：算不準，照檔名比') if t is None else ('WARN' if abs(t) > TURN else 'PASS', f'{at} 照片的相機角度：實際約 {int(a) + t:.0f}°，差 {t:+.1f}°'))
        if not v['points']: rows.append(('FAIL', f'{at}：找不到臉，沒有量'))
    return rows


def main(argv):
    if not argv: print(page(), end=''); return 0
    wrong, bad = audit(open(os.path.join(argv[0], 'run_all.log'), encoding='utf-8', errors='replace').read()); fails = [b for b in bad if b[1] == 'FAIL']
    print(f'第一關：登記 {total()} 項，FAIL {len(fails)}、WARN {len(bad) - len(fails)}'); print('\n'.join(f'  和登記的不同：{w}' for w in wrong) or '  和登記的一樣')
    for g, lv, t in bad: print(f'  [{lv}] {g}｜{t[:90]}')
    off = []
    if len(argv) > 1:
        import face_sheet
        rows = face(face_sheet.measure(argv[0], argv[1])); off = [x for x in rows if x[0] == 'FAIL']
        print(f'\n第一關之二：臉，量了 {len(rows)} 項，FAIL {len(off)}、WARN {sum(x[0] == "WARN" for x in rows)}（≤ {NEAR:g} mm 過，> {OFF:g} mm 不過）')
        for lv, t in rows:
            if lv != 'PASS': print(f'  [{lv}] {t}')
    else:
        print('\n第一關之二：臉，沒有量（後面加照片的資料夾）'); wrong.append('臉沒有量')
    print('\n第二關（AI 看圖，每張寫過或不過）\n\n| # | 圖 | 過／不過 | 看到什麼 |\n| --- | --- | --- | --- |'); print('\n'.join(f'| {i} | {p[0]} | | |' for i, p in enumerate(PICTURES, 1)))
    return 1 if fails or wrong or off else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
