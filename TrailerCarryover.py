"""Build the standalone Trailer Carryover v0.1.0 changes into the combined PAK."""
import io
import struct

from BlueprintKit import import_native
from PakKit import (
    CookedBlueprint, branch_false, context, copied, disk_string, field, final_call, jump,
    name_hashes, op, pack, peek, raw, read_patch_assets, read_string, unpack, virtual_call,
)


LEVEL = "UnderTheSandREDUX/Content/_MAPS/CONT_Level"
HERO = "UnderTheSandREDUX/Content/_HERO/BP_Hero"
TRAILER_SOURCE_HASHES = {
    LEVEL + ".uasset": "0599bd149ccd4fca9da09ff08d214a1ade2dc98bbd296a84766829ea55659b55",
    LEVEL + ".uexp": "b8a1785048f4c87c09fb897d828f8420010ec327c9a4c6d2b49f364ee31fd367",
    HERO + ".uasset": "516e441119a885e9d00410bbe8f17f650ef7fdc86fc8b025c15b44a6fcdfa0f5",
    HERO + ".uexp": "e7af7c1fbb75d23f47dc38cc8d88f08d355ac67a180d9da24c118ae9b8ff5650",
}
LEVEL_GRAPH, LEVEL_SCRIPT = "ExecuteUbergraph_CONT_Level", 15672
HERO_GRAPH, HERO_SCRIPT = "ExecuteUbergraph_BP_Hero", 25173
LEVEL_HOOKS = ((35384, 35423), (35798, 35803), (36918, 36923), (36923, 36933))


def find_ubergraph(package, graph, owner, return_address):
    _, size, start = package.export_entry(graph)
    operand = op(0x4e, op(0x00, field(package, "EntryPoint", owner)))
    signature = op(0x4c, raw(pack("I", return_address))) + operand
    script = package.exports.find(signature.disk, start + 8, start + size)
    if script < 0:
        raise ValueError(f"Unexpected trailer graph layout in {graph}")
    return script


def hero_hooks(blueprint):
    _, _, binding = blueprint.export_entry("InputKeyDelegateBinding")
    _, _, wrapper = blueprint.export_entry("InpActEvt_G_K2Node_InputKeyEvent")
    if blueprint.exports[wrapper + 122] != 0x1D:
        raise ValueError("Unexpected trailer hotkey wrapper")
    return binding + 620, wrapper + 123


def bind_trailer_test_key(blueprint, binding):
    if "F6" not in blueprint.names:
        # Match the standalone build, which renames the original test key.
        names = io.BytesIO(blueprint.header)
        names.seek(unpack("i", blueprint.header, 45)[0])
        for name in blueprint.names:
            start = names.tell()
            if read_string(names) != name:
                raise ValueError("Unexpected test key name table")
            hashes = names.read(4)
            if name == "G":
                if hashes != name_hashes("G"):
                    raise ValueError("Unexpected test key name hashes")
                blueprint.edit_name_table(start, names.tell(), disk_string("F6") + name_hashes("F6"))
                blueprint.names[blueprint.names.index("G")] = "F6"
                break

    # SIERRA already has an unmodified F6 binding. Reuse the name and add Ctrl
    # only to the stock trailer test chord.
    blueprint.exports[binding:binding + 8] = blueprint.fname("F6")
    blueprint.exports[binding + 66] = 1
    blueprint.append_names(["SetPhysics"])


def add_float(blueprint, value, delta):
    return final_call(blueprint, 0x68, "Add_FloatFloat", value, op(0x1E, raw(pack("f", delta))))


def trip_cargo(blueprint, start_vm, shift):
    """Collect loose trailer cargo and deliver the combined load inside the shed."""
    b = blueprint
    hero_refresh = copied(b, 35260 + shift, 35306 + shift, 46)
    hero = copied(b, 35308 + shift, 35325 + shift, 9)
    car = peek(b, hero, field(b, "LastCar", b.ref("BP_Hero_C")))
    trailer = peek(b, car, field(b, "MyTrailer", b.ref("Vehicle_DemoBase_C")))
    locked = peek(b, car, field(b, "LockedItems", b.ref("Vehicle_DemoBase_C")))
    mathlib = lambda name, *args: final_call(b, 0x68, name, *args)
    local = lambda name, number=0: op(0x00, field(b, name, 1, number))
    member = lambda name: field(b, name, b.ref("__ITEM_Parent_C"))
    native_object = lambda name: op(0x20, raw(pack("i", b.ref(name)), 8))
    integer = lambda value: op(0x1D, raw(pack("i", value)))
    number = lambda value: op(0x1E, raw(pack("f", value)))

    def assign(name, value, instance=0):
        prop = field(b, name, 1, instance)
        return op(0x0F, prop, op(0x00, prop), value)

    def array_call(name, *args, result=None):
        return context(b, native_object("Default__KismetArrayLibrary"),
                       final_call(b, 0x1C, name, *args), result)

    index = local("Temp_int_Array_Index_Variable", 12)
    count_name, count_number = "CallFunc_Array_Length_ReturnValue", 23
    count = local(count_name, count_number)
    items = local("CallFunc_GetAllActorsOfClass_OutActors", 22)
    candidate = local("CallFunc_Array_Get_Item", 23)
    parent = local("CallFunc_GetAttachParentActor_ReturnValue")
    transform_name = "CallFunc_GetTransform_ReturnValue"
    transform = local(transform_name)
    position_name = "CallFunc_K2_GetActorLocation_ReturnValue"
    position = local(position_name)
    axes = [local(f"CallFunc_BreakVector_{axis}") for axis in "XYZ"]
    stock_loop_start = 0x39A3
    init = copied(b, 35384 + shift, 35423 + shift, 23) + hero_refresh
    stop_if_no_trailer = branch_false(stock_loop_start, mathlib("IsValid", trailer))
    init += stop_if_no_trailer
    init += assign(transform_name, context(
        b, trailer, final_call(b, 0x1C, "GetTransform"), field(b, transform_name, 1),
    ))
    init += op(0x31, items, op(0x32))
    init += mathlib("GetAllActorsOfClass", op(0x17), native_object("__ITEM_Parent_C"), items)
    init += assign(count_name, array_call(
        "Array_Length", items, result=field(b, count_name, 1, count_number),
    ), count_number)
    init += assign("Temp_int_Array_Index_Variable", integer(0), 12)
    test_at = start_vm + init.vm
    scan = branch_false(stock_loop_start, mathlib("Less_IntInt", index, count))
    scan += array_call("Array_Get", items, index, candidate)

    # This build ships the small trailer. Check the item origin in the trailer's
    # local space so driving direction and slope do not change the cargo volume.
    def selected(axis, center, half_extent):
        return mathlib("LessEqual_FloatFloat",
                       mathlib("Abs", add_float(b, axes[axis], -center)), number(half_extent))

    none_name = op(0x21, raw(b.fname("None"), 12))
    def not_item_flag(flag):
        return mathlib("Not_PreBool", peek(b, candidate, member(flag)))
    excluded = [
        (mathlib("IsValid", candidate), raw(b"")),
        (not_item_flag("InHand"), raw(b"")),
        (not_item_flag("IsDestroying"), raw(b"")),
        (not_item_flag("IsSelling"), raw(b"")),
        (mathlib("Not_PreBool", mathlib("NotEqual_NameName",
            peek(b, candidate, member("NowAttachedToSocket")), none_name)), raw(b"")),
    ]
    read_parent = op(0x5F, parent, context(
        b, candidate, final_call(b, 0x1C, "GetAttachParentActor"),
        field(b, "CallFunc_GetAttachParentActor_ReturnValue", 1),
    ))
    root_or_trailer = mathlib("BooleanOR", mathlib("Not_PreBool", mathlib("IsValid", parent)),
                              mathlib("EqualEqual_ObjectObject", parent, trailer))
    excluded.append((root_or_trailer, read_parent))
    get_local_position = assign(position_name, mathlib(
        "InverseTransformLocation", transform,
        context(b, candidate, final_call(b, 0x1C, "K2_GetActorLocation"), field(b, position_name, 1)),
    ))
    get_local_position += mathlib("BreakVector", position, *axes)
    excluded.extend([
        (selected(0, -321.5, 141), get_local_position),
        (selected(1, 0, 101), raw(b"")),
        (selected(2, 226, 166), raw(b"")),
    ])
    # Assign the integer result, as the stock Blueprint does for Array_AddUnique.
    added = "CallFunc_Array_AddUnique_ReturnValue"
    add = assign(added, array_call("Array_AddUnique", locked, candidate, result=field(b, added, 1)))
    advance_at = test_at + scan.vm + sum(before.vm + 5 + test.vm for test, before in excluded) + add.vm
    for test, before in excluded:
        scan += before + branch_false(advance_at, test)
    scan += add + assign("Temp_int_Array_Index_Variable", mathlib("Add_IntInt", index, integer(1)), 12)
    scan += jump(test_at)
    collect = init + scan

    # Replace the stock tall column with a bounded grid above the container floor.
    index = local("Temp_int_Array_Index_Variable", 14)
    item = copied(b, 36398 + shift, 36415 + shift, 9)
    location = copied(b, 35911 + shift, 36063 + shift, 96)
    get_item = copied(b, 36228 + shift, 36379 + shift, 103)
    group = mathlib("Divide_IntInt", index, integer(6))
    layer = mathlib("Divide_IntInt", index, integer(24))
    def coordinate(axis, value, slots, step, offset):
        return mathlib("Add_FloatFloat", axes[axis], add_float(b, mathlib(
            "Multiply_IntFloat", mathlib("Percent_IntInt", value, integer(slots)), number(step)
        ), offset))
    destination = mathlib("MakeVector",
        coordinate(0, index, 6, 108, -270),
        coordinate(1, group, 4, 55, -82.5),
        coordinate(2, layer, 3, 48, -288),
    )
    keep_world = op(0x24, raw(bytes([1])))
    mesh = peek(b, item, member("StaticMesh"))
    drop = copied(b, 35798 + shift, 35803 + shift, 5) + hero_refresh + get_item
    drop += context(b, item, final_call(b, 0x1C, "K2_DetachFromActor", keep_world, keep_world, keep_world))
    drop += branch_false(0x3AA3, mathlib("IsValid", trailer))  # Ordinary trunk-only trips use the stock placement.
    drop += location
    drop += context(b, mesh, virtual_call(b, "SetSimulatePhysics", op(0x28)))
    drop += context(b, mesh, virtual_call(b, "SetCollisionEnabled", keep_world))
    loc_result = field(b, "CallFunc_K2_SetActorLocation_ReturnValue", 1)
    drop += op(0x14, op(0x00, loc_result), context(b, item, final_call(
        b, 0x1C, "K2_SetActorLocation", destination, op(0x28),
        local("CallFunc_K2_SetActorLocation_SweepHitResult"), op(0x27),
    ), loc_result))
    drop += op(0x14, peek(b, item, member("DontDelete")), op(0x27))
    drop += copied(b, 36674 + shift, 36732 + shift, 34)  # Native physics flag, then pop the loop frame.
    return collect, drop



def patch_level(blueprint):
    script = find_ubergraph(blueprint, LEVEL_GRAPH, 1, 0x5729)
    shift = script - LEVEL_SCRIPT
    blueprint.append_names(("InHand", "NowAttachedToSocket", "StaticMesh",
                            "SetSimulatePhysics", "SetCollisionEnabled"))
    math_names = ("InverseTransformLocation", "Abs", "LessEqual_FloatFloat",
                  "Divide_IntInt", "Percent_IntInt")
    import_native(blueprint, LEVEL_GRAPH, (), [(name, "KismetMathLibrary") for name in math_names])
    collect_at = unpack("i", blueprint.exports, script - 8)[0] - 1
    collect, detach = trip_cargo(blueprint, collect_at, shift)
    detach_at = collect_at + collect.vm
    capture_at = detach_at + detach.vm
    get_hero = copied(blueprint, 35260 + shift, 35306 + shift, 46)
    hero = copied(blueprint, 35308 + shift, 35325 + shift, 9)
    last_car = peek(blueprint, hero, field(blueprint, "LastCar", blueprint.ref("BP_Hero_C")))
    my_trailer = peek(blueprint, last_car, field(blueprint, "MyTrailer", blueprint.ref("Vehicle_DemoBase_C")))

    # The original loop uses item #17. Item #12 and the class/transform locals
    # belong to other entry points and survive the return-to-house cleanup.
    original = op(0x00, field(blueprint, "CallFunc_Array_Get_Item", 1, 12))
    replacement = op(0x00, field(blueprint, "CallFunc_Array_Get_Item", 1, 17))
    trailer_class = op(0x00, field(blueprint, "CallFunc_GetObjectClass_ReturnValue", 1))
    transform_field = field(blueprint, "CallFunc_MakeTransform_ReturnValue", 1)
    transform = op(0x00, transform_field)
    collector = op(0x00, field(blueprint, "CallFunc_GetActorOfClass_ReturnValue", 1, 2))

    def is_valid(value):
        return final_call(blueprint, 0x68, "IsValid", value)

    locate_collector = copied(blueprint, 35911 + shift, 36063 + shift, 96)
    destination = final_call(
        blueprint, 0x68, "MakeVector",
        add_float(blueprint, op(0x00, field(blueprint, "CallFunc_BreakVector_X", 1)), 295),
        add_float(blueprint, op(0x00, field(blueprint, "CallFunc_BreakVector_Y", 1)), -520),
        add_float(blueprint, op(0x00, field(blueprint, "CallFunc_BreakVector_Z", 1)), -331.23),
    )
    parking_transform = final_call(
        blueprint, 0x68, "MakeTransform", destination,
        op(0x22, raw(pack("fff", 0, 0, 0))), op(0x23, raw(pack("fff", 1, 1, 1))),
    )
    remember = get_hero + op(0x5F, trailer_class, op(0x2A)) + op(0x5F, original, my_trailer)
    tests = (is_valid(original), is_valid(collector))
    record = locate_collector + op(0x0F, transform_field, transform, parking_transform)
    record += op(0x5F, trailer_class, final_call(blueprint, 0x68, "GetObjectClass", original))
    continue_unhitch = capture_at + remember.vm + sum(5 + test.vm for test in tests) + record.vm
    for test in tests:
        remember += branch_false(continue_unhitch, test)
    remember += record + jump(0x2EB7)

    restore_at = capture_at + remember.vm
    destroy_world = copied(blueprint, 36923 + shift, 36933 + shift, 14)
    begin_spawn = op(0x5F, replacement, final_call(
        blueprint, 0x68, "BeginDeferredActorSpawnFromClass",
        op(0x17), trailer_class, transform, op(0x24, raw(b"\x02")), op(0x2A),
    ))
    finish_spawn = op(0x5F, replacement, final_call(
        blueprint, 0x68, "FinishSpawningActor", replacement, transform,
    ))
    physics = context(blueprint, replacement, virtual_call(blueprint, "SetPhysics", op(0x27)))
    retire_old = copied(blueprint, 31830 + shift, 31870 + shift, 36)
    restore_steps = (
        (is_valid(trailer_class), begin_spawn),
        (is_valid(replacement), finish_spawn),
        (is_valid(replacement), physics),
        (is_valid(original), retire_old),
    )
    save_resume = restore_at + destroy_world.vm + sum(5 + test.vm + action.vm for test, action in restore_steps)
    before_save = destroy_world
    for test, action in restore_steps:
        before_save += branch_false(save_resume, test) + action
    before_save += jump(0x3DB5)

    # Match both sizes of the replaced assignment (39 disk bytes / 23 VM bytes).
    filler = op(0x00, field(blueprint, "Temp_int_Loop_Counter_Variable", 1, 15))
    blueprint.exports[35384 + shift:35423 + shift] = (jump(collect_at) + filler + filler).disk
    blueprint.exports[35798 + shift:35803 + shift] = jump(detach_at).disk
    blueprint.exports[36918 + shift:36923 + shift] = jump(capture_at).disk
    # This replaces a 10-byte disk / 14-byte VM call. The unreachable null literal
    # keeps the original size in both encodings, so other trip jumps stay valid.
    blueprint.exports[36923 + shift:36933 + shift] = (jump(restore_at) + op(0x20, raw(pack("i", 0), 8))).disk
    blueprint.extend_ubergraph(LEVEL_GRAPH, script, collect + detach + remember + before_save)


def patch_hotkey(blueprint):
    script = find_ubergraph(blueprint, HERO_GRAPH, 2, 0x68F8)
    shift = script - HERO_SCRIPT
    binding, entry = hero_hooks(blueprint)
    if blueprint.exports[binding:binding + 8] != blueprint.fname("G") or blueprint.exports[binding + 66]:
        raise ValueError("Unexpected trailer test binding")
    if unpack("i", blueprint.exports, entry)[0] != 0x1A95:
        raise ValueError("Unexpected stock debug spawn entry point")

    # Reuse the stock trailer test graph with a spawn point beside the player.
    end_vm = unpack("i", blueprint.exports, script - 8)[0] - 1
    spawn = raw(b"")
    cursor = 34997
    for statement, end in ((35247, 35338), (35721, 35812)):
        segment_vm = 162 if cursor == 34997 else 267
        spawn += copied(blueprint, cursor + shift, statement + shift, segment_vm)
        original_x = copied(blueprint, statement + 39 + shift, statement + 56 + shift, 9)
        if original_x.disk[0] != 0:
            raise ValueError("Unexpected test spawn location local")
        spawn += copied(blueprint, statement + shift, statement + 39 + shift, 27)
        spawn += add_float(blueprint, original_x, 550)
        spawn += copied(blueprint, statement + 56 + shift, end + shift, 19)
        cursor = end
    spawn += copied(blueprint, cursor + shift, 35953 + shift, 101)

    for relative in (35219, 35693):
        # Original debug spawn drops the trailer from 5 m. Use 1.15 m at the new test spot.
        at = relative + 23
        if unpack("f", blueprint.exports, at + shift)[0] != 500:
            raise ValueError("Unexpected test trailer vertical offset")
        first_start = 34997 if relative == 35219 else 35338
        prefix = 0 if relative == 35219 else (35338 - 34997) + 11
        index = prefix + at - first_start
        disk = bytearray(spawn.disk)
        if unpack("f", disk, index)[0] != 500:
            raise ValueError("Test spawn bytecode offset did not match")
        struct.pack_into("<f", disk, index, 115)
        spawn = raw(bytes(disk), spawn.vm)

    previous_spawn = copied(blueprint, 35896 + shift, 35913 + shift, 9)
    bind_trailer_test_key(blueprint, binding)
    # The actual roadside spawner calls SetPhysics(true) after FinishSpawningActor.
    # Mirror that call so the trailer settles onto its wheels and can be hitched.
    enable_physics = context(blueprint, previous_spawn, virtual_call(blueprint, "SetPhysics", op(0x27)))
    spawn += enable_physics + op(0x4D)
    is_valid = final_call(blueprint, 0x68, "IsValid", previous_spawn)
    # The existing result local lives on the hero's persistent Ubergraph frame.
    # Keep one live test trailer per map.
    enter_spawn = branch_false(end_vm + 6 + is_valid.vm, is_valid)
    spawn = enter_spawn + op(0x4D) + spawn

    struct.pack_into("<i", blueprint.exports, entry, end_vm)
    blueprint.extend_ubergraph(HERO_GRAPH, script, spawn)


def level_hooks(blueprint):
    shift = find_ubergraph(blueprint, LEVEL_GRAPH, 1, 0x5729) - LEVEL_SCRIPT
    return tuple(blueprint.exports[start + shift:end + shift] for start, end in LEVEL_HOOKS)


def test_binding(blueprint):
    binding, entry = hero_hooks(blueprint)
    key_index, number = unpack("ii", blueprint.exports, binding)
    return (blueprint.names[key_index], number, blueprint.exports[binding + 66],
            unpack("i", blueprint.exports, entry)[0])


def restore_level_hooks(stock, result):
    """Neutralize known carryover entry points in a SIERRA donor."""
    original = level_hooks(stock)
    counter = "Temp_int_Loop_Counter_Variable"
    cleanup = stock.names[unpack("i", original[3], 1)[0]]
    if stock.fname(counter)[:4] != original[0][5:9] or original[3] != virtual_call(stock, cleanup).disk:
        raise ValueError("Unexpected stock trailer hook operands")
    variable = field(result, counter, 1, 15)
    restore_counter = op(0x0F, variable, op(0x00, variable), op(0x1D, raw(pack("i", 0))))
    replacements = (restore_counter.disk, original[1], original[2], virtual_call(result, cleanup).disk)
    shift = find_ubergraph(result, LEVEL_GRAPH, 1, 0x5729) - LEVEL_SCRIPT
    for (start, end), replacement in zip(LEVEL_HOOKS, replacements):
        if len(replacement) != end - start:
            raise ValueError("Unexpected stock trailer hook size")
        result.exports[start + shift:end + shift] = replacement


def restore_test_binding(stock, result):
    key, number, ctrl, target = test_binding(stock)
    if number != 0:
        raise ValueError("Unexpected stock trailer key name")
    binding, entry = hero_hooks(result)
    result.append_names([key])
    result.exports[binding:binding + 8] = result.fname(key)
    result.exports[binding + 66] = ctrl
    struct.pack_into("<i", result.exports, entry, target)


def build_trailer_carryover(assets, sierra=None, *, carryover=True, hotkey=True):
    overrides = read_patch_assets(sierra, TRAILER_SOURCE_HASHES, require_all=False) if sierra else {}
    patches = {}
    for stem, enabled, signature, patch, restore in (
        (LEVEL, carryover, level_hooks, patch_level, restore_level_hooks),
        (HERO, hotkey, test_binding, patch_hotkey, restore_test_binding),
    ):
        header, exports = stem + ".uasset", stem + ".uexp"
        if not enabled and header not in overrides and exports not in overrides:
            continue
        stock = CookedBlueprint(assets[header], assets[exports])
        before = signature(stock)
        if header not in overrides and exports not in overrides:
            result = stock
            patch(result)
        elif header in overrides and exports in overrides:
            result = CookedBlueprint(overrides[header], overrides[exports])
            installed = signature(result)
            if installed == before:
                if not enabled:
                    continue
                patch(result)
            else:
                expected = CookedBlueprint(assets[header], assets[exports])
                patch(expected)
                if installed != signature(expected):
                    raise ValueError(f"SIERRA has an incompatible trailer hook in {stem.rsplit('/', 1)[-1]}")
                if not enabled:
                    restore(stock, result)
        else:
            raise ValueError(f"SIERRA is missing half of the Blueprint package {stem}")
        patches[header], patches[exports] = result.header, result.exports
    return patches
