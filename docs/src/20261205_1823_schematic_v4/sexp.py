"""Minimal S-expression reader/writer for KiCad files."""
class Q(str):
    """A quoted string token."""
    pass

def parse(text):
    i, n = 0, len(text)
    stack, cur = [], None
    root = None
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c == "(":
            new = []
            if cur is not None:
                cur.append(new)
                stack.append(cur)
            cur = new
            i += 1
        elif c == ")":
            if stack:
                cur = stack.pop()
            else:
                root = cur
                cur = None
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while text[j] != '"':
                if text[j] == "\\":
                    buf.append(text[j:j + 2]); j += 2
                else:
                    buf.append(text[j]); j += 1
            cur.append(Q("".join(buf)))
            i = j + 1
        else:
            j = i
            while j < n and text[j] not in " \t\r\n()":
                j += 1
            cur.append(text[i:j])
            i = j
    return root

def dump(node, indent=0):
    if isinstance(node, Q):
        return '"' + str(node) + '"'
    if isinstance(node, str):
        return node
    if isinstance(node, (int, float)):
        return fmt(node)
    simple = all(not isinstance(x, list) for x in node)
    if simple:
        return "(" + " ".join(dump(x) for x in node) + ")"
    pad = "  " * (indent + 1)
    out = ["(" + dump(node[0])]
    k = 1
    while k < len(node) and not isinstance(node[k], list):
        out[0] += " " + dump(node[k]); k += 1
    for x in node[k:]:
        out.append(pad + dump(x, indent + 1))
    return "\n".join(out) + "\n" + "  " * indent + ")"

def fmt(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"

def find(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]

def first(node, key):
    r = find(node, key)
    return r[0] if r else None
