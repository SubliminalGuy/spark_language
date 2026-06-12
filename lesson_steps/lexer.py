def lex(text):
    tokens = []
    num_buffer = ""
    id_buffer = ""
    SINGLE_CHAR_TOKENS = {
        "+": "PLUS",
        "-": "MINUS",
        "*": "STAR",
        "/": "SLASH",
        "=": "EQUALS",
        ";": "SEMI",
        "{": "LBRACE",
        "}": "RBRACE",
        "<": "LT",
        ">": "GT",
        "(": "LPAREN",
        ")": "RPAREN",
        ",": "COMMA",
    }
    KEYWORDS = {
        "let": "LET",
        "if": "IF",
        "else": "ELSE",
        "while": "WHILE",
        "fn": "FN",
        "return": "RETURN",
    }
    for char in text:
        if char.isdigit() and not id_buffer:
            # extends a number run (and we're not mid-identifier like "x1")
            num_buffer += char
        elif char.isalpha() or char == "_" or (id_buffer and char.isdigit()):
            # extends an identifier run
            id_buffer += char
        else:
            # char extends neither — flush whichever buffer is active,
            # then handle this char itself
            if num_buffer:
                tokens.append(("NUMBER", int(num_buffer)))
                num_buffer = ""
            if id_buffer:
                tokens.append((KEYWORDS.get(id_buffer, "IDENT"), id_buffer))
                id_buffer = ""
            if char in SINGLE_CHAR_TOKENS:
                tokens.append((SINGLE_CHAR_TOKENS[char], char))
    # end-of-text flush
    if num_buffer:
        tokens.append(("NUMBER", int(num_buffer)))
    if id_buffer:
        tokens.append((KEYWORDS.get(id_buffer, "IDENT"), id_buffer))

    return tokens


# print(lex("let x = 5"))
# print(lex("let"))
# print(lex("letx"))
# print(lex("x = let"))
# print(lex("if x < 10 { x = x + 1 }"))
# print(lex("while x > 0 { x = x - 1 }"))
# print(lex("fn add(a, b) { return a + b }"))
# print(lex("f(1, 2)"))
