import unittest

from wft.run_bc import is_refusal, without_rule

TEXT = ("\nWeb page content:\n---\npage\n---\n\nList it.\n\nProvide a concise response.\n"
        " - Enforce a limit.\n"
        " - Rule text that should never be word-for-word the same.\n"
        " - Another rule.\n")


class TestWithoutRule(unittest.TestCase):
    def test_removes_exactly_that_line(self):
        out = without_rule(TEXT)
        self.assertNotIn("word-for-word", out)
        self.assertIn(" - Enforce a limit.\n - Another rule.\n", out)
        self.assertEqual(len(TEXT) - len(out), len(TEXT.splitlines(True)[10]))

    def test_refuses_when_rule_missing_or_doubled(self):
        with self.assertRaises(ValueError):
            without_rule("no rule here")
        line = TEXT.splitlines(True)[10]
        with self.assertRaises(ValueError):
            without_rule(TEXT + line)


class TestRefusal(unittest.TestCase):
    def test_refusal_by_stop_reason(self):
        self.assertTrue(is_refusal({"stop_reason": "refusal", "is_error": True, "result": "x"}))

    def test_refusal_by_message(self):
        self.assertTrue(is_refusal({"is_error": True, "result": "API Error: Haiku 5.5 can't help with this."}))

    def test_safety_stop_then_polite_decline_is_a_refusal(self):
        self.assertTrue(is_refusal({"stop_reason": "end_turn", "is_error": False,
                                    "safety_stops": 1,
                                    "result": "I can't continue with that response."}))

    def test_normal_answer(self):
        self.assertFalse(is_refusal({"stop_reason": "end_turn", "is_error": False, "safety_stops": 0, "result": "Title: x"}))


if __name__ == "__main__":
    unittest.main()
