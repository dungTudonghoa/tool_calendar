"""Regression for Google OAuth callback on HTTP localhost.

Mock the Google OAuth exchange; no real Google code/token is accessed.
"""
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from tool_calendar.api import app


def test_loopback_oauth_callback_uses_https_for_oauthlib_parsing_only():
    calls = []

    class FakeFlow:
        code_verifier = "fake-verifier"
        credentials = SimpleNamespace(to_json=lambda: '{"fake_token": "not_real"}')

        def authorization_url(self, **kwargs):
            return "https://accounts.google.com/o/oauth2/auth?state=example-state", "example-state"

        def fetch_token(self, **kwargs):
            calls.append(kwargs)

    def flow_factory(*args, **kwargs):
        calls.append({"flow_init": kwargs})
        return FakeFlow()

    with tempfile.TemporaryDirectory() as directory:
        credentials_path = Path(directory) / "credentials.json"
        credentials_path.write_text("fake client configuration", encoding="utf-8")
        token_path = Path(directory) / "token.json"
        with (patch.dict("os.environ", {
            "GOOGLE_CREDENTIALS_PATH": str(credentials_path),
            "GOOGLE_TOKEN_PATH": str(token_path),
        }),
              patch("google_auth_oauthlib.flow.Flow.from_client_secrets_file",
                    side_effect=flow_factory)):
            with TestClient(app) as client:
                connect = client.get("/api/auth/connect", follow_redirects=False)
                assert connect.status_code in (302, 303, 307)
                assert "tool_calendar_session=" in connect.headers.get("set-cookie", "")
                callback = client.get(
                    "/api/auth/callback?state=example-state&code=fake_auth_code",
                    follow_redirects=False,
                )
                assert callback.status_code in (302, 303, 307), callback.text

        assert calls[-1]["authorization_response"].startswith(
            "https://testserver/api/auth/callback?state=example-state"
        )
        assert calls[1]["flow_init"]["redirect_uri"] == (
            "http://127.0.0.1:8000/api/auth/callback"
        )
        assert calls[1]["flow_init"]["code_verifier"] == "fake-verifier"
        assert token_path.exists()
        assert token_path.stat().st_mode & 0o777 == 0o600
