"""Handle the flashlight toggle and the on-foot test spawn."""
import struct

from BlueprintKit import Graph, SELF, import_native, integer, scalar
from PakKit import context, jump, op, pack, raw, virtual_call
from TirePatchingKit import class_ref, find_graph_script, find_receive_tick_entry


NULL=op(0x2A)
BLUEPRINT_CLASS="/Game/_ITEMS/Flare/ITEM_Flashlight.ITEM_Flashlight_C"
ACTIVE_TAG = "Baron_ActiveFlashlight"
ACTIVE_LIGHT_FUNCTIONS = (
    ("GetAllActorsWithTag", "GameplayStatics"),
    ("Array_Get", "KismetArrayLibrary"),
    ("Array_Length", "KismetArrayLibrary"),
    ("Less_IntInt", "KismetMathLibrary"),
    ("Add_IntInt", "KismetMathLibrary"),
    ("IsValid", "KismetSystemLibrary"),
)


def visit_active_lights(graph, action):
    """Visit only the hidden actors that represent consumed flashlights."""
    package = graph.package
    array, count, index, actor = (
        "ActiveFlashlights", "FlashlightCount", "FlashlightIndex", "CurrentFlashlight",
    )
    package.append_names([ACTIVE_TAG, array, count, index, actor])
    actor_type = pack("i", package.ref("Actor"))
    # Match the stock reference-array local and its nested object property.
    inner = graph.declare(array, "ObjectProperty", 8, suffix=actor_type)
    graph.declarations.extend((
        graph.declare(array, "ArrayProperty", 16, flags=0x08000000, suffix=inner),
        graph.declare(count, "IntProperty", 4),
        graph.declare(index, "IntProperty", 4),
        graph.declare(actor, "ObjectProperty", 8, suffix=actor_type),
    ))
    items, size, cursor, current = (graph.local(name) for name in (array, count, index, actor))
    tag = op(0x21, raw(package.fname(ACTIVE_TAG), 12))
    graph.emit(op(0x31, items, op(0x32)))
    graph.emit(graph.call("GetAllActorsWithTag", SELF, tag, items))
    graph.emit(graph.assign(count, graph.array_call("Array_Length", items, result=graph.local_field(count))))
    graph.emit(graph.assign(index, integer(0)))
    graph.label("active_lights_loop")
    graph.branch("active_lights_done", graph.call("Less_IntInt", cursor, size))
    graph.emit(graph.array_call("Array_Get", items, cursor, current))
    graph.branch("next_active_light", graph.call("IsValid", current))
    graph.emit(action(current))
    graph.label("next_active_light")
    graph.emit(graph.assign(index, graph.call("Add_IntInt", cursor, integer(1))))
    graph.branch("active_lights_loop")
    graph.label("active_lights_done")


def input_key(package, name):
    structure = raw(pack("i", package.ref("Key")), 8)
    return op(0x2f, structure, raw(pack("i", 32)), op(0x21, raw(package.fname(name), 12)), op(0x30))


def patch_toggle(package):
    script_at = find_graph_script(package, "ExecuteUbergraph_CONT_Hero")
    controller = Graph(package, "CONT_Hero", script_at, class_ref(package, "CONT_Hero_C"))
    tick_argument, original_tick_entry = find_receive_tick_entry(package, controller.graph_ref)
    import_native(package, controller.name, [], [
        ("WasInputKeyJustPressed", "PlayerController"), *ACTIVE_LIGHT_FUNCTIONS,
    ], defaults=["KismetArrayLibrary"])
    package.append_names(["L", "StartProcess"])
    controller.branch("continue", controller.on(SELF, "WasInputKeyJustPressed", input_key(package, "L")))
    visit_active_lights(controller, lambda actor: context(package, actor, virtual_call(package, "StartProcess")))
    controller.label("continue")
    controller.emit(jump(original_tick_entry))
    struct.pack_into("<i", package.exports, tick_argument, controller.end)
    controller.finish()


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
    controller_name, item_name, transform_name = "FlashlightController", "FlashlightActor", "FlashlightTransform"
    package.append_names([controller_name, item_name, transform_name, "T", "LeftControl", "RightControl"])
    pc, item, transform = (hero.local(name) for name in (controller_name, item_name, transform_name))

    def key(name):
        return input_key(package, name)

    is_pressed = hero.on(pc, "WasInputKeyJustPressed", key("T"))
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
    hero.branch("continue",valid)
    hero.branch("continue",owned)
    hero.branch("continue",is_pressed)
    hero.branch("continue",control)
    valid_item = hero.call("IsValid", item)
    hero.emit(assign + op(0x5F, item, spawn))
    hero.branch("continue", valid_item)
    hero.emit(op(0x5F, item, finish))
    hero.branch("continue", valid_item)
    hero.label("continue")
    hero.emit(jump(original_tick_entry))
    hero.declarations.extend((
        hero.declare(controller_name, "ObjectProperty", 8, suffix=pack("i", package.ref("PlayerController"))),
        hero.declare(item_name, "ObjectProperty", 8, suffix=pack("i", package.ref("Actor"))),
        hero.declare(transform_name, "StructProperty", 48, flags=2, suffix=pack("i", package.ref("Transform"))),
    ))
    struct.pack_into("<i", package.exports, tick_argument, hero.end)
    hero.finish()

