"""Interactive REPL for Spark.

Each line is first parsed as an expression; if that succeeds, the value is
echoed. Otherwise it's parsed and executed as a statement (or sequence of
statements). The interpreter persists across lines so variables and functions
defined earlier stay in scope.
"""

from __future__ import annotations

from .errors import SparkError
from .interpreter import Interpreter, _stringify
from .lexer import tokenize
from .parser import Parser, parse


BANNER = "Spark REPL — Ctrl-D or Ctrl-C to exit."
PROMPT = ">> "


def run_repl() -> int:
    print(BANNER)
    interp = Interpreter()
    while True:
        try:
            line = input(PROMPT)
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line.strip():
            continue

        # Try to evaluate as a single expression so the user sees its value.
        try:
            tokens = tokenize(line)
            expr = Parser(tokens, line).parse_expression()
            value = interp.evaluate(expr)
            if value is not None:
                print(_stringify(value))
            continue
        except SparkError:
            pass  # fall through to statement parsing

        # Otherwise parse and execute as statements.
        try:
            tokens = tokenize(line)
            stmts = parse(tokens, line)
            interp.interpret(stmts)
        except SparkError as e:
            print(e.render())
