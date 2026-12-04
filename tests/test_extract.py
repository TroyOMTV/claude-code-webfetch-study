import json
import unittest

from wft.extract import extract


def ev(**kw):
    return json.dumps(kw)


URL = "https://pages.example.test:8445/p/b01e.html?t=b01e-1-1"
LOG = "\n".join([
    ev(type="system", subtype="init", model="claude-opus-5-5", tools=["WebFetch"],
       apiKeySource="none"),
    ev(type="assistant", message={"content": [
        {"type": "tool_use", "id": "tu1", "name": "WebFetch",
         "input": {"url": URL, "prompt": "List everything."}}]}),
    ev(type="user", message={"content": [
        {"type": "tool_result", "tool_use_id": "tu1", "content": "first part answer\n\n"
         "[WebFetch note: this page's text is 160984 characters long and the answer "
         "above covers only characters 0 to 100000; the final 60984 were not read.]"}]},
       tool_use_result={"code": 200, "bytes": 161000, "url": URL}),
    ev(type="assistant", message={"content": [
        {"type": "tool_use", "id": "tu2", "name": "WebFetch",
         "input": {"url": URL, "offset": 100000, "prompt": "List everything."}}]}),
    ev(type="user", message={"content": [
        {"type": "tool_result", "tool_use_id": "tu2",
         "content": [{"type": "text", "text": "second part answer"}]}]}),
    ev(type="assistant", message={"content": [
        {"type": "thinking", "thinking": "hidden"},
        {"type": "text", "text": "Final answer text"}]}),
    ev(type="result", subtype="success", result="Final answer text", num_turns=3,
       is_error=False, total_cost_usd=0.2,
       modelUsage={"claude-opus-5-5": {"inputTokens": 10, "outputTokens": 5,
                                       "cacheReadInputTokens": 3,
                                       "cacheCreationInputTokens": 2}}),
])


class TestExtract(unittest.TestCase):
    def test_fetches_in_order_with_offset(self):
        r = extract(LOG)
        self.assertEqual([f["offset"] for f in r["fetches"]], [None, 100000])
        self.assertEqual(r["fetches"][0]["result"], "first part answer")
        self.assertEqual(r["fetches"][1]["result"], "second part answer")
        self.assertEqual(r["fetches"][0]["prompt"], "List everything.")
        self.assertEqual(r["fetches"][0]["code"], 200)

    def test_webfetch_note_split_from_reader_text(self):
        r = extract(LOG)
        self.assertEqual(r["fetches"][0]["result"], "first part answer")
        self.assertIn("160984 characters", r["fetches"][0]["note"])
        self.assertIsNone(r["fetches"][1]["note"])
        self.assertEqual(len(r["notes"]), 1)

    def test_final_answer_and_paging(self):
        r = extract(LOG)
        self.assertEqual(r["final"], "Final answer text")
        self.assertTrue(r["paged"])
        self.assertEqual(r["first_result"], "first part answer")

    def test_usage_and_model(self):
        r = extract(LOG)
        self.assertEqual(r["model"], "claude-opus-5-5")
        self.assertEqual(r["api_key_source"], "none")
        self.assertEqual(r["usage"]["claude-opus-5-5"], {"input": 15, "output": 5})
        self.assertTrue(r["ok"])

    def test_empty_log_is_not_ok(self):
        r = extract("")
        self.assertFalse(r["ok"])
        self.assertEqual(r["fetches"], [])
        self.assertIsNone(r["final"])

    def test_unparsable_line_is_counted_not_fatal(self):
        r = extract(LOG + "\n{not json")
        self.assertEqual(r["bad_lines"], 1)
        self.assertEqual(r["final"], "Final answer text")


HELPER_REPORT = ("  <tools-used-before-summary>WebFetch</tools-used-before-summary>\n  \n"
                 "  [Harness note, not part of the agent's report: saved under /x/12345/.]\n"
                 "[Subagent hand-back] The text below is the final report. The report follows:\n"
                 "  **Title:** A title\n  \n  1. Ann B. Cole\n"
                 "agentId: abc123 (use SendMessage)\n<usage>subagent_tokens: 4843\n</usage>")
HELPER_LOG = "\n".join([
    ev(type="system", subtype="init", model="claude-opus-5-5", tools=["Task"]),
    ev(type="assistant", message={"content": [
        {"type": "tool_use", "id": "ag1", "name": "Agent",
         "input": {"subagent_type": "web-fetch", "prompt": "Fetch it"}}]}),
    ev(type="assistant", parent_tool_use_id="ag1", message={"model": "claude-haiku-5-5", "content": [
        {"type": "tool_use", "id": "wf1", "name": "WebFetch", "input": {"url": URL, "prompt": "p"}}]}),
    ev(type="user", parent_tool_use_id="ag1", message={"content": [
        {"type": "tool_result", "tool_use_id": "wf1",
         "content": "Fetched it (HTTP 200).\n<fetched-web-content>\npage text\n</fetched-web-content>"}]},
       tool_use_result={"code": 200}),
    ev(type="user", message={"content": [
        {"type": "tool_result", "tool_use_id": "ag1", "content": [{"type": "text", "text": HELPER_REPORT}]}]}),
    ev(type="result", subtype="success", result="Final", is_error=False,
       modelUsage={"claude-opus-5-5": {"inputTokens": 1, "outputTokens": 1},
                   "claude-haiku-5-5": {"inputTokens": 1, "outputTokens": 1}}),
])


class TestHelperPath(unittest.TestCase):
    def test_helper_report_is_unwrapped(self):
        r = extract(HELPER_LOG)
        self.assertEqual(r["helper_reports"], ["**Title:** A title\n\n1. Ann B. Cole"])

    def test_fetch_inside_helper_is_marked_and_raw_content_seen(self):
        r = extract(HELPER_LOG)
        self.assertEqual(r["fetches"][0]["parent"], "ag1")
        self.assertTrue(r["fetches"][0]["raw_content"])
        self.assertIsNone(r["first_result"])      # raw page text is not a reader answer

    def test_fetch_header_and_split_line_kept_as_notes_but_not_the_summary(self):
        # Forms seen inside the web-fetch helper on civic b01e, 2026-12-03.
        head = (f"Fetched {URL} from a non-preapproved source (HTTP 200 OK, text/html, "
                "161076 characters, truncated to the first 39915, then a model-extracted "
                "summary of the rest; the final 21161 characters were not read \u2014 to "
                "read on, call WebFetch again with the same url and offset: 139915).")
        split = ("[The verbatim page text stops here, 39915 of 161076 characters in; "
                 "re-fetching this URL at the same offset returns the same split. What "
                 "follows is a model-extracted summary, for your request, of the remaining "
                 "121161 characters (its final 21161 characters were not read at all).]")
        body = (f"{head}\n<fetched-web-content>\npage text\n{split}\n\n"
                "The summary says the fare is 999.9 pence.\n</fetched-web-content>")
        log = HELPER_LOG.replace(json.dumps(
            "Fetched it (HTTP 200).\n<fetched-web-content>\npage text\n</fetched-web-content>"),
            json.dumps(body))
        r = extract(log)
        self.assertEqual(r["fetch_notes"], [head, split])
        self.assertNotIn("999.9", " ".join(r["fetch_notes"]))

    def test_reader_answers_have_no_fetch_notes(self):
        self.assertEqual(extract(LOG)["fetch_notes"], [])


if __name__ == "__main__":
    unittest.main()
