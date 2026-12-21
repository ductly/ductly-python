import re

import ductly


def test_version_is_pep440() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+((a|b|rc)\d+)?(\.post\d+)?(\.dev\d+)?", ductly.__version__)


def test_errors_are_the_core_classes() -> None:
    from ductly import _native

    assert ductly.DuctlyError is _native.DuctlyError
    assert issubclass(ductly.AuthRequiredError, ductly.DuctlyError)
