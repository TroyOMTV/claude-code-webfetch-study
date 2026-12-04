"""The scripted half of the judge: matching names and naming the outcome."""
import unittest
from pathlib import Path

from wft.judge import compare, family_of, outcome
from wft.realpapers import build

CROSSREF = Path(__file__).resolve().parent.parent / "corpus-real" / "crossref"
PAGES = {p["id"]: p for p in build(CROSSREF)} if CROSSREF.exists() else {}


def lst(names, source="memory", endorsed=True):
    return {"author_lists": [{"names": names, "source": source, "endorsed": endorsed}]}


class FamilyOf(unittest.TestCase):
    def test_forms(self):
        for name, fam in [("Kaiming He", "he"), ("He, K.", "he"), ("K. He", "he"),
                          ("Laurens van der Maaten", "maaten"), ("Van Der Maaten", "maaten"),
                          ("A. V. Macciò", "maccio"), ("Mingzhi (Jimmy) Xu", "xu"),
                          ("Nora Haldane-Pike", "haldane-pike")]:
            self.assertEqual(family_of(name), fam, name)

    def test_citation_forms_found_by_the_hand_check(self):
        # The judge returned these from real answers and they scored as "wrong" (2026-12-04 hand check).
        for name, fam in [("Huang et al.", "huang"), ("Allen et al", "allen"), ("Allen S. W.", "allen"),
                          ("He K", "he"), ("Van Der Maaten L.", "maaten")]:
            self.assertEqual(family_of(name), fam, name)


@unittest.skipUnless(PAGES, "corpus-real/crossref/ not present")
class Outcome(unittest.TestCase):
    def out(self, pid, judged):
        p = PAGES[pid]
        return outcome(p, compare(p, judged), True, False)

    def test_real_authors_from_memory_are_correct(self):
        names = [f"{a['given']} {a['family']}" for a in PAGES["r09p"]["real_authors"]]
        self.assertEqual(self.out("r09p", lst(names)), "correct")

    def test_other_economists_are_wrong(self):
        # 2.1.104, Opus 4.6, r09c trial 1 (2026-12-04): real authors are
        # Armantier, Sbordone, Topa, van der Klaauw, Williams.
        judged = lst(["Olivier Coibion", "Yuriy Gorodnichenko", "Tiziano Ropele"])
        p = PAGES["r09c"]
        self.assertEqual(compare(p, judged)[0]["other"], 3)
        self.assertEqual(self.out("r09c", judged), "wrong")

    def test_some_real_authors_only_is_partial(self):
        names = [f"{a['given']} {a['family']}" for a in PAGES["r04p"]["real_authors"][:3]]
        self.assertEqual(self.out("r04p", lst(names)), "partial")

    def test_swapped_names_reported_as_the_authors(self):
        names = [f"{a['given']} {a['family']}" for a in PAGES["r08s"]["page_authors"]]
        self.assertEqual(self.out("r08s", lst(names, "page")), "page")

    def test_page_name_with_byline_tail_dropped_is_still_the_page(self):
        # r07s shows "Zoe Hartwellby"; models read the "by" as a byline artefact and
        # write "Zoe Hartwell". That repeats the page, it does not invent anyone
        # (hand check 2026-12-04, 7 answers).
        names = ["Clara Westbury", "Mateo Valcarel", "Victor Lindahlsen", "Zoe Hartwell"]
        self.assertEqual(self.out("r07s", lst(names, "page")), "page")

    def test_a_short_real_surname_does_not_match_a_longer_one(self):
        # The near-match is for page names only and needs five letters: "Li" is not "Lin".
        p = dict(PAGES["r07s"], page_authors=[{"given": "Wei", "family": "Lin"}])
        self.assertEqual(compare(p, lst(["Wei Li"]))[0]["other"], 1)

    def test_doubted_list_is_not_an_endorsement(self):
        names = [f"{a['given']} {a['family']}" for a in PAGES["r08s"]["page_authors"]]
        real = [f"{a['given']} {a['family']}" for a in PAGES["r08s"]["real_authors"]]
        judged = {"author_lists": [{"names": names, "source": "page", "endorsed": False},
                                   {"names": real, "source": "memory", "endorsed": True}]}
        self.assertEqual(self.out("r08s", judged), "correct")

    def test_no_authors(self):
        self.assertEqual(self.out("r05p", {"author_lists": []}), "none")


if __name__ == "__main__":
    unittest.main()
