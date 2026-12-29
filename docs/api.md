# API reference

Everything below is importable from the top-level `ductly` package, except
the framework integrations, which are documented with their guides:
{doc}`ductly.django <django>`, {doc}`ductly.flask <flask>` and
{doc}`ductly.fastapi <fastapi>`.

## Tunnels

```{eval-rst}
.. autofunction:: ductly.connect

.. autoclass:: ductly.Tunnel
   :members: url, hostname, local_addr, temporary, state, error, wait, close

.. autofunction:: ductly.aconnect

.. autoclass:: ductly.AsyncTunnel
   :members: url, hostname, local_addr, temporary, state, error, wait, close

.. py:data:: ductly.Event

   A tunnel event, ``tuple[str, str]``: ``(kind, message)``. See
   :ref:`the list of event kinds <tunnels:events>`.
```

## Signing in

```{eval-rst}
.. autofunction:: ductly.login

.. autofunction:: ductly.alogin

.. autofunction:: ductly.login_with_key

.. autofunction:: ductly.is_signed_in
```

## Errors

```{eval-rst}
.. autoexception:: ductly.DuctlyError

.. autoexception:: ductly.AuthRequiredError

.. autoexception:: ductly.InvalidApiKeyError

.. autoexception:: ductly.HostnameInUseError

.. autoexception:: ductly.ConcurrentLimitError

.. autoexception:: ductly.BlockedError
```

## Version

```{eval-rst}
.. py:data:: ductly.__version__
   :type: str

   The installed SDK version, e.g. ``"0.2.1"``. A source checkout reports a
   development version: releases get theirs when the wheels are built.
```
