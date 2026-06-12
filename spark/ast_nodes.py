from dataclasses import dataclass, field
from typing import Any

from .tokens import Token


# Expressions ----------------------------------------------------------------

@dataclass(frozen=True)
class Expr:
    """Base for expression nodes."""


@dataclass(frozen=True)
class Literal(Expr):
    value: Any           # int, float, str, bool, or None (nil)
    token: Token         # for error reporting


@dataclass(frozen=True)
class Variable(Expr):
    name: Token


@dataclass(frozen=True)
class Unary(Expr):
    op: Token            # MINUS or NOT
    right: Expr


@dataclass(frozen=True)
class Binary(Expr):
    left: Expr
    op: Token
    right: Expr


@dataclass(frozen=True)
class Logical(Expr):
    """Separate from Binary so the interpreter can short-circuit."""
    left: Expr
    op: Token            # AND or OR
    right: Expr


@dataclass(frozen=True)
class Assign(Expr):
    name: Token
    value: Expr


@dataclass(frozen=True)
class Call(Expr):
    callee: Expr
    paren: Token         # the '(' — used for error location
    args: tuple[Expr, ...]


@dataclass(frozen=True)
class Grouping(Expr):
    expr: Expr


# Statements -----------------------------------------------------------------

@dataclass(frozen=True)
class Stmt:
    """Base for statement nodes."""


@dataclass(frozen=True)
class ExpressionStmt(Stmt):
    expr: Expr


@dataclass(frozen=True)
class LetStmt(Stmt):
    name: Token
    initializer: Expr


@dataclass(frozen=True)
class Block(Stmt):
    statements: tuple[Stmt, ...]


@dataclass(frozen=True)
class IfStmt(Stmt):
    condition: Expr
    then_branch: Stmt
    else_branch: Stmt | None


@dataclass(frozen=True)
class WhileStmt(Stmt):
    condition: Expr
    body: Stmt


@dataclass(frozen=True)
class FnDecl(Stmt):
    name: Token
    params: tuple[Token, ...]
    body: tuple[Stmt, ...]


@dataclass(frozen=True)
class ReturnStmt(Stmt):
    keyword: Token       # for error location
    value: Expr | None


# Pretty-printer (debug aid) --------------------------------------------------

def pretty(node: Any, indent: int = 0) -> str:
    """Best-effort s-expression-ish dump for --ast debugging."""
    pad = "  " * indent

    if isinstance(node, Literal):
        return f"{pad}{node.value!r}"
    if isinstance(node, Variable):
        return f"{pad}{node.name.lexeme}"
    if isinstance(node, Unary):
        return f"{pad}({node.op.lexeme}\n{pretty(node.right, indent + 1)})"
    if isinstance(node, (Binary, Logical)):
        return (
            f"{pad}({node.op.lexeme}\n"
            f"{pretty(node.left, indent + 1)}\n"
            f"{pretty(node.right, indent + 1)})"
        )
    if isinstance(node, Assign):
        return f"{pad}(= {node.name.lexeme}\n{pretty(node.value, indent + 1)})"
    if isinstance(node, Call):
        head = f"{pad}(call\n{pretty(node.callee, indent + 1)}"
        for a in node.args:
            head += "\n" + pretty(a, indent + 1)
        return head + ")"
    if isinstance(node, Grouping):
        return f"{pad}(group\n{pretty(node.expr, indent + 1)})"
    if isinstance(node, ExpressionStmt):
        return f"{pad}(expr\n{pretty(node.expr, indent + 1)})"
    if isinstance(node, LetStmt):
        return f"{pad}(let {node.name.lexeme}\n{pretty(node.initializer, indent + 1)})"
    if isinstance(node, Block):
        body = "\n".join(pretty(s, indent + 1) for s in node.statements)
        return f"{pad}(block\n{body})"
    if isinstance(node, IfStmt):
        out = f"{pad}(if\n{pretty(node.condition, indent + 1)}\n{pretty(node.then_branch, indent + 1)}"
        if node.else_branch is not None:
            out += f"\n{pretty(node.else_branch, indent + 1)}"
        return out + ")"
    if isinstance(node, WhileStmt):
        return f"{pad}(while\n{pretty(node.condition, indent + 1)}\n{pretty(node.body, indent + 1)})"
    if isinstance(node, FnDecl):
        params = " ".join(p.lexeme for p in node.params)
        body = "\n".join(pretty(s, indent + 1) for s in node.body)
        return f"{pad}(fn {node.name.lexeme} ({params})\n{body})"
    if isinstance(node, ReturnStmt):
        if node.value is None:
            return f"{pad}(return)"
        return f"{pad}(return\n{pretty(node.value, indent + 1)})"
    if isinstance(node, list):
        return "\n".join(pretty(s, indent) for s in node)
    return f"{pad}<?{type(node).__name__}>"
