from lexer import lex
from parser import parse


def evaluate(tree, env):
    kind = tree[0]
    if kind == "NUMBER":
        return tree[1]
    elif kind == "VAR":
        return env[tree[1]]
    elif kind == "ASSIGN":
        name = tree[1]
        value = evaluate(tree[2], env)
        env[name] = value
        return None
    elif kind == "ADD":
        left = evaluate(tree[1], env)
        right = evaluate(tree[2], env)
        return left + right
    elif kind == "MINUS":
        left = evaluate(tree[1], env)
        right = evaluate(tree[2], env)
        return left - right
    elif kind == "MUL":
        left = evaluate(tree[1], env)
        right = evaluate(tree[2], env)
        return left * right
    elif kind == "DIV":
        left = evaluate(tree[1], env)
        right = evaluate(tree[2], env)
        return left / right
    elif kind == "LT":
        left = evaluate(tree[1], env)
        right = evaluate(tree[2], env)
        return left < right
    elif kind == "GT":
        left = evaluate(tree[1], env)
        right = evaluate(tree[2], env)
        return left > right
    elif kind == "IF":
        condition = evaluate(tree[1], env)
        if condition:
            for el in tree[2]:
                evaluate(el, env)
        elif tree[3] is not None:
            for el in tree[3]:
                evaluate(el, env)
        return None
    elif kind == "WHILE":
        while evaluate(tree[1], env):
            for el in tree[2]:
                evaluate(el, env)
        return None
    elif kind == "FN":
        env[tree[1]] = tree  # remember the whole ("FN", ...) tuple under its name
        return None
    elif kind == "CALL":
        func = env[tree[1]]
        params = func[2]
        body = func[3]
        arg_values = [evaluate(a, env) for a in tree[2]]
        new_env = dict(env)
        for el in zip(params, arg_values):
            new_env[el[0]] = el[1]
        result = None
        for statement in body:
            result = evaluate(statement, new_env)
        return result


def run(program):
    env = {}
    result = None
    for statement in program:
        result = evaluate(statement, env)
    return result


# print(run(parse(lex("let x = 0; if 1 < 2 { x = 5 }; x"))))  # → 5
# print(run(parse(lex("let x = 0; if 2 < 1 { x = 5 }; x"))))  # → 0
# print(run(parse(lex("let x = 0; if 1 < 2 { x = 5 } else { x = 9 }; x"))))  # → 5
# print(run(parse(lex("let x = 0; if 2 < 1 { x = 5 } else { x = 9 }; x"))))  # → 9
# print(run(parse(lex("let x = 0; if 1 < 2 { x = 5; x = x + 1 }; x"))))  # → 6
# print(run(parse(lex("let x = 0; while x < 3 { x = x + 1 }; x"))))  # → 3
# print(run(parse(lex("let x = 5; while x < 3 { x = x + 1 }; x"))))  # → 5  (body never runs)
# print(run(parse(lex("let x = 0; let y = 0; while x < 3 { x = x + 1; y = y + 2 }; y"))))  # → 6
