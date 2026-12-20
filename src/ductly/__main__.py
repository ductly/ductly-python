"""``python -m ductly``: sign in, or expose a local port.

python -m ductly login              sign in through the browser
python -m ductly login --with-key   paste an API key instead (no browser)
python -m ductly http PORT          expose localhost:PORT until Ctrl-C
"""

from __future__ import annotations

import argparse
import sys

from ductly import auth
from ductly.errors import DuctlyError
from ductly.tunnel import connect


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ductly", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_login = sub.add_parser("login", help="sign in to Ductly (shared with every Ductly client)")
    p_login.add_argument(
        "--with-key", action="store_true", help="read an API key from stdin instead of a browser"
    )
    p_login.add_argument("--no-browser", action="store_true", help="print the URL only")

    p_http = sub.add_parser("http", help="expose a local port on a public URL")
    p_http.add_argument("port", type=int)
    p_http.add_argument("--host", default="127.0.0.1", help="local host (default 127.0.0.1)")
    p_http.add_argument("--hostname", help="a reserved hostname to serve")
    p_http.add_argument("--temporary", action="store_true", help="use a fresh temporary URL")

    args = parser.parse_args(argv)
    try:
        if args.command == "login":
            if args.with_key:
                if sys.stdin.isatty():
                    print("Paste your API key (from the API Keys page) and press Enter: ", end="")
                    sys.stdout.flush()
                path = auth.login_with_key(sys.stdin.readline())
                print(f"Signed in. API key saved to {path}")
            else:
                auth.login(open_browser=not args.no_browser)
            return 0

        def show(kind: str, message: str) -> None:
            print(
                f"[{kind}] {message}",
                file=sys.stderr if kind in ("warning", "error") else sys.stdout,
            )

        with connect(
            args.port,
            host=args.host,
            hostname=args.hostname,
            temporary=args.temporary,
            on_event=show,
        ) as tunnel:
            print(f"Forwarding {tunnel.url} -> http://{tunnel.local_addr}  (Ctrl-C to stop)")
            tunnel.wait()
            return 0 if tunnel.error is None else 1
    except DuctlyError as exc:
        print(f"ductly: {exc}", file=sys.stderr)
        if getattr(exc, "kind", "") == "auth_required":
            print("Sign in with `python -m ductly login`.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
