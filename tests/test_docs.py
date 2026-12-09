"""The documents follow the program (the person, 2026-12-09: 「要把程式跟文件一起」): every file, command, option, constant, link
and heading that a document names is there. A change of the program that leaves a document behind fails here"""
import glob, os, re, subprocess, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [os.path.join(ROOT, 'body3d')]
FILES = [f for f in subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True).stdout.split('\n') if f] or [os.path.relpath(f, ROOT) for f in glob.glob(os.path.join(ROOT, '**', '*'), recursive=True)]
DOCS = [f for f in FILES if f.endswith('.md') and f != 'CHANGELOG.md']          # the changelog is a record: what it names may be gone
HERE = {os.path.basename(f) for f in FILES}
TEXT = {f: open(os.path.join(ROOT, f), encoding='utf-8').read() for f in FILES if f.endswith(('.md', '.py', '.js', '.html')) and os.path.exists(os.path.join(ROOT, f))}
PLAIN = {f: re.sub(r'^```.*?^```', '', TEXT[f], flags=re.S | re.M) for f in DOCS}
LOCAL = {'lock_sync.py', 'carve_demo.py', 'face_demo.py', 'insert_figs.py', 'paper_examples.py', 'paper_guides.py'}      # on Claude's own machine; the documents say so
OURS = re.compile(r'(?<![\w/.-])(?:[\w.-]+/)*([a-z][\w-]*\.py)\b')
SOURCE = '\n'.join(t for f, t in TEXT.items() if f.endswith(('.py', '.js')))


def slug(heading):
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', re.sub(r'[`*]', '', heading)).strip().lower()
    return re.sub(r'[^\w\- ]', '', s).replace(' ', '-')


def anchors(f):
    out = set(re.findall(r'(?:id|name)="([^"]+)"', TEXT[f])) | set(re.findall(r'\{:\s*#([\w-]+)', TEXT[f])) | set(re.findall(r'\{#([\w-]+)\}', TEXT[f]))
    for h in re.findall(r'^#{1,6}\s+(.+?)\s*#*$', PLAIN[f], flags=re.M):
        s = slug(re.sub(r'\{[:#].*?\}', '', h)); out.add(s if s not in out else s + '-1')
    return out


def test_every_link_leads_somewhere():
    bad = []
    for f in DOCS:
        for to in re.findall(r'\]\(([^)\s]+)\)', re.sub(r'`[^`\n]*`', '', PLAIN[f])):
            if re.match(r'\w+:|\{\{', to): continue
            path, _, at = to.partition('#'); g = os.path.normpath(os.path.join(os.path.dirname(f), path)) if path else f
            if g.endswith('.html') and g[:-5] + '.md' in FILES: g = g[:-5] + '.md'
            if not os.path.exists(os.path.join(ROOT, g)): bad.append(f'{f}：{to}')
            elif at and g in PLAIN and at.lower() not in anchors(g): bad.append(f'{f}：{to}（沒有這個標題）')
    assert not bad, '\n'.join(bad)


def test_every_program_a_document_names_is_there():
    bad = sorted({f'{f}：{n}' for f in DOCS for n in OURS.findall(TEXT[f]) if n not in HERE | LOCAL})
    assert not bad, '\n'.join(bad)


def test_every_option_in_a_command_is_one_of_the_programs():
    bad = []
    for f in DOCS:
        lines = re.findall(r'`([^`\n]*\.py [^`\n]*)`', TEXT[f]) + [x for b in re.findall(r'^\s*```[^\n]*\n(.*?)^\s*```', TEXT[f], flags=re.S | re.M) for x in b.replace('\\\n', ' ').split('\n')]
        for line in lines:
            m = re.search(r'(?:[\w./~-]+/)?([a-z_]\w*\.py)\b(.*)', line)
            g = m and next((x for x in FILES if os.path.basename(x) == m[1]), None)
            if not g: continue
            for o in re.findall(r'(?<![\w-])--[a-z][\w-]*', re.split(r'[#|]| && ', m[2])[0]):
                if o not in TEXT[g] and o != '--help': bad.append(f'{f}：{m[1]} {o}')
    assert not bad, '\n'.join(sorted(set(bad)))


def test_every_constant_a_document_names_is_in_the_program():
    bad = []
    for f in DOCS:
        for mod, name in re.findall(r'`([a-z_]\w*)\.([A-Za-z_]\w*)(?:\([^`]*\))?`', TEXT[f]):
            g = next((x for x in FILES if os.path.basename(x) == mod + '.py'), None)
            if g and name not in ('py', 'js', 'json', 'md') and not re.search(rf'\b{name}\b', TEXT[g]): bad.append(f'{f}：{mod}.{name}')
        for name in re.findall(r'`([A-Z][A-Z0-9]*_[A-Z0-9_]+)`', TEXT[f]):
            if not re.search(rf'\b{name}\b', SOURCE) and name + '.md' not in HERE: bad.append(f'{f}：{name}')
    assert not bad, '\n'.join(sorted(set(bad)))


def test_the_requests_for_code_name_programs_that_are_there():
    """ai_request.STAGE_FILES sent the executors to seven programs that had been gone for weeks"""
    import ai_request
    said = ' '.join(x for pair in ai_request.STAGE_FILES.values() for x in pair)
    assert not [n for n in re.findall(r'[a-z]\w*\.py', said) if n not in HERE]


def test_the_file_list_has_every_program():
    assert not [f for f in FILES if re.fullmatch(r'body3d/\w+\.py', f) and os.path.basename(f) not in TEXT['docs/File-List.md']]


def test_the_steps_and_the_number_of_checks_are_the_programs():
    import acceptance, run_all
    n = len(run_all.STEPS); sop, flow, paper = (TEXT[f'docs/{f}.md'] for f in ('SOP', 'Workflow-and-Validation', 'papers/12-every-check'))
    assert set(re.findall(r'\[ ?\d+/(\d+)\]', sop)) == {str(n)} and f'## {n} 步重建' in flow and f'{n} 步' in TEXT['docs/index.md']
    for k, name in enumerate(run_all.STEPS, 1):
        for at in re.findall(rf'\[ ?(\d+)/\d+\] {name}$', sop, flags=re.M): assert int(at) == k, name
        assert f'`{name}`' in flow, name
    t = [acceptance.total(g) for g in range(5)]
    table = [int(r.split()[-1]) for r in re.search(r'\[12/12\] fit(.*?)可交付', sop, flags=re.S)[1].split('\n') if re.match(r'  \d ', r)]
    assert table == t
    assert f'照片檢查 {t[0]} 項、烘焙前檢查 {t[1]} 項、模型檔驗證 {t[2] + t[3]} 項、最終驗收 {t[4]} 項' in paper
    for f in ('12-flow', '12-count', '12-g234'):
        svg = open(os.path.join(ROOT, 'docs', '_includes', 'figs', f + '.html'), encoding='utf-8').read()
        assert all(f'{x} 項' in svg for x in (t[1], t[2] + t[3], t[4])), f
    assert SAFE() == set(run_all.SAFE_FROM)


def SAFE():
    """the steps the SOP says a run can be taken up at"""
    return set(re.findall(r'`(\w+)`', re.search(r'只在量過的步驟接續\*\*：(.*?)（', TEXT['docs/SOP.md'])[1]))


def test_the_videos_the_documents_count_are_the_programs():
    import release
    assert f'現在 {len(release.demo_list())} 支' in TEXT['docs/Release-Quality.md']
    for name, page, *_ in release.demo_list():
        assert page in TEXT['demo/README.md'], page


def test_the_rules_of_the_executors_are_the_programs():
    import next_step
    for f in ('docs/Agent-Runbook.md', 'AGENTS.md', 'GEMINI.md'):
        for i, rule in enumerate(next_step.MUST, 1):
            assert f'{i}. {rule}' in TEXT[f], (f, i)


def test_the_links_between_the_papers_lead_somewhere():
    """the site's own links ({{ '/papers/NN-name.html' | relative_url }}, NN-name.html): renumbering the papers once left them on the old names"""
    have = {os.path.basename(f)[:-3] for f in FILES if f.startswith('docs/papers/') and f.endswith('.md')}
    bad = sorted({f'{f}：{n}' for f in FILES if f.startswith('docs/') and f.endswith(('.md', '.html')) and f in TEXT
                  for n in re.findall(r"(?:papers/|(?<![\w/-]))(\d{2}-[a-z][a-z-]*)\.html", TEXT[f]) if n not in have})
    assert not bad, '\n'.join(bad)
