#!/usr/bin/env python3
"""token-doctor: read Claude Code transcripts (~/.claude/projects) and show where your
context tokens go -- startup cost, hook reminders, huge tool results, re-reads, and how
often you run past a context threshold. Prints a ranked list of prescriptions.
Read-only: it never edits settings, hooks or transcripts. Standard library only."""
import argparse, collections, json, os, re, sys, time
from pathlib import Path
from statistics import median

PROJECTS = Path.home() / '.claude' / 'projects'
DEMO = Path(__file__).resolve().parents[1] / 'examples' / 'demo' / 'sample.jsonl'

T = {
 'en': dict(
  title='# Token Doctor ({n} session{ns}, {h} user message{hs}, {c} model call{cs})',
  first='- First call of a session: median {a:,} tokens, max {b:,}',
  peak='- Peak context per session: median {a:,} tokens',
  total='- Total input across calls (including cache reads): {a:,} tokens; output {b:,}',
  ratio='- Conversion: about {r:.2f} characters = 1 token ({how})',
  ratio_m='measured from this batch', ratio_g='guessed from text; no request snapshot in transcripts',
  rx='## Top prescriptions', rx_none='Nothing stands out. Your setup looks lean.',
  s1='## 1. Startup cost (average per session)', s1h='| Source | ~tokens | chars |',
  tools5='Largest always-on tool schemas: ',
  s2='## 2. Reminders injected by hooks (whole batch)', s2h='| Reminder | times | ~tokens added | ~tokens re-read later |',
  s3='## 3. Biggest single tool results', s3h='| ~tokens | tool | target | session | calls after it |',
  s4='## 4. Same file read again in one session (top 12)', s4h='| File | extra reads |',
  s5='## 5. Context size vs threshold ({t:,} tokens)', s5h='| Kind | calls | avg | over threshold | sessions that crossed it |',
  main='Main sessions', sub='Subagents',
  k=dict(system='System prompt', tools='Always-on tool schemas', skills='Skill listing', instructions='Instruction files (CLAUDE.md etc.)',
         deferred='Deferred tool names (MCP etc.)', agents='Subagent listing', mcp='MCP server instructions', session_hook='SessionStart hook output',
         builtin='Built-in prompt + tools (remainder estimate)'),
  rx_startup={
   'tools': 'Always-on tool schemas cost ~{tok:,} tokens on every call. Disable MCP servers or plugins this project never uses; restricting the tool list with --tools did not shrink it in our tests.',
   'skills': 'The skill listing costs ~{tok:,} tokens per call. Shorten skill descriptions to one line and move single-project skills into that project.',
   'instructions': 'Instruction files cost ~{tok:,} tokens per call. Move how-to detail into files read on demand. Keep red lines as short bans: in our A/B test a "positive" rewrite lost compliance on small models.',
   'session_hook': 'SessionStart hooks add ~{tok:,} tokens per session. Print only what changed since last time.',
   'mcp': 'MCP server instructions cost ~{tok:,} tokens per call. Remove servers you do not use here.',
   'agents': 'The subagent listing costs ~{tok:,} tokens per call. Delete agent definitions nobody calls.',
  },
  rx_inject='Hook reminder "{k}" was injected {n} times (~{tok:,} tokens), then re-read ~{rr:,} tokens. Inject it only when it changes, or once per session.',
  rx_big='One {tool} result was ~{tok:,} tokens and stayed in context for {left} more calls (~{rr:,} re-read). Cap output (head, --limit, line ranges) or send broad searches to a subagent.',
  rx_reread='{f} was read {n} extra times in one batch. Read the needed line range once, or note the fact where the agent will see it.',
  rx_thresh='{pct:.0%} of main-session calls ran above {t:,} tokens. Compact earlier, or write a short handoff file and start a fresh session for the next stage.',
  rx_sub='{pct:.0%} of subagent calls ran above {t:,} tokens. Give subagents a narrower brief and a clear stopping point.',
  none='No transcripts found in {d}. Use --dir or --all.',
 ),
 'zh': dict(
  title='# Token 醫生診斷（{n} 個視窗，{h} 句人話、{c} 次模型呼叫）',
  first='- 開窗第一次呼叫：中位數 {a:,} token，最大 {b:,}',
  peak='- 視窗最高脈絡：中位數 {a:,} token',
  total='- 全部呼叫累計讀入 {a:,} token（含快取讀取），輸出 {b:,}',
  ratio='- 換算：約 {r:.2f} 字元 = 1 token（{how}）',
  ratio_m='由本批開窗實測回推', ratio_g='對話紀錄沒有請求快照，依文字推估',
  rx='## 處方（依浪費量排序）', rx_none='沒有明顯浪費，設定很精簡。',
  s1='## 一、開窗固定成本（每個視窗平均）', s1h='| 來源 | 約 token | 字元 |',
  tools5='常駐工具說明最大五個：',
  s2='## 二、每輪自動補的提醒（本批合計）', s2h='| 提醒 | 次數 | 佔脈絡 token | 之後被重讀 token |',
  s3='## 三、一次回傳最大的工具結果', s3h='| 約 token | 工具 | 對象 | 視窗 | 之後被重讀次數 |',
  s4='## 四、同一視窗重複讀同一檔（多讀次數，前 12）', s4h='| 檔案 | 多讀次數 |',
  s5='## 五、脈絡大小與門檻（{t:,} token）', s5h='| 類別 | 呼叫次數 | 平均 | 超過門檻 | 曾破門檻的視窗 |',
  main='對話視窗', sub='子代理',
  k=dict(system='系統提示', tools='常駐工具說明', skills='技能清單', instructions='規矩檔（CLAUDE.md 等）',
         deferred='延後載入工具名單（MCP 等）', agents='子代理清單', mcp='MCP 使用說明', session_hook='開窗自動提醒（SessionStart）',
         builtin='內建提示與工具（以差額推估）'),
  rx_startup={
   'tools': '常駐工具說明每次呼叫約 {tok:,} token。關掉本專案用不到的 MCP 或外掛；實測用 --tools 限縮工具反而變大。',
   'skills': '技能清單每次呼叫約 {tok:,} token。技能說明縮成一行，只有單一專案用的技能搬進該專案。',
   'instructions': '規矩檔每次呼叫約 {tok:,} token。做法細節搬到用到才讀的檔；紅線保留短禁令（實測改成正面講法，小模型遵守率下降）。',
   'session_hook': '開窗提醒每個視窗約 {tok:,} token。只印跟上次不同的部分。',
   'mcp': 'MCP 使用說明每次呼叫約 {tok:,} token。移除這裡用不到的伺服器。',
   'agents': '子代理清單每次呼叫約 {tok:,} token。刪掉沒人叫的代理定義。',
  },
  rx_inject='提醒「{k}」補了 {n} 次（約 {tok:,} token），之後被重讀約 {rr:,} token。改成有變才補，或同視窗只補一次。',
  rx_big='一次 {tool} 回傳約 {tok:,} token，之後又留在脈絡 {left} 次呼叫（重讀約 {rr:,}）。限制輸出（head、--limit、行號範圍），大範圍搜尋交子代理。',
  rx_reread='{f} 在本批多讀了 {n} 次。只讀需要的行號範圍一次，或把結論記在 AI 看得到的地方。',
  rx_thresh='對話視窗有 {pct:.0%} 的呼叫超過 {t:,} token。早點壓縮，或寫一份短交接檔、開新視窗接下一段。',
  rx_sub='子代理有 {pct:.0%} 的呼叫超過 {t:,} token。派工範圍寫窄、講清楚做到哪就停。',
  none='{d} 找不到對話紀錄；用 --dir 或 --all。',
 )}

def L(v): return len(v) if isinstance(v, str) else len(json.dumps(v, ensure_ascii=False))

def text_of(c):
    if isinstance(c, str): return c
    if isinstance(c, list): return ''.join(text_of(x) for x in c)
    if isinstance(c, dict): return text_of(c.get('text') or c.get('content') or '')
    return ''

def label(t):
    t = re.sub(r'^<system-reminder>\s*', '', t.strip())
    t = re.sub(r'^([A-Za-z.]+ hook [a-z ]+|[A-Za-z]+ hook additional context):\s*', '', t)
    m = re.match(r'(【[^】]{1,20}】|〈[^〉]{1,12}〉|\[[^\]]{1,30}\])', t)
    return m.group(1) if m else t.splitlines()[0][:30] if t else '?'

def usage_total(u):
    return u.get('input_tokens', 0) + u.get('cache_creation_input_tokens', 0) + u.get('cache_read_input_tokens', 0)

def records(path):
    with path.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                yield row

def scan(p):
    s = dict(file=p.name, calls=0, human=0, first=0, peak=0, read=0, out=0, startup={}, tools={}, ctx=[],
             inject=collections.Counter(), inject_n=collections.Counter(), inject_reread=collections.Counter(),
             results=[], reads=collections.Counter(), ratio=None, sample='')
    uses, pending, seen = {}, [], set()
    first_blob = None
    put = lambda k, v: s['startup'].setdefault(k, v)
    for d in records(p):
        t = d.get('type'); msg = d.get('message') if isinstance(d.get('message'), dict) else {}
        if t == 'assistant':
            u = msg.get('usage'); mid = msg.get('id')
            if isinstance(u, dict) and u and (not mid or mid not in seen):
                if mid: seen.add(mid)
                tot = usage_total(u)
                if not s['calls']: s['first'] = tot
                s['calls'] += 1; s['peak'] = max(s['peak'], tot); s['read'] += tot; s['ctx'].append(tot)
                s['out'] += u.get('output_tokens', 0)
            for b in msg.get('content') or []:
                if isinstance(b, dict) and b.get('type') == 'tool_use':
                    i = b.get('input') or {}
                    key = i.get('file_path') or i.get('command') or i.get('pattern') or i.get('query') or i.get('url') or ''
                    uses[b.get('id')] = (b.get('name'), str(key)[:90])
                    if b.get('name') == 'Read' and i.get('file_path'): s['reads'][i['file_path']] += 1
                    if b.get('name') == 'Bash':
                        for f in re.findall(r'(?:\bcat|sed -n \S+|\bhead(?: -n? ?\d+)?|\btail(?: -n? ?\d+)?)\s+(~?/[^\s;|&>]+)', i.get('command', '')):
                            s['reads'][f.replace('~', str(Path.home()), 1)] += 1
        elif t == 'user':
            c = msg.get('content')
            if isinstance(c, str) and not d.get('isMeta'): s['human'] += 1
            elif isinstance(c, list):
                kinds = {b.get('type') for b in c if isinstance(b, dict)}
                if 'text' in kinds and 'tool_result' not in kinds and not d.get('isMeta'): s['human'] += 1
                for b in c:
                    if isinstance(b, dict) and b.get('type') == 'tool_result':
                        n, k = uses.get(b.get('tool_use_id'), ('?', ''))
                        s['results'].append((L(text_of(b.get('content'))), n, k, s['calls']))
        elif t == 'attachment':
            a = d.get('attachment') or {}; at = a.get('type')
            if at in ('hook_additional_context', 'hook_success', 'hook_system_message', 'hook_blocking_error'):
                body = text_of(a.get('content')) or text_of(a.get('blockingError'))
                if not body.strip(): continue
                if len(s['sample']) < 4000: s['sample'] += body[:800]
                ev = a.get('hookEvent') or a.get('hookName', '?')
                if ev == 'SessionStart': s['startup']['session_hook'] = s['startup'].get('session_hook', 0) + L(body)
                else:
                    k = f'{ev} | {label(body)}'
                    s['inject'][k] += L(body); s['inject_n'][k] += 1; pending.append((k, L(body), s['calls']))
            elif at == 'skill_listing': put('skills', L(a.get('content')))
            elif at == 'instructions':
                put('instructions', L(a.get('files')))
                if len(s['sample']) < 4000: s['sample'] += text_of(a.get('files'))[:2000]
            elif at == 'deferred_tools_delta': put('deferred', L(a.get('addedLines')))
            elif at == 'agent_listing_delta': put('agents', L(a.get('addedLines')))
            elif at == 'mcp_instructions_delta': put('mcp', L(a.get('addedBlocks')))
        elif t == 'api-request-shape' and 'system' not in s['startup']:
            sh = d.get('shape') or {}
            s['startup']['system'] = L(sh.get('system', [])); s['startup']['tools'] = L(sh.get('tools', []))
            s['tools'] = {x.get('name'): L(x) for x in sh.get('tools', []) if isinstance(x, dict)}
        elif t == 'api-request-blob' and first_blob is None:
            first_blob = L(msg.get('content'))
    # every reminder stays in context and is re-read by each later call
    for k, size, at in pending: s['inject_reread'][k] += size * max(s['calls'] - at, 0)
    base = s['startup'].get('system', 0) + s['startup'].get('tools', 0) + (first_blob or 0)
    if s['first'] and base and 'system' in s['startup']: s['ratio'] = base / s['first']
    return s

def scan_ctx(p):
    seen, vals = set(), []
    for d in records(p):
        m = d.get('message') if isinstance(d.get('message'), dict) else {}
        u = m.get('usage')
        mid = m.get('id')
        if d.get('type') == 'assistant' and isinstance(u, dict) and u and (not mid or mid not in seen):
            if mid: seen.add(mid)
            vals.append(usage_total(u))
    return vals

def guess_ratio(sample):
    if not sample: return 3.0
    cjk = sum(1 for ch in sample if '⺀' <= ch <= '鿿' or '가' <= ch <= '힯') / len(sample)
    return 1 / (cjk / 1.3 + (1 - cjk) / 4.0)

def default_dir():
    d = PROJECTS / re.sub(r'[^A-Za-z0-9]', '-', os.getcwd())
    return d if d.is_dir() else None

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dir', help='transcript folder (default: the one for the current directory)')
    ap.add_argument('--demo', action='store_true', help='use only the bundled synthetic transcript')
    ap.add_argument('--all', action='store_true', help='scan every project under ~/.claude/projects')
    ap.add_argument('--last', type=int, default=40, help='newest N sessions (default 40)')
    ap.add_argument('--days', type=float, help='only sessions touched in the last N days')
    ap.add_argument('--threshold', type=int, default=150000, help='context size to flag (default 150000)')
    ap.add_argument('--min-calls', type=int, default=3)
    ap.add_argument('--lang', choices=['en', 'zh'], default=os.environ.get('TOKEN_DOCTOR_LANG', 'en'))
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv); M = T[a.lang]
    if a.last < 1 or a.min_calls < 0:
        ap.error('--last must be positive and --min-calls must be non-negative')
    if a.demo:
        if a.dir is not None or a.all or a.days is not None:
            ap.error('--demo uses a fixed sample and cannot be combined with --dir, --all or --days')
        dirs, files = [DEMO.parent], [DEMO]
    else:
        dirs = [Path(a.dir).expanduser()] if a.dir else sorted(p for p in PROJECTS.glob('*') if p.is_dir()) if a.all else [default_dir()]
        dirs = [d for d in dirs if d and d.is_dir()]
        if not dirs: sys.exit(M['none'].format(d=a.dir or PROJECTS))
        cut = time.time() - a.days * 86400 if a.days else 0
        files = sorted((f for d in dirs for f in d.glob('*.jsonl') if f.stat().st_mtime >= cut),
                       key=os.path.getmtime, reverse=True)
    ss, sub = [], []
    for file in files:
        session = scan(file)
        if session['calls'] < a.min_calls:
            continue
        ss.append(session)
        for child in (file.parent / file.stem / 'subagents').glob('*.jsonl'):
            values = scan_ctx(child)
            if values:
                sub.append(values)
        if len(ss) == a.last:
            break
    if not ss: sys.exit(M['none'].format(d=', '.join(map(str, dirs))))
    ratios = [s['ratio'] for s in ss if s['ratio']]
    R, measured = (median(ratios), True) if ratios else (guess_ratio(''.join(s['sample'] for s in ss[:5])), False)
    tk = lambda chars: int(chars / R)
    n = len(ss); calls = sum(s['calls'] for s in ss); human = sum(s['human'] for s in ss)
    st, tools, inj, injn, rer, reread = (collections.Counter() for _ in range(6)); big = []
    for s in ss:
        st.update(s['startup']); tools.update(s['tools'])
        inj.update(s['inject']); injn.update(s['inject_n']); rer.update(s['inject_reread'])
        big += [(sz, nm, k, s['file'][:8], s['calls'] - at) for sz, nm, k, at in s['results']]
        for f, c in s['reads'].items():
            if c >= 2: reread[f] += c - 1
    if not measured:
        known = sum(tk(v / n) for v in st.values())
        rest = median(s['first'] for s in ss) - known
        if rest > 0: st['builtin'] = int(rest * R * n)
    mainctx = [v for s in ss for v in s['ctx']]; subctx = [v for vs in sub for v in vs]
    over = lambda xs: sum(x > a.threshold for x in xs) / len(xs) if xs else 0
    avg_calls = calls / n
    # prescriptions, scored by estimated tokens re-read
    rx = []
    for k, v in st.items():
        if k in M['rx_startup'] and tk(v / n) >= 1000:
            per = tk(v / n); rx.append((per * (avg_calls if k != 'session_hook' else 1) * n, M['rx_startup'][k].format(tok=per)))
    for k, v in rer.items():
        if injn[k] >= 3 and tk(v) >= 20000:
            rx.append((tk(v), M['rx_inject'].format(k=k, n=injn[k], tok=tk(inj[k]), rr=tk(v))))
    for sz, nm, k, f, left in sorted(big, reverse=True)[:3]:
        if tk(sz) >= 10000: rx.append((tk(sz) * left, M['rx_big'].format(tool=nm, tok=tk(sz), left=left, rr=tk(sz) * left)))
    for f, c in reread.most_common(2):
        if c >= 5: rx.append((c * 2000, M['rx_reread'].format(f=f.replace(str(Path.home()), '~'), n=c)))
    if over(mainctx) >= 0.2: rx.append((10 ** 12, M['rx_thresh'].format(pct=over(mainctx), t=a.threshold)))
    if over(subctx) >= 0.2: rx.append((10 ** 11, M['rx_sub'].format(pct=over(subctx), t=a.threshold)))
    rx.sort(key=lambda x: -x[0])
    if a.json:
        summary = dict(sessions=n, calls=calls, chars_per_token=round(R, 2), startup={k: tk(v / n) for k, v in st.items()},
              first_median=median(s['first'] for s in ss), peak_median=median(s['peak'] for s in ss),
              reminders_per_session={k: tk(v / n) for k, v in rer.most_common(10)},
              prescriptions=[t for _, t in rx], over_threshold=dict(main=over(mainctx), subagents=over(subctx), threshold=a.threshold))
        if a.demo:
            summary['source'] = 'synthetic-demo'
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        return
    P = print
    if a.demo:
        P('示範資料（合成對話）\n' if a.lang == 'zh' else 'Demo data (synthetic transcript)\n')
    P(M['title'].format(n=n, ns='' if n == 1 else 's', h=human, hs='' if human == 1 else 's',
                        c=calls, cs='' if calls == 1 else 's') + '\n')
    P(M['first'].format(a=median(s['first'] for s in ss), b=max(s['first'] for s in ss)))
    P(M['peak'].format(a=median(s['peak'] for s in ss)))
    P(M['total'].format(a=sum(s['read'] for s in ss), b=sum(s['out'] for s in ss)))
    P(M['ratio'].format(r=R, how=M['ratio_m'] if measured else M['ratio_g']) + '\n')
    P(M['rx'] + '\n')
    P('\n'.join(f'{i}. {t}' for i, (_, t) in enumerate(rx[:5], 1)) if rx else M['rx_none'])
    P('\n' + M['s1'] + '\n\n' + M['s1h'] + '\n| --- | ---: | ---: |')
    for k, v in st.most_common(): P(f"| {M['k'].get(k, k)} | {tk(v / n):,} | {int(v / n):,} |")
    if tools: P('\n' + M['tools5'] + ', '.join(f'{k} {tk(v / n):,}' for k, v in tools.most_common(5)))
    P('\n' + M['s2'] + '\n\n' + M['s2h'] + '\n| --- | ---: | ---: | ---: |')
    for k, v in rer.most_common(15): P(f"| {k.replace('|', '/')} | {injn[k]} | {tk(inj[k]):,} | {tk(v):,} |")
    P('\n' + M['s3'] + '\n\n' + M['s3h'] + '\n| ---: | --- | --- | --- | ---: |')
    for sz, nm, k, f, left in [b for b in sorted(big, reverse=True) if tk(b[0]) >= 1000][:12]:
        P(f"| {tk(sz):,} | {nm} | {k.replace('|', '/').replace(chr(10), ' ')[:60]} | {f} | {left} |")
    P('\n' + M['s4'] + '\n\n' + M['s4h'] + '\n| --- | ---: |')
    for f, c in reread.most_common(12): P(f"| {f.replace(str(Path.home()), '~')} | {c} |")
    P('\n' + M['s5'].format(t=a.threshold) + '\n\n' + M['s5h'] + '\n| --- | ---: | ---: | ---: | ---: |')
    for name, xs, peaks in ((M['main'], mainctx, [s['peak'] for s in ss]), (M['sub'], subctx, [max(v) for v in sub])):
        if xs: P(f'| {name} | {len(xs)} | {sum(xs) // len(xs):,} | {over(xs):.0%} | {sum(p > a.threshold for p in peaks)}/{len(peaks)} |')

if __name__ == '__main__': main()
