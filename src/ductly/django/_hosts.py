"""Let the development server accept requests for the tunnel's hostname."""

from __future__ import annotations

from django.conf import settings

#: Set by the runserver parent process for its autoreloaded child.
PUBLIC_HOST_ENV = "DUCTLY_DJANGO_PUBLIC_HOST"

# What Django allows when DEBUG is on and ALLOWED_HOSTS is empty
# (django.http.request.HttpRequest.get_host). Appending to an empty list
# would otherwise switch those defaults off.
_DEBUG_DEFAULT_HOSTS = [".localhost", "127.0.0.1", "[::1]"]


def trust_public_host(host: str) -> None:
    """Add *host* to ALLOWED_HOSTS and ``https://host`` to CSRF_TRUSTED_ORIGINS.

    Requests reach the dev server through the tunnel as plain HTTP with the
    public ``Host``, and browsers send ``Origin: https://<host>`` on POSTs, so
    without both a form or the admin login over the public URL would fail.
    Only the running process's settings change; nothing is written to disk.
    """
    allowed = list(getattr(settings, "ALLOWED_HOSTS", []) or [])
    if not allowed and settings.DEBUG:
        allowed = list(_DEBUG_DEFAULT_HOSTS)
    if "*" not in allowed and host not in allowed:
        allowed.append(host)
    settings.ALLOWED_HOSTS = allowed

    origin = f"https://{host}"
    trusted = list(getattr(settings, "CSRF_TRUSTED_ORIGINS", []) or [])
    if origin not in trusted:
        trusted.append(origin)
    settings.CSRF_TRUSTED_ORIGINS = trusted
