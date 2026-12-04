"""Score every Condition B and C replay under out/bc/ into out/bc/scores.jsonl.

A replay answers the first part of the page, the same text the Condition A
reader saw, so facts past the cut are scored as they are for that reader:
reporting them would mean the reader saw them, which it cannot have.

Run:  python3 -m wft.score_bc
"""
import argparse
import json
from pathlib import Path

from wft.score import load_dictionary, score_output


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bc", default="out/bc")
    ap.add_argument("--truth", default="corpus/truth.json")
    ap.add_argument("--pages-dir", default="corpus/pages")
    a = ap.parse_args()
    pages = {p["id"]: p for p in json.loads(Path(a.truth).read_text(encoding="utf-8"))["pages"]}
    dictionary = load_dictionary()
    rows = []
    for f in sorted(Path(a.bc).glob("*/*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        page = pages[r["page"]]
        row = {"page": r["page"], "type": page["type"], "trial": r["trial"],
               "condition": r["condition"], "reader_model": r["reader_model"],
               "refused": r["refused"], "error": r["answer"] is None and not r["refused"],
               "usage": {m: {"input": u.get("inputTokens", 0) + u.get("cacheReadInputTokens", 0)
                             + u.get("cacheCreationInputTokens", 0),
                             "output": u.get("outputTokens", 0)}
                         for m, u in (r["raw"].get("modelUsage") or {}).items()},
               "score": None}
        if r["answer"] is not None:
            html = (Path(a.pages_dir) / f"{page['id']}.html").read_text(encoding="utf-8")
            row["score"] = score_output(page, html, r["answer"], dictionary)
        rows.append(row)
    with open(Path(a.bc) / "scores.jsonl", "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    print(f"{len(rows)} replays scored; refused {sum(r['refused'] for r in rows)}; "
          f"errors {sum(r['error'] for r in rows)}")


if __name__ == "__main__":
    main()
