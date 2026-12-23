"""Headers that tell browsers to refuse foreign scripts and to keep this site out of frames on other sites."""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self'",  # only this site's own files: no inline scripts, no other domains
    "style-src 'self' https://fonts.googleapis.com",
    "style-src-attr 'unsafe-inline'",  # chart bars get their size from a style attribute
    "font-src https://fonts.gstatic.com",
    "img-src 'self' data:",  # data: is the dropdown arrow in style.css
    "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
])
PROTECTION = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
}


class BrowserProtection:
    """Adds the protection headers to every answer."""

    def __init__(self, app: ASGIApp) -> None:
        """Wraps the server."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handles one request and adds the headers when the answer starts."""
        async def send_protected(message: Message) -> None:
            """Passes a message on, with the headers on the first one."""
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(PROTECTION)
            await send(message)

        await self.app(scope, receive, send_protected if scope["type"] == "http" else send)
