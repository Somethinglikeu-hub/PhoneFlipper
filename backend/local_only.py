"""Lets only PhoneFlipper's own page use the API.

The server listens on 127.0.0.1, but every web page open in the phone's browser
can also send requests there. Without this check such a page could reach the ADB
shell endpoint. Standard library only, so it can be tested without FastAPI.
"""

from urllib.parse import urlsplit

LOCAL_HOSTS = {"127.0.0.1", "localhost"}


def _hostname(netloc):
    try:
        return urlsplit(f"//{netloc}").hostname
    except ValueError:
        return None


def rejection_reason(path, headers):
    """Return why a request must be refused, or None if it is allowed.

    `headers` is any mapping with lower-case names.
    """
    # A foreign domain can be pointed at 127.0.0.1 (DNS rebinding). The browser
    # still sends that domain as Host.
    host = headers.get("host", "").lower()
    if _hostname(host) not in LOCAL_HOSTS:
        return "unknown host"

    # Browsers add Origin to cross-site writes; curl and the scripts send none.
    origin = headers.get("origin")
    if origin is not None and origin.lower() not in (f"http://{host}", f"https://{host}"):
        return "foreign origin"

    # Covers requests without Origin, such as an <img> pointing at the API.
    site = headers.get("sec-fetch-site", "none").lower()
    if path.startswith("/api") and site not in ("same-origin", "none"):
        return "request from another site"

    return None
