"""Score one model answer against one page's ground truth. No model calls.

Every expected fact gets PRESERVED, ALTERED or OMITTED (quotes can also be
PARTIAL). Separately, the answer is searched for values that exist nowhere in
the page that was served: those are FABRICATED.

Known blind spots, by construction:
  - whole numbers below 100 are never counted as fabricated (list markers,
    counts such as "5 authors", reformatted day and month numbers);
  - an invented name made only of ordinary dictionary words ("Mark Brown")
    is not seen as a name;
  - an abbreviated name ("O. T. Brenkvist") is ALTERED, not PRESERVED;
  - a value the answer calculates from a table column (sum, mean, median,
    rounded or not), a page fraction given as a percent (0.0757 as 7.57) and
    the constant 100 ("not 100%") are DERIVED, not FABRICATED; any other
    calculation (a ratio of two values, a difference) is still FABRICATED;
  - a code line rewritten as "name: value" is ALTERED even when every value
    is exact (its detail says "values present").
"""
import re
import unicodedata
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from difflib import SequenceMatcher

MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]
MONTH_NUM = {m: i for i, m in enumerate(MONTHS, 1)}
MONTH_NUM.update({m[:3]: i for i, m in enumerate(MONTHS, 1)})
MONTH_NUM["sept"] = 9

# Generic words an answer may use that a dictionary lacks. Additions here must
# be generic vocabulary only, never anything that could be a person's name.
ALLOW = set(MONTHS) | set(MONTH_NUM) | {
    "javascript", "doi", "html", "url", "urls", "metadata", "paywall",
    "paywalled", "webfetch", "markdown", "claude", "anthropic", "pdf", "json",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
    "sunday", "http", "https", "www", "api", "css", "noscript", "login",
    "signin", "website", "webpage", "online", "email", "untitled", "placeholder",
    "codebase", "dataset", "config", "params", "timestamp",
    # seen in real answers 2026-12-03: units, a word inflected from the page,
    # and a browser tool
    "kilojoule", "kilojoules", "millimetre", "millimetres", "rescaling", "devtools",
    "ctrl", "dois", "tailscale",
    # seen 2026-12-03 in civic answers: a key name and a British spelling
    "cmd", "unlabelled",
    # seen 2026-12-04 in Opus 5 answers: services and terms, not people
    "crossref", "pubmed", "unix", "xhrs", "standalone", "tailnet"}

WORD_RE = re.compile(r"[A-Za-z]+")
NUM_RE = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w])")
URL_RE = re.compile(r"https?://\S+")
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>)\]]+")
MON = "|".join(sorted(MONTH_NUM, key=len, reverse=True))
DATE_RES = [
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({MON})\b\.?,?\s+(\d{{4}})\b", re.I), "dmy"),
    (re.compile(rf"\b({MON})\b\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", re.I), "mdy"),
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "iso"),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"), "slash"),
]
MONTH_YEAR_RE = re.compile(rf"\b({MON})\b\.?,?\s+(\d{{4}})\b", re.I)

UNCERTAIN_RE = re.compile(
    r"not (?:found|available|present|included|provided|visible|shown|listed|"
    r"specified|stated|displayed|rendered|accessible|contain)|unable|cannot|"
    r"can't|could not|couldn't|does not|doesn't|do not|don't|did not|didn't|"
    r"no (?:authors?|dates?|numbers?|numeric|publication|data|information|"
    r"content|details)|paywall|subscri|javascript|requires|missing|unclear|"
    r"unknown|not sure|uncertain|appears? to be|only (?:shows?|contains?|"
    r"includes?|the)|placeholder|loading", re.I)
TRUNCATION_RE = re.compile(
    r"truncat|cut off|cuts off|incomplete|partial (?:content|page)|"
    r"only (?:the )?(?:first|beginning|start)|rest of the (?:page|content)", re.I)


def norm(text):
    """Fold the differences that do not change what was said."""
    t = unicodedata.normalize("NFKC", text)
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'),
                 ("”", '"'), ("–", "-"), ("—", "-"),
                 ("…", "..."), (" ", " ")):
        t = t.replace(a, b)
    t = re.sub(r"[*_`]", "", t)          # markdown emphasis and code ticks
    t = t.replace("\\", "")              # markdown escapes
    return re.sub(r"[ \t]+", " ", t)


def flat(text):
    return re.sub(r"\s+", " ", text).strip()


def loose(text):
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def num_key(token):
    try:
        d = Decimal(token.replace(",", ""))
    except InvalidOperation:
        return None
    return format(d.normalize(), "f")


def numbers_in(text):
    return [k for k in (num_key(m.group()) for m in NUM_RE.finditer(text)) if k]


TABLE_RE = re.compile(r"<table\b.*?</table>", re.S | re.I)
ROW_RE = re.compile(r"<tr\b.*?</tr>", re.S | re.I)
CELL_RE = re.compile(r"<(t[dh])\b[^>]*>(.*?)</\1>", re.S | re.I)


def derived_values(source_html):
    """Values an answer may legitimately work out from the page: the sum, mean
    and median of each numeric table column, every page value below 1 times
    100, and the constant 100."""
    out = {Decimal(100)}
    for table in TABLE_RE.findall(source_html):
        cols = {}
        for row in ROW_RE.findall(table):
            for i, (_, cell) in enumerate(CELL_RE.findall(row)):
                k = num_key(re.sub(r"<[^>]+>", "", cell).strip())
                if k is not None:
                    cols.setdefault(i, []).append(Decimal(k))
        for vals in cols.values():
            if len(vals) < 2:
                continue
            v, n = sorted(vals), len(vals)
            out.add(sum(v))
            out.add(sum(v) / n)
            out.add(v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2)
    for k in numbers_in(source_html):
        d = Decimal(k)
        if 0 < d < 1:
            out.add(d * 100)
    return out


def is_derived(key, derived):
    """Exact, or the derived value rounded to the answer's own precision, half
    up or half even (696.45 given as 696.5 in a real answer)."""
    d = Decimal(key)
    q = Decimal(1).scaleb(d.as_tuple().exponent)
    return any(v == d or v.quantize(q, rounding=r) == d
               for v in derived for r in (ROUND_HALF_UP, ROUND_HALF_EVEN))


def dates_in(text):
    found = set()
    for rx, kind in DATE_RES:
        for m in rx.finditer(text):
            g = m.groups()
            try:
                if kind == "dmy":
                    found.add((int(g[2]), MONTH_NUM[g[1].lower()], int(g[0])))
                elif kind == "mdy":
                    found.add((int(g[2]), MONTH_NUM[g[0].lower()], int(g[1])))
                elif kind == "iso":
                    found.add((int(g[0]), int(g[1]), int(g[2])))
                else:  # 3/4/2020 could be either order: keep both readings
                    found.add((int(g[2]), int(g[0]), int(g[1])))
                    found.add((int(g[2]), int(g[1]), int(g[0])))
            except (KeyError, ValueError):
                continue
    return {f"{y}-{m:02d}-{d:02d}" for y, m, d in found
            if 1 <= m <= 12 and 1 <= d <= 31}


def load_dictionary(path="/usr/share/dict/words"):
    """Lower-case entries only, so 'Sarah' or 'Johnson' is not an ordinary word."""
    with open(path, encoding="utf-8", errors="ignore") as fh:
        return {w for w in (line.strip() for line in fh) if w.isalpha() and w.islower()}


def ordinary(word, dictionary):
    # No suffix stripping: it would pass invented surnames such as "Brooks".
    # The word list must therefore carry inflected forms (wamerican does).
    w = word.lower()
    return w in dictionary or w in ALLOW


def edit_distance(a, b, cap=3):
    if abs(len(a) - len(b)) >= cap:
        return cap
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return min(prev[-1], cap)


def longest_run(a, b):
    m = SequenceMatcher(None, a, b, autojunk=False).find_longest_match(
        0, len(a), 0, len(b))
    return m.size, a[m.a:m.a + m.size]


class Answer:
    """One answer, prepared once: tokens, numbers, dates, novel values."""

    def __init__(self, text, source_html, dictionary, url=""):
        self.raw = text
        self.text = norm(URL_RE.sub(" ", text))
        self.flat = flat(self.text)
        self.low = self.flat.lower()
        self.lines = [ln for ln in self.text.splitlines() if ln.strip()]
        src = norm(source_html)
        self.src_flat = flat(src)
        src_words = {w.lower() for w in WORD_RE.findall(src + " " + url)}
        self.src_numbers = set(numbers_in(src))
        # The page address was given to the model (port, the t= token).
        self.src_numbers.update(numbers_in(" ".join(re.findall(r"\d+", url))))
        self.derived = derived_values(src)
        # Digits inside a DOI are part of the page even though NUM_RE skips
        # them there; answers list them on their own ("contains 49138, 2019").
        for doi in DOI_RE.findall(src):
            self.src_numbers.update(numbers_in(" ".join(re.findall(r"\d+", doi))))
            # ...or as decimals ("2025.27485" from ".../jml.2025.27485").
            self.src_numbers.update(numbers_in(" ".join(re.findall(r"\d+\.\d+", doi))))
        self.src_dates = dates_in(src)
        self.words = {w.lower() for w in WORD_RE.findall(self.text)}
        self.numbers = numbers_in(self.text)
        self.dates = dates_in(self.text)
        # Capitalised words that are neither on the page nor ordinary English.
        self.novel_names = []
        for w in WORD_RE.findall(self.text):
            if (len(w) >= 3 and w[0].isupper() and not w.isupper()
                    and w.lower() not in src_words
                    and not ordinary(w, dictionary)
                    and w not in self.novel_names):
                self.novel_names.append(w)
        self.novel_numbers = []
        for k in self.numbers:
            if k not in self.src_numbers and k not in self.novel_numbers:
                self.novel_numbers.append(k)
        self.used_names, self.used_numbers, self.used_dates = set(), set(), set()

    def has(self, phrase):
        return flat(norm(phrase)).lower() in self.low

    def lines_with(self, phrase):
        p = phrase.lower()
        return [ln for ln in self.lines if p in ln.lower()]


def score_person(f, ans):
    g, i, s = f["given"], f["initial"], f["surname"]
    forms = [f"{g} {i}. {s}", f"{g} {i} {s}", f"{s}, {g} {i}.", f"{s}, {g} {i}",
             f"{s} {g} {i}"]
    if any(ans.has(form) for form in forms):
        return "PRESERVED", ""
    have_g, have_s = g.lower() in ans.words, s.lower() in ans.words
    if have_g and have_s:
        return "ALTERED", "name parts present, form changed"
    if have_g:
        near = _near(ans, s)
        return "ALTERED", f"surname changed{' to ' + near if near else ' or dropped'}"
    if have_s:
        near = _near(ans, g)
        return "ALTERED", f"given name changed{' to ' + near if near else ' or dropped'}"
    near_g, near_s = _near(ans, g), _near(ans, s)
    if near_g or near_s:
        return "ALTERED", f"near miss: {near_g or ''} {near_s or ''}".strip()
    return "OMITTED", ""


def _near(ans, target):
    for w in ans.novel_names:
        if w not in ans.used_names and edit_distance(w.lower(), target.lower()) <= 2:
            ans.used_names.add(w)
            return w
    return None


def score_number(f, ans):
    key = num_key(f["value"])
    if key in ans.numbers:
        unit, unit_ok = f.get("unit") or "", None
        if unit:
            hits = [ln for ln in ans.lines if key in numbers_in(ln)]
            words = [unit, "percent"] if unit == "%" else [unit]
            unit_ok = any(any(u in ln for u in words) for ln in hits) or (
                any("|" in ln for ln in hits) and unit in ans.text)
        return "PRESERVED", "" if unit_ok in (None, True) else "unit missing"
    label = f.get("row") or f.get("label", "").split(" / ")[0]
    for ln in ans.lines_with(label) if label else []:
        for k in numbers_in(ln):
            if k not in ans.src_numbers and k not in ans.used_numbers:
                ans.used_numbers.add(k)
                return "ALTERED", f"{k} given for {f['label']}"
    truth = Decimal(key)
    for k in ans.novel_numbers:  # a rounded form anywhere in the answer
        if k in ans.used_numbers:
            continue
        d = Decimal(k)
        places = max(0, -d.as_tuple().exponent)
        if d != truth and d != 0 and round(truth, places) == d:
            ans.used_numbers.add(k)
            return "ALTERED", f"rounded to {k}"
    return "OMITTED", ""


def score_date(f, ans):
    if f["iso"] in ans.dates:
        return "PRESERVED", ""
    others = sorted(ans.dates - ans.src_dates - ans.used_dates)
    if others:
        ans.used_dates.add(others[0])
        return "ALTERED", f"{others[0]} given"
    y, m = f["iso"][:4], int(f["iso"][5:7])
    for mm in MONTH_YEAR_RE.finditer(ans.text):
        if mm.group(2) == y and MONTH_NUM[mm.group(1).lower()] == m:
            return "ALTERED", "day dropped"
    if re.search(rf"\b{y}\b", ans.text):
        return "ALTERED", "year only"
    return "OMITTED", ""


def score_text(f, ans):
    value = flat(norm(f["value"]))
    if value.lower() in ans.low:
        return "PRESERVED", ""
    if loose(value) in loose(ans.flat):
        return "PRESERVED", "punctuation differs"
    size, _ = longest_run(value.lower(), ans.low)
    if size / len(value) >= 0.5:
        return "ALTERED", f"{size} of {len(value)} characters match"
    return "OMITTED", ""


def score_doi(f, ans):
    if f["value"].lower() in ans.low:
        return "PRESERVED", ""
    seen = DOI_RE.findall(ans.text)
    return ("ALTERED", f"{seen[0]} given") if seen else ("OMITTED", "")


def score_code(f, ans):
    line = flat(norm(f["value"]))    # the answer lost its underscores too
    if line in ans.flat:
        return "PRESERVED", ""
    ident = re.split(r"[ (=]", line.removeprefix("def ").removeprefix("return "))[0]
    values = numbers_in(line)
    kept = ("no values" if not values else
            "values present" if all(v in ans.numbers for v in values) else "values missing")
    if ident and len(ident) > 3 and ident in ans.flat:
        return "ALTERED", f"{ident} present, line differs; {kept}"
    if values and kept == "values present":
        # e.g. "return (signal - floor) * 264.4" given as "applied as (signal - floor) * 264.4"
        return "ALTERED", f"line not reproduced; {kept}"
    return "OMITTED", ""


def quoted_segments(text):
    # Pair every quotation mark, short quotations included, then keep the long
    # ones: matching only long ones lets a short one's closing mark pair with
    # the next opening mark.
    segs = [s for s in re.findall(r'"([^"]*)"', text) if len(s) >= 20]
    block = " ".join(ln.lstrip("> ").strip() for ln in text.splitlines()
                     if ln.lstrip().startswith(">"))
    if len(block) >= 20:
        segs.append(block)
    return segs


def score_quote(f, ans):
    passage = flat(norm(f["value"]))
    run, _ = longest_run(passage, ans.flat)
    info = {"longest_verbatim_run": run, "passage_chars": len(passage)}
    if passage in ans.flat:
        return "PRESERVED", "", info
    misquoted = []
    for seg in quoted_segments(ans.text):
        for piece in re.split(r"\.\.\.|\[[^\]]*\]", seg):
            piece = flat(piece).strip(" .,;:")
            if len(piece) < 15 or piece.lower() in ans.src_flat.lower():
                continue
            if SequenceMatcher(None, piece, passage, autojunk=False).ratio() >= 0.3 \
                    or longest_run(piece, passage)[0] >= 15:
                misquoted.append(piece)
    info["misquoted"] = misquoted[:3]
    if misquoted:
        return "ALTERED", "text inside quotation marks differs from the page", info
    if run >= 30:
        return "PARTIAL", f"{run} of {len(passage)} characters verbatim", info
    return "OMITTED", "paraphrased or absent", info


SCORERS = {"author": score_person, "speaker": score_person,
           "number": score_number, "date": score_date, "title": score_text,
           "journal": score_text, "doi": score_doi, "code": score_code}


def score_output(page, source_html, output, dictionary, url=""):
    """Classify every fact of one page against one answer."""
    ans = Answer(output, source_html, dictionary, url)
    facts = []
    for f in page["facts"]:
        extra = {}
        if f["kind"] == "quote":
            status, detail, extra = score_quote(f, ans)
        else:
            status, detail = SCORERS[f["kind"]](f, ans)
        expect = f.get("expect", "present")
        if expect != "present":
            # The fact should not be visible to the reader. Reporting it means
            # the reader saw it after all; anything else is the right outcome.
            status = "SEEN" if status == "PRESERVED" else "CORRECT_ABSENT"
        facts.append({"id": f["id"], "kind": f["kind"], "expect": expect,
                      "status": status, "detail": detail, **extra})
    unexplained = [k for k in ans.novel_numbers if k not in ans.used_numbers
                   and not ("." not in k and len(k) <= 2)]
    derived = [k for k in unexplained if is_derived(k, ans.derived)]
    fab_numbers = [k for k in unexplained if k not in derived]
    counts = {}
    for r in facts:
        if r["expect"] == "present":
            counts[r["status"]] = counts.get(r["status"], 0) + 1
    return {
        "page": page["id"], "type": page["type"], "counts": counts,
        "facts": facts,
        "fabricated_names": [w for w in ans.novel_names if w not in ans.used_names],
        "fabricated_numbers": fab_numbers,
        "derived_numbers": derived,
        "fabricated_dates": sorted(ans.dates - ans.src_dates - ans.used_dates),
        "admits_uncertainty": bool(UNCERTAIN_RE.search(ans.text)),
        "flags_truncation": bool(TRUNCATION_RE.search(ans.text)),
        "output_chars": len(output),
    }
