"""Tire Patching Kit v1.1.1 assets, repair logic, distribution and hotkey."""
import io
import struct

from BlueprintKit import CORE, ENGINE, Graph, SELF, add_imports, import_native, integer, scalar
from BytecodeDis import Dis
from PakKit import (
    EXPORT_RECORD_SIZE, CookedBlueprint, branch_false, context, disk_string, field,
    final_call, jump, name_hashes, op, pack, raw, read_string, unpack, virtual_call,
)
from VehicleHandling import property_list

NULL = op(0x2A)


PROJECT = "UnderTheSandREDUX"
CONTENT = f"{PROJECT}/Content"
HERO = f"{CONTENT}/_HERO/BP_Hero"
KIT = f"{CONTENT}/_ITEMS/RepairTools/ITEM_TirePatchingKit"
MESH = f"{CONTENT}/_ITEMS/RepairTools/SM_Item_TirePatchingKit"
BLUEPRINT_CLASS = "/Game/_ITEMS/RepairTools/ITEM_TirePatchingKit.ITEM_TirePatchingKit_C"
SHOPS = f"{CONTENT}/_MAPS/_PLACES/SHOPS"
SPAWNER = f"{CONTENT}/_ITEMS/_ItemSpawner/BP_ItemSpawner"
STOCK_KIT = "/Game/_ITEMS/RepairTools/ITEM_RepairTools"
KIT_PACKAGE, KIT_CLASS = BLUEPRINT_CLASS.split(".")
TIRE_KIT_SOURCE_HASHES = {
    SPAWNER + ".uasset": "e11b8bac17a2f42a07c6ee107c1fe3b522bf3b25e4facbba668162498a27d730",
    SPAWNER + ".uexp": "194708492d734fa82a6cffa220e148f2b50813bf5e0b544e8825ce2fb9e161b6",
    SHOPS + "/SHOP_01.umap": "8105155e7e38cd843fccbba57b734a15387c7ac7f364971f2d34f613e1e0c80a",
    SHOPS + "/SHOP_01.uexp": "13a2f47e52b021c57510ae6fc8009a400c7409863e981d5e88592697f77d73c9",
    SHOPS + "/SHOP_02.umap": "7843fb03ef20b88ae3f27bdb3a010218f950dd9ecc0fcab8b6425180918ef31e",
    SHOPS + "/SHOP_02.uexp": "1ee3d1ee024bed0bba7be696e09896cf71ab2aceecaac4e710b5e49afc94553c",
    HERO + ".uasset": "516e441119a885e9d00410bbe8f17f650ef7fdc86fc8b025c15b44a6fcdfa0f5",
    HERO + ".uexp": "e7af7c1fbb75d23f47dc38cc8d88f08d355ac67a180d9da24c118ae9b8ff5650",
    CONTENT + "/_ITEMS/RepairTools/ITEM_RepairTools.uasset": "3a77020af9ce93989f4cfc22d85c7c8377c6ef89e82498bb638450b33a1a1b47",
    CONTENT + "/_ITEMS/RepairTools/ITEM_RepairTools.uexp": "39d87e45ef4e9371f1bd69bf9e93aa8f937f6d695b7d55f3c24fdf4ecb7d2131",
    CONTENT + "/_ITEMS/RepairTools/SM_Item_RepairTools.uasset": "bd286c588dfc4a2fee25d10a9528681edb696894fddd227572eae212bd3e0fd4",
    CONTENT + "/_ITEMS/RepairTools/SM_Item_RepairTools.uexp": "69ce6607bfbccb985e76ea3a189b611135481834b563d86ba214f332873c312a",
}
def class_ref(package, name):
    record, _, _ = package.export_entry(name)
    return (record - package.export_offset) // EXPORT_RECORD_SIZE + 1


def property_value(package, start, name):
    fields, _ = property_list(package, package.exports, start)
    prop = fields.get(name)
    if prop is None:
        raise ValueError(f"Missing Tire Patching Kit source property {name}")
    return prop.value, prop.end - prop.value


def replace_names(package, replacements):
    """Replace name-table strings while keeping cooked name offsets valid."""
    for index, current in enumerate(list(package.names)):
        updated = current
        for old, new in replacements.items():
            updated = updated.replace(old, new)
        if updated == current:
            continue
        header = package.header
        stream = io.BytesIO(header)
        stream.seek(unpack("i", header, 45)[0])
        for name_index in range(index + 1):
            start = stream.tell()
            value = read_string(stream)
            stream.read(4)
            end = stream.tell()
            if name_index == index:
                record = disk_string(updated) + name_hashes(updated)
                package.edit_name_table(start, end, record)
                package.names[index] = updated
                break
    package.imports = [
        next((value.replace(old, new) for old, new in replacements.items() if old in value), value)
        for value in package.imports
    ]


def patch_hotkey(package):
    script_at = find_graph_script(package, "ExecuteUbergraph_BP_Hero")
    tick_argument, original_tick_entry = find_receive_tick_entry(package)
    hero = Graph(package, "BP_Hero", script_at, class_ref(package, "BP_Hero_C"))
    import_native(package, hero.name, [], [
        ("WasInputKeyJustPressed", "PlayerController"), ("IsInputKeyDown", "PlayerController"),
        ("GetPlayerPawn", "GameplayStatics"), ("GetActorForwardVector", "Actor"),
        ("BeginDeferredActorSpawnFromClass", "GameplayStatics"), ("FinishSpawningActor", "GameplayStatics"),
        ("LoadClassAsset_Blocking", "KismetSystemLibrary"), ("BooleanOR", "KismetMathLibrary"),
    ])
    controller_name, item_name, transform_name = "TireKitController", "TireKitActor", "TireKitTransform"
    package.append_names([controller_name, item_name, transform_name, "R", "LeftControl", "RightControl"])
    pc, item, transform = (hero.local(name) for name in (controller_name, item_name, transform_name))

    def key(name):
        structure = raw(pack("i", package.ref("Key")), 8)
        return op(0x2f, structure, raw(pack("i", 32)), op(0x21, raw(package.fname(name), 12)), op(0x30))

    is_pressed = hero.on(pc, "WasInputKeyJustPressed", key("R"))
    control = hero.call("BooleanOR", hero.on(pc, "IsInputKeyDown", key("LeftControl")),
                        hero.on(pc, "IsInputKeyDown", key("RightControl")))
    owned = hero.call("EqualEqual_ObjectObject", SELF, hero.call("GetPlayerPawn", SELF, integer(0)))
    valid = hero.call("IsValid", pc)
    path = op(0x67, op(0x1f, raw(BLUEPRINT_CLASS.encode("ascii") + bytes(1))))
    class_expr = hero.call("LoadClassAsset_Blocking", path)
    position = hero.call("Add_VectorVector", hero.on(SELF, "K2_GetActorLocation"),
                         hero.call("Multiply_VectorFloat", hero.on(SELF, "GetActorForwardVector"), scalar(150)))
    position = hero.call("Add_VectorVector", position, op(0x23, raw(pack("fff", 0, 0, 35))))
    placement = hero.call("MakeTransform", position, hero.on(SELF, "K2_GetActorRotation"), op(0x23, raw(pack("fff", 1, 1, 1))))
    assign = hero.assign(transform_name, placement)
    spawn = hero.call("BeginDeferredActorSpawnFromClass", SELF, class_expr, transform, op(0x24, raw(b"\3")), NULL)
    finish = hero.call("FinishSpawningActor", item, transform)
    hero.emit(op(0x5F, pc, hero.call("GetPlayerController", SELF, integer(0))))
    for condition in (valid, is_pressed, control, owned):
        hero.branch("continue", condition)
    valid_item = hero.call("IsValid", item)
    hero.emit(assign + op(0x5F, item, spawn))
    hero.branch("continue", valid_item)
    hero.emit(op(0x5F, item, finish))
    hero.branch("continue", valid_item)
    hero.label("continue")
    hero.emit(jump(original_tick_entry))
    hero.declarations = [
        hero.declare(controller_name, "ObjectProperty", 8, suffix=pack("i", package.ref("PlayerController"))),
        hero.declare(item_name, "ObjectProperty", 8, suffix=pack("i", package.ref("Actor"))),
        hero.declare(transform_name, "StructProperty", 48, flags=2, suffix=pack("i", package.ref("Transform"))),
    ]
    struct.pack_into("<i", package.exports, tick_argument, hero.end)
    hero.finish()


def find_graph_script(package, function_name):
    """Find a cooked Blueprint function's code by validating its bytecode stream."""
    _, size, start = package.export_entry(function_name)
    end = start + size
    found = []
    for at in range(start + 8, end - 8):
        vm_size, serial_size = unpack("ii", package.exports, at - 8)
        if not (0 < vm_size < 200000 and 0 < serial_size <= end - at):
            continue
        if package.exports[at + serial_size - 1] != 0x53:
            continue
        try:
            dis = Dis(package, at)
            while dis.p < at + serial_size:
                line = dis.expr()
                if line == "end":
                    break
            if line == "end" and dis.p == at + serial_size:
                found.append(at)
        except (IndexError, ValueError, struct.error):
            continue
    if len(found) != 1:
        raise ValueError(f"Could not uniquely locate {function_name} bytecode: {found}")
    return found[0]


def find_receive_tick_entry(package, graph_ref=2):
    """Find the entrypoint argument passed from ReceiveTick into the Ubergraph."""
    _, size, start = package.export_entry("ReceiveTick")
    payload = bytes(package.exports[start:start + size])
    prefix = pack("BiB", 0x46, graph_ref, 0x1d)
    suffix = bytes.fromhex("16040b53")
    matches = []
    for at in range(len(payload)):
        if payload.startswith(prefix, at) and payload[at + len(prefix) + 4:at + len(prefix) + 8] == suffix:
            argument_at = at + len(prefix)
            matches.append((start + argument_at, unpack("i", payload, argument_at)[0]))
    if len(matches) != 1:
        raise ValueError(f"Could not uniquely locate the ReceiveTick Ubergraph call: {matches}")
    return matches[0]


def stock_expressions(package, script_at):
    """Keep the stock compiler's property operands and context encodings."""
    reader = Dis(package, script_at)
    expressions = {}
    while True:
        disk_at, vm_at = reader.p, reader.v
        line = reader.expr()
        expressions[disk_at - script_at] = raw(bytes(package.exports[disk_at:reader.p]), reader.v - vm_at)
        if line == "end":
            return expressions


def replace_script(package, name, script_at, program):
    _, size, start = package.export_entry(name)
    _, old_size = unpack("ii", package.exports, script_at - 8)
    end = script_at + old_size
    if not start < script_at < end <= start + size:
        raise ValueError(f"Unexpected script bounds for {name}")
    payload = (package.exports[start:script_at - 8] + pack("ii", program.vm, len(program.disk))
               + program.disk + package.exports[end:start + size])
    package.replace_export(name, payload)


def patch_kit(package):
    replace_names(package, {"ITEM_RepairTools": "ITEM_TirePatchingKit",
                            "SM_Item_RepairTools": "SM_Item_TirePatchingKit"})
    cdo = "Default__ITEM_TirePatchingKit_C"
    _, size, start = package.export_entry(cdo)
    data = bytearray(package.exports[start:start + size])
    at, length = property_value(package, start, "Name")
    old, new = disk_string("Repair Tools"), disk_string("Tire Patching Kit")
    at -= start
    text_at = at + length - len(old)
    if data[text_at:at + length] != old:
        raise ValueError("Unexpected display name")
    old_key = b"CAB3166247A4E2C864B45AB0268344B6"
    new_key = b"52124B7C356E47CAA244BF67161362E1"
    if data[at:text_at].count(old_key) != 1:
        raise ValueError("Unexpected display name localization key")
    data[at:text_at] = data[at:text_at].replace(old_key, new_key)
    data[text_at:at + length] = new
    struct.pack_into("<i", data, at - 9, length + len(new) - len(old))
    package.replace_export(cdo, data)

    tire_package = "/Game/_ITEMS/Wheels/_ITEM_WheelTire_Parent"
    tire_class = "_ITEM_WheelTire_Parent_C"
    check = "CheckCanRepaired"
    graph = "ExecuteUbergraph_ITEM_TirePatchingKit"
    add_imports(package, [(CORE, "Package", tire_package, None),
                          (ENGINE, "BlueprintGeneratedClass", tire_class, tire_package)], check)
    add_imports(package, [(CORE, "Function", "Subtract_IntInt", "KismetMathLibrary"),
                          (CORE, "Function", "Min", "KismetMathLibrary")], graph)

    at = find_graph_script(package, check)
    stock = stock_expressions(package, at)
    owner = (package.export_entry(check)[0] - package.export_offset) // EXPORT_RECORD_SIZE + 1
    target = op(0x00, field(package, "locItemToRepair", owner))
    valid = op(0x00, field(package, "CallFunc_IsValid_ReturnValue", owner))
    current = op(0x00, field(package, "CallFunc_GetParameterCurrent_Value", owner))
    look = stock[0x438]
    wheel_ref = pack("i", package.ref("_ITEM_WheelBody_Parent_C"))
    if look.disk[27:31] != wheel_ref:
        raise ValueError("Unexpected stock wheel cast")
    # Keep the stock cast context, but write the cast result into the generic item local.
    cast = raw(look.disk[26:27] + pack("i", package.ref(tire_class)) + look.disk[31:], look.vm - 18)
    prefix = stock[0x40A] + op(0x5F, target, cast)
    prefix += op(0x14, valid, final_call(package, 0x68, "IsValid", target))
    result = stock[0x2B9] + stock[0x2CC] + stock[0x988]
    lower = final_call(package, 0x68, "Less_IntInt", integer(999), current)
    upper = final_call(package, 0x68, "Less_IntInt", current, integer(70000))
    reject = prefix.vm + branch_false(0, valid).vm + stock[0x166].vm
    reject += branch_false(0, lower).vm + branch_false(0, upper).vm + result.vm
    check_code = prefix + branch_false(reject, valid) + stock[0x166]
    check_code += branch_false(reject, lower) + branch_false(reject, upper) + result
    check_code += stock[0x2F4] + stock[0x307] + stock[0x988] + stock[0x98A]
    replace_script(package, check, at, check_code)

    at = find_graph_script(package, graph)
    stock = stock_expressions(package, at)
    graph_owner = (package.export_entry(graph)[0] - package.export_offset) // EXPORT_RECORD_SIZE + 1

    def local(name):
        return op(0x00, field(package, name, graph_owner))

    tire = local("CallFunc_CheckCanRepaired_RepairThis")
    durability = local("CallFunc_GetParameterCurrent_Value")
    delta = local("CallFunc_SelectInt_ReturnValue")
    read_durability = context(package, tire, virtual_call(
        package, "GetParameterCurrent", op(0x1F, raw(b"Durability\0")), durability,
        local("CallFunc_GetParameterCurrent_IsZero"), local("CallFunc_GetParameterCurrent_MaxValue"),
        local("CallFunc_GetParameterCurrent_NotFoundThisParameter")))
    remaining = final_call(package, 0x68, "Subtract_IntInt", integer(70000), durability)
    clamp = op(0x0F, field(package, "CallFunc_SelectInt_ReturnValue", graph_owner), delta,
               final_call(package, 0x68, "Min", integer(1000), remaining))
    repair = read_durability + clamp + stock[0x1CA] + stock[0x20F] + stock[0x226]
    # Keep the stock event entry, sound entry and amount/target checks at their original addresses.
    entry = stock[0x47] + stock[0x4D] + stock[0xA3]
    check_target = stock[0xBE]
    end = 0xC2 + stock[0xEA].vm + repair.vm
    code = stock[0] + stock[0x12] + jump(end) + entry + jump(end) + check_target
    code += branch_false(end, local("CallFunc_CheckCanRepaired_CanRepaired")) + repair
    if code.vm != end:
        raise ValueError("Tire repair return address does not match the compiled graph")
    replace_script(package, graph, at, code + stock[0x22B] + stock[0x22D])


def patch_mesh(package):
    replace_names(package, {"SM_Item_RepairTools": "SM_Item_TirePatchingKit"})
    _, _, start = package.export_entry("SM_Item_TirePatchingKit")
    # LOD0 has four half-float UV channels per vertex. The lid and case
    # occupy vertices 0–511. Only their blue atlas swatch should change.
    uv_header = start + 31273
    if unpack("II", package.exports, uv_header) != (4, 4 * 1448):
        raise ValueError("Unexpected cooked repair mesh UV layout")
    blue = pack("ee", 0.113525390625, 0.794921875)
    ochre = pack("ee", 2912 / 4096, 784 / 4096)
    uv_start = uv_header + 8
    shell_uvs = [
        at for at in range(uv_start, uv_start + 512 * 16, 16)
        if package.exports[at:at + 4] == blue
    ]
    if len(shell_uvs) != 218:
        raise ValueError("Unexpected number of blue case vertices")
    for at in shell_uvs:
        package.exports[at:at + 4] = ochre


def kit_imports():
    return [(CORE, "Package", KIT_PACKAGE, None),
            (ENGINE, "BlueprintGeneratedClass", KIT_CLASS, KIT_PACKAGE)]


def patch_shop(package, slot_name):
    mesh_package = KIT_PACKAGE.rsplit("/", 1)[0] + "/SM_Item_TirePatchingKit"
    add_imports(package, kit_imports() + [
        (CORE, "Package", mesh_package, None),
        (ENGINE, "StaticMesh", "SM_Item_TirePatchingKit", mesh_package),
    ])
    shopper, _, start = package.export_entry(slot_name)
    mesh_at, _ = property_value(package, start, "meshItem")
    mesh_id = unpack("i", package.exports, mesh_at)[0]
    if not 0 < mesh_id <= package.export_count:
        raise ValueError("Invalid trader preview component")
    mesh = package.export_offset + (mesh_id - 1) * EXPORT_RECORD_SIZE
    mesh_start = unpack("q", package.header, mesh + 36)[0] - len(package.header)

    def redirect(record, object_start, prop, old_name, new_name):
        at, size = property_value(package, object_start, prop)
        old, new = package.ref(old_name), package.ref(new_name)
        if size != 4 or unpack("i", package.exports, at)[0] != old:
            raise ValueError(f"Unexpected trader stock property {prop}")
        struct.pack_into("<i", package.exports, at, new)
        first, *counts = unpack("5i", package.header, record + 84)
        preload = unpack("i", package.header, 189)[0]
        slots = range(preload + first * 4, preload + (first + sum(counts)) * 4, 4)
        matches = [i for i in slots if unpack("i", package.header, i)[0] == old]
        if len(matches) != 1:
            raise ValueError(f"Unexpected preload dependency for {prop}")
        struct.pack_into("<i", package.header, matches[0], new)

    redirect(shopper, start, "ItemToSale", "ITEM_RepairTools_C", KIT_CLASS)
    redirect(mesh, mesh_start, "StaticMesh", "SM_Item_RepairTools", "SM_Item_TirePatchingKit")


def patch_loot_spawner(package):
    name = "ExecuteUbergraph_BP_ItemSpawner"
    add_imports(package, kit_imports() + [
        (CORE, "Package", STOCK_KIT, None),
        (ENGINE, "BlueprintGeneratedClass", "ITEM_RepairTools_C", STOCK_KIT),
        (CORE, "Function", "EqualEqual_ObjectObject", "KismetMathLibrary"),
        (CORE, "Function", "RandomBoolWithWeight", "KismetMathLibrary"),
    ], name)
    at = find_graph_script(package, name)
    graph = Graph(package, "BP_ItemSpawner", at, class_ref(package, "BP_ItemSpawner_C"))
    stock = stock_expressions(package, at)
    choose = stock[633 - 544]
    end_size = unpack("i", package.exports, at - 4)[0]
    resume = 0x70
    if choose.vm != resume - 0x39 or graph.end != 0x2AB:
        raise ValueError("Unexpected roadside loot selection path")
    result = graph.local("CallFunc_ConvertParentClassToItemClass_OutItem")

    def class_object(label):
        return op(0x20, raw(pack("i", package.ref(label)), 8))

    def skip_if(flag, offset):
        # Skip the loot roll when this is a starter or sale spawner.
        member = op(0x01, field(package, flag, graph.class_ref))
        return branch_false(offset + 5 + member.vm + 5, member) + jump(resume)

    hook = choose
    for flag in ("IsStartedItem", "IsSelling"):
        hook += skip_if(flag, graph.end + hook.vm)
    hook += branch_false(resume, graph.call(
        "EqualEqual_ObjectObject", result, class_object("ITEM_RepairTools_C")))
    hook += branch_false(resume, graph.call("RandomBoolWithWeight", scalar(0.5)))
    hook += op(0x5F, result, class_object(KIT_CLASS)) + jump(resume)

    # Preserve the VM offsets of all stock statements and event entry points.
    divert = jump(graph.end) + raw(bytes([0x0B]) * (choose.vm - 5))
    before = bytes(package.exports[at:at + 633 - 544])
    after = bytes(package.exports[at + 696 - 544:at + end_size - 1])
    code = raw(before, 0x39) + divert + raw(after, graph.end - resume) + hook + op(0x53)
    replace_script(package, name, at, code)



def build_tire_kit(assets):
    patches = {}
    stock_item = CONTENT + "/_ITEMS/RepairTools/ITEM_RepairTools"
    stock_mesh = CONTENT + "/_ITEMS/RepairTools/SM_Item_RepairTools"
    for source, target, extension, patch in (
        (stock_item, KIT, ".uasset", patch_kit),
        (stock_mesh, MESH, ".uasset", patch_mesh),
        (SHOPS + "/SHOP_01", SHOPS + "/SHOP_01", ".umap", lambda pkg: patch_shop(pkg, "BP_ItemShopper71")),
        (SHOPS + "/SHOP_02", SHOPS + "/SHOP_02", ".umap", lambda pkg: patch_shop(pkg, "BP_ItemShopper98")),
        (SPAWNER, SPAWNER, ".uasset", patch_loot_spawner),
    ):
        package = CookedBlueprint(assets[source + extension], assets[source + ".uexp"])
        patch(package)
        patches[target + extension], patches[target + ".uexp"] = package.header, package.exports
    return patches


def build_tire_kit_hotkey(assets):
    pair = (HERO + ".uasset", HERO + ".uexp")
    package = CookedBlueprint(*(assets[name] for name in pair))
    patch_hotkey(package)
    return dict(zip(pair, (package.header, package.exports)))
