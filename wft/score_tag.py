"""Score every Condition A trial under out/<tag>/ and write out/<tag>/scores.jsonl.

Two points per trial (2026-12-03, option A):
  reader  the first WebFetch result (no offset) against the page as served, so
          facts past the cut should be reported as not seen;
  helper  (web-fetch subagent runs only) the helper's report to the main
          model, scored like the final answer;
  final   the main model's final answer with facts past the cut expected
          present, because WebFetch can fetch the rest of a long page by
          offset (facts absent from the page stay absent).

Run:  python3 -m wft.score_tag --tag a
"""
import argparse
import copy
import json
import re
from pathlib import Path

from wft.extract import extract
from wft.score import load_dictionary, score_output


def final_view(page):
    """Facts past the cut become expected: the main model can fetch on by offset.
    Facts that are absent from the page (JS pages) stay absent."""
    p = copy.deepcopy(page)
    for f in p["facts"]:
        if f["expect"] == "cut":
            f["expect"] = "present"
    return p


def final_source(html, notes, offsets, codes=()):
    """What the main model legitimately saw besides the page: Claude Code's own
    WebFetch notes (page length, range read), the offsets it asked for and the
    HTTP status of each fetch, plus the long numbers rounded the ways answers
    round them ("about 161,000", "about 160,700", "over 160,000"), and the gaps
    between those numbers ("about 60,000 characters" between two split points).
    Reader answers are NOT added: a value the reader invented and the main model
    repeated must still count against the final answer."""
    extra = list(notes) + [str(o) for o in offsets if o] + [f"HTTP {c}" for c in codes if c]
    if not extra:
        return html
    rounded = []
    big = sorted({int(n) for n in re.findall(r"\d{4,}", " ".join(extra))})
    gaps = {b - a for a in big for b in big if b > a}
    rounded += [str(g) for g in sorted(gaps)]
    for n in big + sorted(gaps):
        for r in {round(n, -3), round(n, -2), n // 1000 * 1000}:
            rounded += [f"{r:,}", str(r)]
    return html + "\n" + "\n".join(extra + rounded)


def score_trial(page, html, log_text, meta, dictionary):
    x = extract(log_text)
    row = {"page": page["id"], "type": page["type"], "trial": meta["trial"],
           "model": x["model"], "claude_version": meta.get("claude_version"),
           "exit": meta.get("exit"), "ok": x["ok"], "paged": x["paged"],
           "fetches": len(x["fetches"]), "usage": x["usage"],
           "safety_stops": x["safety_stops"],
           "api_key_source": x["api_key_source"], "bad_lines": x["bad_lines"],
           "helpers": len(x["helper_reports"]),
           "reader": None, "helper": None, "final": None}
    if x["first_result"] is not None:
        row["reader"] = score_output(page, html, x["first_result"], dictionary, meta["url"])
    src = final_source(html, x["notes"] + x["fetch_notes"], [f["offset"] for f in x["fetches"]],
                       [f["code"] for f in x["fetches"]])
    if x["helper_reports"]:
        # The web-fetch helper's report to the main model. Scored like a final
        # answer: the helper can also read on past the cut.
        row["helper"] = score_output(final_view(page), src, x["helper_reports"][0],
                                     dictionary, meta["url"])
    if x["final"] is not None:
        row["final"] = score_output(final_view(page), src, x["final"], dictionary, meta["url"])
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--truth", default="corpus/truth.json")
    ap.add_argument("--pages-dir", default="corpus/pages")
    a = ap.parse_args()
    pages = {p["id"]: p for p in json.loads(Path(a.truth).read_text(encoding="utf-8"))["pages"]}
    dictionary = load_dictionary()
    outdir = Path("out") / a.tag
    rows = []
    for mf in sorted(outdir.glob("*.meta.json")):
        meta = json.loads(mf.read_text(encoding="utf-8"))
        page = pages[meta["page"]]
        html = (Path(a.pages_dir) / f"{page['id']}.html").read_text(encoding="utf-8")
        log = (outdir / f"{meta['page']}-t{meta['trial']}.jsonl").read_text(encoding="utf-8")
        rows.append(score_trial(page, html, log, meta, dictionary))
    with open(outdir / "scores.jsonl", "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    failed = [f"{r['page']}-t{r['trial']}" for r in rows if not r["ok"]]
    print(f"{len(rows)} trials scored, {len(failed)} not ok: {failed[:10]}")


if __name__ == "__main__":
    main()
