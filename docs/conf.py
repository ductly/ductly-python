"""Sphinx configuration for the Ductly Python SDK documentation."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent

# Import the SDK from this checkout. It has no native core (that ships only
# in the release wheels), so stand in for it before anything imports ductly.
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(DOCS))
import _native_stub  # noqa: E402

sys.modules["ductly._native"] = _native_stub

# -- Project ------------------------------------------------------------------

project = "Ductly Python SDK"
author = "Ductly"
copyright = "Ductly"


# The version a release's docs are for comes from the tag being built:
# src/ductly/_version.py stays at a development version, because the
# monorepo's release tag stamps the real one into the wheels. ReadTheDocs
# gives the tag (also for "stable") in READTHEDOCS_GIT_IDENTIFIER; the
# monorepo's release workflow tags this repository v<version>.
# DUCTLY_DOCS_VERSION overrides it, for a local build.
def _docs_version() -> str:
    if override := os.environ.get("DUCTLY_DOCS_VERSION"):
        return override
    ref = os.environ.get("READTHEDOCS_GIT_IDENTIFIER", "")
    if re.fullmatch(r"v\d+(\.\d+)*\S*", ref):
        return ref[1:]
    return "development"


release = _docs_version()
version = release

# -- General ------------------------------------------------------------------

extensions = [
    "myst_parser",
    "sphinx.ext.autodoc",
    "sphinx.ext.intersphinx",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx_copybutton",
]

source_suffix = {".md": "markdown", ".rst": "restructuredtext"}
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]
nitpicky = True
nitpick_ignore = [
    # Private helper types that appear in public signatures.
    ("py:class", "ductly.tunnel._AsyncConnect"),
    ("py:class", "ductly.auth._Writer"),
    ("py:class", "EventHandler"),
    ("py:class", "AsyncEventHandler"),
    ("py:class", "core.Tunnel"),
    ("py:class", "Starlette"),
    ("py:class", "Flask"),
    ("py:class", "flask.app.Flask"),
    ("py:class", "starlette.applications.Starlette"),
]

myst_enable_extensions = ["colon_fence", "deflist", "fieldlist"]
myst_heading_anchors = 3

autodoc_member_order = "bysource"
autodoc_typehints = "description"
autodoc_typehints_format = "short"
autodoc_preserve_defaults = True
autodoc_default_options = {"members": True, "undoc-members": False}

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
}

copybutton_prompt_text = r"\$ "
copybutton_prompt_is_regexp = True
copybutton_only_copy_prompt_lines = False

# -- HTML ---------------------------------------------------------------------

html_theme = "furo"
html_title = f"Ductly Python SDK {release}"
html_static_path = ["_static"]
html_theme_options = {
    "source_repository": "https://github.com/ductly/ductly-python",
    "source_branch": "main",
    "source_directory": "docs/",
}


# -- Tunnel and AsyncTunnel ---------------------------------------------------
# They are made by connect() and aconnect(), never by hand, so their
# constructors (which take the native tunnel) stay out of the docs.

_NO_CONSTRUCTOR = {"ductly.Tunnel", "ductly.AsyncTunnel"}


def _hide_signature(app, what, name, obj, options, signature, return_annotation):  # type: ignore[no-untyped-def]
    if what == "class" and name in _NO_CONSTRUCTOR:
        return "", None
    return None


def _drop_constructor_types(app, domain, objtype, contentnode):  # type: ignore[no-untyped-def]
    # Runs just before autodoc adds the recorded type hints as a field list.
    document = getattr(app.env, "current_document", None)
    if document is not None and hasattr(document, "autodoc_annotations"):
        annotations = document.autodoc_annotations  # Sphinx 9+
    else:
        annotations = app.env.temp_data.get("annotations", {})  # Sphinx 8
    for name in _NO_CONSTRUCTOR:
        annotations.pop(name, None)


def setup(app):  # type: ignore[no-untyped-def]
    app.connect("autodoc-process-signature", _hide_signature)
    app.connect("object-description-transform", _drop_constructor_types, priority=499)
