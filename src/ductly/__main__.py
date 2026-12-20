"""``python -m ductly``: the Ductly CLI, same as the ``ductly`` command.

python -m ductly http PORT        share a local server on a public URL
python -m ductly auth login       sign in (shared with the SDK and every client)
python -m ductly --help           everything else
"""

from __future__ import annotations

import sys

from ductly.cli import main

if __name__ == "__main__":
    sys.exit(main())
