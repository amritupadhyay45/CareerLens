"""Security-related ASGI middleware (pure ASGI: no response buffering)."""

import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings

DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
HSTS = "max-age=31536000; includeSubDomains"
STATIC_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"no-referrer",
    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
}


class SecurityHeadersMiddleware:
    """Adds hardening headers to every response.

    The Swagger and ReDoc pages load scripts from a CDN, so they are exempt from the
    strict Content-Security-Policy and from no-store caching.
    """

    def __init__(self, app: ASGIApp, app_settings: Settings) -> None:
        self.app = app
        self.settings = app_settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope["path"]
        is_docs = path.startswith(DOCS_PATHS)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = {name.lower(): value for name, value in message.get("headers", [])}
                extra = dict(STATIC_HEADERS)
                if not is_docs:
                    extra[b"content-security-policy"] = API_CSP.encode()
                    extra.setdefault(b"cache-control", b"no-store")
                if self.settings.is_production:
                    extra[b"strict-transport-security"] = HSTS.encode()
                for name, value in extra.items():
                    headers.setdefault(name, value)
                message = {**message, "headers": list(headers.items())}
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RequestSizeLimitMiddleware:
    """Rejects requests whose declared Content-Length is over the limit, before any body is read.

    Chunked uploads without a Content-Length are not caught here; the upload route also
    caps how much of the file it reads.
    """

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            declared = dict(scope["headers"]).get(b"content-length", b"")
            if declared.isdigit() and int(declared) > self.max_bytes:
                body = json.dumps({"detail": "Request body is too large"}).encode()
                await send(
                    {
                        "type": "http.response.start",
                        "status": 413,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode()),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)
