class SparkError(Exception):
    """Any user-facing Spark error: lex, parse, or runtime."""

    def __init__(self, message: str, line: int, col: int, source: str | None = None):
        self.message = message
        self.line = line
        self.col = col
        self.source = source
        super().__init__(self.render())

    def render(self) -> str:
        header = f"error: {self.message} (line {self.line}, col {self.col})"
        if self.source is None:
            return header
        lines = self.source.splitlines()
        if not (1 <= self.line <= len(lines)):
            return header
        snippet = lines[self.line - 1]
        caret = " " * max(self.col - 1, 0) + "^"
        gutter = f"{self.line:>4} | "
        pad = " " * len(gutter)
        return f"{header}\n{gutter}{snippet}\n{pad}{caret}"


class LexError(SparkError):
    pass


class ParseError(SparkError):
    pass


class RuntimeErr(SparkError):
    """Named with trailing 'r' to avoid shadowing Python's RuntimeError."""
    pass
