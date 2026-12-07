"""Minimal UE4 bytecode expression reader used to rebase Blueprint jumps."""
from PakKit import unpack


def ref(package, value):
    if value < 0:
        return package.imports[-value - 1]
    if value == 0:
        return "-"
    record = package.export_offset + (value - 1) * 104
    index = unpack("i", package.header, record + 16)[0]
    number = unpack("i", package.header, record + 20)[0]
    return package.names[index] + ("_" + str(number - 1) if number else "")


class Dis:
    def __init__(self, package, at):
        self.c = package
        self.x = package.exports
        self.p = at
        self.v = 0

    def read(self, fmt, vm=None):
        value = unpack(fmt, self.x, self.p)
        self.p += __import__("struct").calcsize("<" + fmt)
        self.v += __import__("struct").calcsize("<" + fmt) if vm is None else vm
        return value[0] if len(value) == 1 else value

    def name(self, vm=12):
        index, number = self.read("ii", vm)
        return self.c.names[index] + ("_" + str(number - 1) if number else "")

    def obj(self):
        return ref(self.c, self.read("i", 8))

    def field(self):
        count = self.read("i", 0)
        names = [self.name(0) for _ in range(count)]
        owner = self.obj()
        return ".".join(names) + "@" + owner

    def expr(self):
        token = self.read("B")
        e = self.expr
        if token in (0x00, 0x01, 0x02, 0x48):
            return ("local " if token in (0, 0x48) else "self.") + self.field()
        if token in (0x04, 0x51, 0x4E):
            return {4: "return", 0x51: "interface", 0x4E: "computed_jump"}[token] + " " + e()
        if token in (0x06, 0x4C, 0x5B):
            return {6: "jump", 0x4C: "push", 0x5B: "skipoffset"}[token] + " " + hex(self.read("I"))
        if token == 0x07:
            address = self.read("I")
            return "goto " + hex(address) + " if not " + e()
        if token in (0x0B, 0x16, 0x17, 0x25, 0x26, 0x27, 0x28, 0x2A, 0x30, 0x32, 0x3A, 0x4D, 0x53, 0x66):
            return {0x0B: "nop", 0x16: "endparams", 0x17: "self", 0x25: "0", 0x26: "1",
                    0x27: "true", 0x28: "false", 0x2A: "null", 0x30: "iteratorpop",
                    0x32: "endarray", 0x3A: "nullinterface", 0x4D: "pop", 0x53: "end",
                    0x66: "endarrayconst"}[token]
        if token in (0x0F, 0x5F):
            lhs = self.field() if token == 0x0F else e()
            old = e() if token == 0x0F else lhs
            return lhs + " = " + e()
        if token in (0x14, 0x43, 0x44, 0x5E, 0x64):
            return e() + " = " + e()
        if token in (0x18, 0x19, 0x1A):
            root = e()
            self.read("I")
            self.field()
            return "(" + root + ")." + e()
        if token == 0x67:
            return "softobject " + e()
        if token in (0x1B, 0x1C, 0x45, 0x46, 0x68):
            function = self.name() if token in (0x1B, 0x45) else self.obj()
            values = []
            while self.x[self.p] != 0x16:
                values.append(e())
            e()
            return function + "(" + ", ".join(values) + ")"
        if token in (0x1D, 0x1E, 0x20, 0x21, 0x22, 0x23, 0x24, 0x2C, 0x35, 0x3E, 0x47, 0x4F):
            if token == 0x20:
                return "object " + self.obj()
            if token == 0x21:
                return "name " + self.name()
            if token in (0x3E, 0x47):
                return "cast(" + self.obj() + ", " + e() + ")"
            if token == 0x4F:
                return "pop_if_not " + e()
            fmt = {0x1D: "i", 0x1E: "f", 0x22: "fff", 0x23: "fff", 0x24: "B", 0x2C: "B", 0x35: "i"}.get(token)
            return str(self.read(fmt)) if fmt else e()
        if token in (0x1F, 0x34):
            out = bytearray()
            while True:
                ch = self.read("B" if token == 0x1F else "H")
                if not ch:
                    break
                out.extend(ch.to_bytes(1 if token == 0x1F else 2, "little"))
            return repr(out.decode("utf-8" if token == 0x1F else "utf-16-le"))
        if token in (0x13, 0x2E, 0x52, 0x54, 0x55):
            return "cast " + self.obj() + " " + e()
        if token == 0x31:
            array = e()
            values = []
            while self.x[self.p] != 0x32:
                values.append(e())
            e()
            return array + " = [" + ", ".join(values) + "]"
        if token == 0x65:
            self.field()
            count = self.read("i")
            values = [e() for _ in range(count)]
            e()
            return "[" + ", ".join(values) + "]"
        if token == 0x12:
            return "class_context " + e() + " " + str(self.read("I")) + " " + self.field() + " " + e()
        if token == 0x42:
            self.field()
            return "(" + e() + ").field"
        if token == 0x36:
            return e() + "." + self.field()
        if token == 0x38:
            return "convert" + str(self.read("B")) + "(" + e() + ")"
        if token == 0x4B:
            return "delegate " + self.name()
        if token == 0x2D:
            return "convert " + str(self.read("B")) + " " + e()
        if token == 0x2B:
            return str(self.read("ffffffffff"))
        if token == 0x2F:
            obj = self.obj()
            self.read("I")
            values = []
            while self.x[self.p] != 0x30:
                values.append(e())
            e()
            return obj + "{" + ", ".join(values) + "}"
        if token == 0x29:
            kind = self.read("B")
            return "text(" + ",".join(e() for _ in range({0: 0, 1: 3, 2: 1, 3: 1, 4: 2}[kind])) + ")"
        if token == 0x61:
            return "bind " + self.name() + " " + e() + " " + e()
        if token in (0x5C, 0x62):
            return "delegate-update " + e() + " " + e()
        if token == 0x63:
            function = self.obj()
            source = e()
            args = []
            while self.x[self.p] != 0x16:
                args.append(e())
            e()
            return "broadcast " + function + " " + source + str(args)
        if token == 0x69:
            count = self.read("H")
            self.read("I")
            source = e()
            for _ in range(count):
                e()
                self.read("I")
                e()
            return "switch " + source + " " + e()
        raise ValueError(f"Unknown UE4 bytecode token {token:02x} at {self.p - 1}")
