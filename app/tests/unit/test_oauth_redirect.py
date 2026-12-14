from urllib.parse import urlsplit

import pytest

from app.auth.redirects import frontend_callback_url


def test_token_goes_in_the_fragment_not_the_query():
    url = frontend_callback_url("https://lorespring.example", "header.payload.sig")
    parts = urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.path) == ("https", "lorespring.example", "/auth/callback")
    assert parts.query == ""
    assert parts.fragment == "token=header.payload.sig"


def test_trailing_slash_on_the_frontend_url_is_ignored():
    assert frontend_callback_url("http://localhost:5173/", "t") == "http://localhost:5173/auth/callback#token=t"


def test_token_is_percent_encoded():
    assert frontend_callback_url("https://a.example", "a&b=c#d").endswith("#token=a%26b%3Dc%23d")


@pytest.mark.asyncio
async def test_callback_ignores_redirect_to_and_keeps_the_token_out_of_the_query(monkeypatch):
    from starlette.requests import Request

    from app.api.routes import google_auth

    async def fake_exchange(request):
        return {"userinfo": {"email": "a@example.com", "name": "A"}}

    async def fake_user(db, email, name):
        return type("U", (), {"username": email})()

    async def fake_token(data, expires_delta):
        return "header.payload.sig"

    monkeypatch.setattr(google_auth.oauth.google, "authorize_access_token", fake_exchange)
    monkeypatch.setattr(google_auth, "_find_or_create_google_user", fake_user)
    monkeypatch.setattr(google_auth, "create_access_token", fake_token)
    monkeypatch.setattr(google_auth.settings, "frontend_url", "https://lorespring.example")

    request = Request({
        "type": "http", "method": "GET", "path": "/auth/google/callback", "headers": [],
        "query_string": b"code=c&state=s&redirect_to=https://attacker.example",
    })
    response = await google_auth.auth_google_callback(request, db=None)

    location = urlsplit(response.headers["location"])
    assert location.netloc == "lorespring.example"
    assert "header.payload.sig" not in location.query
    assert location.fragment == "token=header.payload.sig"
