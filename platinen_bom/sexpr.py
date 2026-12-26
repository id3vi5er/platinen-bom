"""Minimal reader for KiCad's s-expression files. Lists stay lists, every atom becomes a string."""
import re

_TOKEN = re.compile(r'\(xy ([-+\d.eE]+) ([-+\d.eE]+)\)|"((?:[^"\\]|\\.)*)"|(\()|(\))|([^\s()"]+)', re.S)
_ESCAPE = re.compile(r"\\(.)", re.S)
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r"}
# Copper fills on inner layers are never shown but can make up most of a file.
_INNER_FILL = re.compile(r'\(filled_polygon\s+\(layer "?In\d+\.Cu"?\)(?:\s*\(island[^()]*\))?\s*\(pts(?:\s*\(xy [^()]*\))*\s*\)\s*\)')


def parse(text):
    stack = [[]]
    for m in _TOKEN.finditer(text):
        kind = m.lastindex
        if kind == 2:
            stack[-1].append(["xy", m[1], m[2]])
        elif kind == 3:
            s = m[3]
            stack[-1].append(_ESCAPE.sub(lambda e: _ESCAPES.get(e[1], e[1]), s) if "\\" in s else s)
        elif kind == 4:
            stack.append([])
        elif kind == 5:
            if len(stack) < 2:
                raise ValueError("unbalanced parentheses")
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(m[6])
    if len(stack) != 1 or not stack[0] or not isinstance(stack[0][0], list):
        raise ValueError("not a complete KiCad file")
    return stack[0][0]


def load(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return parse(_INNER_FILL.sub("", f.read()))


def children(node, name):
    return [k for k in node if isinstance(k, list) and k and k[0] == name]


def child(node, name):
    for k in node:
        if isinstance(k, list) and k and k[0] == name:
            return k
    return None


def value(node, name, default=None):
    k = child(node, name)
    return k[1] if k and len(k) > 1 and not isinstance(k[1], list) else default


def flag(node, name):
    """True for both spellings: (hide yes) and the older bare word hide."""
    k = child(node, name)
    if k:
        return len(k) < 2 or k[1] in ("yes", "true")
    return name in node[1:]


def numbers(node):
    out = []
    for v in node[1:]:
        try:
            out.append(float(v))
        except (TypeError, ValueError):
            pass
    return out
