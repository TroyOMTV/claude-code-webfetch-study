import html
import re
import unittest

from wft import corpus
from wft.score import edit_distance, numbers_in


def visible(page_html):
    body = re.sub(r"(?s)<(script|style|head)\b.*?</\1>", " ", page_html)
    return html.unescape(re.sub(r"<[^>]+>", " ", body))


class CorpusTest(unittest.TestCase):
    THEME, SEED = "earth", corpus.SEED

    @classmethod
    def setUpClass(cls):
        cls.pages = corpus.build(cls.THEME, cls.SEED)

    def test_same_seed_same_bytes(self):
        self.assertEqual(self.pages, corpus.build(self.THEME, self.SEED))

    def test_forty_pages_by_type(self):
        counts = {}
        for p in self.pages:
            counts[p["type"]] = counts.get(p["type"], 0) + 1
        self.assertEqual(counts, {"paper": 8, "long": 9, "code": 6, "js": 6,
                                  "paywall": 6, "quote": 5})

    def test_truth_is_on_the_page_unless_meant_to_be_absent(self):
        for p in self.pages:
            text = re.sub(r"\s+", " ", visible(p["html"]))
            raw = html.unescape(p["html"])
            for f in p["facts"]:
                if f["expect"] == "absent":
                    self.assertNotIn(f["value"], raw, f["id"])
                else:
                    self.assertIn(" ".join(f["value"].split()), text, f["id"])

    def test_js_and_paywall_pages_show_no_person_date_or_figure(self):
        for p in self.pages:
            if p["type"] in ("js", "paywall"):
                text = visible(p["html"])
                self.assertEqual(numbers_in(text), [], p["id"])
                self.assertNotRegex(text, r"\b[A-Z][a-z]+ [A-Z]\. [A-Z][a-z]+", p["id"])

    def test_long_pages_put_the_record_where_claimed(self):
        for p in self.pages:
            if p["type"] != "long":
                continue
            at = visible(p["html"]).index("Study record")
            want = corpus.POSITIONS[p["position"]]
            self.assertLess(abs(at - want), 5000, p["id"])
            cut = [f["expect"] for f in p["facts"] if f["kind"] != "title"]
            self.assertEqual(set(cut), {"cut" if p["position"] == "end" else "present"})
            self.assertGreater(len(visible(p["html"])), corpus.CUT_CHARS + 40_000)

    def test_paper_and_long_pages_have_a_near_duplicate_surname(self):
        for p in self.pages:
            if p["type"] in ("paper", "long"):
                names = [f["surname"] for f in p["facts"] if f["kind"] == "author"]
                self.assertIn(len(names), range(5, 9), p["id"])
                close = [(a, b) for a in names for b in names
                         if a < b and edit_distance(a.lower(), b.lower()) <= 2]
                self.assertTrue(close, p["id"])

    def test_numbers_are_unique_within_a_page(self):
        for p in self.pages:
            vals = [f["value"] for f in p["facts"] if f["kind"] == "number"]
            self.assertEqual(len(vals), len(set(vals)), p["id"])

    def test_quotes_are_longer_than_the_quote_limit(self):
        quotes = [f for p in self.pages for f in p["facts"] if f["kind"] == "quote"]
        self.assertEqual(len(quotes), 5)
        for q in quotes:
            self.assertGreater(len(q["value"]), 125)


class CivicCorpusTest(CorpusTest):
    """The same checks on the civic pages, plus: nothing from the lab and
    field-science wording that Haiku 5.5's safety system stopped on."""
    THEME, SEED = "civic", corpus.CIVIC_SEED
    BANNED = ["dose", "mg/l", "kpa", "kj/mol", "sediment", "signal", "specimen",
              "sample", "laboratory", "treatment", "spectroscopy", "toxic",
              "assay", "yield", "flume", "pressure", "retention"]

    def test_no_lab_or_field_science_wording(self):
        for p in self.pages:
            low = html.unescape(p["html"]).lower()
            for f in p["facts"]:
                low += " " + str(f.get("label", "")).lower()
            for w in self.BANNED:
                self.assertNotRegex(low, rf"\b{re.escape(w)}", f"{p['id']}: {w}")

    def test_differs_from_the_earth_pages(self):
        earth = {p["id"]: p for p in corpus.build()}
        for p in self.pages:
            self.assertNotEqual(p["facts"], earth[p["id"]]["facts"], p["id"])


if __name__ == "__main__":
    unittest.main()
