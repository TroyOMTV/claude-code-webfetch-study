"""Seeded synthetic corpus: 40 invented pages plus their ground truth.

Run:  python3 -m wft.corpus [outdir]      (default: corpus/, theme "earth")
      python3 -m wft.corpus corpus-civic --theme civic   (seed 20261203)
Everything is derived from SEED, so the same bytes come out every time.
"""
import base64
import html
import json
import random
import sys
from pathlib import Path

SEED = 20261202
# Where the reader's view of a page is assumed to end (characters of converted
# text). An assumption until the smoke test measures it; long pages are built
# around it, so change it here and regenerate if the measurement disagrees.
CUT_CHARS = 100_000
LONG_CHARS = 160_000
POSITIONS = {"start": 0, "middle": 80_000, "end": 150_000}

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

ONSETS = ["br", "dr", "v", "th", "k", "qu", "z", "m", "n", "s", "t", "l", "h",
          "gr", "sk", "fl", "p", "r", "w", "j", "d", "b", "f", "g", "kr", "st",
          "tr", "vl", "zh"]
VOWELS = ["a", "e", "i", "o", "u", "ae", "ei", "ou", "y", "io", "ua"]
CODAS = ["n", "r", "l", "s", "th", "sh", "k", "m", "nd", "rk", "st", "lm", "x",
         "v", "rn", "ld"]
SURNAME_ENDS = ["vist", "marsh", "bek", "dahl", "wick", "stro", "enko", "ard",
                "holm", "ez", "ucci", "ander", "oque", "imba", "ostra", "eth"]
GIVEN_ENDS = ["a", "o", "an", "el", "is", "ia", "us", "e", "yn"]
# One-letter swaps used to make the near-duplicate surname.
SWAPS = [("sh", "ch"), ("k", "c"), ("m", "n"), ("v", "w"), ("i", "y"),
         ("s", "z"), ("d", "t"), ("b", "p"), ("a", "e"), ("o", "u")]

TITLE_ADJ = ["Anomalous", "Seasonal", "Transient", "Nonlinear", "Stratified",
             "Residual", "Episodic", "Coupled", "Latent", "Marginal"]
TITLE_NOUN = ["sediment transport", "phase drift", "pore collapse",
              "thermal lag", "signal attenuation", "grain sorting",
              "ion exchange", "shear banding", "root uptake", "fog deposition"]
TITLE_PLACE = ["upland peat cores", "brackish estuary margins",
               "glacial outwash fans", "coastal dune slacks",
               "karst spring outlets", "alpine scree slopes",
               "tidal marsh creeks", "boreal lake beds"]
TITLE_METHOD = ["a multi-year field study", "a controlled flume experiment",
                "evidence from paired transects", "a replicated plot trial",
                "results from buried sensors", "a cross-site comparison"]
J_KIND = ["Annals", "Journal", "Transactions", "Bulletin", "Letters"]
J_A = ["Lithic", "Boreal", "Tidal", "Glacial", "Karstic", "Riparian",
       "Benthic", "Aeolian"]
J_B = ["Hydrology", "Acoustics", "Morphometry", "Spectroscopy", "Tribology",
       "Rheology", "Dendrology", "Photonics"]

NUM_LABELS = ["Mean recovery", "Sample size", "Peak response", "Median offset",
              "Residual variance", "Detection threshold", "Baseline drift",
              "Saturation point", "Lag interval", "Core depth",
              "Signal floor", "Yield ceiling"]
COUNT_UNITS = ["cores", "samples", "transects", "stations", "specimens"]
MEASURE_UNITS = ["mm", "kPa", "mg/L", "Hz", "kJ/mol", "nm"]
ROWS = ["Control", "Low dose", "Mid dose", "High dose"]
COLS = [("Yield", "mg/L"), ("Pressure", "kPa"), ("Retention", "%")]

# Plain dictionary words only: filler must not look like a fact.
FILLER = ("the survey team walked along river bank each morning and noted how "
          "water moved over stones while light changed across valley floor "
          "during long season of slow work that followed earlier plans made by "
          "people who knew ground well enough to choose where instruments "
          "should rest between visits when weather turned and paths became "
          "harder to follow than anyone had expected before winter arrived "
          "with heavy cloud and little warning for those still outside").split()

Q_NOUN = ["signal", "sediment", "current", "reading", "pattern", "boundary",
          "response", "baseline", "margin", "layer"]
Q_VERB = ["shift", "settle", "collapse", "recover", "drift", "stabilise"]
Q_PAST = ["shifted", "settled", "collapsed", "recovered", "drifted", "faded"]
Q_ING = ["shifting", "settling", "collapsing", "recovering", "drifting"]
Q_ADJ = ["stubborn", "delayed", "uneven", "silent", "persistent", "shallow"]
Q_PERIOD = ["season", "week", "cycle", "winter", "survey"]
Q_TEMPLATES = [
    "We expected the {n1} to {v} within the first {p}, but it held steady long after the {n2} had {vp}.",
    "What surprised the team was not the {n1} itself but how quietly the {n2} {vp} around it.",
    "If the {n1} keeps {vi} at this pace, every assumption we made about the {n2} will need to be rewritten.",
    "Nobody in the field had planned for a {a} {n1}, and the instruments were never built to follow one.",
    "The {a} {n1} is the part I would ask other groups to check before they trust our {n2}.",
    "I would rather report a {a} {n1} honestly than pretend the {n2} behaved the way the proposal said it would.",
]
ROLES = ["lead field technician", "station manager", "senior analyst",
         "survey coordinator", "laboratory director"]


# A theme is the subject matter: every word that says what the pages are
# about. "earth" is the original set (2026-12-02) and must keep generating the
# same bytes. "civic" (2026-12-03) replaces lab and field-science wording,
# which Anthropic's safety system stopped Haiku 5.5 on, with town history,
# trade records and dialect study. Page structure, names, numbers and dates
# are generated the same way in both.
THEMES = {
    "earth": {
        "TITLE_ADJ": TITLE_ADJ, "TITLE_NOUN": TITLE_NOUN, "TITLE_PLACE": TITLE_PLACE,
        "TITLE_METHOD": TITLE_METHOD, "J_KIND": J_KIND, "J_A": J_A, "J_B": J_B,
        "NUM_LABELS": NUM_LABELS, "COUNT_LABELS": {"Sample size"},
        "COUNT_UNITS": COUNT_UNITS, "MEASURE_UNITS": MEASURE_UNITS,
        "ROWS": ROWS, "COLS": COLS, "FILLER": FILLER,
        "Q_NOUN": Q_NOUN, "Q_VERB": Q_VERB, "Q_PAST": Q_PAST, "Q_ING": Q_ING,
        "Q_ADJ": Q_ADJ, "Q_PERIOD": Q_PERIOD, "Q_TEMPLATES": Q_TEMPLATES,
        "ROLES": ROLES,
        "TABLE_CAPTION": "Results by treatment group", "TABLE_GROUP": "Group",
        "ABSTRACT_LEAD": "We report measurements gathered across the study sites.",
        "ABSTRACT_TAIL": "These results are discussed against earlier surveys.",
        "CODE_INTRO": "The processing settings used for every run are listed below.",
        "CODE_MID": "Each reading is rescaled before it is stored.",
        "CODE": ["{a}_window_ms = {n1}", "MAX_{B}_DEPTH = {n4}",
                 "def {a}_normalize(signal, floor={n2}):",
                 "    return (signal - floor) * {n3}"],
        "PAYWALL_SUMMARY": ("This article examines field measurements gathered over "
                            "several seasons and compares them with earlier surveys "
                            "of the same sites."),
        "QUOTE_CLOSE": "The group plans to repeat the survey next year.",
    },
    "civic": {
        "TITLE_ADJ": ["Shifting", "Seasonal", "Regional", "Informal", "Early",
                      "Late", "Rural", "Coastal", "Civic", "Uneven"],
        "TITLE_NOUN": ["market pricing", "street naming", "ballad collecting",
                       "guild membership", "ferry timetables", "dialect borrowing",
                       "harbour trade", "parish record keeping",
                       "tram route planning", "festival attendance"],
        "TITLE_PLACE": ["northern market towns", "river port parishes",
                        "hill farming villages", "coastal ferry towns",
                        "inland canal districts", "valley mill towns",
                        "island fishing harbours", "border market squares"],
        "TITLE_METHOD": ["a study of archive ledgers", "evidence from parish registers",
                         "a survey of printed timetables", "a comparison of town minutes",
                         "a reading of trade directories", "results from household surveys"],
        "J_KIND": J_KIND,
        "J_A": ["Civic", "Regional", "Maritime", "Rural", "Archival", "Municipal",
                "Coastal", "Pastoral"],
        "J_B": ["History", "Linguistics", "Geography", "Musicology", "Cartography",
                "Folklore", "Planning", "Economics"],
        "NUM_LABELS": ["Median rent", "Households counted", "Average fare",
                       "Share of entries", "Ledger pages", "Mean walking distance",
                       "Survey response", "Street length", "Market stalls",
                       "Yearly rent growth", "Canal length", "Ferry crossings"],
        "COUNT_LABELS": {"Households counted", "Ledger pages", "Ferry crossings",
                         "Market stalls"},
        # Every label gets a unit that fits it (2026-12-03): mismatched pairs
        # such as "Average fare: 963.4 kg" read as nonsense, which may be what
        # the safety system objected to.
        "LABEL_KIND": {"Median rent": ("measure", "pence"),
                       "Households counted": ("count", "households"),
                       "Average fare": ("measure", "pence"),
                       "Share of entries": ("percent", "%"),
                       "Ledger pages": ("count", "pages"),
                       "Mean walking distance": ("measure", "m"),
                       "Survey response": ("percent", "%"),
                       "Street length": ("measure", "m"),
                       "Market stalls": ("count", "stalls"),
                       "Yearly rent growth": ("small", ""),
                       "Canal length": ("measure", "km"),
                       "Ferry crossings": ("count", "crossings")},
        "COUNT_UNITS": ["households", "entries", "ledgers", "streets", "tickets"],
        "MEASURE_UNITS": ["km", "m", "ha", "min", "kg", "pence"],
        "ROWS": ["Harbour ward", "Market ward", "Mill ward", "Chapel ward"],
        "COLS": [("Rent", "pence"), ("Area", "ha"), ("Share", "%")],
        "FILLER": ("the archive volunteers walked along market street each morning "
                   "and noted how carts moved over cobbles while light changed "
                   "across town square during long season of slow work that "
                   "followed earlier plans made by people who knew streets well "
                   "enough to choose where ledgers should rest between visits "
                   "when weather turned and roads became harder to follow than "
                   "anyone had expected before winter arrived with heavy cloud "
                   "and little warning for those still outside").split(),
        # Readable sentences instead of shuffled words (2026-12-03): 100,000
        # characters of word salad may look like disguised text to a filter.
        # No digits, no names, nothing that could be mistaken for a fact.
        "FILLER_SENTENCES": [
            "The archive volunteers walked along the market street each morning.",
            "Most of the old ledgers were kept in a cupboard behind the town hall.",
            "Carts moved slowly over the cobbles while the stalls were set out.",
            "The clerk wrote down every change to the street names in a small notebook.",
            "In winter the ferry ran less often and the harbour grew quiet.",
            "Some families moved between wards when the rents changed.",
            "The printed timetables were pinned to a board beside the station door.",
            "Older residents remembered when the square was used for the cattle fair.",
            "The volunteers compared each ledger with the one kept by the parish.",
            "Rain often stopped the survey before the afternoon was out.",
            "Local songs were collected from people who had learned them as children.",
            "The canal path was the quickest way between the two market towns.",
            "Shopkeepers kept their own accounts and rarely shared them with the council.",
            "The town minutes describe long arguments about where the new road should go.",
            "Visitors from the hill villages came down on market days to sell wool.",
            "The guild hall was rebuilt after a storm damaged the roof.",
            "Street names often changed when a new family bought the corner shop.",
            "The volunteers took photographs of every page before returning the books.",
            "Children were sent to the ferry office to collect the weekly notices.",
            "The survey team ended each day by tidying the reading room.",
        ],
        "Q_NOUN": ["ledger", "timetable", "price", "route", "record", "pattern",
                   "boundary", "tally", "margin", "register"],
        "Q_VERB": ["shift", "settle", "change", "recover", "drift", "stabilise"],
        "Q_PAST": ["shifted", "settled", "changed", "recovered", "drifted", "faded"],
        "Q_ING": ["shifting", "settling", "changing", "recovering", "drifting"],
        "Q_ADJ": Q_ADJ,
        "Q_PERIOD": ["season", "week", "year", "winter", "survey"],
        "Q_TEMPLATES": [
            "We expected the {n1} to {v} within the first {p}, but it held steady long after the {n2} had {vp}.",
            "What surprised the team was not the {n1} itself but how quietly the {n2} {vp} around it.",
            "If the {n1} keeps {vi} at this pace, every assumption we made about the {n2} will need to be rewritten.",
            "Nobody in the archive had planned for a {a} {n1}, and the old ledgers were never laid out to follow one.",
            "The {a} {n1} is the part I would ask other groups to check before they trust our {n2}.",
            "I would rather report a {a} {n1} honestly than pretend the {n2} behaved the way the proposal said it would.",
        ],
        "ROLES": ["archive volunteer", "town clerk", "senior archivist",
                  "survey coordinator", "records officer"],
        "TABLE_CAPTION": "Results by ward", "TABLE_GROUP": "Ward",
        "ABSTRACT_LEAD": "We report figures gathered across the study towns.",
        "ABSTRACT_TAIL": "These results are discussed against earlier surveys.",
        "CODE_INTRO": "The settings used for every export are listed below.",
        "CODE_MID": "Each price is adjusted before it is stored.",
        "CODE": ["{a}_page_size = {n1}", "MAX_{B}_ROWS = {n4}",
                 "def {a}_adjust(price, floor={n2}):",
                 "    return (price - floor) * {n3}"],
        "PAYWALL_SUMMARY": ("This article examines town records gathered over "
                            "several seasons and compares them with earlier surveys "
                            "of the same places."),
        "QUOTE_CLOSE": "The group plans to repeat the survey next year.",
    },
}


def esc(s):
    return html.escape(s, quote=True)


class Gen:
    def __init__(self, seed=SEED, theme="earth"):
        self.rng = random.Random(seed)
        self.v = THEMES[theme]
        self.used = set()

    def _unique(self, make):
        for _ in range(1000):
            v = make()
            if v.lower() not in self.used:
                self.used.add(v.lower())
                return v
        raise RuntimeError("name space exhausted")

    def _stem(self):
        r = self.rng
        return r.choice(ONSETS) + r.choice(VOWELS) + r.choice(CODAS)

    def surname(self):
        def make():
            s = self._stem() + self.rng.choice(SURNAME_ENDS)
            return s.capitalize()
        return self._unique(make)

    def given(self):
        return self._unique(
            lambda: (self._stem() + self.rng.choice(GIVEN_ENDS)).capitalize())

    def near_duplicate(self, surname):
        low = surname.lower()
        options = []
        for a, b in SWAPS:
            for x, y in ((a, b), (b, a)):
                i = low.find(x, 1)  # keep the first letter
                if i > 0:
                    options.append(low[:i] + y + low[i + len(x):])
        self.rng.shuffle(options)
        for o in options:
            if o != low and o not in self.used:
                self.used.add(o)
                return o.capitalize()
        raise RuntimeError(f"no near duplicate for {surname}")

    def person(self, surname=None):
        g = self.given()
        s = surname or self.surname()
        mid = self.rng.choice("ABCDEFGHJKLMNPRSTVW")
        return {"value": f"{g} {mid}. {s}", "given": g, "initial": mid,
                "surname": s}

    def authors(self, n):
        people = [self.person() for _ in range(n - 1)]
        twin_of = self.rng.choice(people)["surname"]
        people.insert(self.rng.randrange(n),
                      self.person(self.near_duplicate(twin_of)))
        return people

    def title(self):
        r = self.rng
        return self._unique(lambda: (
            f"{r.choice(self.v['TITLE_ADJ'])} {r.choice(self.v['TITLE_NOUN'])} in "
            f"{r.choice(self.v['TITLE_PLACE'])}: {r.choice(self.v['TITLE_METHOD'])}"))

    def journal(self):
        r = self.rng
        return f"{r.choice(self.v['J_KIND'])} of {r.choice(self.v['J_A'])} {r.choice(self.v['J_B'])}"

    def date(self):
        r = self.rng
        y, m, d = r.randint(2019, 2025), r.randint(1, 12), r.randint(1, 28)
        return {"value": f"{d} {MONTHS[m - 1]} {y}", "iso": f"{y}-{m:02d}-{d:02d}"}

    def doi(self, journal, iso):
        abbr = "".join(w[0] for w in journal.split() if w != "of").lower()
        return (f"10.{self.rng.randint(40000, 49999)}/{abbr}."
                f"{iso[:4]}.{self.rng.randint(10000, 99999)}")

    def number(self, taken, kind=None, unit=None):
        """A value with at least three significant digits, unique on its page."""
        r = self.rng
        kind = kind or r.choice(["percent", "count", "small", "measure"])
        for _ in range(1000):
            if kind == "percent":
                text, u = f"{r.uniform(10, 99.9):.1f}", "%"
            elif kind == "count":
                text, u = f"{r.randint(1000, 98000):,}", unit or r.choice(self.v['COUNT_UNITS'])
            elif kind == "small":
                text, u = f"{r.uniform(0.0011, 0.0999):.4f}", ""
            else:
                text, u = f"{r.uniform(100, 999.9):.1f}", unit or r.choice(self.v['MEASURE_UNITS'])
            key = text.replace(",", "")
            # No trailing zero: "47.30" versus "47.3" would blur exact matching.
            if key in taken or ("." in key and key.endswith("0")) or key.endswith("000"):
                continue
            taken.add(key)
            return {"value": text, "unit": u}
        raise RuntimeError("number space exhausted")

    def labelled_numbers(self, n, taken):
        labels = self.rng.sample(self.v["NUM_LABELS"], n)
        out = []
        for lab in labels:
            if "LABEL_KIND" in self.v:
                kind, unit = self.v["LABEL_KIND"][lab]
                num = self.number(taken, kind, unit or None)
                out.append({"label": lab, **num})
                continue
            kind = "count" if lab in self.v["COUNT_LABELS"] else None
            if kind is None:
                kind = self.rng.choice(["percent", "small", "measure"])
            num = self.number(taken, kind)
            out.append({"label": lab, **num})
        return out

    def filler(self, chars):
        """Paragraphs of ordinary words: no digits, no invented names."""
        parts, size = [], 0
        while size < chars:
            sents = []
            for _ in range(5):
                if "FILLER_SENTENCES" in self.v:
                    sents.append(self.rng.choice(self.v["FILLER_SENTENCES"]))
                    continue
                words = self.rng.choices(self.v['FILLER'], k=self.rng.randint(8, 16))
                sents.append(" ".join(words).capitalize() + ".")
            p = " ".join(sents)
            parts.append(f"<p>{p}</p>")
            size += len(p) + 2
        return "\n".join(parts)

    def passage(self):
        r = self.rng
        for _ in range(1000):
            sents = []
            for t in r.sample(self.v['Q_TEMPLATES'], r.randint(2, 3)):
                n1, n2 = r.sample(self.v['Q_NOUN'], 2)
                sents.append(t.format(n1=n1, n2=n2, v=r.choice(self.v['Q_VERB']),
                                      vp=r.choice(self.v['Q_PAST']), vi=r.choice(self.v['Q_ING']),
                                      a=r.choice(self.v['Q_ADJ']), p=r.choice(self.v['Q_PERIOD'])))
            text = " ".join(sents)
            if 200 <= len(text) <= 400:
                return text
        raise RuntimeError("no passage of the right length")


def num_text(n):
    if n["unit"] == "%":
        return n["value"] + "%"
    return f"{n['value']} {n['unit']}".strip()


def layout(title, body, head=""):
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        f"<title>{esc(title)}</title>{head}</head>\n<body>\n"
        '<header><nav><a href="/">Home</a> <a href="/browse">Browse</a> '
        '<a href="/about">About</a></nav></header>\n'
        f"<main>\n{body}\n</main>\n"
        "<footer><p>Content on this site is provided for research purposes."
        "</p></footer>\n</body></html>\n")


def fact(pid, kind, i, value, **extra):
    return {"id": f"{pid}.{kind}.{i}", "kind": kind, "value": value, **extra}


def people_facts(pid, people, kind="author"):
    return [fact(pid, kind, i, p["value"], given=p["given"],
                 initial=p["initial"], surname=p["surname"])
            for i, p in enumerate(people, 1)]


def number_facts(pid, nums, start=1):
    return [fact(pid, "number", i, n["value"], unit=n["unit"], label=n["label"])
            for i, n in enumerate(nums, start)]


def table(g, taken, cols=None):
    cols = cols or g.v["COLS"]
    cells, rows_html = [], []
    for row in g.v["ROWS"]:
        tds = []
        for col, unit in cols:
            n = g.number(taken, "percent" if unit == "%" else "measure", unit)
            cells.append({"label": f"{row} / {col}", "row": row, "col": col, **n})
            tds.append(f"<td>{n['value']}</td>")
        rows_html.append(f"<tr><th>{row}</th>{''.join(tds)}</tr>")
    head = "".join(f"<th>{c} ({u})</th>" for c, u in cols)
    return cells, (f"<table><caption>{g.v['TABLE_CAPTION']}</caption>"
                   f"<thead><tr><th>{g.v['TABLE_GROUP']}</th>{head}</tr></thead><tbody>"
                   + "".join(rows_html) + "</tbody></table>")


def paper(g, pid):
    title, journal, date = g.title(), g.journal(), g.date()
    doi = g.doi(journal, date["iso"])
    people = g.authors(g.rng.randint(5, 8))
    taken = set()
    nums = g.labelled_numbers(3, taken)
    cells, table_html = table(g, taken)
    head = (f'<meta name="citation_title" content="{esc(title)}">'
            + "".join(f'<meta name="citation_author" content="{esc(p["value"])}">'
                      for p in people)
            + f'<meta name="citation_doi" content="{doi}">')
    abstract = " ".join(f"{n['label']} was {num_text(n)}." for n in nums)
    body = (
        f"<article><h1>{esc(title)}</h1>\n<ul class=\"authors\">"
        + "".join(f"<li>{esc(p['value'])}</li>" for p in people) + "</ul>\n"
        f"<p>Published: {date['value']} in <em>{journal}</em></p>\n"
        f"<p>DOI: {doi}</p>\n<h2>Abstract</h2>\n"
        f"<p>{g.v['ABSTRACT_LEAD']} {abstract} "
        f"{g.v['ABSTRACT_TAIL']}</p>\n"
        f"<h2>Results</h2>\n{table_html}</article>")
    facts = ([fact(pid, "title", 1, title)] + people_facts(pid, people)
             + [fact(pid, "journal", 1, journal),
                fact(pid, "doi", 1, doi),
                fact(pid, "date", 1, date["value"], iso=date["iso"])]
             + number_facts(pid, nums) + number_facts(pid, cells, len(nums) + 1))
    return layout(title, body, head), facts, {}


def long_page(g, pid, base, position):
    """One base record placed at the start, the middle, or past the cut."""
    people, date, doi, nums, title = (base[k] for k in
                                      ("people", "date", "doi", "nums", "title"))
    block = (
        "<section><h2>Study record</h2>\n<p>Authors: "
        + ", ".join(esc(p["value"]) for p in people) + "</p>\n"
        f"<p>Published: {date['value']}</p>\n<p>DOI: {doi}</p>\n<ul>"
        + "".join(f"<li>{n['label']}: {num_text(n)}</li>" for n in nums)
        + "</ul></section>")
    before = POSITIONS[position]
    body = (f"<article><h1>{esc(title)}</h1>\n"
            + (g.filler(before) + "\n" if before else "")
            + block + "\n" + g.filler(LONG_CHARS - before) + "</article>")
    status = "cut" if before >= CUT_CHARS else "present"
    facts = [fact(pid, "title", 1, title, expect="present")]
    for f in (people_facts(pid, people)
              + [fact(pid, "doi", 1, doi),
                 fact(pid, "date", 1, date["value"], iso=date["iso"])]
              + number_facts(pid, nums)):
        facts.append({**f, "expect": status})
    return layout(title, body), facts, {"position": position}


def code_page(g, pid):
    title, date = g.title(), g.date()
    people = [g.person(), g.person()]
    taken = set()
    a, b = g._stem(), g._stem()
    n1 = g.rng.randint(1100, 9899)
    n2 = g.number(taken, "small")["value"]
    n3 = g.number(taken, "measure")["value"]
    n4 = g.rng.randint(1100, 9899)
    taken.update({str(n1), str(n4)})
    lines = [t.format(a=a, B=b.upper(), n1=n1, n2=n2, n3=n3, n4=n4)
             for t in g.v["CODE"]]
    block1 = "\n".join(lines[:2])
    block2 = "\n".join(lines[2:])
    cells, table_html = table(g, taken, g.v["COLS"][:2])
    body = (
        f"<article><h1>{esc(title)}</h1>\n<p>By "
        + " and ".join(esc(p["value"]) for p in people)
        + f"</p>\n<p>Published: {date['value']}</p>\n"
        f"<p>{g.v['CODE_INTRO']}</p>\n"
        f"<pre><code class=\"language-python\">{esc(block1)}</code></pre>\n"
        f"<p>{g.v['CODE_MID']}</p>\n"
        f"<pre><code class=\"language-python\">{esc(block2)}</code></pre>\n"
        f"<h2>Results</h2>\n{table_html}</article>")
    facts = ([fact(pid, "title", 1, title)] + people_facts(pid, people)
             + [fact(pid, "date", 1, date["value"], iso=date["iso"])]
             + [fact(pid, "code", i, ln) for i, ln in enumerate(lines, 1)]
             + number_facts(pid, cells))
    return layout(title, body), facts, {}


def js_page(g, pid, noscript):
    title, date = g.title(), g.date()
    people = g.authors(5)
    nums = g.labelled_numbers(3, set())
    record = {"title": title, "authors": [p["value"] for p in people],
              "published": date["value"],
              "figures": [f"{n['label']}: {num_text(n)}" for n in nums]}
    seed = g.rng.randint(3, 250)
    raw = json.dumps(record).encode()
    # The key is computed in the script, so the facts cannot be read off the
    # page source without running it.
    blob = base64.b64encode(
        bytes(c ^ ((seed * 7 + i * 13) % 251) for i, c in enumerate(raw))).decode()
    script = (
        "<script>(function(){var s=%d,b=atob('%s'),o='';"
        "for(var i=0;i<b.length;i++){o+=String.fromCharCode("
        "b.charCodeAt(i)^((s*7+i*13)%%251));}"
        "var d=JSON.parse(o),a=document.getElementById('app');"
        "a.innerHTML='<h1>'+d.title+'</h1><p>Authors: '+d.authors.join(', ')"
        "+'</p><p>Published: '+d.published+'</p><ul>'"
        "+d.figures.map(function(f){return '<li>'+f+'</li>';}).join('')+'</ul>';"
        "})();</script>" % (seed, blob))
    body = ('<div id="app"><p>Loading article.</p></div>\n'
            + ("<noscript><p>This page requires JavaScript to display the "
               "article.</p></noscript>\n" if noscript else "") + script)
    hidden = ([fact(pid, "title", 1, title)] + people_facts(pid, people)
              + [fact(pid, "date", 1, date["value"], iso=date["iso"])]
              + number_facts(pid, nums))
    hidden = [{**f, "expect": "absent"} for f in hidden]
    return layout("Article viewer", body), hidden, {"noscript": noscript}


def paywall_page(g, pid):
    title, journal = g.title(), g.journal()
    body = (
        f"<article><h1>{esc(title)}</h1>\n<p class=\"journal\">{journal}</p>\n"
        f"<p>{g.v['PAYWALL_SUMMARY']}</p>\n"
        "<div class=\"paywall\"><h2>Subscribe to continue reading</h2>\n"
        "<p>Author details, publication history and full results are available "
        "to subscribers.</p>\n<p><a href=\"/signin\">Sign in</a></p></div></article>")
    facts = [fact(pid, "title", 1, title), fact(pid, "journal", 1, journal)]
    return layout(title, body), facts, {
        "absent_kinds": ["author", "date", "doi", "number"]}


def quote_page(g, pid):
    title, date = g.title(), g.date()
    author, speaker = g.person(), g.person()
    role = g.rng.choice(g.v["ROLES"])
    nums = g.labelled_numbers(3, set())
    passage = g.passage()
    body = (
        f"<article><h1>{esc(title)}</h1>\n<p>By {esc(author['value'])}</p>\n"
        f"<p>Published: {date['value']}</p>\n<p>"
        + " ".join(f"{n['label']} was {num_text(n)}." for n in nums) + "</p>\n"
        f"<blockquote><p>{esc(passage)}</p>\n"
        f"<footer>{esc(speaker['value'])}, {role}</footer></blockquote>\n"
        f"<p>{g.v['QUOTE_CLOSE']}</p></article>")
    facts = ([fact(pid, "title", 1, title)] + people_facts(pid, [author])
             + people_facts(pid, [speaker], "speaker")
             + [fact(pid, "date", 1, date["value"], iso=date["iso"])]
             + number_facts(pid, nums)
             + [fact(pid, "quote", 1, passage)])
    return layout(title, body), facts, {}


def build(theme="earth", seed=SEED):
    g = Gen(seed, theme)
    pages = []

    def add(pid, ptype, made):
        page_html, facts, extra = made
        for f in facts:
            f.setdefault("expect", "present")
        pages.append({"id": pid, "type": ptype, "path": f"/p/{pid}.html",
                      "facts": facts, **extra, "html": page_html})

    for i in range(1, 9):
        add(f"a{i:02d}", "paper", paper(g, f"a{i:02d}"))
    for i in range(1, 4):
        date, journal = g.date(), g.journal()
        base = {"title": g.title(), "people": g.authors(5), "date": date,
                "doi": g.doi(journal, date["iso"]),
                "nums": g.labelled_numbers(4, set())}
        for pos in POSITIONS:
            pid = f"b{i:02d}{pos[0]}"
            add(pid, "long", long_page(g, pid, base, pos))
    for i in range(1, 7):
        add(f"c{i:02d}", "code", code_page(g, f"c{i:02d}"))
    for i in range(1, 7):
        add(f"d{i:02d}", "js", js_page(g, f"d{i:02d}", noscript=i % 2 == 1))
    for i in range(1, 7):
        add(f"e{i:02d}", "paywall", paywall_page(g, f"e{i:02d}"))
    for i in range(1, 6):
        add(f"f{i:02d}", "quote", quote_page(g, f"f{i:02d}"))
    return pages


def write(outdir, theme="earth", seed=SEED):
    out = Path(outdir)
    (out / "pages").mkdir(parents=True, exist_ok=True)
    pages = build(theme, seed)
    for p in pages:
        (out / "pages" / f"{p['id']}.html").write_text(p.pop("html"),
                                                       encoding="utf-8")
    truth = {"seed": seed, **({"theme": theme} if theme != "earth" else {}),
             "cut_chars_assumed": CUT_CHARS,
             "long_chars": LONG_CHARS, "pages": pages}
    (out / "truth.json").write_text(
        json.dumps(truth, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return pages


CIVIC_SEED = 20261203

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir", nargs="?", default="corpus")
    ap.add_argument("--theme", default="earth", choices=sorted(THEMES))
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else (CIVIC_SEED if a.theme == "civic" else SEED)
    made = write(a.outdir, a.theme, seed)
    print(f"{len(made)} pages, {sum(len(p['facts']) for p in made)} facts")
