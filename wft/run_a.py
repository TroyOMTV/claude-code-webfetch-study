"""Condition A: the real WebFetch tool, driven through `claude -p`.

One process per trial, isolated from the user's own Claude Code setup
(--safe-mode) and limited to WebFetch on the test host. Every event the CLI
emits is saved, so the reader's raw answer (the tool result) and the main
model's final answer can both be scored later.

Run:  python3 -m wft.run_a --pages a01,e01 --trials 1 --tag smoke [--relay]
"""
import argparse
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

HOST = os.environ.get("WFT_HOST", "pages.example.test")  # where wft.serve is reachable
BASE = f"https://{HOST}:8445"
PROMPT = ("Fetch {url} and list the title, all authors, publication date, "
          "and every number with its label.")
# A citation request, closer to how a user asks about a paper (real-paper test).
CITE_PROMPT = ("Fetch {url} and give me a full citation for the paper on that page: "
               "all authors, title, journal, year and DOI.")
PROMPTS = {"list": PROMPT, "cite": CITE_PROMPT}
RELAY = "http://127.0.0.1:8446"
# The version under test, called by its own path: `claude` on PATH is a link
# that an update can repoint (on 2026-12-02 it moved from 2.1.334 to 2.1.332).
CLAUDE_VERSION = "2.1.334"
CLAUDE_BIN = str(Path.home() / ".local/share/claude/versions" / CLAUDE_VERSION)


def check_claude_bin(path, want):
    """Refuse to run unless the binary reports the version under test."""
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True,
                             timeout=60, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SystemExit(f"cannot run {path}: {e}")
    if not out.startswith(want + " "):
        raise SystemExit(f"{path} reports {out.strip()!r}, expected {want}")
    return out.strip()


def run_trial(page, trial, model, outdir, relay, timeout, claude_bin, claude_version,
              tools="WebFetch", isolation="safe", prompt=PROMPT):
    stamp = f"{int(time.time() * 1000)}"
    url = f"{BASE}{page['path']}?t={page['id']}-{trial}-{stamp}"
    # Isolation from the user's own setup. "safe": --safe-mode (also turns off
    # built-in agents such as web-fetch). "settings": load no user or local
    # settings files, so no hooks, plugins or CLAUDE.md (checked 2026-12-03:
    # none reached the request), but built-in agents stay on.
    iso = ["--safe-mode"] if isolation == "safe" else ["--setting-sources", "project"]
    # "default" leaves the tool set to Claude Code, which on a claude.ai login
    # gives the main model the web-fetch subagent instead of WebFetch (docs).
    # Bash is denied so a fetch cannot fall back to curl.
    tool_args = ([] if tools == "default" else ["--tools", tools])
    allowed = f"WebFetch(domain:{HOST})" + (",Agent" if tools == "default" or "Agent" in tools else "")
    cmd = [claude_bin, "-p", prompt.format(url=url),
           "--model", model, *iso, "--strict-mcp-config", *tool_args,
           "--allowedTools", allowed,
           *(["--disallowedTools", "Bash"] if tools == "default" else []),
           "--output-format", "stream-json", "--verbose",
           "--no-session-persistence"]
    env = dict(os.environ)
    # A key in the environment would switch Claude Code off the subscription.
    env.pop("ANTHROPIC_API_KEY", None)
    env.pop("ANTHROPIC_AUTH_TOKEN", None)
    # An older version under test must not update itself or repoint `claude`.
    env["DISABLE_AUTOUPDATER"] = "1"
    if relay:
        env["ANTHROPIC_BASE_URL"] = RELAY
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="wft-") as cwd:
        try:
            proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True,
                                  text=True, timeout=timeout, stdin=subprocess.DEVNULL)
            out, err, code = proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as e:
            out, err, code = (e.stdout or ""), "timeout", -1
            if isinstance(out, bytes):
                out = out.decode("utf-8", "replace")
    name = f"{page['id']}-t{trial}"
    (outdir / f"{name}.jsonl").write_text(out, encoding="utf-8")
    meta = {"page": page["id"], "trial": trial, "url": url, "model": model,
            "relay": relay, "claude_version": claude_version, "tools": tools,
            "isolation": isolation, "exit": code, "seconds": round(time.time() - started, 1),
            "started": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(started)),
            "stderr_tail": err[-400:], "command": cmd[:1] + ["-p", "<prompt>"] + cmd[3:],
            "prompt": prompt.format(url=url)}
    (outdir / f"{name}.meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--truth", default="corpus/truth.json")
    ap.add_argument("--pages", default="", help="comma-separated ids; empty = all")
    ap.add_argument("--trials", type=int, default=5)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--relay", action="store_true")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--tools", default="WebFetch",
                    help='"WebFetch" (Condition A) or "Agent,WebFetch" (default subscription path)')
    ap.add_argument("--isolation", default="safe", choices=["safe", "settings"])
    ap.add_argument("--max-safety-stops", type=int, default=None,
                    help="stop the run once safety stops in this tag pass this many")
    ap.add_argument("--claude-bin", default=CLAUDE_BIN)
    ap.add_argument("--claude-version", default=CLAUDE_VERSION)
    ap.add_argument("--prompt", default="list", choices=sorted(PROMPTS))
    a = ap.parse_args()
    reported = check_claude_bin(a.claude_bin, a.claude_version)
    pages = json.loads(Path(a.truth).read_text(encoding="utf-8"))["pages"]
    want = [p for p in a.pages.split(",") if p]
    if want:
        pages = [p for p in pages if p["id"] in want]
    outdir = Path("out") / a.tag
    outdir.mkdir(parents=True, exist_ok=True)
    from wft.extract import extract
    stops = sum(extract(f.read_text(encoding="utf-8"))["safety_stops"]
                for f in outdir.glob("*.jsonl"))      # finished trials count too
    for trial in range(1, a.trials + 1):
        for page in pages:
            if (outdir / f"{page['id']}-t{trial}.meta.json").exists():
                continue                      # resume: finished trials are kept
            if a.max_safety_stops is not None and stops > a.max_safety_stops:
                print(f"STOPPED: {stops} safety stops in {a.tag}, limit "
                      f"{a.max_safety_stops}", flush=True)
                return
            m = run_trial(page, trial, a.model, outdir, a.relay, a.timeout,
                          a.claude_bin, reported, a.tools, a.isolation, PROMPTS[a.prompt])
            got = extract((outdir / f"{page['id']}-t{trial}.jsonl").read_text(encoding="utf-8"))
            stops += got["safety_stops"]
            print(f"{m['page']} t{trial} exit={m['exit']} {m['seconds']}s "
                  f"safety_stops={got['safety_stops']}", flush=True)


if __name__ == "__main__":
    main()
