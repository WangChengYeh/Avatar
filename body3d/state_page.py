#!/usr/bin/env python3
"""state_page.py — 一個 avatar 走過的路，寫成一頁可以看的 state_machine.html（使用者，2026-11-29）

    階段 1.1 → 1.2 → … → 1.7 → 1 照片檢查 → 2 重建 → 3 模型 → 4 驗收 → 交付
    哪一關沒過就回到前面：例如 1.1 → 1.2 → 2 ✗ → 1.1 → …

next_step 每決定一次下一步，就在 WS/trace.json 記一筆（record）：在哪一段、量到的數字、哪幾張要重畫、為什麼往那裡走；
量過的照片和它的輪廓圖各留一張小圖在 WS/trace/（照片重畫時會被覆蓋，小圖不會）。write 把整份記錄畫成
WS/state_machine.html：上面是狀態圖（每個箭頭走過幾次、現在在哪）、中間是走過的順序、下面每一站一張卡片。
單一個檔，小圖都在裡面，可以直接放到雲端硬碟給人看。小圖是照片：這個檔和照片一樣，不上傳到公開的 GitHub。

    python body3d/state_page.py --workspace ~/avatar/gemini/avatar_001      # 只重畫這一頁

已經在做的 avatar 沒有 trace.json：第一次從每一版的 gates.json 補出跑過的記錄（分段畫的過程補不回來）。
這個檔只記錄、只畫頁面，不產生任何結果（run_all.CONTROL_FILES）。
"""
import argparse
import base64
import datetime
import hashlib
import html
import json
import os
import re
import sys

TRACE, PAGE, THUMBS = 'trace.json', 'state_machine.html', 'trace'
MAX_PICS = 16                           # thumbnails of one run's blamed photos at most
THUMB_H = 220                           # px: the height of a thumbnail (a 2048 px photo, about 8 KB)
RUN_NODES = (('g1', '1 照片檢查'), ('g2', '2 重建'), ('g3', '3 模型'), ('g4', '4 驗收'))
DONE, CLAUDE, STOP = 'done', 'claude', 'stop'
SIDE = (CLAUDE, STOP)
ASKS_NOTED = 3                          # the same answer this many times is worth a line on the page
FRESH = 'Claude 要這個 avatar 從正面照開始整組重畫'      # how next_step's answer begins when all 33 are drawn again (keep: [])
STAGE_TITLES = ('正面', '背面', '左右側面', '四個斜角', '頭部放大圖', '俯視', '俯角與仰角')


def _load(p, default):
    try:
        return json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        return default


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def thumb(src, folder):
    """a small JPEG of src in folder, named by what it shows; its file name, or None"""
    try:
        import cv2
        im = cv2.imread(src)
        if im is None:
            return None
        h, w = im.shape[:2]
        im = cv2.resize(im, (max(1, round(w * THUMB_H / h)), THUMB_H), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 72])
        if not ok:
            return None
        data = buf.tobytes()
        name = hashlib.sha256(data).hexdigest()[:16] + '.jpg'
        os.makedirs(folder, exist_ok=True)
        p = os.path.join(folder, name)
        if not os.path.exists(p):
            open(p, 'wb').write(data)
        return name
    except Exception:
        return None


def backfill(ws):
    """the runs of an avatar that has no trace yet, from the gates.json of its versions"""
    out = []
    for d in sorted(os.listdir(ws)):
        g = os.path.join(ws, d, 'output', 'gates.json')
        if re.fullmatch(r'v\d+', d) and os.path.exists(g):
            e = run_event(int(d[1:]), _load(g, {}), [], None, '（補記：這一版在開始記錄之前就跑完了）')
            e['at'] = datetime.datetime.fromtimestamp(os.path.getmtime(g)).astimezone().isoformat(timespec='seconds')
            e['backfilled'] = True
            out.append(e)
    return out


def _last_rung():
    """the last coefficient of the ladder in body3d/checks.json: only a run passed at this one is a delivery"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ease
    return ease.rungs()[-1]


def run_event(version, gates, fail, state, why, diagnosis=None, redo=None, pics=None):
    g = {}
    for k, v in (gates or {}).get('gates', {}).items():
        m = re.match(r'\d+', str(k))
        if m:
            g[m.group()] = dict(PASS=v.get('PASS', 0), WARN=v.get('WARN', 0), FAIL=v.get('FAIL', 0))
    # why it did not pass and which photos are to blame: the leaves of the diagnosis (diagnose.py), first to fix first
    causes = [dict(item=d.get('item', ''), cause=d.get('cause', ''), owner=d.get('owner', ''), action=d.get('action', ''),
                   where=d.get('stage_name', ''), gate=d.get('gate'), confidence=d.get('confidence', ''),
                   photos=list((d.get('evidence') or {}).get('photos') or []))
              for d in sorted(diagnosis or [], key=lambda d: d.get('order', 99))]
    return dict(kind='run', version=version, gates=g, fail=list(fail or []), deliverable=bool((gates or {}).get('deliverable')),
                ease=float((gates or {}).get('ease', 1) or 1),
                state=state, why=why, causes=causes, redo=list(redo or []), pics=dict(pics or {}))


def record(ws, r, extra=None):
    """one decision of next_step into WS/trace.json. r: what decide returned; extra: what it measured (draw_step's
    'trace', or a finished run's gates and FAIL items). The same decision twice in a row is counted, not repeated"""
    p = os.path.join(ws, TRACE)
    trace = _load(p, None)
    if trace is None:
        trace = backfill(ws)
    extra = dict(extra or {})
    kind = extra.pop('kind', None)
    if kind == 'draw':
        e = dict(kind='draw', state=r['state'], why=r['why'], **extra)
    elif kind == 'run':
        e = run_event(extra['version'], extra.get('gates'), extra.get('fail'), r['state'], r['why'],
                      extra.get('diagnosis'), extra.get('redo'), extra.get('pics'))
    else:
        e = dict(kind='note', state=r['state'], why=r['why'], version=extra.get('version'))
    same = lambda x: {k: v for k, v in x.items() if k not in ('at', 'again', 'last', 'backfilled', 'why', 'state', 'then')}
    last = trace[-1] if trace else None
    if last and last['kind'] == e['kind'] == 'run' and last['version'] == e['version']:
        # a version is run once: the same run asked about again (or backfilled without its FAIL items)
        last.update(gates=e['gates'], fail=e['fail'], deliverable=e['deliverable'], ease=e['ease'], causes=e['causes'], redo=e['redo'], pics=e['pics'])
    if last and same(last) == same(e) and (e['kind'] != 'note' or last.get('state') == e['state']):
        if e['kind'] == 'run' and not last.get('state'):
            last['state'], last['why'] = e['state'], e['why']       # a backfilled run: the first time it is decided
        else:
            last['again'] = last.get('again', 1) + 1; last['last'] = now()
        if e['kind'] == 'run' and e.get('state'):       # decided again, differently: what came of it later
            if e['state'] != ([last['state']] + [t['state'] for t in last.get('then', [])])[-1]:
                last.setdefault('then', []).append(dict(state=e['state'], why=e['why'], at=now()))
    else:
        e['at'] = now(); trace.append(e)
    json.dump(trace, open(p + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(p + '.tmp', p)
    return trace


def run_trace(ws, n, out, photos, gates, fail):
    """what a finished run found, for record(): the gates, the FAIL items, the leaves of its diagnosis (why, whose,
    which photos), the photos its retouch sheet asks for, and small pictures of the photos named"""
    diagnosis = _load(os.path.join(out, 'diagnosis.json'), []) or []
    req = os.path.join(out, 'ai_fix_request', 'photos')
    redo = sorted(os.path.splitext(f)[0] for f in os.listdir(req) if f.lower().endswith('.jpg')) if os.path.isdir(req) else []
    named = []
    for d in diagnosis:
        for name in (d.get('evidence') or {}).get('photos') or []:
            if name not in named:
                named.append(name)
    pics = {}
    for name in (named + [x for x in redo if x not in named])[:MAX_PICS]:
        f = thumb(os.path.join(photos, name + '.jpg'), os.path.join(ws, THUMBS)) if photos else None
        if f:
            pics[name] = dict(photo=f)
    return dict(kind='run', version=n, gates=gates, fail=fail, diagnosis=diagnosis, redo=redo, pics=pics)


def draw_trace(ws, n, st, photos, gdir):
    """what a DRAW decision measured, for record(): the numbers of every stage up to this one and small pictures of
    the photos of this stage with their guides"""
    folder = os.path.join(ws, THUMBS)
    rows = lambda res: [dict(photo=x['photo'], item=x['item'], value=x.get('value'), limit=x.get('limit'),
                             unit=x.get('unit', ''), level=x['level'], **({'msg': x['msg']} if x['level'] == 'FAIL' and x.get('msg') else {}))
                        for x in res]
    pics = {}
    for name in sorted({x['photo'] for x in st['results']} | set(st['redo'])):
        f = thumb(os.path.join(photos, name + '.jpg'), folder)
        if f:
            pics[name] = dict(photo=f)
    for name, f in (st.get('files') or {}).items():
        g = thumb(os.path.join(gdir, f), folder)
        if g:
            pics.setdefault(name, {})['guide'] = g
    passed = {}                                        # the stage just passed: its photos as they were let through
    for b in (st.get('before') or [])[-1:]:
        for name in sorted({x['photo'] for x in b['results']}):
            f = thumb(os.path.join(photos, name + '.jpg'), folder)
            if f:
                passed[name] = f
    have = sorted(os.path.splitext(f)[0] for f in os.listdir(photos) if f.lower().endswith('.jpg')) if os.path.isdir(photos) else []
    try:
        import guides
        stages = [list(names) for _, _, names in guides.STAGES]
    except Exception:
        stages = []
    return dict(kind='draw', version=n, stage=st['stage'], title=st['title'], draw=list(st['draw']), redo=list(st['redo']), passed=passed,
                have=have, stages=stages,
                waived=list(st['waived']), results=rows(st['results']),
                before=[dict(stage=b['stage'], results=rows(b['results'])) for b in st.get('before') or []], pics=pics)


# ---------------------------------------------------------------------------------------------------------------
# the page

def visits(trace):
    """the trace as the nodes it went through: [{node, ok, i (event), label}]. A run goes through every gate it
    reached; the last one is where it stopped"""
    out = []
    for i, e in enumerate(trace):
        if e['kind'] == 'draw':
            # arriving at a stage is neither passed nor failed: it is passed when the next visit is further on
            out.append(dict(node=f's{e["stage"]}', ok=False if e['redo'] else None, i=i, label=f'1.{e["stage"]}'))
        elif e['kind'] == 'run':
            ns = sorted(int(k) for k in e['gates'])
            for n in ns:
                failed = e['gates'][str(n)]['FAIL'] > 0
                out.append(dict(node=f'g{n}', ok=not failed, i=i, label=dict(RUN_NODES)[f'g{n}'].split()[0],
                                through=n != ns[-1]))
            if e.get('deliverable'):
                out.append(dict(node=DONE, ok=True, i=i, label='交付'))
            else:
                said = [e.get('state')] + [t['state'] for t in e.get('then', [])]
                if {'ESCALATE', 'CODE'} & set(said):
                    out.append(dict(node=CLAUDE, ok=None, i=i, label='Claude'))
                if 'STOP' in said:                     # the round limit: it stops here for a person
                    out.append(dict(node=STOP, ok=None, i=i, label='停'))
        elif e.get('state') == 'STOP':
            if not out or out[-1]['node'] != STOP:
                out.append(dict(node=STOP, ok=None, i=i, label='停'))
        elif e.get('state') in ('ESCALATE', 'WAITING', 'CODE') and '還在跑' not in e.get('why', ''):
            if not out or out[-1]['node'] != CLAUDE:
                out.append(dict(node=CLAUDE, ok=None, i=i, label='Claude'))
    return out


def edges(vs):
    count = {}
    for a, b in zip(vs, vs[1:]):
        if a['node'] != b['node']:
            count[(a['node'], b['node'])] = count.get((a['node'], b['node']), 0) + 1
    return count


def diagram(vs):
    """the state diagram as SVG: the stages in a row, a forward arrow above the row, a way back as an arc below it"""
    nodes = [(f's{k + 1}', f'1.{k + 1}', t) for k, t in enumerate(STAGE_TITLES)] \
        + [(k, v.split()[0], v.split()[1]) for k, v in RUN_NODES] + [(DONE, '交付', '四包都好')]
    W, H, step, x0, y0, bw, bh = 1230, 340, 100, 16, 96, 82, 52
    pos = {k: (x0 + i * step, y0) for i, (k, _, _) in enumerate(nodes)}
    pos[CLAUDE] = (x0 + 9 * step, y0 + 170); pos[STOP] = (x0 + 6 * step, y0 + 170)
    seen = {}
    for v in vs:
        s = seen.setdefault(v['node'], dict(n=0, bad=0))
        s['n'] += 1; s['bad'] += v['ok'] is False
    here = vs[-1]['node'] if vs else None
    cnt = edges(vs)
    order = [k for k, _, _ in nodes]
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="狀態圖">',
         '<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
         '<path d="M0,0L10,5L0,10z" fill="context-stroke"/></marker></defs>']
    for (a, b), c in sorted(cnt.items(), key=lambda kv: str(kv[0])):
        if a not in pos or b not in pos:
            continue
        (ax, ay), (bx, by) = pos[a], pos[b]
        if a in SIDE or b in SIDE:
            down = b in SIDE
            sx, sy = ax + bw / 2 + (6 if down else -6), (ay + bh if down else ay)
            ex, ey = bx + bw / 2 + (6 if down else -6), (by if down else by + bh)
            o.append(f'<path class="e side" d="M{sx},{sy} C{sx},{(sy + ey) / 2} {ex},{(sy + ey) / 2} {ex},{ey}" marker-end="url(#ah)"/>')
            o.append(f'<text class="ec sd" x="{(sx + ex) / 2 + (10 if down else -10)}" y="{(sy + ey) / 2}" text-anchor="{"start" if down else "end"}">{c}</text>')
        elif order.index(b) == order.index(a) + 1:
            o.append(f'<path class="e fwd" d="M{ax + bw},{ay + bh / 2} L{bx - 2},{by + bh / 2}" marker-end="url(#ah)"/>')
            o.append(f'<text class="ec" x="{(ax + bw + bx) / 2}" y="{ay + bh / 2 - 9}" text-anchor="middle">{c}</text>')
        else:
            back = order.index(b) < order.index(a)
            span = abs(order.index(b) - order.index(a))
            lift = min(22 + 13 * span, 150)
            sx, ex = ax + bw / 2 + (-8 if back else 8), bx + bw / 2 + (8 if back else -8)
            y = ay + bh if back else ay
            cy = y + lift if back else y - lift * 0.55
            o.append(f'<path class="e {"back" if back else "fwd skip"}" d="M{sx},{y} C{sx},{cy} {ex},{cy} {ex},{y + (2 if back else -2)}" marker-end="url(#ah)"/>')
            o.append(f'<text class="ec {"bk" if back else ""}" x="{(sx + ex) / 2}" y="{y + (lift * 0.75 + 12 if back else -lift * 0.42 - 4)}" text-anchor="middle">{c}</text>')
    for k, name, sub in nodes + [(CLAUDE, 'Claude', '發 issue／等'), (STOP, '停', '等 Claude 看')]:
        if k in SIDE and k not in seen:
            continue
        x, y = pos[k]; s = seen.get(k)
        cls = 'n' + (' here' if k == here else '') + (' stop' if k == STOP else '') + ('' if s else ' never') + (' bad' if s and s['bad'] else '')
        o.append(f'<g class="{cls}"><rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="9"/>'
                 f'<text class="nt" x="{x + bw / 2}" y="{y + 22}" text-anchor="middle">{name}</text>'
                 f'<text class="ns" x="{x + bw / 2}" y="{y + 40}" text-anchor="middle">{sub}</text>'
                 + (f'<text class="nc" x="{x + bw / 2}" y="{y + bh + 15 if k in SIDE else y - 7}" text-anchor="middle">到過 {s["n"]} 次'
                    + (f'・沒過 {s["bad"]}' if s['bad'] else '') + '</text>' if s else '') + '</g>')
    o.append(f'<text class="grp" x="{x0}" y="26">階段 1　照片，分七段畫，每一段量有沒有照著輪廓圖</text>'
             f'<text class="grp" x="{x0 + 7 * step}" y="26">跑 run_all：四道關卡</text>'
             f'<path class="brace" d="M{x0},34 H{x0 + 6 * step + bw}"/><path class="brace" d="M{x0 + 7 * step},34 H{x0 + 10 * step + bw}"/>')
    o.append('</svg>')
    return ''.join(o)


def flags(trace):
    """what a reviewer should look at: [(i, text)]. A stage that was skipped (its photos appeared without their guides
    ever being made), the same answer asked again and again, photos let through, a stop"""
    out = []
    prev = None
    for i, e in enumerate(trace):
        if e['kind'] == 'draw' and e.get('again', 1) >= ASKS_NOTED:
            out.append((i, f'階段 1.{e["stage"]}：同一個答案問了 {e["again"]} 次，照片都沒有變（沒有放進來，或放回去的是同一張）'))
        if e['kind'] == 'draw' and e.get('waived') and not (prev and prev['kind'] == 'draw' and prev.get('waived') == e['waived']):
            out.append((i, '連續沒照著線、先放行的照片（帶著沒過的照片往下走）：' + '、'.join(e['waived'])))
        for t in [e] + list(e.get('then', [])):
            if t.get('state') == 'STOP':
                out.append((i, '停下來等 Claude 看：' + (t.get('why') or '')))
        if prev and prev['kind'] == 'draw' and prev.get('stages') and e.get('version') == prev.get('version') and e['kind'] in ('draw', 'run'):
            upto = e['stage'] - 1 if e['kind'] == 'draw' else len(prev['stages'])
            for k in range(prev['stage'] + 1, upto + 1):          # the stages between the two stops
                new = [n for n in prev['stages'][k - 1] if n not in prev.get('have', [])]
                if new:
                    out.append((i, f'跳過了階段 1.{k}：它的照片（{"、".join(new)}）是和前一段一起放進來的，這一段的輪廓圖從來沒有產生過，'
                                   '所以不是照輪廓圖畫的。照片仍然量過，但該回去照輪廓圖重畫'))
        if e['kind'] in ('draw', 'run'):
            prev = e
    return out


def go_backs(trace, vs):
    """every time the avatar did not go on: [{i, where, to, why: [(photo or '', text)], photos: [names], pics}]"""
    out = []
    for i, e in enumerate(trace):
        later = [v for v in vs if v['i'] > i]
        if later:
            n = later[0]['node']
            to = '交給 Claude' if n == CLAUDE else '停下來等 Claude 看' if n == STOP else '交付' if n == DONE else f'階段 {later[0]["label"]}' if n.startswith('s') else \
                '同一組或修過的照片再跑一次（第 1 關起）'
        else:                                          # nothing after it yet: what was decided
            to = {'RETOUCH': '照修圖單重畫（還沒畫回來）', 'ESCALATE': '交給 Claude', 'CODE': '程式的問題：開 PR 給 Claude',
                  'WAITING': '等 Claude', 'RUN': '再跑一次', 'STOP': '停下來等 Claude 看', 'REVIEW': '等 Claude 複核正面照', 'UPLOAD': '先放到雲端硬碟（還沒登記）'}.get(e.get('state'), '（還沒有下一步）')
        if e['kind'] == 'draw' and e['redo']:
            why = [(x['photo'], f'{x["item"]}：{x.get("msg") or ""}'.rstrip('：')
                    + (f'（量到 {num(x.get("value"))} {x.get("unit") or ""}，門檻 {num(x.get("limit"))} {x.get("unit") or ""}）'
                       if x.get('value') is not None and x.get('limit') else ''))
                   for x in e['results'] if x['level'] == 'FAIL' and x['photo'] in e['redo']]
            out.append(dict(i=i, where=f'階段 1.{e["stage"]}', to=f'留在階段 1.{e["stage"]}：重畫', why=why, photos=list(e['redo']),
                            pics=e.get('pics', {}), version=e.get('version')))
        elif e['kind'] == 'run' and not e.get('deliverable') and (e['fail'] or any(g['FAIL'] for g in e['gates'].values())):
            ns = sorted(int(k) for k in e['gates'])
            why = [('、'.join(c['photos']), f'{c["item"]}：{c["cause"]}（原因在{c["where"]}，歸{c["owner"]}）') for c in e.get('causes', [])]
            if not why:
                why = [('', '沒過的項目：' + '、'.join(e['fail']))] if e['fail'] else [('', '這一版沒有留下沒過的項目')]
                why.append(('', '沒有診斷指出是哪一張照片（補記的版本，或診斷沒有對應的規則）'))
            photos = []
            for c in e.get('causes', []):
                photos += [n for n in c['photos'] if n not in photos]
            photos += [n for n in e.get('redo', []) if n not in photos]
            out.append(dict(i=i, where=f'第 {ns[-1]} 關（{dict(RUN_NODES)["g%d" % ns[-1]].split()[1]}）' if ns else '跑 run_all',
                            to=to, why=why, photos=photos, pics=e.get('pics', {}), version=e.get('version')))
    return out


def back_table(backs, used):
    if not backs:
        return '<p class="sub">還沒有退回過：每一站都是往前走的。</p>'
    o = ['<table class="backs"><thead><tr><th>#</th><th>版本</th><th>在哪裡沒過</th><th>回到哪裡</th><th>為什麼</th><th>哪幾張圖有問題</th></tr></thead><tbody>']
    for b in backs:
        why = ''.join('<li>' + (f'<span class="mono">{html.escape(p)}</span>　' if p else '') + html.escape(t) + '</li>' for p, t in b['why'])
        pics = ''
        for name in b['photos']:
            f = (b['pics'].get(name) or {}).get('photo')
            if f:
                used.add(f)
            pics += ('<div class="mini">' + (f'<img data-i="{html.escape(f)}" alt="">' if f else '')
                     + f'<div class="mono">{html.escape(name)}</div></div>')
        o.append(f'<tr><td><a href="#e{b["i"]}">{b["i"] + 1}</a></td><td class="mono">' + (f'v{b["version"]:03d}' if b.get('version') else '')
                 + f'</td><td>{html.escape(b["where"])}</td><td>{html.escape(b["to"])}</td><td><ul>{why}</ul></td>'
                 f'<td><div class="minis">{pics or "（沒有指出照片）"}</div></td></tr>')
    o.append('</tbody></table>')
    return ''.join(o)


def num(v):
    if v is None:
        return ''
    return f'{v:g}' if isinstance(v, (int, float)) else html.escape(str(v))


def table(rows, only_bad=False):
    rows = [x for x in rows if not only_bad or x['level'] != 'PASS']
    if not rows:
        return ''
    o = ['<table><thead><tr><th>照片</th><th>量什麼</th><th class="r">量到</th><th class="r">門檻</th><th>結果</th></tr></thead><tbody>']
    for x in rows:
        o.append(f'<tr class="{x["level"].lower()}"><td class="mono">{html.escape(x["photo"])}</td><td>{html.escape(x["item"])}</td>'
                 f'<td class="r">{num(x.get("value"))} {html.escape(x.get("unit") or "")}</td>'
                 f'<td class="r">{num(x.get("limit"))} {html.escape(x.get("unit") or "")}</td>'
                 f'<td><span class="lv {x["level"].lower()}">{ {"PASS": "過", "FAIL": "沒過", "WARN": "看一下"}.get(x["level"], x["level"]) }</span></td></tr>')
    o.append('</tbody></table>')
    return ''.join(o)


def when(e):
    t = e.get('at', '')[:16].replace('T', ' ')
    if e.get('again'):
        t += f'　同樣的結果又問了 {e["again"] - 1} 次（到 {e.get("last", "")[11:16]}）'
    return t


def card(i, e, nxt, used):
    v = f'v{e["version"]:03d}' if e.get('version') else ''
    if e['kind'] == 'draw':
        bad = sorted({x['photo'] for x in e['results'] if x['level'] == 'FAIL'})
        missing = [n for n in e['draw'] if n not in e['redo']]
        if e['redo']:
            verdict, cls = f'{len(e["redo"])} 張沒照著線，重畫', 'fail'
        elif missing:
            verdict, cls = f'要畫 {len(missing)} 張', 'todo'
        else:
            verdict, cls = '過', 'pass'
        body = []
        if missing:
            body.append('<p><b>這一段要畫：</b>' + '、'.join(f'<span class="mono">{html.escape(n)}</span>' for n in missing) + '</p>')
        if e['waived']:
            body.append('<p class="warn"><b>連續沒照著線、先放行的：</b>' + '、'.join(map(html.escape, e['waived'])) + '</p>')
        pics = []
        for name, p in sorted(e.get('pics', {}).items()):
            cell = ''.join(f'<figure><img data-i="{html.escape(p[k])}" alt=""><figcaption>{t}</figcaption></figure>'
                           for k, t in (('guide', '輪廓圖'), ('photo', '畫出來的')) if p.get(k))
            used.update(x for x in p.values())
            pics.append(f'<div class="pic {"bad" if name in bad else ""}"><div class="pair">{cell}</div>'
                        f'<div class="mono">{html.escape(name)}{"　沒過" if name in bad else ""}</div></div>')
        if e['redo']:
            body.append('<h4>為什麼要重畫</h4><ul>' + ''.join(
                f'<li><span class="mono">{html.escape(x["photo"])}</span>　{html.escape(x["item"])}'
                + (f'：{html.escape(x["msg"])}' if x.get('msg') else '') + '</li>'
                for x in e['results'] if x['level'] == 'FAIL' and x['photo'] in e['redo']) + '</ul>')
        if pics:
            body.append('<div class="pics">' + ''.join(pics) + '</div>')
        if e['results']:
            body.append('<h4>這一段量到的</h4>' + table(e['results']))
        for k, b in enumerate(e.get('before', [])):
            n_bad = sum(x['level'] == 'FAIL' for x in b['results'])
            if b['results']:
                last = k == len(e['before']) - 1 and e.get('passed')
                shown = ''
                if last:                               # the stage just passed is shown open, with the photos let through
                    used.update(e['passed'].values())
                    shown = '<div class="pics">' + ''.join(
                        f'<div class="pic"><figure><img data-i="{html.escape(f)}" alt=""><figcaption>過了的</figcaption></figure>'
                        f'<div class="mono">{html.escape(n)}</div></div>' for n, f in sorted(e['passed'].items())) + '</div>'
                body.append(f'<details{" open" if last else ""}><summary>階段 1.{b["stage"]} 已經過了：量了 {len(b["results"])} 項'
                            + (f'，其中 {n_bad} 項沒過但已放行' if n_bad else '') + '</summary>' + shown + table(b['results']) + '</details>')
        title = f'階段 1.{e["stage"]}　{html.escape(e.get("title", ""))}'
    elif e['kind'] == 'run':
        ns = sorted(int(k) for k in e['gates'])
        stop = ns[-1] if ns else None
        failed = bool(e['fail']) or any(g['FAIL'] for g in e['gates'].values())
        verdict, cls = (('四道關卡全過，可以交付' if abs(e.get('ease', 1) - _last_rung()) < 1e-9 else f'係數 {e["ease"]:g} 四道關卡全過，還不是交付'), 'pass') if e.get('deliverable') else \
            ((f'停在第 {stop} 關' if stop else '沒跑完'), 'fail') if failed else ('沒有 FAIL，但沒跑完四關', 'todo')
        gates = ''.join(f'<span class="gate {"fail" if g["FAIL"] else "pass"}">{dict(RUN_NODES)["g" + k]}　'
                        f'過 {g["PASS"]}・看 {g["WARN"]}・沒過 {g["FAIL"]}</span>' for k, g in sorted(e['gates'].items()))
        body = [f'<div class="gates">{gates}</div>']
        if e.get('causes'):
            body.append('<h4>為什麼沒過、是哪幾張圖（診斷，先修的排前面）</h4>')
            for c in e['causes']:
                body.append('<div class="cause"><p><b>' + html.escape(c['item']) + '</b>　' + html.escape(c['cause'])
                            + f'<br><span class="who">原因在{html.escape(c["where"])}，歸{html.escape(c["owner"])}，信心{html.escape(c["confidence"])}</span></p>'
                            + ('<p><b>有問題的圖：</b>' + '、'.join(f'<span class="mono">{html.escape(n)}</span>' for n in c['photos']) + '</p>' if c['photos'] else '')
                            + (f'<p><b>要做的：</b>{html.escape(c["action"])}</p>' if c['action'] else '') + '</div>')
        elif failed:
            body.append('<p class="warn">沒有診斷指出是哪一張照片（補記的版本，或診斷沒有對應的規則）。</p>')
        if e.get('redo'):
            body.append('<p><b>修圖單要重畫的：</b>' + '、'.join(f'<span class="mono">{html.escape(n)}</span>' for n in e['redo']) + '</p>')
        if e.get('pics'):
            used.update(p['photo'] for p in e['pics'].values() if p.get('photo'))
            body.append('<div class="pics">' + ''.join(
                f'<div class="pic bad"><figure><img data-i="{html.escape(p["photo"])}" alt=""><figcaption>這一版的</figcaption></figure>'
                f'<div class="mono">{html.escape(n)}</div></div>' for n, p in sorted(e['pics'].items()) if p.get('photo')) + '</div>')
        if e['fail']:
            body.append('<h4>沒過的項目</h4><ul>' + ''.join(f'<li>{html.escape(x)}</li>' for x in e['fail']) + '</ul>')
        title = '跑 run_all'
    else:
        verdict, cls = {'ESCALATE': '發 issue 給 Claude', 'WAITING': '等', 'CODE': '程式的問題，開 PR', 'UPDATE': '更新程式', 'STOP': '停下來等 Claude 看', 'REVIEW': '等 Claude 複核正面照',
                        'RUN': '開始跑', 'DRAW': '準備照片', 'DONE': '交付'}.get(e['state'], e['state']), 'fail' if e['state'] == 'STOP' else 'note'
        body = []; title = e['state']
    go = f'<p class="go"><b>決定：</b>{html.escape(e.get("state") or "")}　{html.escape(e.get("why") or "")}</p>' if e.get('why') else ''
    for t in e.get('then', []):
        go += f'<p class="go"><b>之後（{t["at"][5:16].replace("T", " ")}）：</b>{html.escape(t["state"])}　{html.escape(t["why"])}</p>'
    if nxt:
        go += f'<p class="next">接著到　<a href="#e{nxt["i"]}">{html.escape(nxt["label"])}</a></p>'
    return (f'<section class="card {cls}" id="e{i}"><header><span class="no">{i + 1}</span><h3>{title}</h3>'
            f'<span class="ver mono">{v}</span><span class="verdict {cls}">{verdict}</span>'
            f'<time>{html.escape(when(e))}</time></header>{"".join(body)}{go}</section>')


CSS = '''
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d1d1b;--mute:#6b6a65;--line:#dcdad2;--pass:#1f7a4d;--passbg:#e3f3ea;--fail:#b3261e;--failbg:#fbe6e3;
--todo:#8a5a00;--todobg:#fbf0d6;--acc:#2f5fd0;--accbg:#e6ecfb}
@media(prefers-color-scheme:dark){:root{--bg:#161614;--card:#21211e;--ink:#eceae3;--mute:#a09e96;--line:#3a3934;--pass:#6fcf97;--passbg:#1d3528;
--fail:#ff8a80;--failbg:#40201d;--todo:#f0c060;--todobg:#3a2f14;--acc:#8fb0ff;--accbg:#1e2944}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 -apple-system,"PingFang TC","Noto Sans TC","Microsoft JhengHei",sans-serif}
main{max-width:1220px;margin:0 auto;padding:28px 20px 80px}h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:34px 0 10px}
h3{font-size:16px;margin:0}h4{font-size:13px;margin:14px 0 6px;color:var(--mute);font-weight:600}
.sub{color:var(--mute);margin:0 0 18px}.mono{font-family:ui-monospace,Menlo,monospace;font-size:12.5px}
.tiles{display:flex;gap:10px;flex-wrap:wrap}.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 16px;min-width:130px}
.tile b{display:block;font-size:22px;line-height:1.25}.tile span{color:var(--mute);font-size:12.5px}
.box{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;overflow-x:auto}
svg{width:100%;min-width:900px;height:auto;display:block}
svg .n rect{fill:var(--card);stroke:var(--ink);stroke-width:1.4}svg .n.never rect{stroke:var(--line);stroke-dasharray:4 3}
svg .n.never text{fill:var(--mute)}svg .n.bad rect{stroke:var(--fail)}svg .n.stop rect{stroke:var(--fail);stroke-width:2.4}svg .n.here rect{fill:var(--accbg);stroke:var(--acc);stroke-width:3}
svg .nt{font-weight:700;font-size:15px;fill:var(--ink)}svg .ns{font-size:11px;fill:var(--mute)}svg .nc{font-size:10.5px;fill:var(--mute)}
svg .e{fill:none;stroke-width:1.8}svg .e.fwd{stroke:var(--pass)}svg .e.back{stroke:var(--fail)}svg .e.side{stroke:var(--todo)}svg .e.skip{stroke-dasharray:6 4}
svg .ec{font-size:12px;font-weight:700;fill:var(--pass)}svg .ec.bk{fill:var(--fail)}svg .ec.sd{fill:var(--todo)}svg .grp{font-size:12.5px;fill:var(--mute)}
svg .brace{stroke:var(--line);stroke-width:2;fill:none}
.legend{display:flex;gap:18px;flex-wrap:wrap;color:var(--mute);font-size:12.5px;margin-top:8px}.legend i{display:inline-block;width:22px;height:0;border-top:2.5px solid;vertical-align:middle;margin-right:6px}
.path{display:flex;flex-wrap:wrap;gap:4px 2px;align-items:center}.path a{text-decoration:none;border:1px solid var(--line);border-radius:7px;padding:1px 8px;color:var(--ink);background:var(--card);font-weight:600;font-size:13.5px}
.path a.bad{background:var(--failbg);border-color:var(--fail);color:var(--fail)}.path a.ok{border-color:var(--pass)}.path a.thru{opacity:.55;font-weight:400}
.path a.side{background:var(--todobg);border-color:var(--todo);color:var(--todo)}.path .ar{color:var(--mute)}.path .v{color:var(--mute);font-size:11.5px;margin:0 4px 0 10px}
.card{background:var(--card);border:1px solid var(--line);border-left:5px solid var(--line);border-radius:10px;padding:14px 16px;margin:12px 0;scroll-margin-top:12px}
.card.pass{border-left-color:var(--pass)}.card.fail{border-left-color:var(--fail)}.card.todo{border-left-color:var(--todo)}
.card header{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.card time{margin-left:auto;color:var(--mute);font-size:12.5px}
.no{background:var(--ink);color:var(--card);border-radius:50%;width:26px;height:26px;display:inline-flex;align-items:center;justify-content:center;font-size:12.5px;font-weight:700}
.verdict,.lv,.gate{border-radius:6px;padding:1px 8px;font-size:12.5px;font-weight:600}.pass.verdict,.lv.pass,.gate.pass{background:var(--passbg);color:var(--pass)}
.fail.verdict,.lv.fail,.gate.fail{background:var(--failbg);color:var(--fail)}.todo.verdict,.lv.warn{background:var(--todobg);color:var(--todo)}
.note.verdict{background:var(--accbg);color:var(--acc)}.gates{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
table{border-collapse:collapse;width:100%;font-size:13.5px}th,td{text-align:left;padding:4px 10px;border-bottom:1px solid var(--line)}th{color:var(--mute);font-weight:600;font-size:12px}
.r{text-align:right;font-variant-numeric:tabular-nums}tr.fail td{background:var(--failbg)}
.pics{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}.pic{border:1px solid var(--line);border-radius:8px;padding:6px;text-align:center}.pic.bad{border-color:var(--fail);border-width:2px}
.pair{display:flex;gap:4px}figure{margin:0}figure img{height:180px;display:block;border-radius:4px;background:#fff;cursor:zoom-in}figcaption{font-size:11px;color:var(--mute)}
.notes{margin:0;padding-left:18px}.notes li{margin:3px 0}.backs td{vertical-align:top}.backs ul{margin:0;padding-left:18px}.minis{display:flex;gap:6px;flex-wrap:wrap}.mini{text-align:center;font-size:11px}
.mini img{height:92px;display:block;margin:0 auto;border:2px solid var(--fail);border-radius:4px;background:#fff;cursor:zoom-in}
.cause{border-left:3px solid var(--fail);padding:2px 0 2px 12px;margin:8px 0}.cause p{margin:4px 0}.who{color:var(--mute);font-size:12.5px}
.go{margin:12px 0 0;color:var(--ink)}.next{margin:4px 0 0;color:var(--mute);font-size:13px}.warn{color:var(--todo)}details{margin-top:8px}summary{cursor:pointer;color:var(--mute);font-size:13px}
a{color:var(--acc)}#zoom{position:fixed;inset:0;background:rgba(0,0,0,.82);display:none;align-items:center;justify-content:center;cursor:zoom-out}#zoom img{max-width:96vw;max-height:96vh;background:#fff}
'''

JS = '''
document.querySelectorAll('img[data-i]').forEach(function(im){im.src='data:image/jpeg;base64,'+PICS[im.dataset.i];
im.addEventListener('click',function(){var z=document.getElementById('zoom');z.firstChild.src=im.src;z.style.display='flex';});});
document.getElementById('zoom').addEventListener('click',function(){this.style.display='none';});
'''


def this_set(trace):
    """(the part of the trace that is about the photos the avatar has now, how many entries came before it). All 33
    drawn again is another set of photos: what the sets before it went through is not this one's road. The person,
    2026-12-04, on Gemini avatar_001's page (313 entries, 124 versions, 1343 thumbnails, 3.7 MB, the first 266 entries
    about photos that no longer exist): 「這個弄太複雜了，包含太多之前」. The whole record stays in trace.json"""
    starts, seen = [0], set()
    for i, e in enumerate(trace):
        v = e.get('version')
        if e.get('kind') == 'note' and str(e.get('why') or '').startswith(FRESH):
            starts.append(i)
        elif e.get('kind') == 'draw' and e.get('stage') == 1 and e.get('have') == [] and v and v not in seen and seen:
            # a version that begins at the front photo with no photo in it: nothing was copied into it. ChatGPT
            # avatar_001's v116 has no note of its own (the answer that began it was the same as the one before and
            # was counted, not added). A version that goes back to the front photo after a failed run has its photos
            starts.append(i)
        if v:
            seen.add(v)
    return trace[starts[-1]:], starts[-1]


def page(ws, trace):
    trace, before = this_set(trace)
    vs = visits(trace)
    ws = os.path.abspath(ws)
    agent, avatar = os.path.basename(os.path.dirname(ws)), os.path.basename(ws)
    first_visit = {}
    for k, v in enumerate(vs):
        first_visit.setdefault(v['i'], k)
    def next_of(i):
        later = [v for v in vs if v['i'] > i]
        return later[0] if later else None
    used = set()
    cards = [card(i, e, next_of(i), used) for i, e in enumerate(trace)]
    back_list = back_table(go_backs(trace, vs), used)
    notes = flags(trace); noted = {i for i, _ in notes}
    note_list = ('<ul class="notes">' + ''.join(f'<li><a href="#e{i}">第 {i + 1} 站</a>　{html.escape(t)}</li>' for i, t in notes) + '</ul>'
                 if notes else '<p class="sub">沒有：沒有跳過的階段、沒有重複問同一個答案、沒有放行的照片、沒有停下來。</p>')
    chips = []; ver = None
    for k, v in enumerate(vs):
        e = trace[v['i']]
        if e.get('version') != ver:
            ver = e.get('version'); chips.append(f'<span class="v">v{ver:03d}</span>' if ver else '')
        elif k:
            chips.append('<span class="ar">→</span>')
        cls = 'side' if v['node'] == CLAUDE else 'bad' if v['node'] == STOP else 'thru' if v.get('through') and v['ok'] else \
            'ok' if v['ok'] else 'bad' if v['ok'] is False else ''
        mark = ' ✓' if v['ok'] else ' ✗' if v['ok'] is False else ''
        mark += ' ⚠' if v['i'] in noted and k == first_visit[v['i']] else ''
        chips.append(f'<a class="{cls}" href="#e{v["i"]}">{html.escape(v["label"])}{mark}</a>')
    runs = [e for e in trace if e['kind'] == 'run']
    backs = sum(c for (a, b), c in edges(vs).items() if a not in SIDE and b not in SIDE and
                [n for n in ('s1', 's2', 's3', 's4', 's5', 's6', 's7', 'g1', 'g2', 'g3', 'g4', DONE)].index(b) <
                [n for n in ('s1', 's2', 's3', 's4', 's5', 's6', 's7', 'g1', 'g2', 'g3', 'g4', DONE)].index(a))
    here = vs[-1]['label'] if vs else '還沒開始'
    here = {'交付': '交付', 'Claude': '等 Claude', '停': '停，等 Claude 看', '還沒開始': '還沒開始'}.get(here, '階段 ' + here)
    vers = sorted({e['version'] for e in trace if e.get('version')})
    tiles = [(here, '現在在'), (len(vers), '個版本'), (len(runs), '次跑完 run_all'), (backs, '次退回前面'),
             (sum(len(e['redo']) for e in trace if e['kind'] == 'draw'), '張次被叫回去重畫')]
    pics = {}
    for f in sorted(used):
        try:
            pics[f] = base64.b64encode(open(os.path.join(ws, THUMBS, f), 'rb').read()).decode()
        except OSError:
            pics[f] = ''
    note = ('<p class="sub">前面幾筆是補記的：這個 avatar 在開始記錄之前就跑過，只補得回每一版跑完的結果，分段畫的過程補不回來。</p>'
            if any(e.get('backfilled') for e in trace) else '')
    return ('<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(agent)}/{html.escape(avatar)} 走過的路</title><style>{CSS}</style></head><body><main>'
            f'<h1>{html.escape(agent)} / {html.escape(avatar)}　走過的路</h1>'
            f'<p class="sub">每問一次「下一步做什麼」記一筆。更新於 {now()[:16].replace("T", " ")}，共 {len(trace)} 筆。</p>'
            + (f'<p class="sub">只畫現在這一組照片走過的路（從 v{vers[0]:03d} 整組重畫開始）。之前的 {before} 筆是已經換掉的照片，'
               f'不畫在這一頁；完整的記錄在 {TRACE}。</p>' if before and vers else '') +
            '<div class="tiles">' + ''.join(f'<div class="tile"><b>{html.escape(str(a))}</b><span>{b}</span></div>' for a, b in tiles) + '</div>'
            '<h2>狀態圖</h2><div class="box">' + diagram(vs) +
            '<div class="legend"><span><i style="color:var(--pass)"></i>往前（過了）</span><span><i style="color:var(--fail)"></i>退回前面（沒過）</span>'
            '<span><i style="color:var(--todo)"></i>交給 Claude／回來</span><span><i style="color:var(--pass);border-top-style:dashed"></i>跳過中間幾段（照片本來就有，或一起放進來的：看「要注意的」）</span><span>箭頭上的數字：走過幾次。藍底：現在在這裡。虛線框：還沒到過。</span></div></div>'
            '<h2>走過的順序</h2>' + note + '<div class="box"><div class="path">' + ''.join(chips) + '</div>'
            '<div class="legend"><span>✓ 過　✗ 沒過（階段 1.x：有照片沒照著線，重畫）　⚠ 要注意，見下面　沒有記號：到了這一段，要畫　淡的：路過　點一下跳到那一站</span></div></div>'
            '<h2>要注意的</h2><div class="box">' + note_list + '</div>'
            '<h2>沒有往前的每一次：為什麼、是哪幾張圖</h2><div class="box">' + back_list + '</div>'
            '<h2>每一站</h2>' + ''.join(cards) +
            f'</main><div id="zoom"><img alt=""></div><script>var PICS={json.dumps(pics)};{JS}</script></body></html>')


def write(ws, trace=None):
    """WS/state_machine.html from WS/trace.json; returns its path"""
    if trace is None:
        trace = _load(os.path.join(ws, TRACE), None)
        if trace is None:
            trace = backfill(ws)
    p = os.path.join(ws, PAGE)
    open(p + '.tmp', 'w', encoding='utf-8').write(page(ws, trace))
    os.replace(p + '.tmp', p)
    return p


def main(argv=None):
    ap = argparse.ArgumentParser(description='把一個 avatar 走過的路畫成 state_machine.html')
    ap.add_argument('--workspace', required=True)
    a = ap.parse_args(argv)
    print(write(os.path.abspath(a.workspace)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
