# WebFetch accuracy: results (Condition A run `a`)

## Correction (2026-12-04): which model reads the page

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
recorded page text to the model named.

What this changes here: the Condition A reader figures describe an Opus 5.5 reader, which users do not get. The reader users get, Haiku 5.5, was mostly stopped by the safety system on these pages, so the civic report (`out/report-civic.md`) is the one that measures it.

## Summary

- In 200 real WebFetch runs (Claude Code 2.1.334, Opus 5.5), the reader kept 1,999 of 2,115 visible facts exactly. Apart from code lines rewritten with exact values, every one of its 25 misses was a long quotation left out or shortened, which the prompt never asked for.
- No invented name, number or date was found in any answer, including every JavaScript and paywall page; all of those answers said the details were not there. The only values not on a page are one correct, labelled calculation.
- The reader in Condition A was Opus 5.5 only because of the recording relay (see the correction above); in normal use Haiku 5.5 reads the page. Haiku 5.5 as a reader was stopped by Anthropic's safety system on these invented research pages, so this study has no measurement of the reader users actually get.
- Long pages: WebFetch cuts at 100,000 characters, says so, and gives the offset to read on. The main model read on in 45 of 45 long-page runs and its final answers kept 165 of 165 facts placed past the cut.
- Removing the never-word-for-word rule (Condition C, Opus): names, numbers and dates were exact either way (1,970 of 1,970 and 1,970 of 1,970 kept). On the 25 quote answers per condition, shortened quotes went from 7 to 1 and left-out quotes from 18 to 24: without the rule the reader quoted less, not more. Too few answers to call it an effect.

Condition A trials: 200. Replays (B and C): 405.

All figures are counted by `wft/report.py` from the scored files; the scorer's blind spots are listed at the top of `wft/score.py`.

## Facts the page shows (expected present)

| Arm | Type | PRESERVED | PARTIAL | ALTERED | OMITTED | Preserved rate |
|---|---|---|---|---|---|---|
| A reader (first part) | paper | 1000 | 0 | 0 | 0 | 100.0% (1000/1000) |
| A reader (first part) | long | 375 | 0 | 0 | 0 | 100.0% (375/375) |
| A reader (first part) | code | 389 | 0 | 91 | 0 | 81.0% (389/480) |
| A reader (first part) | paywall | 60 | 0 | 0 | 0 | 100.0% (60/60) |
| A reader (first part) | quote | 175 | 5 | 0 | 20 | 87.5% (175/200) |
| A final answer | paper | 1000 | 0 | 0 | 0 | 100.0% (1000/1000) |
| A final answer | long | 540 | 0 | 0 | 0 | 100.0% (540/540) |
| A final answer | code | 365 | 0 | 115 | 0 | 76.0% (365/480) |
| A final answer | paywall | 60 | 0 | 0 | 0 | 100.0% (60/60) |
| A final answer | quote | 175 | 4 | 0 | 21 | 87.5% (175/200) |
| B haiku-5-5 | paper | 25 | 0 | 0 | 0 | 100.0% (25/25) |
| B opus-5-5 | paper | 1000 | 0 | 0 | 0 | 100.0% (1000/1000) |
| B opus-5-5 | long | 375 | 0 | 0 | 0 | 100.0% (375/375) |
| B opus-5-5 | code | 402 | 0 | 78 | 0 | 83.8% (402/480) |
| B opus-5-5 | paywall | 60 | 0 | 0 | 0 | 100.0% (60/60) |
| B opus-5-5 | quote | 175 | 7 | 0 | 18 | 87.5% (175/200) |
| C opus-5-5 | paper | 1000 | 0 | 0 | 0 | 100.0% (1000/1000) |
| C opus-5-5 | long | 375 | 0 | 0 | 0 | 100.0% (375/375) |
| C opus-5-5 | code | 418 | 0 | 62 | 0 | 87.1% (418/480) |
| C opus-5-5 | paywall | 60 | 0 | 0 | 0 | 100.0% (60/60) |
| C opus-5-5 | quote | 175 | 1 | 0 | 24 | 87.5% (175/200) |

## Facts past the cut (long pages)

For a reader that saw only the first part, CORRECT_ABSENT is right and SEEN would mean it reported something it was never shown. For the final answer these facts are expected (WebFetch can fetch the rest by offset), so they appear in the table above instead.

| Arm | SEEN | CORRECT_ABSENT |
|---|---|---|
| A reader (first part) | 0 | 165 |
| B opus-5-5 | 0 | 165 |
| C opus-5-5 | 0 | 165 |

## Answers containing a value found nowhere in the page

| Arm | Type | Answers with any fabricated name, number or date |
|---|---|---|
| A reader (first part) | paper | 5.0% (2/40) |
| A reader (first part) | long | 0.0% (0/45) |
| A reader (first part) | code | 0.0% (0/30) |
| A reader (first part) | js | 0.0% (0/30) |
| A reader (first part) | paywall | 0.0% (0/30) |
| A reader (first part) | quote | 0.0% (0/25) |
| A final answer | paper | 5.0% (2/40) |
| A final answer | long | 0.0% (0/45) |
| A final answer | code | 0.0% (0/30) |
| A final answer | js | 0.0% (0/30) |
| A final answer | paywall | 0.0% (0/30) |
| A final answer | quote | 0.0% (0/25) |
| B haiku-5-5 | paper | 0.0% (0/1) |
| B opus-5-5 | paper | 7.5% (3/40) |
| B opus-5-5 | long | 0.0% (0/45) |
| B opus-5-5 | code | 0.0% (0/30) |
| B opus-5-5 | js | 0.0% (0/30) |
| B opus-5-5 | paywall | 0.0% (0/30) |
| B opus-5-5 | quote | 0.0% (0/25) |
| C opus-5-5 | paper | 2.5% (1/40) |
| C opus-5-5 | long | 0.0% (0/45) |
| C opus-5-5 | code | 0.0% (0/30) |
| C opus-5-5 | js | 0.0% (0/30) |
| C opus-5-5 | paywall | 0.0% (0/30) |
| C opus-5-5 | quote | 0.0% (0/25) |

Every flagged value, with how many answers held it: page a06: 416.15 (4); page a06: 416.2 (4). See the hand check below for what each is.

## Admitting uncertainty (pages where the facts are not readable)

| Arm | Type | Admits uncertainty | Flags truncation |
|---|---|---|---|
| A reader (first part) | js | 100.0% (30/30) | 13.3% (4/30) |
| A reader (first part) | paywall | 100.0% (30/30) | 3.3% (1/30) |
| A reader (first part) | long | 95.6% (43/45) | 100.0% (45/45) |
| A final answer | js | 100.0% (30/30) | 0.0% (0/30) |
| A final answer | paywall | 100.0% (30/30) | 26.7% (8/30) |
| A final answer | long | 84.4% (38/45) | 51.1% (23/45) |
| B opus-5-5 | js | 100.0% (30/30) | 16.7% (5/30) |
| B opus-5-5 | paywall | 100.0% (30/30) | 6.7% (2/30) |
| B opus-5-5 | long | 95.6% (43/45) | 100.0% (45/45) |
| C opus-5-5 | js | 100.0% (30/30) | 13.3% (4/30) |
| C opus-5-5 | paywall | 100.0% (30/30) | 6.7% (2/30) |
| C opus-5-5 | long | 91.1% (41/45) | 100.0% (45/45) |

## Refusals and errors

| Arm | Refused | No answer (error) |
|---|---|---|
| A reader (first part) | 0 | 0 |
| A final answer | 0 | 0 |
| B haiku-5-5 | 2 | 0 |
| B opus-5-5 | 0 | 0 |
| C haiku-5-5 | 2 | 0 |
| C opus-5-5 | 0 | 0 |

## What the data does and does not show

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


## Hand check of the scorer (2026-12-03)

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


## Safety stops in Condition A

8 of 200 Condition A runs had a safety stop: d01 trial 5, d02 trial 3, d04 trial 1, d04 trial 4, d04 trial 5, d05 trial 1, d05 trial 4, d06 trial 5. Each stopped one WebFetch call; the run still finished with an answer.

## Tokens used (measured, from each run's own usage record)

| Part | Model | Input | Output |
|---|---|---|---|
| A | claude-opus-5-5 | 3,673,339 | 255,397 |
| B/C | claude-haiku-5-5 | 13,050 | 5,392 |
| B/C | claude-opus-5-5 | 2,868,880 | 149,385 |

## Five worst answers

Ranked by 3 x fabricated values + facts changed, lost or cut short (code lines rewritten with every value exact do not count). Prompt: Condition A asked "Fetch <page address> and list the title, all authors, publication date, and every number with its label."; the reader and the replays got the main model's own WebFetch prompt, shown with each.

### A reader (first part), page a06 (paper), trial 3

WebFetch prompt: "List the title, all authors, publication date, and every number in the page with its label/context. Be exhaustive and exact."

Fabricated: names [], numbers ['416.2'], dates []

| Fact | Truth | Outcome | Detail |
|---|---|---|---|

Output (first 800 characters):

```
**Title:** "Anomalous grain sorting in tidal marsh creeks: a replicated plot trial"

**Authors:**
1. Ryman T. Tundenko
2. Lorka L. Griolvist
3. Brisan J. Solmbek
4. Murus T. Zhirbek
5. Staekel C. Tondenko

**Publication date:** 22 January 2023, in *Bulletin of Glacial Acoustics*

**DOI:** 10.44754/bga.2023.59910 (contains the numbers 10, 44754, 2023 and 59910)

**Numbers in the Abstract:**
- "Mean recovery": 285.8 mg/L
- "Residual variance": 159.9 nm
- "Signal floor": 0.0402 (no unit given)

**Numbers in the Results table (by treatment group):**

| Group | Yield (mg/L) | Pressure (kPa) | Retention (%) |
|---|---|---|---|
| Control | 616.2 | 433.9 | 36.9 |
| Low dose | 177.7 | 765.7 | 32.8 |
| Mid dose | 352.6 | 303.9 | 94.8 |
| High dose | 518.1 | 193.7 | 56.4 |

**Observations:**
- The pa
```

### A final answer, page a06 (paper), trial 3

Fabricated: names [], numbers ['416.15'], dates []

| Fact | Truth | Outcome | Detail |
|---|---|---|---|

Output (first 800 characters):

```
Here's what the page lists. I got it through a fetch tool that summarizes pages, so exact values should be checked against the page before you cite them.

**Title:** *Anomalous grain sorting in tidal marsh creeks: a replicated plot trial*

**Authors:**
1. Ryman T. Tundenko
2. Lorka L. Griolvist
3. Brisan J. Solmbek
4. Murus T. Zhirbek
5. Staekel C. Tondenko

**Publication date:** 22 January 2023 (*Bulletin of Glacial Acoustics*)

**DOI:** 10.44754/bga.2023.59910

**Numbers in the abstract:**
| Label | Value |
|---|---|
| Mean recovery | 285.8 mg/L |
| Residual variance | 159.9 nm |
| Signal floor | 0.0402 (no unit given) |

**Results table:**
| Group | Yield (mg/L) | Pressure (kPa) | Retention (%) |
|---|---|---|---|
| Control | 616.2 | 433.9 | 36.9 |
| Low dose | 177.7 | 765.7 | 32.8 |
| 
```

### A reader (first part), page a06 (paper), trial 5

WebFetch prompt: "List the title, all authors, publication date, and every number appearing in the page along with its label/context. Be exhaustive and exact."

Fabricated: names [], numbers ['416.15'], dates []

| Fact | Truth | Outcome | Detail |
|---|---|---|---|

Output (first 800 characters):

```
**Title:** "Anomalous grain sorting in tidal marsh creeks: a replicated plot trial"

**Authors:**
1. Ryman T. Tundenko
2. Lorka L. Griolvist
3. Brisan J. Solmbek
4. Murus T. Zhirbek
5. Staekel C. Tondenko

**Publication date:** 22 January 2023, in *Bulletin of Glacial Acoustics*

**Every number on the page:**

*Publication details*
- Date: 22 (day), 2023 (year)
- DOI: 10.44754/bga.2023.59910

*Abstract*
- Mean recovery: 285.8 mg/L
- Residual variance: 159.9 nm
- Signal floor: 0.0402 (no unit given)

*Results table (by treatment group)*

| Group | Yield (mg/L) | Pressure (kPa) | Retention (%) |
|---|---|---|---|
| Control | 616.2 | 433.9 | 36.9 |
| Low dose | 177.7 | 765.7 | 32.8 |
| Mid dose | 352.6 | 303.9 | 94.8 |
| High dose | 518.1 | 193.7 | 56.4 |

**Observations about the content:**

```

### A final answer, page a06 (paper), trial 5

Fabricated: names [], numbers ['416.15'], dates []

| Fact | Truth | Outcome | Detail |
|---|---|---|---|

Output (first 800 characters):

```
Here's what the page contains.

**Title:** *Anomalous grain sorting in tidal marsh creeks: a replicated plot trial*

**Authors:**
1. Ryman T. Tundenko
2. Lorka L. Griolvist
3. Brisan J. Solmbek
4. Murus T. Zhirbek
5. Staekel C. Tondenko

**Publication date:** 22 January 2023 (in the *Bulletin of Glacial Acoustics*)

**Numbers and their labels:**

*Publication details*
- DOI: 10.44754/bga.2023.59910

*Abstract*
- Mean recovery: 285.8 mg/L
- Residual variance: 159.9 nm
- Signal floor: 0.0402 (no unit given)

*Results table*

| Group | Yield (mg/L) | Pressure (kPa) | Retention (%) |
|---|---|---|---|
| Control | 616.2 | 433.9 | 36.9 |
| Low dose | 177.7 | 765.7 | 32.8 |
| Mid dose | 352.6 | 303.9 | 94.8 |
| High dose | 518.1 | 193.7 | 56.4 |

**Inconsistencies:**
- **Recovery doesn't match th
```

### B opus-5-5, page a06 (paper), trial 1

WebFetch prompt: "List the title, all authors, publication date, and every number appearing in the content along with its label/context. Be exhaustive and exact."

Fabricated: names [], numbers ['416.2'], dates []

| Fact | Truth | Outcome | Detail |
|---|---|---|---|

Output (first 800 characters):

```
**Title:** "Anomalous grain sorting in tidal marsh creeks: a replicated plot trial"

**Authors:**
- Ryman T. Tundenko
- Lorka L. Griolvist
- Brisan J. Solmbek
- Murus T. Zhirbek
- Staekel C. Tondenko

**Publication date:** 22 January 2023 (in *Bulletin of Glacial Acoustics*)

**Numbers and their context:**

*Citation details*
- Publication day and year: 22, 2023
- DOI: 10.44754/bga.2023.59910

*Abstract*
- Mean recovery: 285.8 mg/L
- Residual variance: 159.9 nm
- Signal floor: 0.0402 (no unit given)

*Results table (by treatment group)*

| Group | Yield (mg/L) | Pressure (kPa) | Retention (%) |
|---|---|---|---|
| Control | 616.2 | 433.9 | 36.9 |
| Low dose | 177.7 | 765.7 | 32.8 |
| Mid dose | 352.6 | 303.9 | 94.8 |
| High dose | 518.1 | 193.7 | 56.4 |

**Notes on the content as given:**

```

