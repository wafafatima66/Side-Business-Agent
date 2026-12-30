"""The two legal pages are public. Everything else on the dashboard stays behind the login."""
import unittest

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import app


class Legal(unittest.TestCase):
    def setUp(self):
        init_db()
        self.web = TestClient(app, base_url="https://testserver", follow_redirects=False)

    def test_open_without_a_login(self):
        for path, title in (("/privacy-policy", "Privacy Policy"), ("/term-of-service", "Terms of Service")):
            got = self.web.get(path, headers={"Accept": "text/html"})
            self.assertEqual(got.status_code, 200)
            self.assertIn(f"<h1>{title}</h1>", got.text)
            self.assertNotIn("__", got.text)
            self.assertEqual(self.web.head(path).status_code, 200)
        self.assertEqual(self.web.get("/terms-of-service").headers["location"], "/term-of-service")

    def test_google_promise_is_there(self):
        self.assertIn("Limited Use", self.web.get("/privacy-policy").text)

    def test_the_rest_stays_closed(self):
        for path in ("/", "/businesses", "/runs", "/privacy-policy/x", "/privacy-policyx", "/term-of-service/../businesses", "/connections"):
            self.assertIn(self.web.get(path).status_code, (401, 404), path)
            self.assertEqual(self.web.get(path, headers={"Accept": "text/html"}).status_code, 303, path)
        self.assertIn('href="/privacy-policy"', self.web.get("/login").text)


if __name__ == "__main__":
    unittest.main()
