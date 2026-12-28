"""Формат ANT1: компилятор и виртуальная машина.

Файл: b"ANT\\x01" + zlib(дерево команд). Команда это список [номер, аргументы...].
Исходник пишется на подмножестве Python (без class, yield, async).
"""
import ast, builtins, operator as op, struct, zlib

MAGIC = b"ANT\x01"
# порядок менять нельзя: номер команды записан в файлах, новые добавляются в конец
OPS = ("Module Import ImportFrom FunctionDef Lambda Return Assign AugAssign Expr If While For Break "
       "Continue Pass Try With Raise Nonlocal Global Constant Name Attribute Subscript Slice Call Starred "
       "BinOp UnaryOp BoolOp Compare IfExp Tuple List Set Dict JoinedStr FormattedValue ListComp "
       "SetComp DictComp GeneratorExp").split()
BINARY = dict(Add=op.add, Sub=op.sub, Mult=op.mul, Div=op.truediv, FloorDiv=op.floordiv, Mod=op.mod,
              Pow=op.pow, BitAnd=op.and_, BitOr=op.or_, BitXor=op.xor, LShift=op.lshift, RShift=op.rshift)
UNARY = dict(Not=op.not_, USub=op.neg, UAdd=op.pos, Invert=op.invert)
COMPARE = dict(Eq=op.eq, NotEq=op.ne, Lt=op.lt, LtE=op.le, Gt=op.gt, GtE=op.ge, Is=op.is_,
               IsNot=op.is_not, In=lambda a, b: a in b, NotIn=lambda a, b: a not in b)

# ---------- компилятор ----------

def tree(n):
    if isinstance(n, list):
        return [tree(x) for x in n]
    if not isinstance(n, ast.AST):
        return n
    kind = type(n).__name__
    if kind in BINARY or kind in UNARY or kind in COMPARE:
        return kind
    if kind in ("Load", "Store", "Del"):
        return None
    if kind == "alias":
        return [n.name, n.asname]
    if kind == "keyword":
        return [n.arg, tree(n.value)]
    if kind == "arguments":
        if n.kwonlyargs:
            fail(n, "arguments after *")
        return [[a.arg for a in n.posonlyargs + n.args], tree(n.defaults),
                n.vararg and n.vararg.arg, n.kwarg and n.kwarg.arg]
    if kind in ("withitem", "ExceptHandler", "comprehension"):
        return [tree(getattr(n, f)) for f in n._fields if f != "is_async"]
    if kind not in OPS or getattr(n, "decorator_list", None) or (kind in ("For", "While") and n.orelse) \
            or (kind == "Try" and n.orelse):
        fail(n, kind)
    skip = ("ctx", "type_comment", "returns", "decorator_list", "type_params", "kind", "type_ignores")
    return [OPS.index(kind)] + [tree(getattr(n, f)) for f in n._fields if f not in skip]

def fail(n, what):
    raise SyntaxError(f"ANT does not support: {what} (line {getattr(n, 'lineno', '?')})")

def pack(v):
    if v is None or v is True or v is False:
        return {None: b"N", True: b"T", False: b"F"}[v]
    if isinstance(v, list):
        return b"L" + struct.pack("<I", len(v)) + b"".join(map(pack, v))
    tag = {str: b"s", int: b"i", float: b"f"}[type(v)]
    data = (v if tag == b"s" else repr(v)).encode()
    return tag + struct.pack("<I", len(data)) + data

def compile_source(source):
    return MAGIC + zlib.compress(pack(tree(ast.parse(source))), 9)

def unpack(data, i=0):
    tag, i = data[i:i + 1], i + 1
    if tag in b"NTF":
        return {b"N": None, b"T": True, b"F": False}[tag], i
    size, i = struct.unpack_from("<I", data, i)[0], i + 4
    if tag == b"L":
        items = []
        for _ in range(size):
            item, i = unpack(data, i)
            items.append(item)
        return items, i
    text = data[i:i + size].decode()
    return {b"s": str, b"i": int, b"f": float}[tag](text), i + size

# ---------- виртуальная машина ----------
# Сигналы наследуют BaseException, чтобы "except Exception" в утилите их не ловил.

class Return(BaseException): pass
class Break(BaseException): pass
class Continue(BaseException): pass

class Scope:
    def __init__(self, parent=None, names=None):
        self.names, self.parent, self.outer = {} if names is None else names, parent, set()

    def find(self, name):
        s = self
        while s:
            if name in s.names:
                return s.names
            s = s.parent

    def get(self, name):
        names = self.find(name)
        if names is not None:
            return names[name]
        if hasattr(builtins, name):
            return getattr(builtins, name)
        raise NameError(f"name '{name}' is not defined")

    def set(self, name, value):
        names = (self.parent.find(name) if name in self.outer else None)
        (self.names if names is None else names)[name] = value

def run(node, s):
    code, a = OPS[node[0]], node[1:]
    return HANDLERS[code](s, *a)

def block(body, s):
    for node in body:
        run(node, s)

def assign(target, value, s):
    code, a = OPS[target[0]], target[1:]
    if code == "Name":
        s.set(a[0], value)
    elif code == "Attribute":
        setattr(run(a[0], s), a[1], value)
    elif code == "Subscript":
        run(a[0], s)[run(a[1], s)] = value
    else:                                   # a, b = ...
        values = list(value)
        if len(values) != len(a[0]):
            raise ValueError("wrong number of values")
        for t, v in zip(a[0], values):
            assign(t, v, s)

def items(nodes, s):
    result = []
    for n in nodes:
        if OPS[n[0]] == "Starred":
            result.extend(run(n[1], s))
        else:
            result.append(run(n, s))
    return result

def function(s, name, spec, body, is_lambda=False):
    params, defaults, vararg, kwarg = spec
    defaults = dict(zip(params[len(params) - len(defaults):], items(defaults, s)))
    def call(*args, **kwargs):
        local = Scope(s)
        if len(args) > len(params) and not vararg:
            raise TypeError(f"{name}: too many arguments")
        given = dict(zip(params, args))
        for p in params:
            if p in kwargs:
                if p in given:
                    raise TypeError(f"{name}: argument {p} passed twice")
                given[p] = kwargs.pop(p)
            elif p not in given:
                if p not in defaults:
                    raise TypeError(f"{name}: missing argument {p}")
                given[p] = defaults[p]
        local.names.update(given)
        if vararg:
            local.names[vararg] = args[len(params):]
        if kwarg:
            local.names[kwarg] = kwargs
        elif kwargs:
            raise TypeError(f"{name}: unexpected arguments {list(kwargs)}")
        if is_lambda:
            return run(body, local)
        try:
            block(body, local)
        except Return as r:
            return r.args[0]
    call.__name__ = name
    return call

def loops(s, generators):
    target, source, conditions = generators[0]
    for value in run(source, s):
        assign(target, value, s)
        if all(run(c, s) for c in conditions):
            if generators[1:]:
                yield from loops(s, generators[1:])
            else:
                yield s

def compare(s, left, ops, others):
    value = run(left, s)
    for o, node in zip(ops, others):
        other = run(node, s)
        result = COMPARE[o](value, other)
        if not result:
            return result
        value = other
    return result

def boolean(s, kind, values):
    for node in values:
        result = run(node, s)
        if bool(result) == (kind == "Or"):
            break
    return result

# And и Or записываются в файл строкой
BINARY_NAMES = ("And", "Or")
_tree = tree
def tree(n):
    return type(n).__name__ if isinstance(n, (ast.And, ast.Or)) else _tree(n)

def import_(s, names):
    for name, alias in names:
        module = __import__(name)
        if alias:
            for part in name.split(".")[1:]:
                module = getattr(module, part)
        s.set(alias or name.split(".")[0], module)

def import_from(s, module, names, level):
    found = __import__(module, fromlist=[n for n, _ in names], level=level)
    for name, alias in names:
        s.set(alias or name, getattr(found, name))

def while_(s, test, body, _):
    while run(test, s):
        try:
            block(body, s)
        except Break:
            break
        except Continue:
            pass

def for_(s, target, source, body, _):
    for value in run(source, s):
        assign(target, value, s)
        try:
            block(body, s)
        except Break:
            break
        except Continue:
            pass

def try_(s, body, handlers, _, final):
    try:
        block(body, s)
    except Exception as error:
        for kind, name, code in handlers:
            if kind is None or isinstance(error, run(kind, s)):
                if name:
                    s.set(name, error)
                return block(code, s)
        raise
    finally:
        block(final, s)

def with_(s, managers, body):
    if not managers:
        return block(body, s)
    context, target = managers[0]
    with run(context, s) as value:
        if target:
            assign(target, value, s)
        with_(s, managers[1:], body)

def raise_(s, error, cause):
    if error is None:
        raise
    raise run(error, s)

def signal(kind, value=None):
    raise kind(value)

def call(s, func, args, keywords):
    f, positional, named = run(func, s), items(args, s), {}
    for key, node in keywords:
        named.update(run(node, s) if key is None else {key: run(node, s)})
    return f(*positional, **named)

def formatted(s, value, conversion, spec):
    v = run(value, s)
    v = {115: str, 114: repr, 97: ascii}.get(conversion, lambda x: x)(v)
    return format(v, run(spec, s) if spec else "")

HANDLERS = {
    "Module": lambda s, body, *_: block(body, s),
    "Import": import_, "ImportFrom": import_from,
    "FunctionDef": lambda s, name, spec, body: s.set(name, function(s, name, spec, body)),
    "Lambda": lambda s, spec, body: function(s, "lambda", spec, body, True),
    "Return": lambda s, v: signal(Return, v and run(v, s)),
    "Assign": lambda s, targets, v: (lambda value: [assign(t, value, s) for t in targets])(run(v, s)),
    "AugAssign": lambda s, t, o, v: assign(t, getattr(op, "i" + BINARY[o].__name__.rstrip("_"))(run(t, s), run(v, s)), s),
    "Expr": lambda s, v: run(v, s) and None,
    "If": lambda s, test, body, other: block(body if run(test, s) else other, s),
    "While": while_, "For": for_, "Try": try_, "With": with_, "Raise": raise_,
    "Break": lambda s: signal(Break), "Continue": lambda s: signal(Continue), "Pass": lambda s: None,
    "Nonlocal": lambda s, names: s.outer.update(names),
    "Global": lambda s, names: s.outer.update(names),
    "Constant": lambda s, v: v,
    "Name": lambda s, name, *_: s.get(name),
    "Attribute": lambda s, v, name, *_: getattr(run(v, s), name),
    "Subscript": lambda s, v, key, *_: run(v, s)[run(key, s)],
    "Slice": lambda s, *p: slice(*(x and run(x, s) for x in p)),
    "Call": call,
    "BinOp": lambda s, a, o, b: BINARY[o](run(a, s), run(b, s)),
    "UnaryOp": lambda s, o, v: UNARY[o](run(v, s)),
    "BoolOp": boolean, "Compare": compare,
    "IfExp": lambda s, test, a, b: run(a if run(test, s) else b, s),
    "Tuple": lambda s, v, *_: tuple(items(v, s)),
    "List": lambda s, v, *_: items(v, s),
    "Set": lambda s, v: set(items(v, s)),
    "Dict": lambda s, keys, values: {run(k, s): run(v, s) for k, v in zip(keys, values)},
    "JoinedStr": lambda s, parts: "".join(run(p, s) for p in parts),
    "FormattedValue": formatted,
    "ListComp": lambda s, e, g: (lambda c: [run(e, x) for x in loops(c, g)])(Scope(s)),
    "SetComp": lambda s, e, g: (lambda c: {run(e, x) for x in loops(c, g)})(Scope(s)),
    "DictComp": lambda s, k, v, g: (lambda c: {run(k, x): run(v, x) for x in loops(c, g)})(Scope(s)),
    "GeneratorExp": lambda s, e, g: (lambda c: (run(e, x) for x in loops(c, g)))(Scope(s)),
}

def load(data, path):
    """Выполняет программу ANT1 и возвращает её имена."""
    if not data.startswith(MAGIC):
        raise ValueError("Not an ANT1 program. Compile the source: tools/antc.py")
    scope = Scope(names={"__name__": "ant", "__file__": path})
    run(unpack(zlib.decompress(data[len(MAGIC):]))[0], scope)
    return scope.names
