"""Command-line entry point: ``python -m orgx schema`` prints the Decision Object schema."""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    """Run the CLI."""
    args = sys.argv[1:] if argv is None else argv
    if args == ["schema"]:
        from orgx.schema import schema_json

        sys.stdout.write(schema_json())
        return 0
    if args == ["version"]:
        from orgx import __version__

        sys.stdout.write(f"{__version__}\n")
        return 0
    sys.stderr.write("usage: python -m orgx {schema|version}\n")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
