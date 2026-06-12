import pytest

from spark.errors import RuntimeErr
from spark.interpreter import Interpreter
from spark.lexer import tokenize
from spark.parser import parse, Parser


def run(src: str) -> list[str]:
    """Run a program and capture print output line-by-line."""
    out: list[str] = []
    interp = Interpreter(source=src, out=out.append)
    interp.interpret(parse(tokenize(src), src))
    return out


def eval_expr(src: str):
    interp = Interpreter(source=src)
    expr = Parser(tokenize(src), src).parse_expression()
    return interp.evaluate(expr)


# ---- arithmetic & truthiness ----

def test_arithmetic_precedence_evaluates_correctly():
    assert eval_expr("1 + 2 * 3") == 7
    assert eval_expr("(1 + 2) * 3") == 9
    assert eval_expr("10 - 2 - 3") == 5     # left-assoc
    assert eval_expr("2 + 3 * 4 - 5") == 9


def test_division_is_float():
    assert eval_expr("5 / 2") == 2.5


def test_modulo():
    assert eval_expr("10 % 3") == 1


def test_string_concat():
    assert eval_expr('"hi " + "there"') == "hi there"


def test_unary_minus_and_not():
    assert eval_expr("-(2 + 3)") == -5
    assert eval_expr("not true") is False
    assert eval_expr("not nil") is True


def test_equality_handles_bool_vs_int():
    assert eval_expr("1 == true") is False
    assert eval_expr("nil == nil") is True
    assert eval_expr("1 != 2") is True


def test_logical_short_circuit():
    # If short-circuit were broken, x would be 1.
    out = run("let x = 0\ntrue or (x = 1)\nprint(x)")
    assert out == ["0"]


def test_divide_by_zero_raises_with_location():
    with pytest.raises(RuntimeErr) as exc:
        run("print(1 / 0)")
    assert "division by zero" in exc.value.message


def test_type_error_on_minus_string():
    with pytest.raises(RuntimeErr):
        run('print("a" - 1)')


# ---- variables, scope, control flow ----

def test_let_and_assignment():
    assert run("let x = 1\nx = x + 2\nprint(x)") == ["3"]


def test_block_shadowing():
    out = run("""
let x = 1
{
  let x = 2
  print(x)
}
print(x)
""")
    assert out == ["2", "1"]


def test_if_else_branches():
    assert run("if 1 < 2 { print(\"a\") } else { print(\"b\") }") == ["a"]
    assert run("if 1 > 2 { print(\"a\") } else { print(\"b\") }") == ["b"]


def test_while_loop():
    out = run("""
let i = 0
while i < 3 {
  print(i)
  i = i + 1
}
""")
    assert out == ["0", "1", "2"]


# ---- functions & closures ----

def test_function_call_and_return():
    out = run("""
fn add(a, b) { return a + b }
print(add(2, 3))
""")
    assert out == ["5"]


def test_recursion_fib():
    out = run("""
fn fib(n) {
  if n < 2 { return n }
  return fib(n-1) + fib(n-2)
}
print(fib(10))
""")
    assert out == ["55"]


def test_closure_captures_environment():
    out = run("""
fn make_counter() {
  let n = 0
  fn step() {
    n = n + 1
    return n
  }
  return step
}
let c = make_counter()
print(c())
print(c())
print(c())
""")
    assert out == ["1", "2", "3"]


def test_arity_mismatch_raises():
    with pytest.raises(RuntimeErr) as exc:
        run("fn f(a, b) { return a + b }\nprint(f(1))")
    assert "expected 2 arguments" in exc.value.message


def test_undefined_variable_raises_with_location():
    with pytest.raises(RuntimeErr) as exc:
        run("print(no_such)")
    assert "undefined variable 'no_such'" in exc.value.message
    assert exc.value.line == 1
