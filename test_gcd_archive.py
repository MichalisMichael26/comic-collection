import unittest
from unittest.mock import patch

import gcd_archive
from app import app


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(str(self.status_code))


class GCDArchiveTests(unittest.TestCase):
    def setUp(self):
        gcd_archive.clear_cache_for_tests()
        self.client = app.test_client()

    @patch("gcd_archive.requests.get")
    def test_series_search_uses_v2_filters_and_returns_attribution(self, get):
        get.return_value = FakeResponse({
            "count": 1,
            "next": None,
            "results": [{
                "id": 61067,
                "name": "Batman",
                "year_began": 2011,
                "publisher": {"name": "DC Comics"},
                "country": "United States",
                "language": "English",
            }],
        })
        response = self.client.get(
            "/api/gcd-archive?resource=series&q=Batman&country=us&language=en&year=2011"
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["source"], "Grand Comics Database")
        self.assertEqual(data["license"], "CC BY-SA 4.0")
        self.assertEqual(data["results"][0]["title"], "Batman")
        self.assertEqual(data["results"][0]["source"], "https://www.comics.org/series/61067/")
        self.assertIn({"label": "Publisher", "value": "DC Comics"}, data["results"][0]["facts"])
        self.assertEqual(get.call_args.kwargs["params"]["year_began"], 2011)

    @patch("gcd_archive.requests.get")
    def test_issue_search_accepts_isbn_and_barcode(self, get):
        get.return_value = FakeResponse({
            "count": 1,
            "next": None,
            "results": [{
                "id": 878149,
                "number": "1",
                "isbn": ["9781234567890"],
                "barcode": "123456789012",
            }],
        })
        isbn = self.client.get("/api/gcd-archive?resource=issues&q=978-1-23456-789-0")
        self.assertEqual(isbn.status_code, 200)
        self.assertEqual(get.call_args.kwargs["params"]["isbn"], "9781234567890")
        barcode = self.client.get("/api/gcd-archive?resource=issues&q=123456789012")
        self.assertEqual(barcode.status_code, 200)
        self.assertEqual(get.call_args.kwargs["params"]["barcode"], "123456789012")

    @patch("gcd_archive.requests.get")
    def test_series_issue_list_and_issue_detail(self, get):
        get.side_effect = [
            FakeResponse({
                "count": 1,
                "next": None,
                "results": [{
                    "id": 878149,
                    "number": "1",
                    "key_date": "2011-11",
                    "cover_url": "https://www.comics.org/cover/123456/",
                }],
            }),
            FakeResponse({
                "id": 878149,
                "number": "1",
                "key_date": "2011-11",
                "cover_url": "https://www.comics.org/cover/123456/",
                "stories": [{
                    "id": 999,
                    "title": "Batman story",
                    "type": "Story",
                    "sequence_number": "1",
                    "characters": [{"name": "Batman"}],
                }],
            }),
        ]
        listing = self.client.get("/api/gcd-archive/series/61067/issues")
        self.assertEqual(listing.status_code, 200)
        issue = listing.get_json()["results"][0]
        self.assertEqual(issue["title"], "Issue 1")
        self.assertTrue(issue["cover_available"])
        self.assertNotIn("image", issue)
        detail = self.client.get("/api/gcd-archive/issues/878149")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.get_json()["stories"][0]["title"], "Batman story")
        self.assertEqual(get.call_count, 2)

    @patch("gcd_archive.requests.get")
    def test_identical_search_is_cached(self, get):
        get.return_value = FakeResponse({"count": 0, "next": None, "results": []})
        first = self.client.get("/api/gcd-archive?resource=creators&q=Jack%20Kirby")
        second = self.client.get("/api/gcd-archive?resource=creators&q=Jack%20Kirby")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(get.call_count, 1)

    @patch("gcd_archive.requests.get")
    def test_invalid_queries_are_rejected_without_upstream_call(self, get):
        for url in (
            "/api/gcd-archive?resource=unknown&q=Batman",
            "/api/gcd-archive?resource=series&q=x",
            "/api/gcd-archive?resource=series&q=Batman&page=0",
            "/api/gcd-archive?resource=series&q=Batman&year=1700",
            "/api/gcd-archive?resource=issues&q=Batman",
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 400)
        get.assert_not_called()

    @patch("gcd_archive.requests.get")
    def test_anonymous_hourly_limit_is_respected(self, get):
        from time import monotonic
        get.return_value = FakeResponse({"count": 0, "next": None, "results": []})
        with gcd_archive.LOCK:
            gcd_archive.REQUEST_TIMES.extend([monotonic()] * gcd_archive.MAX_REQUESTS_PER_HOUR)
        response = self.client.get("/api/gcd-archive?resource=series&q=Batman")
        self.assertEqual(response.status_code, 429)
        get.assert_not_called()

    def test_world_archive_page_exposes_gcd_search_and_license_notice(self):
        response = self.client.get("/museum/world-archive")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="gcd-form"', response.data)
        self.assertIn(b"gcd-archive.js", response.data)
        self.assertIn(b"CC BY-SA 4.0", response.data)
        self.assertIn(b"rights remain with the respective owners", response.data)


if __name__ == "__main__":
    unittest.main()
