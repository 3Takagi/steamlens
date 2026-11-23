import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import collect


class CollectorTests(unittest.TestCase):
    def test_new_api_pagination_and_filters(self):
        pages = [
            {"response": {"reviews": [{"recommendationid": "1", "review": "good", "voted_up": True}], "cursor": "next", "query_summary": {"num_reviews": 1}}},
            {"response": {"reviews": [{"recommendationid": "1"}, {"recommendationid": "2", "review": "bad", "voted_up": False}], "cursor": "end"}},
        ]
        with patch.object(collect, "request_json", side_effect=pages) as request, patch.object(collect.time, "sleep"):
            reviews, summary = collect.collect_reviews(2358720, 2)
        self.assertEqual([r["id"] for r in reviews], ["1", "2"])
        self.assertEqual(summary["num_reviews"], 1)
        queries = [json.loads(collect.urllib.parse.parse_qs(collect.urllib.parse.urlparse(call.args[0]).query)["input_json"][0]) for call in request.call_args_list]
        self.assertEqual(queries[0]["filter"], 1)
        self.assertEqual(queries[0]["purchase_type"], 1)
        self.assertEqual(queries[0]["languages"], ["all"])
        self.assertEqual(queries[1]["cursor"], "next")

    def test_html_response_retries_without_becoming_empty_data(self):
        def html_response(*args, **kwargs):
            response = io.BytesIO(b"<html>Store homepage</html>")
            response.headers = {"Content-Type": "text/html"}
            response.geturl = lambda: "https://store.steampowered.com/"
            return response
        with patch.object(collect.urllib.request, "urlopen", side_effect=html_response) as request, patch.object(collect.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "Expected JSON"):
                collect.request_json(collect.REVIEWS_API)
        self.assertEqual(request.call_count, 4)

    def test_snapshot_merge_keeps_published_history(self):
        public = {"snapshots": [{"date": "2026-10-22", "generated_at": "2026-10-22T01:00:00Z"}]}
        local = {"snapshots": [{"date": "2026-07-07", "generated_at": "2026-07-07T01:00:00Z"}]}
        with patch.object(collect, "load_json", side_effect=[public, local]):
            snapshots = collect.load_snapshots()["snapshots"]
        self.assertEqual([s["date"] for s in snapshots], ["2026-07-07", "2026-10-22"])


if __name__ == "__main__":
    unittest.main()
