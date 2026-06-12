from .errors import LexError
from .tokens import KEYWORDS, Token, TokenType


SINGLE_CHAR: dict[str, TokenType] = {
    "(": TokenType.LEFT_PAREN,
    ")": TokenType.RIGHT_PAREN,
    "{": TokenType.LEFT_BRACE,
    "}": TokenType.RIGHT_BRACE,
    ",": TokenType.COMMA,
    ";": TokenType.SEMICOLON,
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
    "%": TokenType.PERCENT,
}


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens: list[Token] = []
        # Position of the start of the current token, captured before each scan.
        self._tok_line = 1
        self._tok_col = 1

    # --- cursor helpers ---

    def _at_end(self) -> bool:
        return self.pos >= len(self.source)

    def _peek(self, offset: int = 0) -> str:
        i = self.pos + offset
        return self.source[i] if i < len(self.source) else "\0"

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _match(self, expected: str) -> bool:
        if self._peek() != expected:
            return False
        self._advance()
        return True

    def _add(self, type_: TokenType, lexeme: str, literal=None) -> None:
        self.tokens.append(Token(type_, lexeme, literal, self._tok_line, self._tok_col))

    def _error(self, message: str) -> LexError:
        return LexError(message, self._tok_line, self._tok_col, self.source)

    # --- main loop ---

    def scan(self) -> list[Token]:
        while not self._at_end():
            self._tok_line = self.line
            self._tok_col = self.col
            self._scan_token()
        self._tok_line = self.line
        self._tok_col = self.col
        self._add(TokenType.EOF, "")
        return self.tokens

    def _scan_token(self) -> None:
        ch = self._advance()

        # Skip horizontal whitespace; newlines are skipped too (statements are
        # terminated by ; or by structural cues, not by newlines in v0).
        if ch in " \t\r\n":
            return

        # Line comment.
        if ch == "#":
            while not self._at_end() and self._peek() != "\n":
                self._advance()
            return

        # Two-char operators first, then their one-char fallbacks.
        if ch == "=":
            return self._add(TokenType.EQUAL_EQUAL, "==") if self._match("=") else self._add(TokenType.EQUAL, "=")
        if ch == "!":
            if self._match("="):
                return self._add(TokenType.BANG_EQUAL, "!=")
            return self._add(TokenType.BANG, "!")
        if ch == "<":
            return self._add(TokenType.LESS_EQUAL, "<=") if self._match("=") else self._add(TokenType.LESS, "<")
        if ch == ">":
            return self._add(TokenType.GREATER_EQUAL, ">=") if self._match("=") else self._add(TokenType.GREATER, ">")

        if ch in SINGLE_CHAR:
            return self._add(SINGLE_CHAR[ch], ch)

        if ch == '"':
            return self._string()

        if ch.isdigit():
            return self._number(ch)

        if ch.isalpha() or ch == "_":
            return self._identifier(ch)

        raise self._error(f"unexpected character {ch!r}")

    # --- literal scanners ---

    def _string(self) -> None:
        chars: list[str] = []
        while not self._at_end() and self._peek() != '"':
            c = self._advance()
            if c == "\\":
                # Minimal escape support: \n \t \" \\
                if self._at_end():
                    break
                esc = self._advance()
                chars.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(esc, esc))
            else:
                chars.append(c)
        if self._at_end():
            raise self._error("unterminated string")
        self._advance()  # closing "
        value = "".join(chars)
        self._add(TokenType.STRING, f'"{value}"', value)

    def _number(self, first: str) -> None:
        chars = [first]
        while self._peek().isdigit():
            chars.append(self._advance())
        is_float = False
        if self._peek() == "." and self._peek(1).isdigit():
            is_float = True
            chars.append(self._advance())  # .
            while self._peek().isdigit():
                chars.append(self._advance())
        lexeme = "".join(chars)
        value = float(lexeme) if is_float else int(lexeme)
        self._add(TokenType.NUMBER, lexeme, value)

    def _identifier(self, first: str) -> None:
        chars = [first]
        while True:
            c = self._peek()
            if c.isalnum() or c == "_":
                chars.append(self._advance())
            else:
                break
        lexeme = "".join(chars)
        type_ = KEYWORDS.get(lexeme, TokenType.IDENTIFIER)
        self._add(type_, lexeme)


def tokenize(source: str) -> list[Token]:
    return Lexer(source).scan()
