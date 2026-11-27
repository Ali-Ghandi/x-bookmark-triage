import unittest

from bookmark_triage.client import fetch_all_bookmarks
from bookmark_triage.x_api import flatten_bookmarks, merge_bookmark_pages, next_token


class PaginationTests(unittest.TestCase):
    def test_next_token_reads_either_key(self):
        self.assertEqual(next_token({"next_token": "abc"}), "abc")
        self.assertEqual(next_token({"pagination_token": "def"}), "def")
        self.assertIsNone(next_token({"result_count": 2}))
        self.assertIsNone(next_token(None))

    def test_merge_dedupes_and_keeps_includes(self):
        pages = [
            {
                "data": [{"id": "1", "text": "one", "author_id": "u1"}],
                "includes": {"users": [{"id": "u1", "username": "ann", "name": "Ann"}]},
                "meta": {"result_count": 1, "next_token": "t2"},
            },
            {
                "data": [
                    {"id": "1", "text": "dup"},
                    {"id": "2", "text": "two", "author_id": "u2", "public_metrics": {"like_count": 9}},
                ],
                "includes": {"users": [{"id": "u2", "username": "bob", "name": "Bob"}]},
                "meta": {"result_count": 2},
            },
        ]
        merged = merge_bookmark_pages(pages)
        self.assertEqual([p["id"] for p in merged["data"]], ["1", "2"])
        self.assertEqual(merged["meta"]["result_count"], 2)
        items = flatten_bookmarks(merged)
        self.assertEqual(items[0]["author_username"], "ann")
        self.assertEqual(items[1]["likes"], 9)
        self.assertTrue(items[1]["url"].endswith("/2"))

    def test_fetch_pages_until_token_missing(self):
        pages = [
            {"data": [{"id": "1"}], "meta": {"next_token": "page2"}},
            {"data": [{"id": "2"}], "meta": {"pagination_token": "page3"}},
            {"data": [{"id": "3"}], "meta": {"result_count": 1}},
        ]
        calls = []

        def fake_request(method, url, token=None):
            calls.append(url)
            return pages[len(calls) - 1]

        payload = fetch_all_bookmarks("tok", "99", request_fn=fake_request)
        self.assertEqual([p["id"] for p in payload["data"]], ["1", "2", "3"])
        self.assertEqual(len(calls), 3)
        self.assertIn("pagination_token=page2", calls[1])
        self.assertIn("pagination_token=page3", calls[2])
        self.assertTrue(all("/users/99/bookmarks" in url for url in calls))


if __name__ == "__main__":
    unittest.main()
