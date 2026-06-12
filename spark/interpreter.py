"""Tree-walking interpreter for Spark.

Walks the AST directly. Each statement type has an `_exec_*` method and each
expression type has an `_eval_*` method; dispatch is via `match` on the node
type so the structure of the language stays visible.

Notable design choices:
  * Lexical scopes are linked `Environment` instances (a dict + parent pointer).
  * Functions close over the environment that was active at their declaration
    (`SparkFunction.closure`), which gives proper closures essentially for free.
  * `return` is implemented by raising `ReturnSignal` and catching it at the
    function's call frame — this is the classic interpreter trick (see Lox).
"""

from __future__ import annotations

from typing import Any, Callable

from .ast_nodes import (
    Assign, Binary, Block, Call, Expr, ExpressionStmt, FnDecl, Grouping,
    IfStmt, LetStmt, Literal, Logical, ReturnStmt, Stmt, Unary, Variable,
    WhileStmt,
)
from .errors import RuntimeErr
from .tokens import Token, TokenType as T


# ---------- runtime values ----------

class Environment:
    def __init__(self, enclosing: "Environment | None" = None):
        self.values: dict[str, Any] = {}
        self.enclosing = enclosing

    def define(self, name: str, value: Any) -> None:
        # Spark allows shadowing in inner scopes and redefinition at the same
        # scope level (useful in the REPL).
        self.values[name] = value

    def get(self, name: Token) -> Any:
        if name.lexeme in self.values:
            return self.values[name.lexeme]
        if self.enclosing is not None:
            return self.enclosing.get(name)
        raise RuntimeErr(f"undefined variable {name.lexeme!r}", name.line, name.col)

    def assign(self, name: Token, value: Any) -> None:
        if name.lexeme in self.values:
            self.values[name.lexeme] = value
            return
        if self.enclosing is not None:
            self.enclosing.assign(name, value)
            return
        raise RuntimeErr(f"undefined variable {name.lexeme!r}", name.line, name.col)


class ReturnSignal(Exception):
    def __init__(self, value: Any):
        super().__init__()
        self.value = value


class SparkFunction:
    def __init__(self, decl: FnDecl, closure: Environment):
        self.decl = decl
        self.closure = closure

    @property
    def arity(self) -> int:
        return len(self.decl.params)

    def call(self, interp: "Interpreter", args: list[Any]) -> Any:
        env = Environment(self.closure)
        for param, arg in zip(self.decl.params, args):
            env.define(param.lexeme, arg)
        try:
            interp._exec_block(self.decl.body, env)
        except ReturnSignal as r:
            return r.value
        return None

    def __repr__(self) -> str:
        return f"<fn {self.decl.name.lexeme}>"


class BuiltinFunction:
    def __init__(self, name: str, arity: int, fn: Callable[[list[Any]], Any]):
        self.name = name
        self.arity = arity
        self._fn = fn

    def call(self, _interp: "Interpreter", args: list[Any]) -> Any:
        return self._fn(args)

    def __repr__(self) -> str:
        return f"<builtin {self.name}>"


# ---------- the interpreter ----------

class Interpreter:
    def __init__(self, source: str = "", out=print):
        self.source = source
        self.globals = Environment()
        self.env = self.globals
        self._install_builtins(out)

    def _install_builtins(self, out: Callable[[str], None]) -> None:
        def _print(args: list[Any]) -> Any:
            out(" ".join(_stringify(a) for a in args))
            return None
        self.globals.define("print", BuiltinFunction("print", -1, _print))

    # --- entry points ---

    def interpret(self, statements: list[Stmt]) -> None:
        for stmt in statements:
            self._execute(stmt)

    def evaluate(self, expr: Expr) -> Any:
        return self._eval(expr)

    # --- statement dispatch ---

    def _execute(self, stmt: Stmt) -> None:
        match stmt:
            case ExpressionStmt(expr):
                self._eval(expr)
            case LetStmt(name, init):
                self.env.define(name.lexeme, self._eval(init))
            case Block(statements):
                self._exec_block(statements, Environment(self.env))
            case IfStmt(cond, then_branch, else_branch):
                if _is_truthy(self._eval(cond)):
                    self._execute(then_branch)
                elif else_branch is not None:
                    self._execute(else_branch)
            case WhileStmt(cond, body):
                while _is_truthy(self._eval(cond)):
                    self._execute(body)
            case FnDecl() as decl:
                self.env.define(decl.name.lexeme, SparkFunction(decl, self.env))
            case ReturnStmt(_, value):
                raise ReturnSignal(None if value is None else self._eval(value))
            case _:
                raise RuntimeErr(f"unknown statement node {type(stmt).__name__}", 0, 0)

    def _exec_block(self, statements: tuple[Stmt, ...], env: Environment) -> None:
        previous = self.env
        self.env = env
        try:
            for s in statements:
                self._execute(s)
        finally:
            self.env = previous

    # --- expression dispatch ---

    def _eval(self, expr: Expr) -> Any:
        match expr:
            case Literal(value, _):
                return value
            case Grouping(inner):
                return self._eval(inner)
            case Variable(name):
                return self.env.get(name)
            case Assign(name, value):
                v = self._eval(value)
                self.env.assign(name, v)
                return v
            case Unary(op, right):
                return self._eval_unary(op, self._eval(right))
            case Binary(left, op, right):
                return self._eval_binary(self._eval(left), op, self._eval(right))
            case Logical(left, op, right):
                lv = self._eval(left)
                if op.type is T.OR:
                    return lv if _is_truthy(lv) else self._eval(right)
                # AND
                return self._eval(right) if _is_truthy(lv) else lv
            case Call(callee, paren, args):
                fn = self._eval(callee)
                if not hasattr(fn, "call"):
                    raise RuntimeErr("can only call functions", paren.line, paren.col)
                arg_values = [self._eval(a) for a in args]
                if fn.arity != -1 and fn.arity != len(arg_values):
                    raise RuntimeErr(
                        f"expected {fn.arity} arguments but got {len(arg_values)}",
                        paren.line, paren.col,
                    )
                return fn.call(self, arg_values)
            case _:
                raise RuntimeErr(f"unknown expression node {type(expr).__name__}", 0, 0)

    # --- operator helpers ---

    def _eval_unary(self, op: Token, right: Any) -> Any:
        if op.type is T.MINUS:
            _check_number(op, right)
            return -right
        if op.type is T.NOT:
            return not _is_truthy(right)
        raise RuntimeErr(f"unknown unary operator {op.lexeme}", op.line, op.col)

    def _eval_binary(self, left: Any, op: Token, right: Any) -> Any:
        t = op.type
        if t is T.PLUS:
            if isinstance(left, str) and isinstance(right, str):
                return left + right
            _check_numbers(op, left, right)
            return left + right
        if t is T.MINUS:
            _check_numbers(op, left, right); return left - right
        if t is T.STAR:
            _check_numbers(op, left, right); return left * right
        if t is T.SLASH:
            _check_numbers(op, left, right)
            if right == 0:
                raise RuntimeErr("division by zero", op.line, op.col)
            return left / right
        if t is T.PERCENT:
            _check_numbers(op, left, right); return left % right
        if t is T.LESS:           _check_numbers(op, left, right); return left <  right
        if t is T.LESS_EQUAL:     _check_numbers(op, left, right); return left <= right
        if t is T.GREATER:        _check_numbers(op, left, right); return left >  right
        if t is T.GREATER_EQUAL:  _check_numbers(op, left, right); return left >= right
        if t is T.EQUAL_EQUAL:    return _is_equal(left, right)
        if t is T.BANG_EQUAL:     return not _is_equal(left, right)
        raise RuntimeErr(f"unknown binary operator {op.lexeme}", op.line, op.col)


# ---------- module-level helpers ----------

def _is_truthy(value: Any) -> bool:
    if value is None or value is False:
        return False
    return True


def _is_equal(a: Any, b: Any) -> bool:
    # Treat bool as a distinct type from int so `1 == true` is false.
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


def _check_number(op: Token, value: Any) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise RuntimeErr(f"operand of '{op.lexeme}' must be a number", op.line, op.col)


def _check_numbers(op: Token, a: Any, b: Any) -> None:
    if (not isinstance(a, (int, float)) or isinstance(a, bool)
            or not isinstance(b, (int, float)) or isinstance(b, bool)):
        raise RuntimeErr(f"operands of '{op.lexeme}' must be numbers", op.line, op.col)


def _stringify(value: Any) -> str:
    if value is None:
        return "nil"
    if value is True:
        return "true"
    if value is False:
        return "false"
    return str(value)
