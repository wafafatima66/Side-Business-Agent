"""The dashboard must offer to sign in again once Google refuses the saved sign-in."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import httpx

from app import google_signin


class Expired(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp(prefix="google-tests-"))
        self.user = folder / "user.json"
        (folder / "client.json").write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "s"}}))
        self.user.write_text(json.dumps({"refresh_token": "old", "email": "a@b.co", "saved": 1}))
        settings = mock.Mock(google_user_file=str(self.user), google_oauth_client_file=str(folder / "client.json"), hosted=False)
        patch = mock.patch.object(google_signin, "Settings", return_value=settings)
        patch.start()
        self.addCleanup(patch.stop)

    def renew(self, status, body, before=lambda: None):
        def answer(*_, **__):
            before()
            return httpx.Response(status, json=body)
        with mock.patch.object(google_signin.httpx, "post", answer):
            return google_signin.headers()

    def state(self):
        got = google_signin.status()
        return got["signed_in"], got["expired"], got["email"]

    def test_refused_sign_in_is_shown_as_expired(self):
        self.assertEqual(self.state(), (True, False, "a@b.co"))
        with self.assertRaisesRegex(google_signin.SignInError, "expired"):
            self.renew(400, {"error": "invalid_grant"})
        self.assertEqual(self.state(), (False, True, "a@b.co"))

    def test_other_trouble_keeps_it(self):
        with self.assertRaises(google_signin.SignInError):
            self.renew(500, {})
        self.assertEqual(self.renew(200, {"access_token": "t"}), {"Authorization": "Bearer t"})
        self.assertEqual(self.state(), (True, False, "a@b.co"))

    def test_a_new_sign_in_meanwhile_stays(self):
        new = json.dumps({"refresh_token": "new", "email": "a@b.co", "saved": 2})
        with self.assertRaises(google_signin.SignInError):
            self.renew(400, {"error": "invalid_grant"}, before=lambda: self.user.write_text(new))
        self.assertEqual(self.state(), (True, False, "a@b.co"))


if __name__ == "__main__":
    unittest.main()
