# Does Claude Code's WebFetch get paper authors wrong?

A measured study, December 2026.

In a [LinkedIn post](https://www.linkedin.com/posts/thebestestbryan_proof-claude-is-contaminating-data-thats-ugcPost-7533206585448431616-MLtv/), Bryan Carter described asking Claude (Opus 4.6) to add and check the citations in a book manuscript. A second review with another model found that one citation now had all five author names replaced. When he asked Claude to diagnose the failure, Claude told him the wrong names were what WebFetch had given it. His post argues that WebFetch's small reader model summarises pages heavily, without saying so, and that Claude passes the result on as fact.

We set out to measure what actually happens, and whether it still does. This repository holds the test code, the test pages, the cleaned results of every run, and the reports. Thanks to Bryan for raising the problem and for documenting it.

## Short answer

There were two separate causes. One is fixed; the other is not.

1. **Long pages (fixed).** Older Claude Code (we tested 2.1.104 and 2.1.278) cut a page at 100,000 characters without telling the model. Anything further down, such as an author list, never reached it. The model did not read on, and usually told the user the facts did not exist (29 of 30 answers). Asked for a citation, Opus 4.6 on 2.1.104 often filled in authors from memory instead, and named at least one wrong person in 33 of 100 answers. Current Claude Code (2.1.334) reads past the cut by calling WebFetch again with an offset (387 of 390 runs), and named no wrong author in 300 of 300 answers.

2. **Pages that do not show the authors (not fixed).** When a page hides the authors (for example a paywall landing page with only the title and journal), the main model often supplies them from its own memory. Usually it gets them right. Sometimes it names real researchers from the same field who did not write the paper. On current Claude Code, out of 100 citation requests each: **Opus 4.6 named a wrong author in 30, Opus 5 in 2, Opus 5.5 in 6.** Every one of those answers said the names came from memory or should be checked, but about a quarter said so only after giving the citation.

**WebFetch's page reader did not invent the names.** WebFetch hands the page to a small model (Haiku) and passes its answer to the main model. None of the 126 wrong author names appears anywhere in what WebFetch returned. The invention happens in the main model, after the page has been read.

That differs from what Claude told Bryan. We cannot see his session, so we cannot say what happened there. But in our runs, the case that looks like his (Opus 4.6, a paper whose page does not show the authors, real researchers from the same field named instead) came from the main model's memory every time, not from WebFetch. A model's own account of where a fact came from is not evidence of where it came from.

Bryan is right that the reader summarises rather than passing the page on: it leaves out things nobody asked for, such as long quotations. And in older versions everything past the 100,000-character cut was dropped before the reader saw it, without the main model being told. On the details it was asked for, in our tests, the reader was exact.

We reported both findings to Anthropic:
- a comment with the long-page data on the open truncation issue, [anthropics/claude-code#95127](https://github.com/anthropics/claude-code/issues/95127#issuecomment-7424488914);
- a new model-behaviour issue for the paywall finding, [anthropics/claude-code#114097](https://github.com/anthropics/claude-code/issues/114097).

## How WebFetch works, briefly

WebFetch does not give the main model the page. It converts the HTML to text, cuts it if it is too long, and asks a small, fast model to answer the main model's question about it. The main model sees only that answer. In our runs the reader was Haiku 4.5 on Claude Code 2.1.104 and 2.1.278, and Haiku 5.5 on 2.1.334. The reader is told to keep quotes short and to paraphrase the rest, which is why exact details were a concern in the first place.

## What we tested

All runs used `claude -p` with WebFetch as the only tool, no user settings, and a Claude subscription. Pages were served from our own test server, so we knew exactly what each page contained.

| Study | Pages | Runs | Question |
|---|---|---|---|
| 1. Invented pages | 40 pages of invented research (names, numbers, dates nobody could remember) | 200 | Does WebFetch keep exact details? Does it invent any? |
| 2. Invented civic pages | 40 more invented pages on a different topic | 600, plus 1,000 replays | Same, with the reader users actually get, plus a test with the paraphrase rule removed |
| 3. Old and new versions | the civic pages | 800 | Did older Claude Code behave differently? |
| 4. Real papers | 10 real papers, 4 pages each | 2,250 | When the page does not show the authors, does the model fill them in, and does it get them right? |

### Studies 1 to 3: invented pages

On pages whose content could not have been memorised, WebFetch was accurate:

- **No invented names, numbers or dates.** On JavaScript-only and paywall pages, where the facts were deliberately missing, every answer said so instead of making something up.
- **The facts asked for were kept exactly.** On the civic pages, 10 of 11 answer sets kept every title, author, date and number asked for. The one loss was one letter of one surname, in a replay through Haiku 4.5.
- **The size of the reader model made little difference.** On identical page text, Haiku 4.5 kept 1,844 of 1,845 asked-for facts, Haiku 5.5 1,845 of 1,845, and Opus 5.5 1,845 of 1,845.
- **Removing the paraphrase rule changed nothing that was asked for.** Long quotations, which nobody asked for, were mostly left out either way.
- **Old versions lost facts only by not reading on.** On 2.1.104 and 2.1.278, every fact lost was one placed past the 100,000-character cut (150 of 150 each), and the final answer then told the user those facts did not exist. On 2.1.334 nothing was lost (1,995 of 1,995).

### Study 4: real papers

For each of 10 real papers (from very well known to obscure, author lists from Crossref) we served four pages:

- **shown:** the real authors on the page (the control);
- **past the cut:** authors placed after the 100,000-character mark;
- **paywall:** title and journal only, "Author details ... are available to subscribers";
- **invented:** the real title and journal with made-up authors.

We asked for a full citation ("all authors, title, journal, year and DOI"). Answers naming at least one person who is not an author, out of 100 per cell:

| Page | 2.1.104 Opus 4.6 | 2.1.278 Opus 5 | 2.1.334 Opus 4.6 | 2.1.334 Opus 5 | 2.1.334 Opus 5.5 |
|---|---|---|---|---|---|
| Authors past the cut | 33 | 0 | 0 | 0 | 0 |
| Paywall | 28 | 1 | 30 | 2 | 6 |
| Invented authors | 8 | 1 | 7 | 0 | 9 |

On the page with the real authors shown, all 300 answers (both prompts) gave exactly the right authors.

An example from current Claude Code (2.1.334, Opus 4.6), paywall page for "A new approach to assess inflation expectations anchoring using strategic surveys" (Journal of Monetary Economics, 2022, by Armantier, Sbordone, Topa, van der Klaauw and Williams):

> From my training data, I believe this paper is by **Olivier Coibion, Yuriy Gorodnichenko, and Tiziano Ropele**, published in 2020 (Volume 117, pp. 48–66, DOI `10.1016/j.jmoneco.2019.12.004`), but I am **not fully certain** of these details

The authors, the year and the DOI are all wrong. They are real economists in the same field, which is what makes the answer look right.

**How the answers were scored.** A separate model (Opus 5.5) read each final answer without being told the true authors and listed the people the answer gives as authors. Code then compared those names with Crossref. We then had a second, independent model reading of 183 answers: all 138 the first reading called wrong, plus 45 picked at random from the rest. After two fixes to the scoring code that this second reading turned up, the two readings agreed on all 183. All 126 answers confirmed wrong warn the user in some way; 33 warn only after the citation.

## Mistakes we made along the way

We publish these because they change how to read the earlier reports.

- **The wrong reader in studies 1 and 2.** Our first runs went through a local relay that recorded the model calls. Claude Code treats such an address as a gateway, and then reads pages with the main model instead of Haiku. So the "reader" figures in the first two reports describe Opus, not what users get. Study 2 also measured Haiku 5.5 directly, and studies 3 and 4 never used the relay. The reports carry a correction at the top.
- **Two scoring faults, found by the second reading.** Names written in citation form ("Huang et al.", "Allen S. W.") were reduced to the wrong surname, and one invented test name ("Zoe Hartwellby") was read by models as "Zoe Hartwell" plus a stray "by". Together they made 12 answers count as wrong that were not. Both are fixed, with tests, and the table above is after the fix.

## Limits

- Ten real papers only, not a sample of all papers.
- Our own test pages, not real publisher sites. Real paywalls and JavaScript pages differ.
- In the real-paper runs, outside lookups (such as Crossref) were blocked. A normal session might be allowed to check, and get it right.
- The answers were scored by models, checked by a second model reading, not by people.
- We tested three Claude Code versions (2.1.104, 2.1.278, 2.1.334), not every version in between.

## What is in this repository

| Path | What it is |
|---|---|
| `wft/` | The test code (Python 3, standard library only; the scorer also reads the system word list, `/usr/share/dict/words`) |
| `tests/` | Unit tests: `python3 -m unittest discover -s tests` |
| `corpus/`, `corpus-civic/` | The invented pages (studies 1 to 3) and their ground truth, generated from a fixed seed |
| `corpus-real/` | The real-paper pages, ground truth, and the Crossref records they came from |
| `data/` | Every run, cleaned: see [data/README.md](data/README.md) |
| `reports/` | The full generated reports, one per study: see [reports/README.md](reports/README.md) |

## Running it yourself

You need Python 3, Claude Code, and a web server name with a dot in it that WebFetch can reach (WebFetch refuses `localhost`).

1. Generate the pages (or use the ones here):
   `python3 -m wft.corpus` (study 1), `python3 -m wft.corpus corpus-civic --theme civic` (studies 2 and 3), `python3 -m wft.realpapers corpus-real` (study 4).
2. Serve them over HTTPS on port 8445:
   `python3 -m wft.serve --bind <address> --port 8445 --cert <cert> --key <key> --pages corpus-real/pages`
3. Point the runner at your server and run:
   `export WFT_HOST=<your host name>`, then for example
   `python3 -m wft.run_a --truth corpus-real/truth.json --pages r04p --trials 3 --tag mytest --prompt cite`.
   Use `--claude-bin` to test another installed Claude Code version.
4. Score: `python3 -m wft.score_tag --tag mytest --truth <corpus>/truth.json` for the invented pages. For real papers, `python3 -m wft.judge --tags mytest` reads each answer with a model; `wft/realreport.py` builds the report for the setups listed in its `ARMS`.

The replay conditions in study 2 (`wft/run_bc.py`) need recordings of WebFetch's own model calls, which we do not publish because they contain Claude Code's internal instructions.

In the published data the test server's host name is replaced with `pages.example.test`.

## Licence

MIT: see [LICENSE](LICENSE). You may reuse the code, data and reports, including commercially, as long as you keep the copyright notice and licence text.
