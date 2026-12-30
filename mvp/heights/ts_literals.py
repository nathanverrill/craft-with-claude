"""Read the constant tables of a TypeScript data file as plain data, without running it."""
import re

TOKEN = re.compile(r"""\s+|//[^\n]*|/\*.*?\*/|(?P<s>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`)|(?P<n>0x[0-9a-fA-F]+|\d+\.?\d*(?:e-?\d+)?)|(?P<i>[A-Za-z_$][\w$]*)|(?P<p>\.\.\.|[^\s])""", re.S)


def tokens(text, pos):
    while pos < len(text):
        m = TOKEN.match(text, pos)
        pos = m.end()
        if m.lastgroup:
            yield m.lastgroup, m.group(m.lastgroup)


class Reader:
    def __init__(self, text):
        self.text, self.known = text, {}

    def const(self, name):
        if name in self.known:
            return self.known[name]
        m = re.search(rf"^(?:export )?const {name}\b[^=\n]*=\s*", self.text, re.M)
        if not m:
            raise KeyError(name)
        outer = getattr(self, "t", None), getattr(self, "cur", None)
        self.t = tokens(self.text, m.end())
        self.step()
        value = self.expr()
        self.t, self.cur = outer
        self.known[name] = value
        return value

    def step(self):
        self.cur = next(self.t, ("end", ""))

    def expr(self):
        v = self.unary()
        while self.cur[1] in "+-*/" and self.cur[0] == "p":
            op = self.cur[1]
            self.step()
            w = self.unary()
            v = {"+": lambda: v + w, "-": lambda: v - w, "*": lambda: v * w, "/": lambda: v / w}[op]()
        while self.cur == ("i", "as"):          # a type note: skip it
            self.step()
            depth = 0
            while self.cur[0] != "end" and not (depth == 0 and self.cur[1] in ",}]);") and not (depth == 0 and self.cur[0] == "i" and self.cur[1] in ("export", "const") and self.seen_type):
                self.seen_type = True
                depth += {"[": 1, "{": 1, "(": 1, "]": -1, "}": -1, ")": -1}.get(self.cur[1], 0)
                self.step()
            self.seen_type = False
        return v

    seen_type = False

    def unary(self):
        kind, x = self.cur
        if kind == "p" and x == "-":
            self.step()
            return -self.unary()
        self.step()
        if kind == "s":
            return re.sub(r"\\(.)", r"\1", x[1:-1])
        if kind == "n":
            return int(x, 16) if x.startswith("0x") else float(x) if "." in x or "e" in x else int(x)
        if kind == "i":
            if x in ("true", "false", "null"):
                return {"true": True, "false": False, "null": None}[x]
            v = self.const(x)
            while self.cur == ("p", "."):
                self.step()
                v = v[self.cur[1]]
                self.step()
            return v
        if x == "[":
            out = []
            while self.cur[1] != "]":
                if self.cur[1] == "...":
                    self.step()
                    out += self.expr()
                else:
                    out.append(self.expr())
                if self.cur[1] == ",":
                    self.step()
            self.step()
            return out
        if x == "{":
            out = {}
            while self.cur[1] != "}":
                if self.cur[1] == "...":
                    self.step()
                    out.update(self.expr())
                else:
                    key = self.cur[1].strip("'\"")
                    self.step()
                    self.step()                  # the colon
                    out[key] = self.expr()
                if self.cur[1] == ",":
                    self.step()
            self.step()
            return out
        raise ValueError(f"cannot read {x!r}")
