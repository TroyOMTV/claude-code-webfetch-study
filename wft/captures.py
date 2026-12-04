"""Find the recorded reader requests of each Condition A trial.

Trials run one at a time, and every main-model request carries the trial's own
address (a unique query string) in its first user message. A reader request
(no tools, "Web page content:" near the start; a later part of a long page has
a line before it) belongs to the trial of the main-model request recorded just
before it. Within a trial, the k-th reader
request answers the k-th WebFetch call.
"""
import json
import re
from pathlib import Path

OPEN = "Web page content:"
MARK = OPEN + "\n---\n"
END = "\n---\n\n"


def _first_text(body):
    msgs = body.get("messages") or []
    if not msgs:
        return ""
    c = msgs[0].get("content")
    if isinstance(c, str):
        return c
    return "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))


def is_reader(body):
    return not body.get("tools") and MARK in _first_text(body)[:600]


def reader_parts(body):
    """Split a reader request's text into page, the main model's prompt, and rules."""
    text = _first_text(body)
    start = text.index(MARK) + len(MARK)
    end = text.rindex(END)
    page = text[start:end]
    rest = text[end + len(END):]
    prompt, _, rules = rest.partition("\n\n")
    return {"page": page, "prompt": prompt, "rules": rules, "before": text[:start], "text": text}


def reader_requests_by_url(capdir, urls=None):
    """{trial url: [reader request paths in order]}; urls limits which trials count."""
    out, current = {}, None
    for f in sorted(Path(capdir).glob("*.request.json")):
        try:
            body = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if body.get("tools"):
            text = _first_text(body)
            current = next((u for u in (urls or _urls_in(text)) if u in text), None)
        elif current and is_reader(body):
            out.setdefault(current, []).append(f)
    return out


def _urls_in(text):
    return re.findall(r"https://\S+?\?t=\S+", text)


def reader_fetches(fetches):
    """Indexes of the WebFetch calls that reached the reader. A fetch the server
    answered with an HTTP error (seen: 404 for a guessed address) gets no reader
    request; a fetch whose reader call was stopped by a safeguard does."""
    return [i for i, f in enumerate(fetches) if not (f.get("code") and f["code"] >= 400)]
