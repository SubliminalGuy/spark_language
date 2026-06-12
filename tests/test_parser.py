import pytest

from spark.ast_nodes import (
    Assign, Binary, Block, Call, ExpressionStmt, FnDecl, IfStmt, LetStmt,
    Literal, Logical, ReturnStmt, Unary, Variable, WhileStmt, pretty,
)
from spark.errors import ParseError
from spark.lexer import tokenize
from spark.parser import parse, Parser


def parse_expr(src: str):
    return Parser(tokenize(src), src).parse_expression()


def parse_program(src: str):
    return parse(tokenize(src), src)


# ---- Pratt precedence / associativity ----

def test_arithmetic_precedence():
    e = parse_expr("1 + 2 * 3")
    assert isinstance(e, Binary) and e.op.lexeme == "+"
    assert isinstance(e.left, Literal) and e.left.value == 1
    assert isinstance(e.right, Binary) and e.right.op.lexeme == "*"


def test_addition_is_left_associative():
    e = parse_expr("1 + 2 + 3")
    # (1 + 2) + 3
    assert isinstance(e, Binary) and e.op.lexeme == "+"
    assert isinstance(e.left, Binary) and e.left.op.lexeme == "+"
    assert isinstance(e.right, Literal) and e.right.value == 3


def test_assignment_is_right_associative():
    e = parse_expr("a = b = 1")
    # a = (b = 1)
    assert isinstance(e, Assign) and e.name.lexeme == "a"
    assert isinstance(e.value, Assign) and e.value.name.lexeme == "b"
    assert isinstance(e.value.value, Literal) and e.value.value.value == 1


def test_unary_minus_binds_tighter_than_multiplication():
    e = parse_expr("-2 * 3")
    # (-2) * 3
    assert isinstance(e, Binary) and e.op.lexeme == "*"
    assert isinstance(e.left, Unary) and e.left.op.lexeme == "-"


def test_grouping_overrides_precedence():
    e = parse_expr("(1 + 2) * 3")
    assert isinstance(e, Binary) and e.op.lexeme == "*"


def test_logical_and_or_use_logical_node():
    e = parse_expr("a or b and c")
    # or has lower precedence than and: a or (b and c)
    assert isinstance(e, Logical) and e.op.lexeme == "or"
    assert isinstance(e.right, Logical) and e.right.op.lexeme == "and"


def test_call_postfix():
    e = parse_expr("f(1, 2 + 3)")
    assert isinstance(e, Call)
    assert isinstance(e.callee, Variable) and e.callee.name.lexeme == "f"
    assert len(e.args) == 2
    assert isinstance(e.args[1], Binary)


def test_chained_calls():
    e = parse_expr("f(1)(2)")
    assert isinstance(e, Call) and len(e.args) == 1
    assert isinstance(e.callee, Call)


def test_invalid_assignment_target_raises():
    with pytest.raises(ParseError) as exc:
        parse_expr("1 + 2 = 3")
    assert "invalid assignment target" in exc.value.message


# ---- statements ----

def test_let_declaration():
    [stmt] = parse_program("let x = 1 + 2")
    assert isinstance(stmt, LetStmt) and stmt.name.lexeme == "x"
    assert isinstance(stmt.initializer, Binary)


def test_if_else():
    [stmt] = parse_program("if x < 1 { print(x) } else { print(0) }")
    assert isinstance(stmt, IfStmt)
    assert isinstance(stmt.then_branch, Block)
    assert isinstance(stmt.else_branch, Block)


def test_else_if_chain():
    [stmt] = parse_program("if a { 1 } else if b { 2 } else { 3 }")
    assert isinstance(stmt, IfStmt)
    assert isinstance(stmt.else_branch, IfStmt)
    assert isinstance(stmt.else_branch.else_branch, Block)


def test_while_loop():
    [stmt] = parse_program("while x < 10 { x = x + 1 }")
    assert isinstance(stmt, WhileStmt)
    assert isinstance(stmt.body, Block)


def test_fn_decl_and_return():
    [stmt] = parse_program("fn add(a, b) { return a + b }")
    assert isinstance(stmt, FnDecl)
    assert [p.lexeme for p in stmt.params] == ["a", "b"]
    assert len(stmt.body) == 1
    assert isinstance(stmt.body[0], ReturnStmt)


def test_fib_program_parses():
    src = """
fn fib(n) {
  if n < 2 { return n }
  return fib(n-1) + fib(n-2)
}
print(fib(10))
"""
    stmts = parse_program(src)
    assert len(stmts) == 2
    assert isinstance(stmts[0], FnDecl) and stmts[0].name.lexeme == "fib"
    assert isinstance(stmts[1], ExpressionStmt)
    assert isinstance(stmts[1].expr, Call)


def test_parse_error_has_position_and_snippet():
    src = "let = 1"
    with pytest.raises(ParseError) as exc:
        parse_program(src)
    rendered = exc.value.render()
    assert "line 1" in rendered
    assert "^" in rendered


def test_pretty_runs_without_error():
    stmts = parse_program("fn f(a) { return a + 1 }\nlet x = f(2)")
    out = pretty(stmts)
    assert "fn f" in out and "let x" in out
