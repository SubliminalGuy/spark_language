"""Spark CLI.

    python -m spark                 # REPL
    python -m spark file.spark      # run a file
    python -m spark --tokens FILE   # dump token stream and exit
    python -m spark --ast FILE      # dump AST and exit
"""

from __future__ import annotations

import sys
from pathlib import Path

from .ast_nodes import pretty
from .errors import SparkError
from .interpreter import Interpreter
from .lexer import tokenize
from .parser import parse
from .repl import run_repl


USAGE = "usage: python -m spark [--tokens|--ast] [FILE]"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    mode = "run"
    if argv and argv[0] in ("--tokens", "--ast"):
        mode = argv.pop(0).lstrip("-")

    if not argv:
        if mode != "run":
            print(USAGE, file=sys.stderr)
            return 2
        return run_repl()

    if len(argv) != 1:
        print(USAGE, file=sys.stderr)
        return 2

    path = Path(argv[0])
    try:
        source = path.read_text()
    except OSError as e:
        print(f"error: cannot read {path}: {e}", file=sys.stderr)
        return 2

    try:
        tokens = tokenize(source)
        if mode == "tokens":
            for t in tokens:
                print(t)
            return 0
        stmts = parse(tokens, source)
        if mode == "ast":
            print(pretty(stmts))
            return 0
        Interpreter(source=source).interpret(stmts)
        return 0
    except SparkError as e:
        print(e.render(), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
