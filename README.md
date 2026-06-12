# Spark

A toy programming language built from scratch in Python to learn lexing, parsing, and tree-walking interpretation.

## Try it

```sh
python -m spark examples/fib.spark      # run a file
python -m spark                         # REPL
python -m spark --tokens examples/fib.spark   # debug: dump token stream
python -m spark --ast examples/fib.spark      # debug: dump AST
```

## A taste

```
fn fib(n) {
  if n < 2 { return n }
  return fib(n-1) + fib(n-2)
}
print(fib(10))   # 55
```

## Language

- Literals: integers, floats, strings (`"hi"`), booleans (`true`/`false`), `nil`
- Variables: `let x = expr`
- Operators: `+ - * / %`, `< > <= >= == !=`, `and or not`, unary `-`
- Control flow: `if cond { ... } else { ... }`, `while cond { ... }`
- Functions: `fn name(a, b) { ... }`, `return expr`, first-class
- Builtin: `print(x)`
- Comments: `# to end of line`

## Architecture

```
spark/
  tokens.py        TokenType + Token
  lexer.py         source -> [Token]
  ast_nodes.py     Expr/Stmt dataclasses
  parser.py        [Token] -> AST  (recursive-descent + Pratt for expressions)
  interpreter.py   AST -> runtime values  (tree-walking)
  errors.py        SparkError with line/col + source snippet
  repl.py          interactive loop
  __main__.py      CLI entry
```

## Tests

```sh
python -m pytest
```
