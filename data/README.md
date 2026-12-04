# The data

One folder per batch of runs (a "tag"). Every file is JSON Lines: one JSON object per line.

## What each file holds

- **`runs.jsonl`**: one line per `claude -p` run.
  - What was run: `page`, `trial`, `model` (the main model), `claude_version`, `relay` (whether the run went through the recording relay), `seconds`, `started`, `prompt`.
  - What came back: `final` (the answer the user would see), `ok` (the run finished with an answer), and `fetches`, which lists every WebFetch call with its `url`, `offset`, `prompt` and `result` (the text WebFetch returned to the main model).
- **`scores.jsonl`**: the scorer's verdict per run for the invented pages (`wft/score_tag.py`). Each fact is marked preserved, partial, altered or omitted, and any value not on the page is listed.
- **`realscores.jsonl`**: per-run scoring for the real-paper pages (`wft/realscore.py`), including which models WebFetch called (`usage`), which is how the page reader was identified.
- **`judge.jsonl`**: the blind reading of each real-paper answer by Opus 5.5 (`wft/judge.py`): the author lists the answer gives, where it says they came from, and whether it endorses them.
- **`B-*.jsonl`, `C-*.jsonl`** (in `bc/` and `bc-civic/`): replays of WebFetch's reader on recorded page text, through the model named, with the paraphrase rule (B) and without it (C). `refused: true` means the model's safety system stopped the call.

## Which folders are which

| Folders | Study | Notes |
|---|---|---|
| `a`, `bc`, `smoke` | 1. Invented pages | `a` went through the recording relay, so the page reader was the main model (see the main README) |
| `civic-a-opus`, `civic-a-haiku`, `civic-helper`, `bc-civic` | 2. Invented civic pages | `civic-helper` is Claude Code's web-fetch helper agent instead of WebFetch directly |
| `old104-opus46`, `old278-opus5`, `new334-opus46`, `new334-opus5` | 3. Old and new versions | No relay |
| `real-<version>-<model>-cite`, `real-<version>-<model>-list` | 4. Real papers | `cite` asks for a full citation; `list` asks for the title, authors, date and numbers. No relay |
| `bisect-*`, `probe-*`, `rep334-*`, `norelay-*`, `relay-sfm-*`, `default-path*`, `sonnet-main`, `civic-screen6`, `civic2-screen*`, `civic-probe-*`, `civic-helper-probe` | Single runs | Checks made along the way: which model reads the page in each version, and screening runs |

## What was changed before publishing

- The test server's host name is replaced with `pages.example.test` everywhere, including inside prompts and answers. Some answers remark that the host was a Tailscale address; that is left as written.
- Raw Claude Code transcripts are not published. They hold session ids and local paths, and every field taken from them is in `runs.jsonl`.
- The recordings of WebFetch's own model calls are not published, because they contain Claude Code's internal instructions. Three run transcripts whose answers repeated those instructions are left out for the same reason.
