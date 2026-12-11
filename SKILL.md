---
name: token-doctor
description: "Find where Claude Code context tokens go: startup cost, hook reminders, huge tool results, re-reads, and sessions past a context threshold. Use when the user asks why a session is so big, where tokens are wasted, or types /token-doctor. Read-only diagnosis with ranked prescriptions."
---

# Token Doctor

For a first-time walkthrough, run `python3 <this skill>/scripts/token_doctor.py --demo`. Use the bundled synthetic session and explain the five extra reads of `docs/handbook.md`. Use real project history when the user wants to diagnose their own sessions.

1. Run `python3 <this skill>/scripts/token_doctor.py` from the project folder (it picks that project's transcripts). Options: `--all` every project, `--days 7`, `--last 40`, `--threshold 150000`, `--lang zh`, `--json`.
2. Lead your reply with the top three prescriptions. For each: how big it is, the one-line fix, and who owns the change (hook script, instruction file, skill author, MCP config).
3. Diagnose only. Do not edit hooks, settings or instruction files unless the user asks.
4. Token numbers are estimates converted from characters (ratio measured from the batch when transcripts include request snapshots). Most input is cache re-reads: cheap in money, but it still fills the context window.
5. Pair with the built-in `/context` and `/usage` for the live view of the current session.
