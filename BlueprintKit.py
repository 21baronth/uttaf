"""Helpers for appending cooked Blueprint bytecode and imports."""
import struct

from PakKit import EXPORT_RECORD_SIZE, branch_false, context, field, final_call, jump, op, pack, raw, unpack


CORE = "/Script/CoreUObject"
ENGINE = "/Script/Engine"
SELF = op(0x17)
TRUE = op(0x27)
FALSE = op(0x28)


def import_native(package, graph, classes, functions, struct_types=(), defaults=(), assets=()):
    imports = [
        *((CORE, "Class", name, ENGINE) for name in classes),
        *((CORE, "ScriptStruct", name, ENGINE) for name in struct_types),
        *((CORE, "Function", name, owner) for name, owner in functions),
        *((ENGINE, owner, "Default__" + owner, ENGINE) for owner in defaults),
        *assets,
    ]
    add_imports(package, imports, graph)


def add_imports(package, imports, graph=None):
    """Append imports and optionally preload them before a script is deserialized."""
    for _, _, name, owner in imports:
        if name in package.imports:
            at = unpack("i", package.header, 69)[0] + (-package.ref(name) - 1) * 28
            if unpack("i", package.header, at + 16)[0] != (package.ref(owner) if owner else 0):
                raise ValueError(f"Unexpected import owner for {name}")

    new = [row for row in imports if row[2] not in package.imports]
    if not new:
        return
    names = (token for _, kind, name, owner in new for token in (kind, name, owner) if token)
    package.append_names(dict.fromkeys((CORE, ENGINE, *names)))
    header = package.header
    records = bytearray()
    for script, kind, name, owner in new:
        records += package.fname(script) + package.fname(kind) + pack("i", package.ref(owner) if owner else 0)
        records += package.fname(name)
        package.imports.append(name)

    deps = b""
    if graph is not None:
        first_new_ref = len(package.imports) - len(new) + 1
        refs = [-index for index in range(first_new_ref, len(package.imports) + 1)]
        deps = pack(f"{len(refs)}i", *refs)
        count, preload = unpack("ii", header, 185)
        graph_record, _, _ = package.export_entry(graph)
        first, serial_deps = unpack("ii", header, graph_record + 84)
        if first < 0 or preload + count * 4 != len(header):
            raise ValueError("Unexpected Blueprint preload table")
        insert = first + serial_deps
        header[preload + insert * 4:preload + insert * 4] = deps
        struct.pack_into("<i", header, graph_record + 88, serial_deps + len(refs))
        struct.pack_into("<i", header, 185, count + len(refs))
    for index in range(package.export_count):
        record = package.export_offset + index * EXPORT_RECORD_SIZE
        dependency = unpack("i", header, record + 84)[0]
        if graph is not None and record != graph_record and dependency >= insert:
            struct.pack_into("<i", header, record + 84, dependency + len(new))
        offset = unpack("q", header, record + 36)[0]
        struct.pack_into("<q", header, record + 36, offset + len(records) + len(deps))
    for at in (61, 73, 165, 189):
        struct.pack_into("<i", header, at, unpack("i", header, at)[0] + len(records))
    bulk = unpack("q", header, 169)[0]
    struct.pack_into("<q", header, 169, bulk + len(records) + len(deps))
    struct.pack_into("<i", header, 65, len(package.imports))
    header[package.export_offset:package.export_offset] = records
    package.export_offset += len(records)
    struct.pack_into("<i", header, 24, len(header))


class Graph:
    """Append to a stock event graph without shifting its original VM addresses."""

    def __init__(self, package, asset, script, class_ref):
        self.package = package
        self.name = "ExecuteUbergraph_" + asset
        self.script = script
        self.class_ref = class_ref
        record, _, _ = package.export_entry(self.name)
        self.graph_ref = (record - package.export_offset) // EXPORT_RECORD_SIZE + 1
        self.end = unpack("i", package.exports, script - 8)[0] - 1
        self.code = raw(b"")
        self.labels = {}
        self.branches = []
        self.declarations = []

    def label(self, name):
        position = self.end + self.code.vm
        self.labels[name] = position
        return position

    def emit(self, statement):
        self.code += statement

    def branch(self, label, condition=None):
        self.branches.append((len(self.code.disk) + 1, label))
        self.emit(jump(0) if condition is None else branch_false(0, condition))

    def redirect(self, offset, old, new, token=0x06):
        if self.package.exports[offset:offset + 5] != pack("BI", token, old):
            raise ValueError(f"Unexpected Blueprint jump at {offset}")
        struct.pack_into("<I", self.package.exports, offset + 1, new)

    def local_field(self, name):
        return field(self.package, name, self.graph_ref)

    def local(self, name):
        return op(0x00, self.local_field(name))

    def member(self, name, owner=None):
        return op(0x01, field(self.package, name, self.class_ref if owner is None else owner))

    def object(self, name):
        return op(0x20, raw(pack("i", self.package.ref(name)), 8))

    def cast(self, name, expression):
        return op(0x2e, raw(pack("i", self.package.ref(name)), 8), expression)

    def call(self, name, *args):
        return final_call(self.package, 0x68, name, *args)

    def on(self, target, name, *args, result=None):
        return context(self.package, target, final_call(self.package, 0x1c, name, *args), result)

    def array_call(self, name, *args, result=None):
        return self.on(self.object("Default__KismetArrayLibrary"), name, *args, result=result)

    def assign(self, name, value):
        return op(0x0f, self.local_field(name), self.local(name), value)

    def declare(self, name, kind, size, flags=0, suffix=b""):
        package = self.package
        package.append_names([kind, name])
        record = package.fname(kind) + package.fname(name) + pack("iiiqH", 1, 1, size, flags, 0)
        return record + package.fname("None") + bytes(1) + suffix

    def declare_bool(self, name):
        # The trailing bytes match the stock UE 4.27 native Boolean fields.
        return self.declare(name, "BoolProperty", 1, suffix=b"\x01\x00\x01\xff\x01\x01")

    def finish(self):
        package = self.package
        code = bytearray(self.code.disk)
        for offset, label in self.branches:
            struct.pack_into("<I", code, offset, self.labels[label])
        package.extend_ubergraph(self.name, self.script, raw(bytes(code), self.code.vm))
        _, size, start = package.export_entry(self.name)
        data = package.exports[start:start + size]
        if data[24:40] != package.fname("IntProperty") + package.fname("EntryPoint"):
            raise ValueError("Unexpected Blueprint graph declarations")
        at = self.script - start - 8
        data[at:at] = b"".join(self.declarations)
        struct.pack_into("<i", data, 20, unpack("i", data, 20)[0] + len(self.declarations))
        package.replace_export(self.name, data)


def integer(value):
    return op(0x1d, raw(pack("i", value)))


def scalar(value):
    return op(0x1e, raw(pack("f", value)))


def string(value):
    return op(0x1f, raw(value.encode("ascii") + b"\0"))

