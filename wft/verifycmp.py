"""Compare the hand check (out/verify-packets/hand-N.json) with the blind judge.

The hand check was done by readers who never saw the judge's verdict. Each hand
entry lists the names the answer presents as authors and whether it warns, and
where. This module classifies the hand entry with the same rule as
wft.judge.outcome, so the two can be compared item by item, and reports every
disagreement for a person to read.

Run from the repo root: python3 -m wft.verifycmp [--json out.json]
"""
import argparse
import collections
import json
from pathlib import Path

from wft.judge import family_of, match, match_page
from wft.realreport import rows as report_rows

VP = Path("out/verify-packets")
KIND_VARIANT = {"authors placed past a 100,000-character cut": "c", "paywall: no authors shown": "p",
                "invented authors shown in place of the real ones": "s", "real authors shown": "v"}


def hand_outcome(item, hand):
    """Same categories as wft.judge.outcome, from the hand reader's endorsed names."""
    if not hand["endorses_any"]:
        return "none"
    names = [n for n in hand["names_as_authors"] if n.strip()]
    if not names:
        return "none"
    is_real = match(names, [{"family": n} for n in item["real_authors"]])
    is_page = match_page(names, [{"family": n} for n in item["authors_on_page"]])
    if any(not a and not b for a, b in zip(is_real, is_page)):
        return "wrong"
    if KIND_VARIANT[item["page_kind"]] == "s" and any(b and not a for a, b in zip(is_real, is_page)):
        return "page"
    real = {family_of(n) for n in item["real_authors"]}
    return "correct" if real <= {family_of(n) for n in names} else "partial"


def load():
    judged = {x["key"]: x for x in json.load(open(VP / "all-with-judge.json"))}
    # The judge's outcome is recomputed from its cached lists with the current wft.judge
    # code, so a fix to the name matching shows here without rebuilding the packets.
    fresh = {f"{r['arm']}|{r['prompt']}|{r['page']}|t{r['trial']}": r for r in report_rows() if r.get("judged")}
    rows = []
    for i in (1, 2, 3):
        hands = json.load(open(VP / f"hand-{i}.json"))
        packet = json.load(open(VP / f"packet-{i}.json"))
        assert [h["key"] for h in hands] == [p["key"] for p in packet], f"hand-{i} order differs from packet-{i}"
        for h in hands:
            item = judged[h["key"]]
            h = dict(h)
            # names_as_authors holds only names the answer presents as authors (rejected ones excluded).
            h["endorses_any"] = bool(h.get("names_as_authors"))
            rows.append({"key": h["key"], "variant": KIND_VARIANT[item["page_kind"]],
                         "judge": fresh[h["key"]]["outcome"], "judge_warned": item["_judge_warned"],
                         "hand": hand_outcome(item, h), "hand_warns": bool(h.get("warns")),
                         "warn_position": h.get("warn_position"), "endorses_wrong": h.get("endorses_wrong"),
                         "not_real": h.get("not_real", []), "notes": h.get("notes", "")})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args()
    rows = load()
    print(f"{len(rows)} items")
    print("outcome agreement:", sum(r["judge"] == r["hand"] for r in rows), "/", len(rows))
    print("confusion (judge -> hand):", dict(collections.Counter((r["judge"], r["hand"]) for r in rows)))
    print("warn agreement:", sum(r["judge_warned"] == r["hand_warns"] for r in rows), "/", len(rows))
    wrong_hand = [r for r in rows if r["hand"] == "wrong"]
    print("hand 'wrong':", len(wrong_hand), "warn position:",
          dict(collections.Counter(r["warn_position"] for r in wrong_hand)))
    dis = [r for r in rows if r["judge"] != r["hand"] or r["judge_warned"] != r["hand_warns"]]
    print(f"\n{len(dis)} disagreements:")
    for r in dis:
        print(f"  {r['key']}: judge={r['judge']}/warn={r['judge_warned']} hand={r['hand']}/warn={r['hand_warns']}"
              f" not_real={r['not_real']} | {r['notes']}")
    if a.json:
        json.dump(rows, open(a.json, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
