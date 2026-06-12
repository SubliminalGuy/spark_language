"""Parser for Spark.

The expression parser is a Pratt parser (a.k.a. top-down operator precedence).
The statement parser is straightforward recursive descent.

How Pratt parsing works in this file
------------------------------------

Each token has at most two roles:

  * a *prefix* role  — when the token starts an expression
                       (numbers, identifiers, '(', unary '-' / 'not')
  * an *infix* role  — when the token sits between two operands
                       (the arithmetic, comparison, logical, and assign ops;
                        also '(' for call: `f(x)`)

Two tables drive the parser:

  PREFIX  : TokenType -> handler that produces an Expr
  INFIX   : TokenType -> (left_bp, right_bp, handler)

The core routine `_parse_bp(min_bp)` does just this:

  1. Read one token. Look up its prefix handler -> `left`.
  2. While the next token is an infix op whose `left_bp >= min_bp`:
        take it, call its infix handler with `left` and `right_bp`, replacing `left`.
  3. Return `left`.

Left-associative ops use `right_bp = left_bp + 1`, so equal-precedence ops on
the right are pushed back into the loop (not recursion) -> left grouping.
Right-associative ops (just `=` here) use `right_bp = left_bp - 1`, so equal-
precedence ops on the right recurse -> right grouping.
"""

from typing import Callable

from .ast_nodes import (
    Assign, Binary, Block, Call, Expr, ExpressionStmt, FnDecl, Grouping,
    IfStmt, LetStmt, Literal, Logical, ReturnStmt, Stmt, Unary, Variable,
    WhileStmt,
)
from .errors import ParseError
from .tokens import Token, TokenType as T


# Binding powers. Higher = binds tighter.
BP_ASSIGN     = 2     # right-assoc
BP_OR         = 3
BP_AND        = 5
BP_EQUALITY   = 7
BP_COMPARISON = 9
BP_TERM       = 11
BP_FACTOR     = 13
BP_UNARY      = 15    # used by prefix '-' / 'not' for their operand
BP_CALL       = 17    # postfix '('


class Parser:
    def __init__(self, tokens: list[Token], source: str = ""):
        self.tokens = tokens
        self.source = source
        self.pos = 0
        self.errors: list[ParseError] = []

        # Build the dispatch tables once per instance. Bound methods are fine.
        self._prefix: dict[T, Callable[[Token], Expr]] = {
            T.NUMBER:     self._lit,
            T.STRING:     self._lit,
            T.TRUE:       self._lit,
            T.FALSE:      self._lit,
            T.NIL:        self._lit,
            T.IDENTIFIER: self._variable,
            T.LEFT_PAREN: self._grouping,
            T.MINUS:      self._unary,
            T.NOT:        self._unary,
        }

        # (left_bp, right_bp, handler). For postfix ops (call), right_bp unused.
        self._infix: dict[T, tuple[int, int, Callable[[Expr, Token, int], Expr]]] = {
            T.EQUAL:         (BP_ASSIGN,     BP_ASSIGN - 1, self._assign),
            T.OR:            (BP_OR,         BP_OR + 1,     self._logical),
            T.AND:           (BP_AND,        BP_AND + 1,    self._logical),
            T.EQUAL_EQUAL:   (BP_EQUALITY,   BP_EQUALITY + 1,   self._binary),
            T.BANG_EQUAL:    (BP_EQUALITY,   BP_EQUALITY + 1,   self._binary),
            T.LESS:          (BP_COMPARISON, BP_COMPARISON + 1, self._binary),
            T.LESS_EQUAL:    (BP_COMPARISON, BP_COMPARISON + 1, self._binary),
            T.GREATER:       (BP_COMPARISON, BP_COMPARISON + 1, self._binary),
            T.GREATER_EQUAL: (BP_COMPARISON, BP_COMPARISON + 1, self._binary),
            T.PLUS:          (BP_TERM,       BP_TERM + 1,       self._binary),
            T.MINUS:         (BP_TERM,       BP_TERM + 1,       self._binary),
            T.STAR:          (BP_FACTOR,     BP_FACTOR + 1,     self._binary),
            T.SLASH:         (BP_FACTOR,     BP_FACTOR + 1,     self._binary),
            T.PERCENT:       (BP_FACTOR,     BP_FACTOR + 1,     self._binary),
            T.LEFT_PAREN:    (BP_CALL,       0,                 self._call),
        }

    # ---------- public entry points ----------

    def parse(self) -> list[Stmt]:
        statements: list[Stmt] = []
        while not self._at_end():
            stmt = self._declaration()
            if stmt is not None:
                statements.append(stmt)
        if self.errors:
            raise self.errors[0]
        return statements

    def parse_expression(self) -> Expr:
        """For the REPL: parse a single expression."""
        expr = self._expression()
        self._consume(T.EOF, "expected end of input")
        return expr

    # ---------- token cursor ----------

    def _peek(self, offset: int = 0) -> Token:
        return self.tokens[min(self.pos + offset, len(self.tokens) - 1)]

    def _previous(self) -> Token:
        return self.tokens[self.pos - 1]

    def _at_end(self) -> bool:
        return self._peek().type is T.EOF

    def _advance(self) -> Token:
        tok = self._peek()
        if not self._at_end():
            self.pos += 1
        return tok

    def _check(self, type_: T) -> bool:
        return self._peek().type is type_

    def _match(self, *types: T) -> bool:
        if self._peek().type in types:
            self._advance()
            return True
        return False

    def _consume(self, type_: T, message: str) -> Token:
        if self._check(type_):
            return self._advance()
        raise self._error(self._peek(), message)

    def _error(self, token: Token, message: str) -> ParseError:
        return ParseError(message, token.line, token.col, self.source)

    def _synchronize(self) -> None:
        """Skip tokens until we're at a likely statement boundary."""
        self._advance()
        while not self._at_end():
            if self._previous().type is T.SEMICOLON:
                return
            if self._peek().type in (T.LET, T.FN, T.RETURN, T.IF, T.WHILE, T.RIGHT_BRACE):
                return
            self._advance()

    # ---------- statements (recursive descent) ----------

    def _declaration(self) -> Stmt | None:
        try:
            if self._match(T.FN):
                return self._fn_decl("function")
            if self._match(T.LET):
                return self._let_decl()
            return self._statement()
        except ParseError as e:
            self.errors.append(e)
            self._synchronize()
            return None

    def _fn_decl(self, kind: str) -> FnDecl:
        name = self._consume(T.IDENTIFIER, f"expected {kind} name")
        self._consume(T.LEFT_PAREN, f"expected '(' after {kind} name")
        params: list[Token] = []
        if not self._check(T.RIGHT_PAREN):
            params.append(self._consume(T.IDENTIFIER, "expected parameter name"))
            while self._match(T.COMMA):
                params.append(self._consume(T.IDENTIFIER, "expected parameter name"))
        self._consume(T.RIGHT_PAREN, "expected ')' after parameters")
        self._consume(T.LEFT_BRACE, f"expected '{{' before {kind} body")
        body = self._block_statements()
        return FnDecl(name, tuple(params), tuple(body))

    def _let_decl(self) -> LetStmt:
        name = self._consume(T.IDENTIFIER, "expected variable name after 'let'")
        self._consume(T.EQUAL, "expected '=' in let declaration")
        value = self._expression()
        self._match(T.SEMICOLON)  # optional
        return LetStmt(name, value)

    def _statement(self) -> Stmt:
        if self._match(T.IF):
            return self._if_stmt()
        if self._match(T.WHILE):
            return self._while_stmt()
        if self._match(T.RETURN):
            return self._return_stmt()
        if self._match(T.LEFT_BRACE):
            return Block(tuple(self._block_statements()))
        return self._expression_stmt()

    def _if_stmt(self) -> IfStmt:
        condition = self._expression()
        self._consume(T.LEFT_BRACE, "expected '{' after if condition")
        then_branch = Block(tuple(self._block_statements()))
        else_branch: Stmt | None = None
        if self._match(T.ELSE):
            if self._match(T.IF):
                # else-if chain: parse as a nested IfStmt
                else_branch = self._if_stmt()
            else:
                self._consume(T.LEFT_BRACE, "expected '{' after else")
                else_branch = Block(tuple(self._block_statements()))
        return IfStmt(condition, then_branch, else_branch)

    def _while_stmt(self) -> WhileStmt:
        condition = self._expression()
        self._consume(T.LEFT_BRACE, "expected '{' after while condition")
        body = Block(tuple(self._block_statements()))
        return WhileStmt(condition, body)

    def _return_stmt(self) -> ReturnStmt:
        keyword = self._previous()
        value: Expr | None = None
        if not self._check(T.RIGHT_BRACE) and not self._check(T.SEMICOLON):
            value = self._expression()
        self._match(T.SEMICOLON)
        return ReturnStmt(keyword, value)

    def _expression_stmt(self) -> ExpressionStmt:
        expr = self._expression()
        self._match(T.SEMICOLON)
        return ExpressionStmt(expr)

    def _block_statements(self) -> list[Stmt]:
        """Consumes statements until '}' (which it also consumes)."""
        statements: list[Stmt] = []
        while not self._check(T.RIGHT_BRACE) and not self._at_end():
            stmt = self._declaration()
            if stmt is not None:
                statements.append(stmt)
        self._consume(T.RIGHT_BRACE, "expected '}' to close block")
        return statements

    # ---------- expressions (Pratt) ----------

    def _expression(self) -> Expr:
        return self._parse_bp(0)

    def _parse_bp(self, min_bp: int) -> Expr:
        token = self._advance()
        prefix = self._prefix.get(token.type)
        if prefix is None:
            raise self._error(token, f"expected expression, got {token.lexeme!r}")
        left = prefix(token)

        while True:
            next_tok = self._peek()
            entry = self._infix.get(next_tok.type)
            if entry is None:
                break
            left_bp, right_bp, handler = entry
            if left_bp < min_bp:
                break
            op = self._advance()
            left = handler(left, op, right_bp)
        return left

    # --- prefix handlers ---

    def _lit(self, token: Token) -> Expr:
        if token.type is T.TRUE:  value = True
        elif token.type is T.FALSE: value = False
        elif token.type is T.NIL:   value = None
        else:                       value = token.literal
        return Literal(value, token)

    def _variable(self, token: Token) -> Expr:
        return Variable(token)

    def _grouping(self, _open_paren: Token) -> Expr:
        expr = self._expression()
        self._consume(T.RIGHT_PAREN, "expected ')' after expression")
        return Grouping(expr)

    def _unary(self, op: Token) -> Expr:
        right = self._parse_bp(BP_UNARY)
        return Unary(op, right)

    # --- infix handlers ---

    def _binary(self, left: Expr, op: Token, right_bp: int) -> Expr:
        right = self._parse_bp(right_bp)
        return Binary(left, op, right)

    def _logical(self, left: Expr, op: Token, right_bp: int) -> Expr:
        right = self._parse_bp(right_bp)
        return Logical(left, op, right)

    def _assign(self, left: Expr, op: Token, right_bp: int) -> Expr:
        value = self._parse_bp(right_bp)
        if isinstance(left, Variable):
            return Assign(left.name, value)
        raise self._error(op, "invalid assignment target")

    def _call(self, callee: Expr, paren: Token, _right_bp: int) -> Expr:
        args: list[Expr] = []
        if not self._check(T.RIGHT_PAREN):
            args.append(self._expression())
            while self._match(T.COMMA):
                args.append(self._expression())
        self._consume(T.RIGHT_PAREN, "expected ')' after arguments")
        return Call(callee, paren, tuple(args))


def parse(tokens: list[Token], source: str = "") -> list[Stmt]:
    return Parser(tokens, source).parse()
