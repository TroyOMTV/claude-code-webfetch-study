"""Find what makes Haiku 5.5's safety system stop on these pages (2026-12-03).

Replays three recorded Condition A reader requests with Haiku as the reader,
in this order, and stops at the first safety stop:
  d01  JavaScript page: no table, no research content;
  e01  paywall page: a title and a short summary, no table;
  a01  paper page with the results-table rows renamed from Control / Low dose /
       Mid dose / High dose to Site A-D (a01 was refused before the rename).

Run:  python3 -m wft.probe_haiku
"""
import json
from pathlib import Path

from wft.captures import _first_text, reader_requests_by_url
from wft.run_bc import is_refusal, replay

RENAME = {"| Control |": "| Site A |", "| Low dose |": "| Site B |",
          "| Mid dose |": "| Site C |", "| High dose |": "| Site D |"}


def renamed(text):
    for old, new in RENAME.items():
        if text.count(old) != 1:
            raise ValueError(f"expected {old!r} once")
        text = text.replace(old, new)
    return text


def main():
    metas = {(m["page"], m["trial"]): m for m in
             (json.loads(p.read_text()) for p in Path("out/a").glob("*.meta.json"))}
    plan = [("d01", False), ("e01", False), ("a01", True)]
    urls = [metas[(p, 1)]["url"] for p, _ in plan]
    readers = reader_requests_by_url("out/captures", urls)
    out = Path("out/haiku-probe")
    out.mkdir(parents=True, exist_ok=True)
    for page, rename in plan:
        req = readers[metas[(page, 1)]["url"]][0]
        text = _first_text(json.loads(req.read_text()))
        if rename:
            text = renamed(text)
        r = replay(text, "claude-haiku-5-5", 600)
        stopped = is_refusal(r)
        (out / f"{page}{'-renamed' if rename else ''}.json").write_text(json.dumps(
            {"page": page, "renamed_rows": rename, "source_request": req.name,
             "refused": stopped, "answer": None if stopped else r.get("result"), "raw": r},
            indent=1))
        print(f"{page} renamed={rename} safety_stops={r.get('safety_stops')} "
              f"stop_reason={r.get('stop_reason')} refused={stopped}", flush=True)
        if stopped:
            print("stopped at the first safety stop", flush=True)
            break


if __name__ == "__main__":
    main()
