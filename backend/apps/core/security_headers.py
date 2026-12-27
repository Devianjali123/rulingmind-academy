"""Stage 10 Item 2 (D8): browser security headers on every Django answer.

Django answers only with JSON (and, from the Media Library and public images, picture
files), so the policy allows nothing at all. The header is REPORT-ONLY (D9): the browser
reports what it would block but blocks nothing. Enforcement needs a separate owner approval.

An answer that already carries a Content-Security-Policy (the Media Library and public
image answers send an enforced ``default-src 'none'; sandbox``) keeps it unchanged and
gets no report-only policy. Headers a view has set itself are never replaced.

``frame-ancestors 'none'`` is part of the approved policy but is not sent while the policy
is report-only, because browsers ignore it there; ``X-Frame-Options: DENY`` (Django's
clickjacking middleware) protects every answer today. HSTS stays with SecurityMiddleware
(production settings only); this middleware never sends it.

Stage 10 Item 3 (C2): ``Cache-Control: no-store`` on an answer that has no
Cache-Control at all (Django's own 404 and error pages, unknown /api/ addresses, slash
redirects). An existing policy is never replaced: public images keep
``public, max-age=0, must-revalidate``, the Admin API ``no-store, private``.
"""

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

REPORT_ONLY = True

CSP_HEADER = "Content-Security-Policy-Report-Only" if REPORT_ONLY else "Content-Security-Policy"

_POLICY = {
    "default-src": "'none'",
    "base-uri": "'none'",
    "form-action": "'none'",
    "frame-ancestors": "'none'",
}

API_CSP = "; ".join(
    f"{name} {value}"
    for name, value in _POLICY.items()
    if not (REPORT_ONLY and name == "frame-ancestors")
)

# The same list as frontend/src/lib/security-headers.ts (PERMISSIONS_POLICY).
PERMISSIONS_POLICY = ", ".join(
    [
        "camera=()",
        "microphone=()",
        "geolocation=()",
        "payment=()",
        "usb=()",
        "serial=()",
        "hid=()",
        "bluetooth=()",
        "midi=()",
        "display-capture=()",
        "publickey-credentials-get=()",
        "publickey-credentials-create=()",
        "xr-spatial-tracking=()",
        "accelerometer=()",
        "gyroscope=()",
        "magnetometer=()",
        "autoplay=()",
        "fullscreen=(self)",
    ]
)


class SecurityHeadersMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if not response.has_header("Content-Security-Policy"):
            response.headers.setdefault(CSP_HEADER, API_CSP)
        response.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        if not response.has_header("Cache-Control"):
            response["Cache-Control"] = "no-store"
        return response
