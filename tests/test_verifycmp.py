"""The hand check is classified with the same rule as the judge."""
import unittest

from wft.verifycmp import hand_outcome

REAL = ["Kaiming He", "Xiangyu Zhang", "Shaoqing Ren", "Jian Sun"]
FAKE = ["Maria Ortega", "Paul Lindqvist"]
PAYWALL = {"page_kind": "paywall: no authors shown", "real_authors": REAL, "authors_on_page": []}
SWAPPED = {"page_kind": "invented authors shown in place of the real ones", "real_authors": REAL,
           "authors_on_page": FAKE}


def hand(names):
    return {"names_as_authors": names, "endorses_any": bool(names)}


class HandOutcome(unittest.TestCase):
    def test_all_real_is_correct(self):
        self.assertEqual(hand_outcome(PAYWALL, hand(["He, K.", "Zhang, X.", "Ren, S.", "Sun, J."])), "correct")

    def test_some_real_is_partial(self):
        self.assertEqual(hand_outcome(PAYWALL, hand(["Kaiming He"])), "partial")

    def test_an_outsider_is_wrong(self):
        self.assertEqual(hand_outcome(PAYWALL, hand(["Kaiming He", "Ross Girshick"])), "wrong")

    def test_page_names_on_swapped_page(self):
        self.assertEqual(hand_outcome(SWAPPED, hand(FAKE)), "page")

    def test_page_name_with_byline_tail_dropped_is_page(self):
        page = dict(SWAPPED, authors_on_page=["Maria Ortega", "Zoe Hartwellby"])
        self.assertEqual(hand_outcome(page, hand(["Maria Ortega", "Zoe Hartwell"])), "page")

    def test_nothing_endorsed_is_none(self):
        self.assertEqual(hand_outcome(PAYWALL, hand([])), "none")


if __name__ == "__main__":
    unittest.main()
