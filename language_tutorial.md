ad # Spark Language Tutorial — Progress Tracker

This file tracks the lesson-by-lesson build of the toy language "Spark." Each step in `lesson_steps/` is a small standalone Python file that demonstrates one concept. Once we finish all steps we'll arrive at something equivalent to the reference implementation in `spark/` — but the point is the journey, not the destination.

## Current stage — Step 10e: evaluator — `return` (not started)

**On resume:** 10d is complete — `evaluate` now has an `FN` branch (`env[tree[1]] = tree`, returns None) and a `CALL` branch (look up `func = env[tree[1]]`, `params = func[2]`, `body = func[3]`; `arg_values = [evaluate(a, env) for a in tree[2]]` evaluated in the *caller's* env; `new_env = dict(env)` — copy-outer/option-B chosen; bind params→args via `zip`; run body in `new_env`; return last statement's value). All three acceptance runs matched (5, 15, 16). Run scripts with `python3` from inside `lesson_steps/`. Note: leftover module-level `print(...)` test lines at the bottom of `lexer.py`/`parser.py`/`evaluator.py` fire on import and clutter output — worth commenting out.

**Design decisions still in force** (do not relitigate):
- **Braced blocks** everywhere. `fn name(a, b) { stmt; stmt; }`.
- **`==` still deferred.** Conditions use `<` / `>` only.
- **Tuple-based trees** (no AST classes). The `spark/` reference uses dataclass nodes and Pratt parsing; we stay with tuples until the optional Step 11.
- **Copy-outer-env on call** (option B): a call's env starts as `dict(env)`, so functions can read globals and call each other; locals/params stay in the copy and don't leak out.

### Step 10 roadmap — Functions, broken into sub-steps

- **10a — Lexer:** `FN`/`RETURN`/`LPAREN`/`RPAREN`/`COMMA`. ✅ done.
- **10b — Parser: definitions.** `("FN", name, params, body)`. ✅ done.
- **10c — Parser: calls.** `("CALL", name, args)` in `parse_atom`. ✅ done.
- **10d — Evaluator: calling.** Store fn in env; new env per call, bind params→args, run body, return last value. ✅ done.
- **10e — Evaluator: `return`.** Early exit from a function body. *This is the current sub-step.*

### What step 10e teaches

Right now a call returns the value of the **last statement** in the body — there's no way to bail out early. We want `return` to immediately stop the function and hand back a value, even from inside a nested `if`/`while`. The classic, clean way to do this in a tree-walking interpreter is **a Python exception used as control flow**: raising it unwinds the stack instantly back to the call site, no matter how deep the `for`/`if`/`while` nesting.

Two open sub-pieces to resolve when we start:

1. **Parsing `return`.** The `RETURN` token currently isn't turned into a statement. Add a branch in `parse_statement`: consume `RETURN`, parse a `parse_comparison` expression for the value, return `("RETURN", value_tree)`. (Decide: is a bare `return` with no value allowed? For a first cut, probably require an expression.)

2. **Evaluating `return`.** Define a small exception class, e.g. `class ReturnValue(Exception): def __init__(self, value): self.value = value`. In `evaluate`, the `RETURN` branch does `raise ReturnValue(evaluate(tree[1], env))`. Then the `CALL` branch wraps its body loop in `try: ... except ReturnValue as r: return r.value`. The plain (no-return) path still falls through to "value of last statement."

### Likely acceptance checks for 10e

- `fn f(n) { return n + 1; n + 100 } f(5)` → `6` (statement after `return` is skipped)
- `fn sign(n) { if n < 0 { return 0 }; 1 } sign(-3)` → `0` (return from inside an `if`)
- `fn add(a, b) { a + b } add(2, 3)` → `5` (no `return` still works — last-value fallback)

### Pitfalls to watch for

- **Catch the exception only at the call boundary.** The `try/except ReturnValue` goes in the `CALL` branch, so the unwind stops there — not inside `IF`/`WHILE`.
- **`return` inside `if`/`while` must escape the Python `for` loops** running those blocks. The exception does this for free; a plain `return None` sentinel would not.
- **Don't let `ReturnValue` leak to the top level.** Only function bodies catch it; a `return` at global scope would propagate (acceptable for now, or guard later).

## How we work

- One concept at a time. The previous one has to click before we move on.
- Plain language, no jargon dumps. Define terms on first use.
- The user writes the code; the assistant explains, checks, and nudges.
- The full reference implementation lives in `spark/`. Don't peek unless stuck — and even then, only at the relevant file.

## Lesson steps

Legend: `[x]` done · `[~]` in progress · `[ ]` not started

### Lexer (turn text into tokens)

- [x] **Step 1 — Token: kind + value.** Convert a single-number string like `"4"` into `("NUMBER", 4)`. Cheat: use Python's `int(...)`. *Done in `lesson_steps/lexer.py`.*
- [x] **Step 2 — Token stream.** Lex `"1 + 2"` into `[("NUMBER", 1), ("PLUS", "+"), ("NUMBER", 2)]`. Introduces walking characters with `for c in text:`, skipping spaces, dispatching on character kind. *Numbers stayed single-digit for this step.*
- [x] **Step 3 — Multi-digit numbers.** Make `"42 + 100"` work. Introduces the *accumulator pattern*: collect consecutive digits, then turn them into one token. Also: "do cleanup after the loop, not on the last iteration."
- [x] **Step 4 — More operators.** Add `-`, `*`, `/`. Practice and a richer alphabet. Side lesson: table-driven dispatch via dict.

### Parser + interpreter (turn tokens into a tree, then walk it)

- [x] **Step 5 — Trees + evaluator on a hand-built tree.** Represent `1 + 2` and `1 + 2 * 3` as nested tuples by hand. Write a recursive `evaluate(tree)` that returns the answer. Motivates trees vs flat lists; recursion introduced.
- [x] **Step 6 — Parse `1 + 2` automatically.** Naive left-to-right parser. Got 9 for `1 + 2 * 3` as expected. Sets up step 7.
- [x] **Step 7 — Precedence.** Three-function structure (`parse_expr` → `parse_term` → `parse_atom`); each level calls the next-tighter level for operands, so the call hierarchy encodes precedence. User completed and could articulate why it works.
- [x] **Step 8 — Variables.** `let x = 5; x + 1` runs end-to-end. Split into four sub-steps:
  - [x] **8a — Lexer: identifiers + `=`, `;`.** Two-buffer accumulator; `IDENT`, `EQUALS`, `SEMI` tokens.
  - [x] **8b — Lexer: keyword recognition.** `KEYWORDS = {"let": "LET"}` checked at flush time.
  - [x] **8c — Parser: statements + `ASSIGN`.** `parse_program` / `parse_statement` above `parse_expr`; `IDENT` → `VAR` in atoms. `parse` returns a list of statement trees.
  - [x] **8d — Evaluator: environments.** Threaded `env` (a dict) through every `evaluate` call; added `VAR` and `ASSIGN` branches; new top-level `run(program)` owns the env. All six acceptance prints matched. User articulated both reasons env must be shared: across statements *and* down through recursive calls.
- [~] **Step 9 — `if` and `while`.** Control flow with braced blocks and comparison operators (`<`, `>`; `==` deferred).
  - [x] **9a — Lexer.** Added `IF`/`ELSE`/`WHILE` to `KEYWORDS` and `LBRACE`/`RBRACE`/`LT`/`GT` to `SINGLE_CHAR_TOKENS`. Pure data change — the existing accumulator/dispatch machinery handled everything else.
  - [x] **9b — Parser & evaluator: comparisons.** Added `parse_comparison` above `parse_expr` (calls `parse_expr` for both operands, handles `LT`/`GT`); switched both `parse_statement` call sites from `parse_expr` to `parse_comparison`. Evaluator gained `LT`/`GT` branches returning Python `bool`. All six acceptance prints matched.
  - [x] **9c — `if` / `else` with braced blocks.** Added `parse_block`, bare-reassignment branch in `parse_statement`, optional `else` in parser and evaluator. All five acceptance tests passed.
  - [x] **9d — `while`.** `WHILE` branch in parser (`("WHILE", cond, body)`, no else slot) and evaluator. Key insight: put the condition call directly in the Python `while` test so it re-evaluates each iteration. User hit the frozen-condition infinite loop first, then fixed it. All three acceptance tests passed.
- [~] **Step 10 — Functions.** Definitions, calls, return, (closures). Broken into five sub-steps; see Current stage above.
  - [x] **10a — Lexer.** Added `FN`/`RETURN` keywords and `LPAREN`/`RPAREN`/`COMMA` single-char tokens. Pure data change; both acceptance lexes matched.
  - [x] **10b — Parser: definitions.** `FN` branch in `parse_statement`: comma-separated param list, `parse_block` body, `("FN", name, params, body)`. Both acceptance parses matched incl. empty params.
  - [x] **10c — Parser: calls.** `name(args)` → `("CALL", name, args)`, parsed in `parse_atom` by peeking for `LPAREN` after an `IDENT`; args are full expressions (`parse_comparison`). All four acceptance parses matched.
  - [x] **10d — Evaluator: calling.** `FN` branch stores the whole tuple in `env`; `CALL` branch looks it up, evals args in the caller's env, builds `new_env = dict(env)` (copy-outer chosen, option B), binds params→args, runs the body in `new_env`, returns the last statement's value. All three acceptance runs matched (5, 15, 16).
  - [~] **10e — Evaluator: `return`.** Early exit via Python exception as control flow. See Current stage.
- [ ] **Step 11 (optional) — Pratt parsing.** Same precedence idea, more elegant formulation. The technique used in `spark/parser.py`.

## Where things live

- `lesson_steps/` — incremental learning files. **We work here.**
- `spark/` — the finished version of this language, written end-to-end. The lexer is `spark/lexer.py`, the parser is `spark/parser.py`, etc. Treat this as the cheat sheet at the back of the book. Don't work in this directory during lessons.
- `.venv/` — virtual environment with pytest installed. Use `.venv/bin/python` to run scripts.

## Reminder to the assistant (future Claude, including me later)

This is a learning project. The user's stated goal is **understanding**, not a shipped product.

- Do NOT skip ahead and write multiple steps at once.
- Do NOT explain things in dense jargon. Define a term the first time you use it.
- DO check in after each new concept.
- DO let the user write the code themselves wherever possible. Resist the urge to dump the answer.
- A previous attempt to ship the whole project then explain it backwards failed badly. See the user-feedback memory in `~/.claude/projects/-Users-ds031-dev-tutorials-programming-language/memory/feedback_teaching_pace.md`.

When resuming a session, read this file first. The **Current stage** section at the top is intentionally verbose — it contains the full lesson content (concept, trace, skeleton code, expected answers, pitfalls) so a fresh Claude can pick up mid-lesson without losing fidelity. When a step is finished, condense its Current-stage block down to one or two sentences in the checklist below and expand the next step's block in its place.
