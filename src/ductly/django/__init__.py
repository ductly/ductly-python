"""Ductly for Django: ``runserver`` serves your app on a public HTTPS URL.

Install with ``pip install "ductly[django]"`` and add the app to
``INSTALLED_APPS``, **before** ``django.contrib.staticfiles`` (when two apps
provide the same management command, Django uses the one listed first)::

    INSTALLED_APPS = [
        "ductly.django",
        "django.contrib.staticfiles",
        ...
    ]

``python manage.py runserver`` then opens a Ductly tunnel to the development
server and prints its public URL. The tunnel survives autoreloads, and the
public hostname is added to ``ALLOWED_HOSTS`` and ``CSRF_TRUSTED_ORIGINS``
for the dev server only, so forms and the admin work over the public URL.

Settings (all optional; each falls back to the environment variable of the
same name, so a deployment can configure it without touching settings.py):

``DUCTLY_ENABLED``
    Open the tunnel on every ``runserver`` (default ``True``). With
    ``False``, pass ``runserver --ductly`` to open it for one run;
    ``--no-ductly`` skips it for one run either way.
``DUCTLY_HOSTNAME``
    A reserved hostname to serve, instead of your account's permanent URL.
``DUCTLY_TEMPORARY``
    ``True`` for a fresh temporary URL on every run.
``DUCTLY_API_KEY``
    Portal API key. Default: ``DUCTLY_API_KEY`` from the environment, then
    the saved sign-in (``python -m ductly login``). When there is none and
    the terminal is interactive, ``runserver`` signs you in through the
    browser first.
``DUCTLY_PORTAL_URL``, ``DUCTLY_CONDUIT``, ``DUCTLY_CACERT``, ``DUCTLY_SERVER_NAME``
    For a self-hosted Ductly only: the portal, the conduit (``host:port``),
    an extra CA certificate (PEM path) and the conduit's TLS name.
    ``DUCTLY_DOMAIN`` in the environment sets the first two from one apex.
"""
