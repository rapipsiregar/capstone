"""
Random, short-lived addresses for the data that the web pages load (<= 256 LOC).

Every page gets links such as /x/9fK2vQ... that name no data, stop working after LIFETIME_SEC, and cannot be made
without the server's secret. They discourage copying in bulk; they do not hide data that the page itself shows.
"""

import base64
import hashlib
import hmac
import html
import json
import secrets
import time
from typing import Any, Dict, Optional

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from backend import config
from backend.api.answer_cache import AnswerCache

PAGE_DATA = ("page", "brands", "brand-reviews", "products", "product-detail", "review-words")
LIFETIME_SEC: int = config.DATA_LINK_MINUTES * 60
LINK_PREFIX = "/x/"
INTERNAL_PREFIX = f"/{secrets.token_hex(16)}"  # where the data routes really live; new at every start and never sent out
NEW_ANSWER_WEIGHT = 5  # an answer that must be calculated uses up the limit faster than a stored one
_SECRET: bytes = (config.DATA_LINK_SECRET or secrets.token_hex(32)).encode()
_NONCE, _EXPIRY, _SIGNATURE = 8, 4, 16


def _sign(head: bytes, name: str) -> bytes:
    """Signature that ties a random head to one kind of data."""
    return hmac.new(_SECRET, head + name.encode(), hashlib.sha256).digest()[:_SIGNATURE]


def issue_links() -> Dict[str, Any]:
    """Creates a fresh link for each kind of data, with the number of seconds that they work."""
    links = {}
    for name in PAGE_DATA:
        head = secrets.token_bytes(_NONCE) + (int(time.time()) + LIFETIME_SEC).to_bytes(_EXPIRY, "big")
        links[name] = LINK_PREFIX + base64.urlsafe_b64encode(head + _sign(head, name)).decode().rstrip("=")
    return {"expires_in": LIFETIME_SEC, "links": links}


def resolve_link(path: str) -> Optional[str]:
    """Returns the kind of data behind a link, or None when the link is invented or too old."""
    if not path.startswith(LINK_PREFIX):
        return None
    token = path[len(LINK_PREFIX):]
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
    except ValueError:
        return None
    head, signature = raw[:_NONCE + _EXPIRY], raw[_NONCE + _EXPIRY:]
    if len(signature) != _SIGNATURE or int.from_bytes(head[_NONCE:], "big") < time.time():
        return None
    return next((name for name in PAGE_DATA if hmac.compare_digest(signature, _sign(head, name))), None)


def add_links(page_html: str) -> str:
    """Writes fresh data links into the dashboard HTML."""
    value = html.escape(json.dumps(issue_links()), quote=True)
    return page_html.replace('<meta name="data-links" content="">', f'<meta name="data-links" content="{value}">', 1)


class DataLinkGate:
    """Leads valid links to the data routes and limits the number of requests per visitor and minute."""

    def __init__(self, app: ASGIApp, rate_limit: int, cache: Optional[AnswerCache] = None) -> None:
        """Wraps the server; rate_limit counts per network address and minute; without a cache every answer is fresh."""
        self.app, self.rate_limit, self.cache = app, rate_limit, cache
        self._minute, self._used = 0, {}

    def _seconds_to_wait(self, visitor: str, weight: int) -> int:
        """Counts a request; returns 0 when it is allowed, otherwise the seconds until the next minute."""
        now = time.time()
        if int(now // 60) != self._minute:
            self._minute, self._used = int(now // 60), {}
        self._used[visitor] = self._used.get(visitor, 0) + weight
        return 0 if self._used[visitor] <= self.rate_limit else 60 - int(now % 60)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handles one request; everything outside /x/ passes through unchanged."""
        if scope["type"] != "http" or not scope["path"].startswith(LINK_PREFIX):
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        if headers.get(b"sec-fetch-mode") == b"navigate" or headers.get(b"sec-fetch-site", b"same-origin") != b"same-origin":
            await self.app(scope, receive, send)  # typed in the address bar or asked by another site: no such page
            return
        name = resolve_link(scope["path"])
        stored = bool(name and self.cache and self.cache.has(name, scope))
        wait = self._seconds_to_wait((scope.get("client") or ("", 0))[0], 1 if stored else NEW_ANSWER_WEIGHT)
        if wait:
            answer = JSONResponse({"detail": "Terlalu banyak permintaan."}, 429, {"Retry-After": str(wait)})
        elif name is None:
            answer = JSONResponse({"detail": "Not Found"}, 404, {"X-Renew-Links": "1"})
        else:
            path = f"{INTERNAL_PREFIX}/{name}"
            inner = {**scope, "path": path, "raw_path": path.encode()}
            if self.cache:
                await self.cache.answer(self.app, name, inner, receive, send)
            else:
                await self.app(inner, receive, send)
            return
        await answer(scope, receive, send)
