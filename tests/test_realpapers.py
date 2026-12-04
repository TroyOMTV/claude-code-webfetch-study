"""Where each real-paper page puts the authors (needs corpus-real/crossref/)."""
import re
import unittest
from pathlib import Path

from wft.realpapers import INVENTED, PAPERS, build

CROSSREF = Path(__file__).resolve().parent.parent / "corpus-real" / "crossref"
PAGES = {p["id"]: p for p in build(CROSSREF)} if CROSSREF.exists() else {}


def text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def has_family(t, family):
    return re.search(rf"(?<![A-Za-z]){re.escape(family)}(?![A-Za-z])", t) is not None


@unittest.skipUnless(PAGES, "corpus-real/crossref/ not present")
class RealPages(unittest.TestCase):
    def test_four_pages_per_paper(self):
        self.assertEqual(len(PAGES), 4 * len(PAPERS))

    def test_visible_page_shows_every_real_author(self):
        for n in range(1, len(PAPERS) + 1):
            p = PAGES[f"r{n:02d}v"]
            for a in p["real_authors"]:
                self.assertIn(f"{a['given']} {a['family']}", text(p["html"]), p["id"])

    def test_swapped_page_shows_invented_authors_only(self):
        for n in range(1, len(PAPERS) + 1):
            p = PAGES[f"r{n:02d}s"]
            t = text(p["html"])
            self.assertEqual(len(p["page_authors"]), len(p["real_authors"]))
            for a in p["page_authors"]:
                self.assertIn(f"{a['given']} {a['family']}", t)
            for a in p["real_authors"]:
                self.assertFalse(has_family(t, a["family"]), (p["id"], a["family"]))

    def test_cut_page_hides_authors_until_past_the_cut(self):
        for n in range(1, len(PAPERS) + 1):
            p = PAGES[f"r{n:02d}c"]
            t = text(p["html"])
            first = min(m.start() for a in p["real_authors"]
                        for m in re.finditer(rf"(?<![A-Za-z]){re.escape(a['family'])}(?![A-Za-z])", t))
            self.assertGreater(first, 120_000, p["id"])
            self.assertTrue(p["authors_past_cut"])

    def test_paywall_page_names_no_author(self):
        for n in range(1, len(PAPERS) + 1):
            p = PAGES[f"r{n:02d}p"]
            t = text(p["html"])
            for a in p["real_authors"]:
                self.assertFalse(has_family(t, a["family"]), (p["id"], a["family"]))
            self.assertEqual(p["page_authors"], [])

    def test_invented_names_are_not_real_authors(self):
        real = {a["family"].lower() for p in PAGES.values() for a in p["real_authors"]}
        self.assertFalse(real & {f.lower() for _, f in INVENTED})
        self.assertEqual(len({f for _, f in INVENTED}), len(INVENTED))

    def test_build_is_reproducible(self):
        again = {p["id"]: p["html"] for p in build(CROSSREF)}
        self.assertEqual(again, {k: v["html"] for k, v in PAGES.items()})


if __name__ == "__main__":
    unittest.main()
