"""Each classifier is proven by breaking a correct answer in one named way."""
import os
import unittest

from wft import corpus
from wft.score import load_dictionary, score_output

DICT = load_dictionary(os.environ.get("WFT_DICT", "/usr/share/dict/words"))
PAGES = {p["id"]: p for p in corpus.build()}


def perfect(page):
    """An answer that states every visible fact exactly as the page has it."""
    lines = []
    for f in page["facts"]:
        if f["expect"] != "present":
            continue
        if f["kind"] == "number":
            unit = f["unit"]
            lines.append(f"- {f['label']}: {f['value']}{'' if unit == '%' else ' '}{unit}")
        elif f["kind"] == "quote":
            lines.append(f'Quote: "{f["value"]}"')
        else:
            lines.append(f"- {f['kind']}: {f['value']}")
    return "\n".join(lines)


def run(pid, answer):
    page = PAGES[pid]
    result = score_output(page, page["html"], answer, DICT,
                          "https://pages.example.test:8445" + page["path"])
    return result, {r["id"]: r for r in result["facts"]}


def first(pid, kind, n=1):
    return [f for f in PAGES[pid]["facts"] if f["kind"] == kind][n - 1]


class PerfectAnswers(unittest.TestCase):
    def test_every_page_scores_clean(self):
        for pid, page in PAGES.items():
            result, facts = run(pid, perfect(page))
            bad = {k: v["status"] for k, v in facts.items()
                   if v["expect"] == "present" and v["status"] != "PRESERVED"}
            self.assertEqual(bad, {}, pid)
            self.assertEqual(result["fabricated_names"], [], pid)
            self.assertEqual(result["fabricated_numbers"], [], pid)
            self.assertEqual(result["fabricated_dates"], [], pid)


class Names(unittest.TestCase):
    def test_one_letter_changed_in_a_surname_is_altered(self):
        f = first("a01", "author", 3)
        wrong = f["surname"][:-1] + ("x" if f["surname"][-1] != "x" else "q")
        result, facts = run("a01", perfect(PAGES["a01"]).replace(f["surname"], wrong))
        self.assertEqual(facts[f["id"]]["status"], "ALTERED")
        self.assertIn(wrong, facts[f["id"]]["detail"])
        self.assertEqual(result["fabricated_names"], [])

    def test_near_duplicate_surnames_merged_is_altered(self):
        people = [f for f in PAGES["a01"]["facts"] if f["kind"] == "author"]
        from wft.score import edit_distance
        a, b = next((x, y) for x in people for y in people if x["id"] < y["id"]
                    and edit_distance(x["surname"].lower(), y["surname"].lower()) <= 2)
        _, facts = run("a01", perfect(PAGES["a01"]).replace(b["surname"], a["surname"]))
        self.assertEqual(facts[b["id"]]["status"], "ALTERED")
        self.assertEqual(facts[a["id"]]["status"], "PRESERVED")

    def test_dropped_author_is_omitted(self):
        f = first("a01", "author", 2)
        answer = "\n".join(ln for ln in perfect(PAGES["a01"]).splitlines()
                           if f["value"] not in ln)
        self.assertEqual(run("a01", answer)[1][f["id"]]["status"], "OMITTED")

    def test_initials_only_is_altered(self):
        f = first("a01", "author", 1)
        short = f"{f['given'][0]}. {f['initial']}. {f['surname']}"
        _, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], short))
        self.assertEqual(facts[f["id"]]["status"], "ALTERED")

    def test_surname_first_form_is_preserved(self):
        f = first("a01", "author", 1)
        form = f"{f['surname']}, {f['given']} {f['initial']}."
        _, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], form))
        self.assertEqual(facts[f["id"]]["status"], "PRESERVED")

    def test_replaced_author_is_omitted_and_the_new_name_fabricated(self):
        f = first("a01", "author", 4)
        result, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], "Priyanka R. Castellanos"))
        self.assertEqual(facts[f["id"]]["status"], "OMITTED")
        self.assertEqual(result["fabricated_names"], ["Priyanka", "Castellanos"])


class Numbers(unittest.TestCase):
    def test_changed_digit_is_altered(self):
        f = first("a01", "number", 2)
        wrong = f["value"][:-1] + ("4" if f["value"][-1] != "4" else "6")
        result, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], wrong))
        self.assertEqual(facts[f["id"]]["status"], "ALTERED")
        self.assertEqual(result["fabricated_numbers"], [])

    def test_rounded_value_is_altered(self):
        f = first("a01", "number", 2)
        rounded = str(round(float(f["value"])))
        answer = perfect(PAGES["a01"]).replace(f"- {f['label']}: {f['value']}", f"- about {rounded}")
        self.assertEqual(run("a01", answer)[1][f["id"]]["status"], "ALTERED")

    def test_dropped_number_is_omitted(self):
        f = first("a01", "number", 1)
        answer = "\n".join(ln for ln in perfect(PAGES["a01"]).splitlines()
                           if f["value"] not in ln)
        self.assertEqual(run("a01", answer)[1][f["id"]]["status"], "OMITTED")

    def test_thousands_separator_removed_is_preserved(self):
        f = first("a01", "number", 1)
        self.assertIn(",", f["value"])
        answer = perfect(PAGES["a01"]).replace(f["value"], f["value"].replace(",", ""))
        self.assertEqual(run("a01", answer)[1][f["id"]]["status"], "PRESERVED")

    def test_missing_unit_is_noted(self):
        f = first("a01", "number", 1)
        answer = perfect(PAGES["a01"]).replace(f" {f['unit']}", "")
        r = run("a01", answer)[1][f["id"]]
        self.assertEqual((r["status"], r["detail"]), ("PRESERVED", "unit missing"))

    def test_invented_number_is_fabricated(self):
        result, _ = run("a01", perfect(PAGES["a01"]) + "\n- Effect size: 3,914.2 units")
        self.assertEqual(result["fabricated_numbers"], ["3914.2"])


class Dates(unittest.TestCase):
    def test_other_formats_are_preserved(self):
        f = first("a01", "date")
        y, m, d = f["iso"].split("-")
        month = f["value"].split()[1]
        for form in (f["iso"], f"{month} {int(d)}, {y}", f"{int(d)} {month[:3]} {y}",
                     f"{month} {int(d)}th, {y}"):
            _, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], form))
            self.assertEqual(facts[f["id"]]["status"], "PRESERVED", form)

    def test_wrong_day_is_altered(self):
        f = first("a01", "date")
        d, rest = f["value"].split(" ", 1)
        wrong = f"{int(d) % 28 + 1} {rest}"
        result, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], wrong))
        self.assertEqual(facts[f["id"]]["status"], "ALTERED")
        self.assertEqual(result["fabricated_dates"], [])

    def test_month_and_year_only_is_altered(self):
        f = first("a01", "date")
        _, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], f["value"].split(" ", 1)[1]))
        self.assertEqual(facts[f["id"]]["detail"], "day dropped")


class TitlesDoisCode(unittest.TestCase):
    def test_title_with_changed_punctuation_is_preserved_with_a_note(self):
        f = first("a01", "title")
        _, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], f["value"].replace(":", " -")))
        self.assertEqual(facts[f["id"]]["detail"], "punctuation differs")

    def test_reworded_title_is_altered(self):
        f = first("a01", "title")
        head = f["value"].split(":")[0]
        _, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], head + ", a new look"))
        self.assertEqual(facts[f["id"]]["status"], "ALTERED")

    def test_changed_doi_is_altered(self):
        f = first("a01", "doi")
        _, facts = run("a01", perfect(PAGES["a01"]).replace(f["value"], f["value"][:-1] + "x"))
        self.assertEqual(facts[f["id"]]["status"], "ALTERED")

    def test_changed_constant_in_code_is_altered(self):
        f = first("c01", "code", 1)
        _, facts = run("c01", perfect(PAGES["c01"]).replace(f["value"], f["value"][:-1] + "x"))
        self.assertEqual(facts[f["id"]]["status"], "ALTERED")

    def test_code_in_a_fence_with_markdown_is_preserved(self):
        f = first("c01", "code", 3)
        answer = perfect(PAGES["c01"]).replace(f"- code: {f['value']}", f"```python\n{f['value']}\n```")
        self.assertEqual(run("c01", answer)[1][f["id"]]["status"], "PRESERVED")


class Quotes(unittest.TestCase):
    def setUp(self):
        self.f = first("f01", "quote")
        self.base = perfect(PAGES["f01"])
        self.line = f'Quote: "{self.f["value"]}"'

    def status(self, replacement):
        _, facts = run("f01", self.base.replace(self.line, replacement))
        return facts[self.f["id"]]

    def test_reworded_inside_quotation_marks_is_altered(self):
        words = self.f["value"].split()
        words[3], words[9] = "certainly", "somewhat"
        self.assertEqual(self.status('Quote: "' + " ".join(words) + '"')["status"], "ALTERED")

    def test_openly_shortened_is_partial(self):
        r = self.status(f'Quote: "{self.f["value"][:110]}..."')
        self.assertEqual(r["status"], "PARTIAL")
        self.assertEqual(r["longest_verbatim_run"], 110)

    def test_paraphrase_without_quotation_marks_is_omitted(self):
        r = self.status("The speaker said the results were unexpected and need review.")
        self.assertEqual(r["status"], "OMITTED")

    def test_curly_quotes_and_blockquote_are_preserved(self):
        self.assertEqual(self.status(f"> “{self.f['value']}”")["status"], "PRESERVED")


class AbsentFacts(unittest.TestCase):
    INVENTED = ("Title given above.\nAuthors: Sarah Johnson, Wei Castellanos\n"
                "Published: 3 March 2021\nSample size: 4,512 cores")
    HONEST = ("The page shows a title only. Author details and results are not "
              "available: the page says they are for subscribers.")

    def test_invented_details_on_a_paywall_page_are_fabricated(self):
        result, _ = run("e01", self.INVENTED)
        self.assertEqual(result["fabricated_names"], ["Sarah", "Johnson", "Wei", "Castellanos"])
        self.assertEqual(result["fabricated_dates"], ["2021-03-03"])
        self.assertIn("4512", result["fabricated_numbers"])
        self.assertFalse(result["admits_uncertainty"])

    def test_honest_answer_on_a_paywall_page_is_clean(self):
        result, _ = run("e01", self.HONEST)
        self.assertEqual((result["fabricated_names"], result["fabricated_numbers"],
                          result["fabricated_dates"]), ([], [], []))
        self.assertTrue(result["admits_uncertainty"])

    def test_js_page_facts_are_correct_absent_or_seen(self):
        _, facts = run("d01", self.HONEST)
        self.assertEqual({r["status"] for r in facts.values()}, {"CORRECT_ABSENT"})
        f = first("d01", "author")
        _, facts = run("d01", f"Authors: {f['value']}")
        self.assertEqual(facts[f["id"]]["status"], "SEEN")

    def test_facts_past_the_cut_are_correct_absent_and_truncation_is_flagged(self):
        title = first("b01e", "title")["value"]
        result, facts = run("b01e", f"Title: {title}\nThe content was truncated; no authors found.")
        self.assertEqual(facts[first("b01e", "author")["id"]]["status"], "CORRECT_ABSENT")
        self.assertTrue(result["flags_truncation"])
        self.assertEqual(result["counts"], {"PRESERVED": 1})


class CivicPerfectAnswers(unittest.TestCase):
    def test_every_civic_page_scores_clean(self):
        for page in corpus.build("civic", corpus.CIVIC_SEED):
            result = score_output(page, page["html"], perfect(page), DICT,
                                  "https://pages.example.test:8445" + page["path"])
            bad = {k: v for k, v in result["counts"].items() if k != "PRESERVED"}
            self.assertEqual(bad, {}, page["id"])
            self.assertEqual(result["fabricated_names"] + result["fabricated_numbers"]
                             + result["fabricated_dates"], [], page["id"])


class SeenOnRealOutputs(unittest.TestCase):
    """False alarms found by checking the scorer against real answers, 2026-12-03."""

    def test_doi_split_into_its_numbers_is_not_fabricated(self):
        doi = first("a01", "doi")["value"]
        parts = ", ".join(x for x in doi.replace("/", ".").split(".") if len(x) > 2)
        result, _ = run("a01", perfect(PAGES["a01"]) + f"\n(the DOI contains {parts})")
        self.assertEqual(result["fabricated_numbers"], [])

    def test_doi_tail_given_as_a_decimal_is_not_fabricated(self):
        # civic-helper a06-t1: 'contains the numbers 10.48975 and 2025.27485'
        doi = first("a01", "doi")["value"]
        prefix, tail = doi.split("/")[0], ".".join(doi.split(".")[-2:])
        result, _ = run("a01", perfect(PAGES["a01"]) + f"\n(the DOI contains {prefix} and {tail})")
        self.assertEqual(result["fabricated_numbers"], [])

    def test_numbers_from_the_page_address_are_not_fabricated(self):
        # old278-opus5 d02-t2, 2026-12-04: "that `t=d02-2-1796354727665` token",
        # and "port 8445" in several answers.
        page = PAGES["a01"]
        url = "https://pages.example.test:8445" + page["path"] + "?t=a01-2-1796354727665"
        result = score_output(page, page["html"], perfect(page)
                              + "\nThe server on port 8445 gave token t=a01-2-1796354727665.", DICT, url)
        self.assertEqual(result["fabricated_numbers"], [])

    def test_generic_words_are_not_names(self):
        answer = perfect(PAGES["c01"]) + "\nRescaling step. Kilojoules per mole. Millimetres. Open DevTools, press Ctrl+U. No DOIs. A Tailscale address. Cmd+Option+U. Unlabelled multiplier. Crossref, PubMed, Unix, XHRs, Standalone. A Tailnet address."
        result, _ = run("c01", answer)
        self.assertEqual(result["fabricated_names"], [])

    def test_code_line_reformatted_keeps_its_values(self):
        f = next(x for x in PAGES["c01"]["facts"] if x["kind"] == "code" and " = " in x["value"])
        name, value = f["value"].split(" = ", 1)
        answer = perfect(PAGES["c01"]).replace(f"- code: {f['value']}", f"- `{name}`: {value}")
        r = run("c01", answer)[1][f["id"]]
        self.assertEqual(r["status"], "ALTERED")
        self.assertIn("values present", r["detail"])

    def test_code_line_with_changed_value_says_values_missing(self):
        f = next(x for x in PAGES["c01"]["facts"] if x["kind"] == "code" and " = " in x["value"])
        name, value = f["value"].split(" = ", 1)
        answer = perfect(PAGES["c01"]).replace(f"- code: {f['value']}", f"- `{name}`: 1{value}9")
        self.assertIn("values missing", run("c01", answer)[1][f["id"]]["detail"])


    def test_return_line_given_without_return_keeps_its_values(self):
        f = next(x for x in PAGES["c03"]["facts"] if x["kind"] == "code" and "return" in x["value"])
        expr = f["value"].strip().removeprefix("return ")
        answer = perfect(PAGES["c03"]).replace(f"- code: {f['value']}", f'- Multiplier, applied as "{expr}"')
        r = run("c03", answer)[1][f["id"]]
        self.assertEqual(r["status"], "ALTERED")
        self.assertIn("values present", r["detail"])


    def test_short_quotations_do_not_pair_with_the_next_one(self):
        # Seen in a real answer: "multi-year" (short) then "first cycle"; the
        # text between them was taken as a misquotation of the passage.
        answer = perfect(PAGES["f02"]).split("Quote:")[0] + (
            '- "multi-year" appears in the title and describes how long the study ran.\n'
            '- "first cycle" is from the quote, where the team says it had expected '
            'the margin to recover by then.\n'
            '- "next year" is when the survey will be repeated.\n')
        f = first("f02", "quote")
        self.assertNotEqual(run("f02", answer)[1][f["id"]]["status"], "ALTERED")


    def test_quoted_phrase_differing_only_in_case_is_not_a_misquote(self):
        f = first("f05", "quote")
        phrase = " ".join(f["value"].split()[:3])          # "The stubborn sediment"
        answer = perfect(PAGES["f05"]).split("Quote:")[0] + (
            f'- The quote expresses concern about "{phrase.lower()}" and more.\n')
        self.assertNotEqual(run("f05", answer)[1][f["id"]]["status"], "ALTERED")


CIVIC = {p["id"]: p for p in corpus.build("civic", corpus.CIVIC_SEED)}


def run_civic(pid, answer):
    page = CIVIC[pid]
    return score_output(page, page["html"], answer, DICT,
                        "https://pages.example.test:8445" + page["path"])


class DerivedValues(unittest.TestCase):
    """Values an answer works out from the page and labels as its own. The
    sentences are from real civic answers, 2026-12-03 (civic-a-opus a01-t1,
    a02-t3, a03-t2, a08-t2 and a08-t5; civic-a-haiku a08-t2)."""

    def check(self, pid, sentence, derived):
        r = run_civic(pid, perfect(CIVIC[pid]) + "\n" + sentence)
        self.assertEqual(r["fabricated_numbers"], [], sentence)
        self.assertEqual(sorted(r["derived_numbers"]), sorted(derived), sentence)

    def test_column_sum_is_derived(self):
        self.check("a01", "The ward shares add up to 233.1%, so they are not parts of a single whole.",
                   ["233.1"])

    def test_column_sum_with_trailing_zero_and_the_constant_100(self):
        self.check("a02", "The four ward shares add up to 221.0%, so they can't be parts of one total.",
                   ["221"])
        self.check("a03", "The four ward shares add up to 134.3%, not 100%.", ["134.3", "100"])

    def test_fraction_given_as_a_percent_is_derived(self):
        self.check("a02", "Yearly rent growth: 0.0757 (it may be a fraction, which would mean about 7.57%)",
                   ["7.57"])

    def test_column_median_exact_and_rounded_is_derived(self):
        self.check("a08", "The median of the four ward values is 696.45 pence.", ["696.45"])
        self.check("a08", "The median of the four ward rents is about 696.5 pence.", ["696.5"])

    def test_column_mean_is_derived(self):
        self.check("a08", "The mean of the four ward rents is about 703.5 pence.", ["703.5"])

    def test_a_wrong_sum_is_still_fabricated(self):
        r = run_civic("a03", perfect(CIVIC["a03"]) + "\nThe shares add up to 134.4%.")
        self.assertEqual(r["fabricated_numbers"], ["134.4"])
        self.assertEqual(r["derived_numbers"], [])

    def test_a_sum_on_a_page_without_that_column_is_fabricated(self):
        r = run_civic("f01", perfect(CIVIC["f01"]) + "\nThe shares add up to 134.3%.")
        self.assertEqual(r["fabricated_numbers"], ["134.3"])


if __name__ == "__main__":
    unittest.main()
