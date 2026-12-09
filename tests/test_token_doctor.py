"""Run: python3 -m unittest discover tests   (builds a synthetic transcript; no real data)"""
import io, json, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import token_doctor as td

def make_session(folder, name='s1', calls=12, ctx_start=40000, ctx_step=20000):
    rows = [{'type': 'api-request-shape', 'shape': {'system': ['x' * 30000], 'tools': [{'name': 'Bash', 'd': 'y' * 40000}, {'name': 'Read', 'd': 'z' * 8000}]}},
            {'type': 'attachment', 'attachment': {'type': 'skill_listing', 'content': 's' * 12000}},
            {'type': 'attachment', 'attachment': {'type': 'instructions', 'files': [{'content': 'rule ' * 3000}]}},
            {'type': 'user', 'message': {'content': 'please check the build'}}]
    for i in range(calls):
        rows.append({'type': 'attachment', 'attachment': {'type': 'hook_additional_context', 'hookEvent': 'UserPromptSubmit',
                     'content': '[project reminder] remember the deploy checklist ' + 'r' * 3000}})
        usage = {'input_tokens': 10, 'cache_creation_input_tokens': 0, 'cache_read_input_tokens': ctx_start + i * ctx_step, 'output_tokens': 50}
        tid = f't{i}'
        msg = {'id': f'm{i}', 'usage': usage, 'content': [{'type': 'tool_use', 'id': tid, 'name': 'Read', 'input': {'file_path': '/repo/README.md'}}]}
        rows.append({'type': 'assistant', 'message': msg})
        rows.append({'type': 'assistant', 'message': dict(msg, content=[{'type': 'text', 'text': 'ok'}])})  # same call, second line
        body = 'L' * (60000 if i == 1 else 200)
        rows.append({'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': tid, 'content': body}]}})
    p = Path(folder) / f'{name}.jsonl'
    p.write_text('\n'.join(json.dumps(r) for r in rows))
    sub = Path(folder) / name / 'subagents'; sub.mkdir(parents=True)
    (sub / 'agent-1.jsonl').write_text('\n'.join(json.dumps({'type': 'assistant', 'message': {'id': f'a{i}', 'usage': {'input_tokens': 20000 * (i + 1)}}}) for i in range(10)))
    return p

def run(*args):
    buf = io.StringIO()
    with redirect_stdout(buf): td.main(list(args))
    return buf.getvalue()

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); make_session(self.d)

    def test_counts_each_call_once(self):
        s = td.scan(Path(self.d) / 's1.jsonl')
        self.assertEqual(s['calls'], 12)
        self.assertEqual(s['reads']['/repo/README.md'], 12)

    def test_report_sections_and_prescriptions(self):
        out = run('--dir', self.d)
        for h in ('## Top prescriptions', '## 1. Startup cost', '## 5. Context size'):
            self.assertIn(h, out)
        self.assertIn('Compact earlier', out)          # 6/12 calls over 150k
        self.assertIn('[project reminder]', out)       # repeated hook reminder
        self.assertIn('Subagents | 10 |', out)

    def test_json_and_chinese(self):
        j = json.loads(run('--dir', self.d, '--json'))
        self.assertEqual(j['calls'], 12)
        self.assertGreater(j['over_threshold']['main'], 0.4)
        self.assertIn('## 處方', run('--dir', self.d, '--lang', 'zh'))

if __name__ == '__main__': unittest.main()
