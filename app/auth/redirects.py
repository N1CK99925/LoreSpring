from urllib.parse import quote


def frontend_callback_url(frontend_url: str, access_token: str) -> str:
    """Where the OAuth callback sends the browser after sign-in.

    The base is always the configured frontend URL, never a request parameter, so the callback cannot be turned
    into an open redirect that hands the token to another host. The token goes in the fragment, which browsers do
    not send to servers, so it stays out of server and proxy logs and Referer headers.
    """
    return f"{frontend_url.rstrip('/')}/auth/callback#token={quote(access_token, safe='')}"
