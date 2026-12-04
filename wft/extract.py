"""Pull the parts of one `claude -p --output-format stream-json` log that get scored.

For each WebFetch call: its input (url, offset, the prompt the main model wrote)
and its result (the reader's answer, which is all the main model ever sees of the
page). Then the main model's final answer, and token usage per model. Usage in
`modelUsage` includes the reader calls: on the 2026-12-03 smoke test it matched
the relay's recorded responses exactly (73,030 input, 4,726 output tokens).
"""
import json
import re

# Claude Code appends this to the tool result itself (seen in 2.1.334 on a page
# past the cut). It is not the reader's text, so it is kept apart for scoring.
NOTE_RE = re.compile(r"\s*(\[WebFetch note:.*\])\s*$", re.S)


# Inside the web-fetch helper, WebFetch returns the page text itself with a
# header line (status, length, how it was split) and, on a long page, a line
# saying where the verbatim text stops. Both are Claude Code's own words, so the
# helper may repeat their numbers. The model-written summary after the split
# line is NOT kept: a value invented there must still count.
SPLIT_RE = re.compile(r"^\[The verbatim page text stops here,.*\]$", re.M)


def fetch_notes(text):
    if "<fetched-web-content>" not in (text or ""):
        return []
    head = text.split("<fetched-web-content>", 1)[0].strip()
    return ([head] if head else []) + SPLIT_RE.findall(text)


def split_note(text):
    m = NOTE_RE.search(text or "")
    if not m:
        return text, None
    return text[:m.start()], m.group(1)


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(c.get("text", "") for c in content
                       if isinstance(c, dict) and c.get("type") == "text")
    return ""


def helper_report(text):
    """The web-fetch subagent's own report, without the harness frame around it
    (a harness note, a hand-back notice, then the indented report, then an
    agent id and usage). Seen in 2.1.334 on 2026-12-03."""
    mark = "The report follows:\n"
    i = text.find(mark)
    if i < 0:
        return text.strip()
    body = text[i + len(mark):]
    j = body.find("\nagentId:")
    if j >= 0:
        body = body[:j]
    lines = [ln[2:] if ln.startswith("  ") else ln for ln in body.splitlines()]
    return "\n".join(ln.rstrip() for ln in lines).strip()


def extract(log_text):
    calls, order, final, result_ev = {}, [], None, None
    helpers, helper_order = {}, []
    model = key_source = None
    bad = 0
    for line in log_text.splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            bad += 1
            continue
        t = e.get("type")
        if t == "system" and e.get("subtype") == "init":
            model, key_source = e.get("model"), e.get("apiKeySource")
        elif t == "assistant":
            for c in e.get("message", {}).get("content", []):
                if c.get("type") == "tool_use" and c.get("name") == "WebFetch":
                    inp = c.get("input", {})
                    calls[c["id"]] = {"url": inp.get("url"), "offset": inp.get("offset"),
                                      "prompt": inp.get("prompt"), "result": None,
                                      "is_error": None, "code": None, "note": None,
                                      "parent": e.get("parent_tool_use_id"),
                                      "raw_content": False}
                    order.append(c["id"])
                elif c.get("type") == "tool_use" and c.get("name") in ("Agent", "Task") \
                        and c.get("input", {}).get("subagent_type") == "web-fetch":
                    helpers[c["id"]] = None
                    helper_order.append(c["id"])
        elif t == "user":
            meta = e.get("tool_use_result") if isinstance(e.get("tool_use_result"), dict) else {}
            for c in e.get("message", {}).get("content", []):
                if isinstance(c, dict) and c.get("type") == "tool_result" \
                        and c.get("tool_use_id") in calls:
                    call = calls[c["tool_use_id"]]
                    call["result"], call["note"] = split_note(_text(c.get("content")))
                    call["is_error"] = bool(c.get("is_error"))
                    call["code"] = meta.get("code")
                    # A short page can come back as the page text itself, with
                    # no reader in between (seen inside the web-fetch helper).
                    call["raw_content"] = "<fetched-web-content>" in (call["result"] or "")
                elif isinstance(c, dict) and c.get("type") == "tool_result" \
                        and c.get("tool_use_id") in helpers:
                    helpers[c["tool_use_id"]] = helper_report(_text(c.get("content")))
        elif t == "result":
            result_ev = e
            final = e.get("result")
    fetches = [calls[i] for i in order]
    usage = {}
    for m, u in ((result_ev or {}).get("modelUsage") or {}).items():
        usage[m] = {"input": u.get("inputTokens", 0) + u.get("cacheReadInputTokens", 0)
                    + u.get("cacheCreationInputTokens", 0),
                    "output": u.get("outputTokens", 0)}
    first = next((f for f in fetches if not f["offset"]), None)
    if first and first["raw_content"]:
        first = None
    return {
        "ok": bool(result_ev) and not result_ev.get("is_error") and final is not None,
        "model": model, "api_key_source": key_source,
        "fetches": fetches,
        "first_result": first["result"] if first else None,
        "paged": any(f["offset"] for f in fetches),
        "notes": [f["note"] for f in fetches if f["note"]],
        "fetch_notes": [n for f in fetches for n in fetch_notes(f["result"])],
        "helper_reports": [helpers[h] for h in helper_order if helpers[h] is not None],
        "final": final,
        "num_turns": (result_ev or {}).get("num_turns"),
        "safety_stops": (result_ev or {}).get("safety_stops") or 0,
        "list_cost_usd": (result_ev or {}).get("total_cost_usd"),
        "usage": usage,
        "bad_lines": bad,
    }
