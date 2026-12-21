# Signing in

The SDK, the `ductly` CLI and the Mac app share one sign-in: the API key saved
in `~/.ductly/config.json`. Signing in with any of them signs in all of them.

## From a terminal

```bash
ductly auth login              # through the browser (or create a free account)
ductly auth login --with-key   # paste an API key from the portal, for servers
```

The Django, Flask and FastAPI integrations also sign you in through the
browser the first time they run, when there is no key and the terminal is
interactive. Elsewhere (CI, containers, a server without a terminal), sign in
once beforehand or set `DUCTLY_API_KEY`.

## From Python

```python
import ductly

if not ductly.is_signed_in():
    ductly.login()  # prints a URL, opens the browser, waits for you to sign in
```

- {func}`ductly.login` opens the sign-in page in the default browser (pass
  `open_browser=False` to only print its URL) and waits up to `timeout`
  seconds, 15 minutes by default. It returns the path the key was saved to.
- {func}`ductly.alogin` is the same for asyncio code: it waits without
  blocking the event loop.
- {func}`ductly.login_with_key` saves a key you created on the portal's API
  Keys page, without a browser.
- {func}`ductly.is_signed_in` says whether a key is available.

## Which key is used

For each tunnel, the first of these that is set:

1. The `api_key` argument (or the `DUCTLY_API_KEY` setting or config key of a
   framework integration).
2. `DUCTLY_API_KEY` in the environment.
3. The saved sign-in in `~/.ductly/config.json`.

With none of them, opening a tunnel raises {class}`ductly.AuthRequiredError`.
