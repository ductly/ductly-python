# ductly-python

Official Python SDK for Ductly.

## Installation

```bash
pip install ductly
```

Requires Python 3.10 or newer.

## Usage

```python
import ductly

print(ductly.__version__)
```

## Development

This project uses [uv](https://docs.astral.sh/uv/) for environment management.

```bash
uv sync                      # create .venv with dev dependencies
uv run pytest                # run tests
uv run ruff check .          # lint
uv run ruff format .         # format
uv run mypy                  # type-check
uv build                     # build sdist and wheel into dist/
```

## Releasing

1. Bump `__version__` in `src/ductly/_version.py` and update `CHANGELOG.md`.
2. Commit, then tag the commit with `v<version>` (for example `v0.1.0`) and push the tag.
3. The `Release` workflow builds the distributions, checks that the tag matches the
   package version, and publishes to PyPI using trusted publishing.

## License

Released under the [MIT License](LICENSE).
