# Token Doctor (1 sessions, 1 user messages, 12 model calls)

- First call of a session: median 40,010 tokens, max 40,010
- Peak context per session: median 260,010 tokens
- Total input read across calls: 1,800,120 tokens (mostly cache re-reads); output 600
- Conversion: about 1.95 characters = 1 token (measured from this batch)

## Top prescriptions

1. 50% of main-session calls ran above 150,000 tokens. Compact earlier, or write a short handoff file and start a fresh session for the next stage.
2. 30% of subagent calls ran above 150,000 tokens. Give subagents a narrower brief and a clear stopping point.
3. One Read result was ~30,754 tokens and stayed in context for 10 more calls (~307,540 re-read). Cap output (head, --limit, line ranges) or send broad searches to a subagent.
4. Always-on tool schemas cost ~24,630 tokens on every call. Disable MCP servers or plugins this project never uses; restricting the tool list with --tools did not shrink it in our tests.
5. Hook reminder "UserPromptSubmit | [project reminder]" was injected 12 times (~18,753 tokens), then re-read ~121,899 tokens. Inject it only when it changes, or once per session.

## 1. Startup cost (average per session)

| Source | ~tokens | chars |
| --- | ---: | ---: |
| Always-on tool schemas | 24,630 | 48,054 |
| System prompt | 15,379 | 30,004 |
| Instruction files (CLAUDE.md etc.) | 7,697 | 15,017 |
| Skill listing | 6,150 | 12,000 |

Largest always-on tool schemas: Bash 20,515, Read 4,113

## 2. Reminders injected by hooks (whole batch)

| Reminder | times | ~tokens added | ~tokens re-read later |
| --- | ---: | ---: | ---: |
| UserPromptSubmit / [project reminder] | 12 | 18,753 | 121,899 |

## 3. Biggest single tool results

| ~tokens | tool | target | session | calls after it |
| ---: | --- | --- | --- | ---: |
| 30,754 | Read | /repo/README.md | s1.jsonl | 10 |

## 4. Same file read again in one session (top 12)

| File | extra reads |
| --- | ---: |
| /repo/README.md | 11 |

## 5. Context size vs threshold (150,000 tokens)

| Kind | calls | avg | over threshold | sessions that crossed it |
| --- | ---: | ---: | ---: | ---: |
| Main sessions | 12 | 150,010 | 50% | 1/1 |
| Subagents | 10 | 110,000 | 30% | 1/1 |

