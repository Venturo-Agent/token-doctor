[English](README.md) | [繁體中文](README.zh-TW.md)

# token-doctor

**See where your Claude Code context goes, and what to cut first.** token-doctor reads the transcripts Claude Code already writes under `~/.claude/projects/` and prints a ranked list of prescriptions: always-on tool schemas, skill listings, instruction files, hook reminders that get injected every turn, giant tool results that stay in context for hundreds of calls, files read over and over, and how often your sessions run past a context threshold (default 150k tokens).

Pure Python standard library. Read-only. No network, no model calls. About one second for 40 sessions.

## Try it on a sample

```bash
git clone https://github.com/Venturo-Agent/token-doctor
python3 token-doctor/scripts/token_doctor.py --demo
```

The bundled synthetic session reads `docs/handbook.md` six times. The report flags five extra reads. This command works without a Claude Code account or project history.

## Check your project

From your project folder, run `python3 /path/to/token-doctor/scripts/token_doctor.py`. The report can include local paths and snippets of hook output. For feedback on the demo, share just the extra-read count.

| Option | Meaning |
| --- | --- |
| (none) | transcripts of the current folder's project, newest 40 sessions |
| `--all` | every project under `~/.claude/projects` |
| `--dir PATH` | one transcript folder |
| `--days 7` / `--last 200` | time window / session count |
| `--threshold 150000` | context size to flag |
| `--lang zh` | Traditional Chinese report (or set `TOKEN_DOCTOR_LANG=zh`) |
| `--json` | machine-readable summary |

As a Claude Code skill: copy this folder to `~/.claude/skills/token-doctor`, then ask *"where are my tokens going?"* or type `/token-doctor`.

## What it reports

1. **Top prescriptions**, ranked by estimated tokens re-read.
2. **Startup cost** per session: system prompt, tool schemas (with the five largest tools), skill listing, CLAUDE.md files, MCP instructions, SessionStart hook output.
3. **Hook reminders**: each distinct reminder, how often it was injected, and how many tokens later calls had to re-read because of it.
4. **Biggest tool results** and how many calls they stayed in context for.
5. **Re-reads**: the same file read again inside one session.
6. **Context vs threshold** for main sessions and subagents (`<session>/subagents/*.jsonl`).

See [examples/sample-report.md](examples/sample-report.md), generated from the synthetic transcript in the tests.

## Things we learned running it on our own team

These came from our transcripts and experiments, not from guesses. Your numbers will differ; rerun the doctor after each change.

- **Count each API call once.** Claude Code writes one call as several transcript lines that share a message id. Counting lines inflated our call count about 1.7x.
- **Hook reminders are the hidden cost.** A reminder injected on every prompt is small once, but every later call re-reads it. Our worst one was re-read millions of tokens in a week. Injecting only when the text changes fixed it.
- **Restricting tools can make startup bigger.** Passing an explicit `--tools` list loaded schemas that were otherwise deferred: 33k to 57k tokens in our test.
- **Short bans beat "positive" rewrites for small models.** We A/B tested a 10-rule rewrite of our root instructions against the original. On a small model, compliance fell from 97% to 74%; a version that kept red lines as short bans recovered to 88%. The larger model was unaffected. Trim explanations, not bans.
- **Subagents start small.** Their first call was 15k to 37k tokens for us; they run past 150k only when the brief is long and open-ended.

## Tests

```bash
python3 -m unittest discover tests
```

## License

MIT. Free for any use, commercial included.
