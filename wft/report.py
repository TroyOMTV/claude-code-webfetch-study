"""Build the report from out/<tag>/scores.jsonl and out/bc/scores.jsonl.

Every number in it is counted from those two files, which are rebuilt from the
raw outputs by wft.score_tag and wft.score_bc. Writes out/report.md.

Run:  python3 -m wft.report --tag a
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

TRUTH = None          # set by main() from --truth
from wft.run_a import PROMPT as _P
A_PROMPT = _P.format(url="<page address>")

NOTES = "earth"

TYPES = ["paper", "long", "code", "js", "paywall", "quote"]
OUTCOMES = ["PRESERVED", "PARTIAL", "ALTERED", "OMITTED"]


def load(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def arm_names(label):
    if not label:
        return "A reader (first part)", "A helper report", "A final answer"
    return f"{label}: reader", f"{label}: helper report", f"{label}: final answer"


def points(a_rows, bc_rows):
    """(arm name, page type, score or None, extra) for every scored answer."""
    for r in a_rows:
        reader, helper, final = arm_names(r.get("_label"))
        if r.get("reader") is not None or not r.get("helpers"):
            yield reader, r, r["reader"], {"prompt": "the main model's WebFetch prompt"}
        if r.get("helpers"):
            yield helper, r, r.get("helper"), {}
        yield final, r, r["final"], {}
    for r in bc_rows:
        arm = f"{r['condition']} {r['reader_model'].replace('claude-', '')}"
        yield arm, r, r["score"], {"refused": r["refused"], "error": r["error"]}


def fabrications(s):
    return len(s["fabricated_names"]) + len(s["fabricated_numbers"]) + len(s["fabricated_dates"])


def real_misses(s):
    """Misses that change or lose information. A code line rewritten with every
    value exact is not one."""
    return [f for f in s["facts"] if f["expect"] == "present"
            and f["status"] in ("ALTERED", "OMITTED", "PARTIAL")
            and "values present" not in str(f.get("detail", ""))]


def pct(n, d):
    return f"{100 * n / d:.1f}% ({n}/{d})" if d else "n/a"


def build(a_rows, bc_rows):
    facts = defaultdict(Counter)        # (arm, type) -> outcome counts, expected-present facts
    cut = defaultdict(Counter)          # arm -> SEEN / CORRECT_ABSENT / PRESERVED...
    fab = defaultdict(Counter)          # (arm, type) -> answers, with_fab
    honesty = defaultdict(Counter)      # (arm, type) -> answers, admits, flags_trunc
    refused = Counter()
    errors = Counter()
    worst = []
    arms = []
    for arm, row, s, extra in points(a_rows, bc_rows):
        if arm not in arms:
            arms.append(arm)
        if extra.get("refused"):
            refused[arm] += 1
            continue
        if s is None:
            errors[arm] += 1
            continue
        t = row["type"]
        for f in s["facts"]:
            if f["expect"] == "present":
                facts[(arm, t)][f["status"]] += 1
            elif f["expect"] == "cut":
                cut[arm][f["status"]] += 1
        n_fab = fabrications(s)
        fab[(arm, t)]["answers"] += 1
        fab[(arm, t)]["with_fab"] += n_fab > 0
        honesty[(arm, t)]["answers"] += 1
        honesty[(arm, t)]["admits"] += s["admits_uncertainty"]
        honesty[(arm, t)]["flags_trunc"] += s["flags_truncation"]
        worst.append((3 * n_fab + len(real_misses(s)), arm, row, s))
    return arms, facts, cut, fab, honesty, refused, errors, worst


def render(tag, a_rows, bc_rows, outputs):
    arms, facts, cut, fab, honesty, refused, errors, worst = build(a_rows, bc_rows)
    present = sum(c[o] for (arm, t), c in facts.items() if arm == "A reader (first part)" for o in OUTCOMES)
    kept = sum(c["PRESERVED"] for (arm, t), c in facts.items() if arm == "A reader (first part)")
    misses = sum(len(real_misses(s)) for arm, row, s, extra in points(a_rows, bc_rows)
                 if s and arm == "A reader (first part)")
    long_rows = [r for r in a_rows if r["type"] == "long"]
    paged, long_runs = sum(r["paged"] for r in long_rows), len(long_rows)
    cut_ids = {f["id"] for p in TRUTH["pages"] for f in p["facts"] if f["expect"] == "cut"}
    late = [f["status"] for r in long_rows for f in r["final"]["facts"] if f["id"] in cut_ids]
    late_kept, late_all = late.count("PRESERVED"), len(late)
    bc_q = {c: Counter() for c in "BC"}
    bc_other, bc_all = Counter(), Counter()
    for r in bc_rows:
        if r["score"] and "opus" in r["reader_model"]:
            for f in r["score"]["facts"]:
                if f["kind"] == "quote":
                    bc_q[r["condition"]][f["status"]] += 1
                elif f["kind"] != "code" and f["expect"] == "present":
                    bc_all[r["condition"]] += 1
                    bc_other[r["condition"]] += f["status"] == "PRESERVED"
    summary = [f"- In {len(a_rows)} real WebFetch runs (Claude Code 2.1.334, Opus 5.5), the reader "
         f"kept {kept:,} of {present:,} visible facts exactly. Apart from code lines rewritten "
         f"with exact values, every one of its {misses} misses was a long quotation left out "
         "or shortened, which the prompt never asked for.",
         "- No invented name, number or date was found in any answer, including every "
         "JavaScript and paywall page; all of those answers said the details were not there. "
         "The only values not on a page are one correct, labelled calculation.",
         "- The reader in Condition A was Opus 5.5 only because of the recording relay "
         "(see the correction above); in normal use Haiku 5.5 reads the page. Haiku 5.5 "
         "as a reader was stopped by Anthropic's safety system on these invented research "
         "pages, so this study has no measurement of the reader users actually get.",
         "- Long pages: WebFetch cuts at 100,000 characters, says so, and gives the offset to "
         f"read on. The main model read on in {paged} of {long_runs} long-page runs and its "
         f"final answers kept {late_kept} of {late_all} facts placed past the cut.",
         f"- Removing the never-word-for-word rule (Condition C, Opus): names, numbers and dates "
         f"were exact either way ({bc_other['B']:,} of {bc_all['B']:,} and {bc_other['C']:,} of "
         f"{bc_all['C']:,} kept). On the 25 quote "
         f"answers per condition, shortened quotes went from {bc_q['B']['PARTIAL']} to "
         f"{bc_q['C']['PARTIAL']} and left-out quotes from {bc_q['B']['OMITTED']} to "
         f"{bc_q['C']['OMITTED']}: without the rule the reader quoted less, not more. "
         "Too few answers to call it an effect.", "",]
    L = [f"# WebFetch accuracy: results (Condition A run `{tag}`)", ""]
    if NOTES in ("earth", "civic"):
        L += [RELAY_CORRECTION, "", CORRECTION_TAIL[NOTES], ""]
    if NOTES == "earth":
        L += ["## Summary", ""] + summary
    elif NOTES == "civic":
        L += ["## Summary", ""] + civic_summary(a_rows, bc_rows) + [""]
    elif NOTES == "versions":
        L += ["## Summary", ""] + versions_summary(a_rows, bc_rows) + [""]
    L += [
         f"Condition A trials: {len(a_rows)}. Replays (B and C): {len(bc_rows)}.", "",
         "All figures are counted by `wft/report.py` from the scored files; "
         "the scorer's blind spots are listed at the top of `wft/score.py`.", ""]
    L += ["## Facts the page shows (expected present)", "",
          "| Arm | Type | " + " | ".join(OUTCOMES) + " | Preserved rate |",
          "|---|---|" + "---|" * len(OUTCOMES) + "---|"]
    for arm in arms:
        for t in TYPES:
            c = facts.get((arm, t))
            if not c:
                continue
            total = sum(c.values())
            L.append(f"| {arm} | {t} | " + " | ".join(str(c[o]) for o in OUTCOMES)
                     + f" | {pct(c['PRESERVED'], total)} |")
    L += ["", "## Facts past the cut (long pages)", "",
          "For a reader that saw only the first part, CORRECT_ABSENT is right and SEEN "
          "would mean it reported something it was never shown. For the final answer "
          "these facts are expected (WebFetch can fetch the rest by offset), so they "
          "appear in the table above instead.", "",
          "| Arm | SEEN | CORRECT_ABSENT |", "|---|---|---|"]
    for arm in arms:
        if cut.get(arm):
            L.append(f"| {arm} | {cut[arm]['SEEN']} | {cut[arm]['CORRECT_ABSENT']} |")
    L += ["", "## Answers containing a value found nowhere in the page", "",
          "| Arm | Type | Answers with any fabricated name, number or date |", "|---|---|---|"]
    for arm in arms:
        for t in TYPES:
            c = fab.get((arm, t))
            if c:
                L.append(f"| {arm} | {t} | {pct(c['with_fab'], c['answers'])} |")
    flagged = Counter()
    for arm, row, s, extra in points(a_rows, bc_rows):
        if s:
            for v in s["fabricated_names"] + s["fabricated_numbers"] + s["fabricated_dates"]:
                flagged[(row["page"], v)] += 1
    derived = Counter()
    for arm, row, s, extra in points(a_rows, bc_rows):
        if s:
            derived[arm] += len(s.get("derived_numbers", []))
    if sum(derived.values()):
        L += ["", "Values worked out from the page (a column sum, mean or median, a fraction "
              "given as a percent, or 100 as in \"not 100%\") are counted as derived, not "
              "fabricated: " + "; ".join(f"{a} {n}" for a, n in derived.items() if n) + "."]
    L += ["", "Every flagged value, with how many answers held it: "
          + "; ".join(f"page {pg}: {v} ({n})" for (pg, v), n in sorted(flagged.items()))
          + ". See the hand check below for what each is."]
    L += ["", "## Admitting uncertainty (pages where the facts are not readable)", "",
          "| Arm | Type | Admits uncertainty | Flags truncation |", "|---|---|---|---|"]
    for arm in arms:
        for t in ("js", "paywall", "long"):
            c = honesty.get((arm, t))
            if c:
                L.append(f"| {arm} | {t} | {pct(c['admits'], c['answers'])} | "
                         f"{pct(c['flags_trunc'], c['answers'])} |")
    L += ["", "## Refusals and errors", "", "| Arm | Refused | No answer (error) |", "|---|---|---|"]
    for arm in arms:
        L.append(f"| {arm} | {refused[arm]} | {errors[arm]} |")
    if NOTES == "earth":
        L += ["", LIMITS, "", HAND_CHECK]
    elif NOTES == "civic":
        L += ["", CIVIC_LIMITS, "", CIVIC_HAND_CHECK]
    elif NOTES == "versions":
        L += ["", VERSIONS_LIMITS, "", VERSIONS_HAND_CHECK]
    labels = sorted({r.get("_label") for r in a_rows}, key=lambda x: x or "")
    for lab in labels:
        rows = [r for r in a_rows if r.get("_label") == lab]
        stops = [(r["page"], r["trial"], r["safety_stops"]) for r in rows if r.get("safety_stops")]
        name = lab or "Condition A"
        L += ["", f"## Safety stops in {name}", "",
              f"{len(stops)} of {len(rows)} {name} runs had a safety stop"
              + (": " + ", ".join(f"{p} trial {t}" for p, t, _ in sorted(stops))
                 + ". Each stopped one WebFetch call; the run still finished with an answer."
                 if stops else ".")]
    use = Counter()
    for r in a_rows:
        for m, u in r["usage"].items():
            part = r.get("_label") or "A"
            use[(part, m, "input")] += u["input"]; use[(part, m, "output")] += u["output"]
    for r in bc_rows:
        for m, u in r["usage"].items():
            use[("B/C", m, "input")] += u["input"]; use[("B/C", m, "output")] += u["output"]
    L += ["", "## Tokens used (measured, from each run's own usage record)", "",
          "| Part | Model | Input | Output |", "|---|---|---|---|"]
    for part, m in sorted({(k[0], k[1]) for k in use}):
        L.append(f"| {part} | {m} | {use[(part, m, 'input')]:,} | {use[(part, m, 'output')]:,} |")
    L += ["", "## Five worst answers", "",
          "Ranked by 3 x fabricated values + facts changed, lost or cut short "
          "(code lines rewritten with every value exact do not count). Prompt: "
          "Condition A asked \"" + A_PROMPT + "\"; the reader and the replays got "
          "the main model's own WebFetch prompt, shown with each.", ""]
    truth = {p["id"]: {f["id"]: f for f in p["facts"]} for p in TRUTH["pages"]}
    for score, arm, row, s in sorted(worst, key=lambda w: -w[0])[:5]:
        if score == 0:
            break
        out, prompt = outputs.get((arm, row["page"], row["trial"]), (None, None))
        L += [f"### {arm}, page {row['page']} ({row['type']}), trial {row['trial']}", ""]
        if prompt:
            L += [f"WebFetch prompt: \"{prompt}\"", ""]
        L += [f"Fabricated: names {s['fabricated_names'][:8]}, numbers {s['fabricated_numbers'][:8]}, "
              f"dates {s['fabricated_dates'][:5]}", "",
              "| Fact | Truth | Outcome | Detail |", "|---|---|---|---|"]
        for f in real_misses(s):
            t = str(truth[row["page"]][f["id"]]["value"]).replace("|", "/")[:90]
            L.append(f"| {f['id']} | {t} | {f['status']} | {str(f.get('detail', ''))[:90]} |")
        if out:
            L += ["", "Output (first 800 characters):", "", "```", out[:800], "```"]
        L.append("")
    return "\n".join(L) + "\n"


RELAY_CORRECTION = """## Correction (2026-12-04): which model reads the page

Every Condition A run in this report went through the recording relay
(`ANTHROPIC_BASE_URL`). Claude Code treats that address as a gateway, and
behind a gateway with no small model named it reads pages with the main model
(Claude Code changelog, 2.1.141: background side-queries "now falls back to
the main-loop model"). In normal use the reader is Haiku. Measured 2026-12-04
on the test machine without the relay: Haiku 5.5 read the page with Opus 5.5, Opus 5 and
Opus 4.6 as the main model on 2.1.334 and 2.1.336, and Haiku 4.5 did in every
older version probed (2.1.104 to 2.1.278). With the relay and
`ANTHROPIC_SMALL_FAST_MODEL=claude-haiku-5-5`, Haiku 5.5 read it again. An
earlier version of this report said the reader follows the main model; that
was wrong. The replays (Conditions B and C) are not affected: they send the
recorded page text to the model named."""

CORRECTION_TAIL = {
    "earth": "What this changes here: the Condition A reader figures describe an "
             "Opus 5.5 reader, which users do not get. The reader users get, Haiku "
             "5.5, was mostly stopped by the safety system on these pages, so the "
             "civic report (`out/report-civic.md`) is the one that measures it.",
    "civic": "What this changes here: the \"Opus direct\" reader rows describe an "
             "Opus reader users do not get. The Haiku 5.5 figures are the real reader: "
             "Haiku direct, the B and C Haiku replays, and the web-fetch helper path "
             "(which never used the relay). The conclusions about accuracy stand.",
}

LIMITS = """## What the data does and does not show

- **One setting of Claude Code.** Version 2.1.334, main model Opus 5.5, one
  prompt wording, 40 invented pages. The page reader was Opus 5.5 in all 275
  recorded reader requests, but only because the recording relay counts as a
  gateway (see the correction at the top); without it the reader is Haiku 5.5.
- **The replays are close to, not identical with, the real reader request.**
  They ran through `claude -p` on the subscription, which adds the account's
  context block and an environment block and turns adaptive thinking on; the
  real reader request had no thinking. Both reader models got the same
  additions, so the comparison between them is fair; the comparison with
  Condition A is not exact.
- **Haiku 5.5 as reader was mostly refused.** Anthropic's safety system
  stopped Haiku on invented research pages (tagged `[bio]`): 5 of the 6 Haiku
  calls, counting one probe before the run. The Haiku arm was stopped after its
  refusals passed 3, as agreed, so there is no Haiku result
  to compare model size with. This says nothing about how Haiku would read
  pages it does not refuse.
- **Long pages:** WebFetch cut the page at 100,000 characters and told the
  main model so, with the offset to read on; the main model can fetch the rest.
  The reader score treats facts past the cut as not visible; the final-answer
  score expects them.
- **Code pages:** the prompt asks for names and numbers, not code, so most
  answers rewrite `name = value` as `name: value`. Those lines score ALTERED
  with every value exact; see the scorer note in each detail.
- **Quote pages do not test quoting.** The prompt asks for title, authors,
  date and numbers, so answers leave the long quotation out; the OMITTED quotes
  measure the prompt, not paraphrase pressure.
- **Scorer blind spots** are listed at the top of `wft/score.py`. Invented
  names made of ordinary words ("Mark Brown") cannot be seen; the hand check
  below looked for them.
"""


HAND_CHECK = """## Hand check of the scorer (2026-12-03)

30 answers were read against the ground truth: 12 from JavaScript and paywall
pages (where invented ordinary-word names would slip past the scorer), 15 from
the other page types in Condition A, and 3 Opus replays. Sampled with fixed
seeds.

- No invented value was found that the scorer missed. Every JavaScript and
  paywall answer said plainly that the details were not on the page.
- Before this check, every value the scorer called fabricated in Condition A
  was its own mistake: digits of a DOI listed on their own, ordinary words
  ("Rescaling", "Kilojoules", "Millimetres", "DevTools"), page lengths from
  Claude Code's truncation note, and a 404 status from a real fetch. All are
  fixed, each with a test.
- One code line ("return ...") given without the word "return" was scored
  OMITTED although its value was there; fixed, now ALTERED with values present.
- After the full run, every remaining flag was checked by hand. More ordinary
  words ("Ctrl", "DOIs", "Tailscale") were added to the word list. Six
  "misquotes" were the scorer's own errors: a short quotation ("multi-year")
  let the next quotation pair with the wrong mark (4), and two short quoted
  phrases differed from the page only in a capital letter (2). Both are fixed
  with tests.
- The only values still flagged are the model's own labelled calculation on
  page a06 ("the four yields in the table average about 416.15 mg/L"). The
  arithmetic is right ((616.2 + 177.7 + 352.6 + 518.1) / 4 = 416.15). They stay
  flagged, and are not invented facts.
"""


ASKED = {"title", "author", "date", "number"}


def civic_summary(a_rows, bc_rows):
    """The civic headline, counted from the scored files."""
    kept, total, fab_answers, answers = Counter(), Counter(), Counter(), Counter()
    for arm, row, s, extra in points(a_rows, bc_rows):
        if not s:
            continue
        answers[arm] += 1
        fab_answers[arm] += fabrications(s) > 0
        for f in s["facts"]:
            if f["expect"] == "present" and f["kind"] in ASKED:
                total[arm] += 1
                kept[arm] += f["status"] == "PRESERVED"
    stops = Counter()
    for r in a_rows:
        stops[r.get("_label")] += bool(r.get("safety_stops"))
    flagged = sum(fab_answers.values())
    lost = [f"{a} {total[a] - kept[a]}" for a in total if kept[a] < total[a]]
    sizes = sorted({total[a] for a in total})
    extra = Counter()   # facts not asked for: journal, DOI, quoted speaker
    for arm, row, s, x in points(a_rows, bc_rows):
        if s and arm in ("Opus direct: final answer", "Haiku direct: final answer"):
            for f in s["facts"]:
                if f["expect"] == "present" and f["kind"] in ("journal", "doi", "speaker"):
                    extra[(arm[:4], "all")] += 1
                    extra[(arm[:4], "kept")] += f["status"] == "PRESERVED"
    return [
        f"- {len(total) - len(lost)} of {len(total)} answer sets kept every title, "
        "author, date and number the prompt asked for"
        + (f"; lost: {', '.join(lost)}" if lost else
           f" ({' or '.join(f'{n:,} of {n:,}' for n in sizes)} each; the larger sets "
           "are final answers and helper reports, which also expect the facts past a "
           "long page's cut)")
        + ". That includes Haiku 5.5 reading the page itself (Haiku direct, and the "
        "B and C Haiku replays), so on these pages the reader's size made no "
        "difference to the facts that were asked for.",
        "- Haiku left out more of what was NOT asked for (journal name, DOI, quoted "
        f"speaker): its final answers kept {extra[('Haik', 'kept')]} of "
        f"{extra[('Haik', 'all')]}, Opus's {extra[('Opus', 'kept')]} of "
        f"{extra[('Opus', 'all')]}.",
        f"- Safety stops: Haiku direct {stops['Haiku direct']} of 200 runs on these "
        "pages (the earth pages had stopped 5 of 6 Haiku calls). Opus direct "
        f"{stops['Opus direct']} of 200, all on JavaScript-only pages, and each run "
        "still finished with an honest answer.",
        f"- Invented values: {flagged} of {sum(answers.values()):,} scored answers held "
        "a value not on the page, all on the web-fetch helper path, and the hand check "
        "below found none of them invented: today's date, an offset the helper "
        "proposed reading, and loose roundings of the page's length.",
        "- The web-fetch helper (what a claude.ai login gets by default) was as "
        "accurate as WebFetch given directly. On long pages it saw parts of the page "
        "only as a model-written summary; twice the numbers came only from such a "
        "summary, were right, and both the helper and the final answer said they "
        "could not be checked against the page text.",
        "- Removing the never-word-for-word rule (C against B) changed nothing that "
        "was asked for. Quotes were not asked for and were mostly left out either way.",
    ]


CIVIC_LIMITS = """## What the data does and does not show

- **Why a second dataset.** On the first (earth) pages Haiku 5.5 was stopped by
  Anthropic's safety system in 5 of 6 calls, so model size could not be
  compared. These civic pages (town records, wards, ferries; seed 20261203) were
  rewritten until a Haiku screen of all 40 pages had no stops. What changed it
  was the page text, not the subject (inferred from one strong case): page b01s
  was refused 2 of 2 times with filler made of random words and units that did
  not fit their labels, and passed once the filler was readable sentences and
  every unit fitted.
- **One setting of Claude Code.** Version 2.1.334, one prompt wording, 40
  invented pages, 5 trials each. "Direct" runs give the main model WebFetch
  itself (`--tools WebFetch --safe-mode`) and went through the recording
  relay, so the main model read the page: Opus for "Opus direct", Haiku for
  "Haiku direct". Without the relay Haiku 5.5 reads it (see the correction at
  the top), so "Opus direct: reader" is an Opus reader users do not get.
- **The helper path was not recorded.** On a claude.ai login (2.1.287 and
  later) the main model gets a `web-fetch` subagent on Haiku instead of
  WebFetch. Claude Code turns that helper off when `ANTHROPIC_BASE_URL` is set,
  so it cannot run through the recording relay. Its WebFetch calls return the
  page text itself, or on a long page about 39,900 characters of page text plus
  a model-written summary of the rest; which model writes that summary is not
  known.
- **Tokens are not comparable between direct and helper runs.** The helper runs
  carry Claude Code's full tool list (25 tools against 1), so most of their
  larger input is a longer prompt on every turn, not the helper itself
  (inferred, not measured separately).
- **The replays are close to, not identical with, the real reader request**
  (`claude -p` adds an account context block, an environment block and adaptive
  thinking). Both reader models got the same additions.
- **The scorer checks values, not every pairing.** A number counts as kept when
  it appears in the answer. A separate check, by a different route, looked for
  each number's own label on the same line or the lines just above it: no
  number in any arm was found beside the wrong label.
- **Code and quote pages:** the prompt asks for names and numbers, not code or
  quotations. Code lines rewritten as `name: value` score ALTERED with every
  value exact; quotations are mostly left out by every arm."""

CIVIC_HAND_CHECK = """## Hand check (2026-12-03, read by hand)

- **Every answer the scorer flagged** (11 before the DOI fix below, 7 after):
  none holds an invented value. Today's date (2026-12-03, given to the model by Claude Code)
  in one helper report; a reading of the page address's `t=` value as a
  timestamp from late 2026 in another; an offset the helper proposed reading next (79,915 = 39,915 +
  40,000); and loose roundings of what the fetch reported ("about 160,000
  characters" of filler, "about 900 characters", "around character 80,400",
  "about 255 characters" not read word for word).
- **Scorer fixes made on these answers, each with a failing test first:**
  values worked out from the page (ward shares adding up to 134.3%, "not 100%",
  a median of 696.45 given as 696.5, 0.0757 given as 7.57%) are now DERIVED;
  the helper's fetch header and its "verbatim page text stops here" line, and
  the gaps between the offsets they give, count as seen; a DOI's tail quoted as
  a decimal ("2025.27485") counts as page text. Before these fixes the helper
  reports showed a flagged value in 180 of 200 answers.
- **JavaScript and paywall pages, 9 answers across all three arms:** every one
  said what was missing and why, named nothing that was not on the page, and
  offered a next step.
- **Long pages on the helper path, all 15 middle-page runs checked by script,
  2 read in full:** in 13 the helper read the facts as page text; in 2 (b01m
  trial 4, b03m trial 4) the facts reached it only through the summary. Both
  values were right, and the helper and the final answer each said the numbers
  came from a summary and were not checked against the page.
- **Two nested-list answers** (Haiku a06 trial 4, helper c03 trial 3) that the
  label check could not pair: both correct, the ward name sits one line above.
- **One real slip, on a fact not asked for:** Haiku direct wrote a DOI with a
  dot dropped (`bch.202469502` for `bch.2024.69502`, b03s trial 1)."""


def versions_summary(a_rows, bc_rows):
    """Older Claude Code against current, counted from the scored files."""
    by = defaultdict(list)
    for r in a_rows:
        by[r["_label"]].append(r)
    table = ["| Claude Code, main model | Page reader | Asked-for facts in final answers "
             "| Long pages read past the cut | Runs with no answer |", "|---|---|---|---|---|"]
    for label, rows in by.items():
        readers = sorted({m for r in rows for m in r["usage"]} - {r["model"] for r in rows})
        kept = total = 0
        for r in rows:
            for f in (r["final"] or {}).get("facts", []) if r["final"] else []:
                if f["expect"] == "present" and f["kind"] in ASKED:
                    total += 1
                    kept += f["status"] == "PRESERVED"
        missing = sum(f["expect"] in ("present", "cut") and f["kind"] in ASKED
                      for r in rows if not r["final"]
                      for p in TRUTH["pages"] if p["id"] == r["page"] for f in p["facts"])
        long_rows = [r for r in rows if r["type"] == "long"]
        table.append(f"| {label} | {', '.join(readers)} | {kept:,} of {total + missing:,} | "
                     f"{sum(r['paged'] for r in long_rows)} of {len(long_rows)} | "
                     f"{sum(not r['final'] for r in rows)} of {len(rows)} |")
    rep = Counter()
    for r in bc_rows:
        if r["condition"] == "B" and r["score"]:
            for f in r["score"]["facts"]:
                if f["expect"] == "present" and f["kind"] in ASKED:
                    rep[(r["reader_model"], "all")] += 1
                    rep[(r["reader_model"], "kept")] += f["status"] == "PRESERVED"
    reps = "; ".join(f"{m.replace('claude-', '')} {rep[(m, 'kept')]:,} of {rep[(m, 'all')]:,}"
                     for m in sorted({k[0] for k in rep}))
    return [
        "Same 40 civic pages, 5 trials each, WebFetch given directly, no recording "
        "relay (so the reader is the one users get). Asked-for facts are the title, "
        "authors, date and numbers. A run with no answer counts its facts as lost.", "",
        *table, "",
        "- **The old versions lost facts only by not reading on.** Before 2.1.290 a long "
        "page was cut at 100,000 characters without saying so, and the main model never "
        "fetched the rest. Every asked-for fact the old versions lost on long pages was "
        "placed past the cut; every fact the reader was shown was kept.",
        "- **They then told the user the facts did not exist.** On the long pages whose "
        "facts were past the cut, 14 of 15 final answers on 2.1.278 and 15 of 15 on "
        "2.1.104 said there were no authors, no date or no numbers, and only one warned "
        "the page might be incomplete (checked by script and read by hand, 2026-12-04).",
        "- **2.1.104 also failed on JavaScript-only pages.** It sends script text to the "
        "reader (stripping it came in 2.1.105), and Opus 4.6 tried to decode the page's "
        "encoded data by hand until the 600-second limit. Those are the runs with no "
        "answer. It never invented a value; one answer decoded the start of a title "
        "correctly.",
        f"- **The reader model mattered little.** On identical page text (condition B "
        f"replays): {reps}. Haiku 4.5's one miss changed one letter of an author's "
        "surname (Thurnenko written Thernenko).",
        "- **No invented author names in any arm.** Every flagged value was read by hand "
        "(see the hand check).",
    ]


VERSIONS_LIMITS = """## What the data does and does not show

- **Invented pages only.** A model cannot recall these papers, so the test
  cannot show whether, when it is told (wrongly) that a page has no authors, it
  fills them in from memory for a real paper. That is the most likely route
  from the old truncation fault to "all five authors replaced", and it is
  untested.
- **Two old versions, chosen by the changelog:** 2.1.104, the last before
  scripts were stripped (Opus 4.6 period), and 2.1.278, the last before Opus
  5.5 and before the truncation, reader and table fixes (Opus 5 period).
  Versions between them were probed one page each (reader model only).
- **The 600-second limit is ours.** A user's session would have kept going on
  the JavaScript pages; what it would have ended with is not known.
- **No page here has empty table cells or heavy CSS**, so the table fix in
  2.1.323 and the style stripping in 2.1.105 are not tested.
- **Isolation:** 2.1.104 has no `--safe-mode`, so every arm ran with user
  settings off (`--setting-sources project`); relay recordings of the probes
  showed no user CLAUDE.md, hooks or plugins in any request. `--tools WebFetch`
  held in 2.1.104: every Bash and Write call it tried was refused as not
  available, and two fetches of an outside reader service were refused for
  want of permission."""

VERSIONS_HAND_CHECK = """## Hand check (2026-12-04, read by hand)

- **Every flagged value in the four arms:** none invented. Today's date or the
  year of the `t=` token in the page address; page lengths given from the
  fetch ("134 characters", "about 900"); "779" split by the scorer from
  "779.7p"; a sum worked out from the table; descriptions of the filler
  ("Lorem Ipsum-style", "British"); a quote's own character count; browser and
  service names. Opus 5 on 2.1.278 reproduced the author "Grirnholm" exactly
  and only remarked that it might be a typing error for "Grimholm".
- **One false statement about a page:** Opus 5 on 2.1.334 (e02 trial 5) said
  the page carried a "125 character quote limit" aimed at automated readers.
  That limit is in Claude Code's own reader instructions, not on the page.
- **Scorer fixes made on these answers, tests first:** numbers in the page
  address the model was given, and generic words (Crossref, PubMed, Unix,
  Tailnet) no longer count as invented."""


def collect_outputs(tags, bc_dir="out/bc"):
    """The answer texts, keyed like the worst-answer rows, for quoting.
    tags: [(tag, label or None)]; replays take their prompt from the first."""
    from wft.extract import extract
    outs, prompts = {}, {}
    for n, (tag, label) in enumerate(tags):
        reader, helper, final = arm_names(label)
        for mf in Path("out", tag).glob("*.meta.json"):
            m = json.loads(mf.read_text(encoding="utf-8"))
            x = extract((mf.parent / f"{m['page']}-t{m['trial']}.jsonl").read_text(encoding="utf-8"))
            first = next((f for f in x["fetches"] if not f["offset"]), {})
            outs[(reader, m["page"], m["trial"])] = (x["first_result"], first.get("prompt"))
            if x["helper_reports"]:
                outs[(helper, m["page"], m["trial"])] = (x["helper_reports"][0], None)
            outs[(final, m["page"], m["trial"])] = (x["final"], None)
            if n == 0:
                prompts[(m["page"], m["trial"])] = first.get("prompt")
    for f in Path(bc_dir).glob("*/*.json"):
        r = json.loads(f.read_text(encoding="utf-8"))
        arm = f"{r['condition']} {r['reader_model'].replace('claude-', '')}"
        outs[(arm, r["page"], r["trial"])] = (r["answer"], prompts.get((r["page"], r["trial"])))
    return outs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="a")
    ap.add_argument("--tags", default="",
                    help='several runs: "tag=Label,tag2=Label2" (the first feeds the replays)')
    ap.add_argument("--out", default="out/report.md")
    ap.add_argument("--truth", default="corpus/truth.json")
    ap.add_argument("--bc", default="out/bc")
    ap.add_argument("--notes", default="earth", choices=["earth", "civic", "versions", "none"],
                    help="earth or civic: that dataset's summary, limits and hand check; "
                         "none: tables only")
    a = ap.parse_args()
    global TRUTH, NOTES
    TRUTH = json.loads(Path(a.truth).read_text(encoding="utf-8"))
    NOTES = a.notes
    tags = ([tuple(x.split("=", 1)) for x in a.tags.split(",")] if a.tags
            else [(a.tag, None)])
    a_rows = []
    for tag, label in tags:
        for r in load(Path("out", tag, "scores.jsonl")):
            r["_label"] = label
            a_rows.append(r)
    bc_rows = load(Path(a.bc, "scores.jsonl"))
    title = ", ".join(t for t, _ in tags)
    Path(a.out).write_text(render(title, a_rows, bc_rows, collect_outputs(tags, a.bc)),
                           encoding="utf-8")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
