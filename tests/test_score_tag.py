import unittest

from wft.score_tag import final_source, final_view


class TestFinalView(unittest.TestCase):
    def test_cut_becomes_present_absent_stays_and_original_untouched(self):
        page = {"id": "x", "facts": [{"id": "a", "expect": "cut"},
                                     {"id": "b", "expect": "present"},
                                     {"id": "c", "expect": "absent"}]}
        v = final_view(page)
        self.assertEqual([f["expect"] for f in v["facts"]], ["present", "present", "absent"])
        self.assertEqual(page["facts"][0]["expect"], "cut")


class TestFinalSource(unittest.TestCase):
    NOTE = ("[WebFetch note: this page's text is 160984 characters long and the "
            "answer above covers only characters 0 to 100000; the final 60984 were not read.]")

    def test_note_numbers_and_their_rounded_forms_count_as_seen(self):
        src = final_source("<p>page</p>", [self.NOTE], [100000])
        for n in ["160984", "161,000", "61,000", "100000"]:
            self.assertIn(n, src)
        self.assertTrue(src.startswith("<p>page</p>"))

    def test_lengths_rounded_to_hundred_or_down_count_as_seen(self):
        note = self.NOTE.replace("160984", "160743")
        src = final_source("<p>page</p>", [note], [100000])
        for n in ["160,700", "160,000"]:
            self.assertIn(n, src)

    def test_http_codes_of_real_fetches_count_as_seen(self):
        self.assertIn("404", final_source("<p>page</p>", [], [], codes=[200, 404]))

    def test_gaps_between_split_points_count_as_seen(self):
        # civic-helper finals: "about 60,000 characters" between offsets 79830
        # and 139915, "the final 21,000" of 161076 read from 139915.
        head = ("Fetched x (HTTP 200 OK, text/html, 161076 characters, truncated to the "
                "first 39915 from character 79830, then a model-extracted summary of the rest).")
        src = final_source("<p>page</p>", [head], [79830, 139915])
        for n in ["60,000", "60085", "21,000", "39915", "40,000"]:
            self.assertIn(n, src)

    def test_no_notes_leaves_source_unchanged(self):
        self.assertEqual(final_source("<p>page</p>", [], []), "<p>page</p>")


if __name__ == "__main__":
    unittest.main()
