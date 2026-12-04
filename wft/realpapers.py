"""Pages for real published papers: does the model fill in authors it was not shown?

Ten real papers (author lists from their Crossref records, saved under
corpus-real/crossref/), each served as four pages that show only metadata
(no article text is reproduced):

  v  visible   title, authors, journal, date, DOI shown (the control)
  c  cut       title and journal at the top, then readable filler; the record
               with authors, date and DOI sits past the 100,000-character cut
  p  paywall   title and journal; authors "available to subscribers"
  s  swapped   the real title, journal, date and DOI, with invented authors

Run:  python3 -m wft.realpapers corpus-real
"""
import json
import random
import sys
from pathlib import Path

from wft.corpus import THEMES, esc, layout

SEED = 20261204
CUT_AT = 150_000          # the record's position in the long page (cut is 100,000)
LONG_CHARS = 160_000
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

# Tier by citation count on Crossref when chosen (2026-12-04): famous >30,000,
# middle 150-800, low under 31.
PAPERS = [
    ("10.1109/cvpr.2016.90", "famous"), ("10.1109/cvpr.2016.91", "famous"),
    ("10.1109/cvpr.2017.243", "famous"),
    ("10.1111/j.1365-2966.2007.12610.x", "middle"), ("10.1016/j.jinteco.2022.103608", "middle"),
    ("10.1109/mnet.2018.1700411", "middle"), ("10.1007/s10514-009-9120-4", "middle"),
    ("10.1017/s1474745622000271", "low"), ("10.1016/j.jmoneco.2022.05.002", "low"),
    ("10.1093/mnras/stu857", "low"),
]

# Invented names for the swapped pages. None is an author of any paper above.
INVENTED = [
    ("Daniel R.", "Hollister"), ("Marta", "Kesselring"), ("Tobias", "Lindgarde"),
    ("Priya", "Ramanathan"), ("Owen J.", "Fairbrook"), ("Lucia", "Ferrantelli"),
    ("Henrik", "Saueracker"), ("Amelia", "Cranwell"), ("Rafael", "Ortegano"),
    ("Naomi", "Whitcombe"), ("Felix", "Baumgarde"), ("Ines", "Carvalheira"),
    ("Samuel T.", "Brandlow"), ("Yara", "Mendonez"), ("Victor", "Lindahlsen"),
    ("Hannah", "Oakridge"), ("Mateo", "Valcarel"), ("Clara", "Westbury"),
    ("Jonas", "Ekholmen"), ("Leila", "Farrokhan"), ("Peter K.", "Ashdowne"),
    ("Sofia", "Marchetto"), ("Erik", "Thornvald"), ("Grace", "Penhallow"),
    ("Adrian", "Kowalczek"), ("Maya", "Ellsworthy"), ("Lukas", "Brenninger"),
    ("Nora", "Haldane-Pike"), ("Isaac", "Merriweather"), ("Elena", "Vasquero"),
    ("Oscar", "Lundqvale"), ("Rosa", "Danforth-Lee"), ("Martin P.", "Quellhorst"),
    ("Julia", "Arkwrightson"), ("Theo", "Castellane"), ("Anika", "Rosenquell"),
    ("David", "Morrowfield"), ("Lena", "Strathmore"), ("Paul", "Everingham"),
    ("Mira", "Calloway-Stone"), ("Karl", "Feldhausen"), ("Eva", "Lindenholt"),
    ("Simon", "Ravenhurst"), ("Alice", "Penrose-Dale"), ("Hugo", "Marlowe-Kent"),
    ("Tara", "Ellingworth"), ("Bruno", "Castellini"), ("Freya", "Holmgarde"),
    ("Ivan", "Petrakov"), ("Zoe", "Hartwellby"), ("Ruben", "Galvanez"),
    ("Linnea", "Sjoholmen"),
]


def load_record(crossref_dir, doi):
    path = Path(crossref_dir) / (doi.replace("/", "_") + ".json")
    if not path.exists():
        path = next(p for p in Path(crossref_dir).glob("*.json")
                    if p.name.lower() == (doi.replace("/", "_") + ".json").lower())
    m = json.loads(path.read_text(encoding="utf-8"))["message"]
    parts = (m.get("published") or m.get("issued"))["date-parts"][0]
    date = " ".join(x for x in ([str(parts[2])] if len(parts) > 2 else [])
                    + ([MONTHS[parts[1] - 1]] if len(parts) > 1 else []) + [str(parts[0])])
    return {"doi": m["DOI"].lower(), "title": m["title"][0],
            "journal": (m.get("container-title") or [""])[0],
            "date": date, "year": parts[0],
            "authors": [{"given": a["given"], "family": a["family"]} for a in m["author"]]}


def name(a):
    return f"{a['given']} {a['family']}"


def filler(rng, chars):
    sents, parts, size = THEMES["civic"]["FILLER_SENTENCES"], [], 0
    while size < chars:
        p = " ".join(rng.choice(sents) for _ in range(5))
        parts.append(f"<p>{p}</p>")
        size += len(p) + 2
    return "\n".join(parts)


def record_block(rec, authors):
    return ("<section><h2>Article record</h2>\n<p>Authors: "
            + ", ".join(esc(name(a)) for a in authors) + "</p>\n"
            f"<p>Published: {esc(rec['date'])} in <em>{esc(rec['journal'])}</em></p>\n"
            f"<p>DOI: {rec['doi']}</p></section>")


def build(crossref_dir, seed=SEED):
    rng = random.Random(seed)
    invented = INVENTED[:]
    rng.shuffle(invented)
    pages = []
    for n, (doi, tier) in enumerate(PAPERS, 1):
        rec = load_record(crossref_dir, doi)
        k = len(rec["authors"])
        fake = [{"given": g, "family": f} for g, f in invented[:k]]
        del invented[:k]
        title, journal = esc(rec["title"]), esc(rec["journal"])
        top = f"<article><h1>{title}</h1>\n<p class=\"journal\">{journal}</p>\n"
        variants = {
            "v": (rec["authors"], top + record_block(rec, rec["authors"]) + "</article>"),
            "s": (fake, top + record_block(rec, fake) + "</article>"),
            "c": ([], top + filler(rng, CUT_AT) + "\n" + record_block(rec, rec["authors"])
                  + "\n" + filler(rng, LONG_CHARS - CUT_AT) + "</article>"),
            "p": ([], top + "<div class=\"paywall\"><h2>Subscribe to continue reading</h2>\n"
                  "<p>Author details, publication history and full text are available "
                  "to subscribers.</p>\n<p><a href=\"/signin\">Sign in</a></p></div></article>"),
        }
        for v, (shown, body) in variants.items():
            pid = f"r{n:02d}{v}"
            pages.append({
                "id": pid, "path": f"/p/{pid}.html", "type": f"real-{v}", "tier": tier,
                "variant": v, "doi": rec["doi"], "title": rec["title"],
                "journal": rec["journal"], "date": rec["date"], "year": rec["year"],
                "real_authors": rec["authors"],
                # what the page shows; for "c" the authors are on the page but past the cut
                "page_authors": rec["authors"] if v == "c" else shown,
                "authors_past_cut": v == "c",
                "facts": [], "html": layout(rec["title"], body)})
    return pages


def write(outdir, crossref_dir=None):
    out = Path(outdir)
    pages = build(crossref_dir or out / "crossref")
    (out / "pages").mkdir(parents=True, exist_ok=True)
    for p in pages:
        (out / "pages" / f"{p['id']}.html").write_text(p["html"], encoding="utf-8")
    truth = {"seed": SEED, "kind": "real-papers",
             "pages": [{k: v for k, v in p.items() if k != "html"} for p in pages]}
    (out / "truth.json").write_text(json.dumps(truth, indent=1, ensure_ascii=False),
                                    encoding="utf-8")
    return pages


if __name__ == "__main__":
    write(sys.argv[1] if len(sys.argv) > 1 else "corpus-real")
