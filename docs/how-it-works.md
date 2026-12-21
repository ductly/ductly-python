# How it fits together

The [ductly-python](https://github.com/ductly/ductly-python) repository is the
public part of the SDK: the Python API, the framework integrations and the
package metadata, under the MIT License.

The tunnel client itself (portal provisioning, the post-quantum TLS and
end-to-end encryption, multiplexing and reconnects) is the closed-source
native module `ductly._native`, written in Rust. The PyPI wheels are built
from the repository's source together with that module and the CLI binary.
The native components in the wheels are proprietary; the wheels include their
license as `LICENSE-NATIVE`.

## Contributing to these docs

The documentation lives in `docs/`, in Markdown ([MyST](https://myst-parser.readthedocs.io/)),
and is built with Sphinx. Build it locally with:

```bash
uv sync --group docs
uv run sphinx-build -W -b html docs docs/_build/html
```

A source checkout has no native core, so the docs build imports a stand-in
for it (`docs/_native_stub.py`), which also documents the exceptions.
