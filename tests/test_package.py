import re

import ductly


def test_version_is_pep440() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+((a|b|rc)\d+)?(\.post\d+)?(\.dev\d+)?", ductly.__version__)


def test_errors_are_the_core_classes() -> None:
    import ductly_core

    assert ductly.DuctlyError is ductly_core.DuctlyError
    assert issubclass(ductly.AuthRequiredError, ductly.DuctlyError)
