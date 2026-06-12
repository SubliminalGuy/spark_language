import pytest

from spark.errors import LexError
from spark.lexer import tokenize
from spark.tokens import TokenType as T


def types(source: str) -> list[T]:
    return [t.type for t in tokenize(source)]


def test_empty_source_produces_only_eof():
    assert types("") == [T.EOF]


def test_arithmetic_operators():
    assert types("1 + 2 * 3 - 4 / 5 % 6") == [
        T.NUMBER, T.PLUS, T.NUMBER, T.STAR, T.NUMBER,
        T.MINUS, T.NUMBER, T.SLASH, T.NUMBER, T.PERCENT, T.NUMBER, T.EOF,
    ]


def test_two_char_operator_disambiguation():
    assert types("= == ! != < <= > >=") == [
        T.EQUAL, T.EQUAL_EQUAL, T.BANG, T.BANG_EQUAL,
        T.LESS, T.LESS_EQUAL, T.GREATER, T.GREATER_EQUAL, T.EOF,
    ]


def test_keywords_vs_identifiers():
    toks = tokenize("let fn return if else while true false nil and or not foo bar_2")
    assert [t.type for t in toks[:-1]] == [
        T.LET, T.FN, T.RETURN, T.IF, T.ELSE, T.WHILE,
        T.TRUE, T.FALSE, T.NIL, T.AND, T.OR, T.NOT,
        T.IDENTIFIER, T.IDENTIFIER,
    ]
    assert toks[-3].lexeme == "foo"
    assert toks[-2].lexeme == "bar_2"


def test_string_literal_with_escapes():
    toks = tokenize(r'"hi\nthere\"\\"')
    assert toks[0].type is T.STRING
    assert toks[0].literal == 'hi\nthere"\\'


def test_unterminated_string_raises():
    with pytest.raises(LexError) as exc:
        tokenize('"oops')
    assert "unterminated" in exc.value.message


def test_numbers_int_and_float():
    toks = tokenize("42 3.14")
    assert toks[0].literal == 42 and isinstance(toks[0].literal, int)
    assert toks[1].literal == 3.14 and isinstance(toks[1].literal, float)


def test_comment_is_skipped():
    assert types("1 # this is a comment\n2") == [T.NUMBER, T.NUMBER, T.EOF]


def test_line_and_column_tracking():
    toks = tokenize("a\n  b")
    a, b = toks[0], toks[1]
    assert (a.line, a.col) == (1, 1)
    assert (b.line, b.col) == (2, 3)
