"""Route a new Backward press through the game's normal ignition checks."""
import struct

from BlueprintKit import FALSE, TRUE, Graph, scalar
from PakKit import EXPORT_RECORD_SIZE, CookedBlueprint, field, jump, op, pack, raw, unpack
from VehicleHandling import name_at, property_at, property_list, typed


BASE = "UnderTheSandREDUX/Content/VehicleSystem/DemoAssets/Vehicle_DemoBase"
REVERSE_START_SOURCE_HASHES = {
    BASE + ".uasset": "3ac6b622b3950adfc7b047f71fb64a4ff566e416c75045c7f5c00a4864da1ec1",
    BASE + ".uexp": "0c5e51f909db12f12e94185c760221ebf3b810850374439f626cd6badee410e5",
}
ASSET = "Vehicle_DemoBase"
GRAPH = "ExecuteUbergraph_" + ASSET

# Addresses in the verified stock graph. SIERRA adds its factory code at the
# end of the graph, preserving these stock entry points.
STOCK_SCRIPT = 45083
AXIS_ENTRY_DISK = 109824 - STOCK_SCRIPT
FORWARD_ENTRY_DISK = 110754 - STOCK_SCRIPT
FORWARD_ENTRY = 0xBA4E
AXIS_CONTINUE = 0xBA74
KEY_BINDING = "InputKeyDelegateBinding"
REVERSE_KEYS = {"W": "S", "Up": "Down", "Gamepad_RightTrigger": "Gamepad_LeftTrigger"}


def bind_reverse_keys(package):
    _, size, start = package.export_entry(KEY_BINDING)
    data = package.exports[start:start + size]
    properties, _ = property_list(package, data)
    array = typed(properties, "InputKeyDelegateBindings", "ArrayProperty", "StructProperty")
    if next(iter(properties)) != "InputKeyDelegateBindings":
        raise ValueError("Unexpected vehicle input binding export")
    count = unpack("i", data, array.value)[0]
    struct_at = array.value + 4
    label, record = property_at(package, data, struct_at, array.end)
    if (label != "InputKeyDelegateBindings" or record is None or record.kind != "StructProperty"
            or record.subtype != "BlueprintInputKeyDelegateBinding" or record.end != array.end):
        raise ValueError("Unexpected vehicle key binding array")

    package.append_names(REVERSE_KEYS.values())
    position = record.value
    additions = bytearray()
    donors = set()
    for _ in range(count):
        fields, terminator = property_list(package, data, position, record.end)
        end = terminator + 8
        chord = typed(fields, "InputChord", "StructProperty", "InputChord")
        chord_fields, _ = property_list(package, data, chord.value, chord.end)
        key = typed(chord_fields, "Key", "StructProperty", "Key")
        key_fields, _ = property_list(package, data, key.value, key.end)
        key_name = typed(key_fields, "KeyName", "NameProperty")
        forward = name_at(package, data, key_name.value)
        if forward in REVERSE_KEYS:
            event = typed(fields, "InputKeyEvent", "ByteProperty")
            callback = typed(fields, "FunctionNameToBind", "NameProperty")
            wanted = f"InpActEvt_{forward}_K2Node_InputKeyEvent_"
            if (forward in donors or name_at(package, data, event.value) != "IE_Pressed"
                    or not name_at(package, data, callback.value).startswith(wanted)):
                raise ValueError(f"Unexpected Forward binding for {forward}")
            entry = data[position:end]
            at = key_name.value - position
            entry[at:at + 8] = package.fname(REVERSE_KEYS[forward])
            # The reverse key still needs to reach the normal driving controls.
            for flag in ("bConsumeInput", "bOverrideParentBinding"):
                prop = typed(fields, flag, "BoolProperty")
                if data[prop.value - 2:prop.value] != b"\x01\x00":
                    raise ValueError(f"Unexpected vehicle input flag {flag}")
                entry[prop.value - position - 2] = 0
            additions.extend(entry)
            donors.add(forward)
        position = end
    if position != record.end or donors != REVERSE_KEYS.keys():
        raise ValueError("Could not find all three stock Forward bindings")

    struct.pack_into("<i", data, 16, array.end - array.value + len(additions))
    struct.pack_into("<i", data, array.value, count + len(REVERSE_KEYS))
    struct.pack_into("<i", data, struct_at + 16, record.end - record.value + len(additions))
    data[record.end:record.end] = additions
    package.replace_export(KEY_BINDING, data)


def patch_reverse_start(package):
    record, size, start = package.export_entry(GRAPH)
    graph_ref = (record - package.export_offset) // EXPORT_RECORD_SIZE + 1
    entry_point = op(0x4E, op(0x00, field(package, "EntryPoint", graph_ref)))
    signature = op(0x4C, raw(pack("I", 0xC061))) + entry_point
    script = package.exports.find(signature.disk, start + 8, start + size)
    if script < 0:
        raise ValueError("Could not locate the vehicle throttle graph")
    forward_key = script + FORWARD_ENTRY_DISK
    if package.exports[forward_key:forward_key + 15] != jump(FORWARD_ENTRY).disk * 3:
        raise ValueError("The vehicle's forward ignition entry has a different layout")

    graph = Graph(package, ASSET, script, class_ref=None)
    held = "BaronReverseHeld"
    graph.declarations = [graph.declare_bool(held)]
    axis = graph.local("K2Node_InputAxisEvent_AxisValue")

    # Forward is already bound to a press event. Detect the corresponding
    # edge on the remappable throttle axis, ignoring analog input near rest.
    begin = graph.label("axis")
    graph.branch("released", graph.call("Less_FloatFloat", axis, scalar(-0.1)))
    graph.branch("pressed", graph.local(held))
    graph.emit(jump(AXIS_CONTINUE))
    graph.label("pressed")
    graph.emit(op(0x14, graph.local(held), TRUE))
    graph.emit(jump(FORWARD_ENTRY))
    graph.label("released")
    graph.emit(op(0x14, graph.local(held), FALSE))
    graph.emit(jump(AXIS_CONTINUE))
    graph.redirect(script + AXIS_ENTRY_DISK, AXIS_CONTINUE, begin)
    graph.finish()
    bind_reverse_keys(package)


def build_reverse_start(assets):
    header, exports = REVERSE_START_SOURCE_HASHES
    package = CookedBlueprint(assets[header], assets[exports])
    patch_reverse_start(package)
    return {header: package.header, exports: package.exports}
