# The `ductly` command

Every install of the SDK includes the full Ductly CLI as the `ductly`
command, so `pip install ductly` is all you need, on Windows too:

```bash
ductly http 3000              # share a local server
ductly files ./dist           # share a folder
ductly -- npm run dev         # start a dev server and share it
ductly auth login             # sign in
```

`python -m ductly` runs it too. See the
[CLI documentation](https://app.ductly.io/docs/cli) for every command.

## How it is installed

The CLI is a native binary inside the wheel; the `ductly` command runs it
with your arguments.

- `pip install -U ductly` upgrades the SDK and the CLI together.
- Set `DUCTLY_BINARY` to run a different `ductly` binary instead.
- If you also installed the CLI another way (the install script, Homebrew),
  whichever `ductly` comes first on your `PATH` wins.

From Python, {func}`ductly.cli.binary_path` gives the binary's path, and
{func}`ductly.cli.main` runs it:

```python
from ductly.cli import main

exit_code = main(["http", "3000"])
```

```{eval-rst}
.. automodule:: ductly.cli
   :members: binary_path, main
```
