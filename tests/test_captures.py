import json
import tempfile
import unittest
from pathlib import Path

from wft.captures import reader_fetches, reader_requests_by_url, reader_parts

U1 = "https://h:8445/p/a01.html?t=a01-1-111"
U2 = "https://h:8445/p/b01e.html?t=b01e-1-222"


def main_req(url):
    return {"model": "m", "tools": [{"name": "WebFetch"}],
            "messages": [{"role": "user", "content": [{"type": "text", "text": f"Fetch {url} and list"}]}]}


def reader_req(page, prompt="List it.", rules="Provide a concise response.\n - rule one\n", pre=""):
    text = f"{pre}\nWeb page content:\n---\n{page}\n---\n\n{prompt}\n\n{rules}"
    return {"model": "m", "system": [{"type": "text", "text": "id"}],
            "messages": [{"role": "user", "content": [{"type": "text", "text": text}]}]}


class TestCaptures(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="wft-test-"))
        seq = [main_req(U1), reader_req("page one"), main_req(U1),
               main_req(U2), reader_req("long part 1"), main_req(U2),
               reader_req("long part 2", pre="The content below is one part of a longer page."),
               main_req(U2),
               {"model": "m", "messages": []}]           # an empty probe
        for i, body in enumerate(seq, 1):
            (self.d / f"20261203T150000-{i:05d}.request.json").write_text(json.dumps(body))
        (self.d / "20261203T150000-00010.request.json").write_text("{broken")

    def test_readers_follow_the_trial_that_asked(self):
        m = reader_requests_by_url(self.d)
        self.assertEqual(len(m[U1]), 1)
        self.assertIn("00002", m[U1][0].name)
        self.assertEqual(len(m[U2]), 2)
        self.assertIn("00005", m[U2][0].name)
        self.assertIn("00007", m[U2][1].name)

    def test_reader_parts_keeps_part_preamble(self):
        body = reader_req("tail", pre="The content below is one part of a longer page.")
        p = reader_parts(body)
        self.assertEqual(p["page"], "tail")
        self.assertTrue(p["before"].startswith("The content below"))

    def test_http_errors_never_reach_the_reader(self):
        fetches = [{"code": 200}, {"code": None, "is_error": True}, {"code": 404}, {"code": 200}]
        self.assertEqual(reader_fetches(fetches), [0, 1, 3])

    def test_reader_parts(self):
        body = reader_req("the page\nline 2", "List it.", "Provide a concise response.\n - rule\n")
        p = reader_parts(body)
        self.assertEqual(p["page"], "the page\nline 2")
        self.assertEqual(p["prompt"], "List it.")
        self.assertTrue(p["rules"].startswith("Provide a concise"))


if __name__ == "__main__":
    unittest.main()
