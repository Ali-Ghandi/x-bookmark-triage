import hashlib
import unittest
from urllib.parse import parse_qs, urlparse

from bookmark_triage.oauth import (
    AUTHORIZE_URL,
    SCOPES,
    authorize_url,
    generate_pkce,
    generate_state,
    refresh_request_body,
    token_request_body,
    urlsafe_b64,
)


class PkceTests(unittest.TestCase):
    def test_challenge_is_s256_of_verifier(self):
        verifier, challenge = generate_pkce()
        self.assertGreaterEqual(len(verifier), 43)
        expected = urlsafe_b64(hashlib.sha256(verifier.encode("ascii")).digest())
        self.assertEqual(challenge, expected)
        self.assertNotIn("=", challenge)
        self.assertNotIn("=", verifier)

    def test_state_is_unique(self):
        self.assertNotEqual(generate_state(), generate_state())

    def test_authorize_url_includes_pkce_and_scopes(self):
        url = authorize_url("abc123", "http://127.0.0.1:8787/callback", "st", "ch")
        parsed = urlparse(url)
        self.assertTrue(url.startswith(AUTHORIZE_URL))
        q = parse_qs(parsed.query)
        self.assertEqual(q["response_type"], ["code"])
        self.assertEqual(q["client_id"], ["abc123"])
        self.assertEqual(q["redirect_uri"], ["http://127.0.0.1:8787/callback"])
        self.assertEqual(q["state"], ["st"])
        self.assertEqual(q["code_challenge"], ["ch"])
        self.assertEqual(q["code_challenge_method"], ["S256"])
        self.assertEqual(q["scope"], [SCOPES])
        for required in ("bookmark.read", "bookmark.write", "tweet.read", "users.read", "offline.access"):
            self.assertIn(required, q["scope"][0])

    def test_token_bodies(self):
        body = token_request_body(
            client_id="abc",
            redirect_uri="http://127.0.0.1:8787/callback",
            code="code1",
            code_verifier="ver",
        )
        self.assertEqual(body["grant_type"], "authorization_code")
        self.assertEqual(body["code_verifier"], "ver")
        self.assertNotIn("client_secret", body)
        refresh = refresh_request_body(client_id="abc", refresh_token="r1")
        self.assertEqual(refresh["grant_type"], "refresh_token")
        self.assertEqual(refresh["refresh_token"], "r1")


if __name__ == "__main__":
    unittest.main()
