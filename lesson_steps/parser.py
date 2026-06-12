from lexer import lex


def parse(tokens):
    return parse_program(list(tokens))  # copy so we don't destroy the caller's list


def parse_program(tokens):
    """Parse a sequence of statements separated by ';'."""
    statements = []
    while tokens:
        statements.append(parse_statement(tokens))
        if tokens and tokens[0][0] == "SEMI":
            tokens.pop(0)  # consume separator
    return statements


def parse_statement(tokens):
    """THis can be a function, a while or an if-block, a let-assignment or a bare expression."""
    if tokens and tokens[0][0] == "FN":
        tokens.pop(0)  # consume FN'
        name = tokens.pop(0)[1]  # function name
        tokens.pop(0)  # consume LPAREN
        params = []
        while tokens[0][0] != "RPAREN":
            params.append(tokens.pop(0)[1])  # collect IDENT names
            if tokens[0][0] == "COMMA":
                tokens.pop(0)
        tokens.pop(0)  # consume RPAREN
        body = parse_block(tokens)
        return ("FN", name, params, body)
    if tokens and tokens[0][0] == "WHILE":
        tokens.pop(0)
        cond_tree = parse_comparison(tokens)
        body_block = parse_block(tokens)
        return ("WHILE", cond_tree, body_block)
    if tokens and tokens[0][0] == "IF":
        tokens.pop(0)
        cond_tree = parse_comparison(tokens)
        then_block = parse_block(tokens)
        else_block = None
        if tokens and tokens[0][0] == "ELSE":
            tokens.pop(0)  # consume ELSE
            else_block = parse_block(tokens)
        return ("IF", cond_tree, then_block, else_block)
    if tokens and tokens[0][0] == "LET":
        tokens.pop(0)  # consume LET
        name_token = tokens.pop(0)  # the IDENT
        name = name_token[1]
        tokens.pop(0)  # the EQUALS
        value_tree = parse_comparison(tokens)
        return ("ASSIGN", name, value_tree)
    if (
        tokens
        and len(tokens) > 1
        and tokens[0][0] == "IDENT"
        and tokens[1][0] == "EQUALS"
    ):
        name_token = tokens.pop(0)  # the IDENT
        name = name_token[1]
        tokens.pop(0)  # the EQUALS
        value_tree = parse_comparison(tokens)
        return ("ASSIGN", name, value_tree)
    else:
        return parse_comparison(tokens)


def parse_comparison(tokens):
    left = parse_expr(tokens)
    while tokens and tokens[0][0] == "LT":
        tokens.pop(0)
        right = parse_expr(tokens)
        left = ("LT", left, right)
    while tokens and tokens[0][0] == "GT":
        tokens.pop(0)
        right = parse_expr(tokens)
        left = ("GT", left, right)
    return left


def parse_expr(tokens):
    """Handles + (lowest precedence). Calls parse_term for operands."""
    left = parse_term(tokens)
    while tokens and tokens[0][0] == "PLUS":
        tokens.pop(0)
        right = parse_term(tokens)  # which function gets the right operand?
        left = ("ADD", left, right)
    while tokens and tokens[0][0] == "MINUS":
        tokens.pop(0)
        right = parse_term(tokens)  # which function gets the right operand?
        left = ("MINUS", left, right)
    return left


def parse_term(tokens):
    """Handles * (higher precedence). Calls parse_atom for operands."""
    left = parse_atom(tokens)  # which function gets the left operand?
    while tokens and tokens[0][0] == "STAR":
        tokens.pop(0)
        right = parse_atom(tokens)
        left = ("MUL", left, right)
    while tokens and tokens[0][0] == "SLASH":
        tokens.pop(0)
        right = parse_atom(tokens)
        left = ("DIV", left, right)
    return left


def parse_atom(tokens):
    token = tokens.pop(0)
    kind = token[0]
    if kind == "NUMBER":
        return token  # NUMBER token IS already a valid leaf
    elif kind == "IDENT":
        name = token[1]
        if tokens and tokens[0][0] == "LPAREN":
            tokens.pop(0)
            args = []
            while tokens[0][0] != "RPAREN":
                args.append(parse_comparison(tokens))  # collect IDENT names
                if tokens[0][0] == "COMMA":
                    tokens.pop(0)
            tokens.pop(0)  # consume RPAREN
            return ("CALL", name, args)
        return ("VAR", token[1])  # build a VAR leaf from the identifier's name


# Helper


def parse_block(tokens):
    tokens.pop(0)
    statements = []
    while tokens and tokens[0][0] != "RBRACE":
        statements.append(parse_statement(tokens))
        if tokens and tokens[0][0] == "SEMI":
            tokens.pop(0)  # consume separator
    tokens.pop(0)
    return statements


# print(parse(lex("1 < 2")))
# print(parse(lex("1 + 2 < 5")))
# print(parse(lex("1 < 2 + 3")))
# print(parse(lex("fn add(a, b) { a + b }")))  # → [('FN', 'add', ['a', 'b'], [('ADD', ('VAR','a'), ('VAR', 'b'))])]

# print(parse(lex("fn noargs() { 1 }")))  # → [('FN', 'noargs', [], [('NUMBER', 1)])]
