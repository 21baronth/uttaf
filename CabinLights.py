"""Wire factory cabin lights to their vehicle's doors."""
from BlueprintKit import FALSE, SELF, TRUE, Graph, import_native, integer, scalar, string
from PakKit import CookedBlueprint, copied, field, jump, op, pack, peek, virtual_call


LAMP = "UnderTheSandREDUX/Content/_CARS/_Components/CeilLight/BP_CarCeilLamp"
DOOR = "UnderTheSandREDUX/Content/_ITEMS/Doors/_ITEM_CarDoor_parent"
CABIN_LIGHT_SOURCE_HASHES = {
    LAMP + ".uasset": "4f56e507bc9447f7f16c0a2b06e361b9cb36123373c0044156cbe64da5116e8a",
    LAMP + ".uexp": "c1fa3bfcac17b27cb7d0ab9e3f44e73e7077763b2b4e44c081c5783861c90e21",
    DOOR + ".uasset": "edbb71b2f7ab650b78ecaa6997763c24809dc219b25a40f71982e7254ad41884",
    DOOR + ".uexp": "5669c7e40f14180aea96eb2da1c47c780f1caa6b672b93d251564fc10ac93763",
}

def patch_lamp(package):
    graph = Graph(package, "BP_CarCeilLamp", 1103, 16)
    import_native(package, graph.name,
                  ["KismetArrayLibrary"],
                  [("GetAttachedActors", "Actor"), ("Array_Get", "KismetArrayLibrary"),
                   ("Array_Length", "KismetArrayLibrary"), ("Add_IntInt", "KismetMathLibrary"),
                   ("Less_IntInt", "KismetMathLibrary"), ("K2_SetTimer", "KismetSystemLibrary")],
                  struct_types=["TimerHandle"], defaults=["KismetArrayLibrary"])
    attached = "BaronCabinAttachedActors"
    attachment = "BaronCabinAttachment"
    door = "BaronCabinDoor"
    index = "BaronCabinIndex"
    length = "BaronCabinCount"
    lamp_on = "BaronCabinLampOn"
    timer = "BaronCabinTimer"
    array_inner = graph.declare(attached, "ObjectProperty", 8, suffix=pack("i", package.ref("Actor")))
    graph.declarations = [
        graph.declare(attached, "ArrayProperty", 16, 0x80000, array_inner),
        graph.declare(attachment, "ObjectProperty", 8, suffix=pack("i", package.ref("Actor"))),
        graph.declare(door, "ObjectProperty", 8, suffix=pack("i", package.ref("_ITEM_CarDoor_parent_C"))),
        graph.declare(index, "IntProperty", 4),
        graph.declare(length, "IntProperty", 4),
        graph.declare_bool(lamp_on),
        graph.declare(timer, "StructProperty", 8, suffix=pack("i", package.ref("TimerHandle"))),
    ]

    # UpdateLighting is shared by the stock manual switch, door notifications
    # and a timer that also covers detaching, reattaching and loading doors.
    update = graph.label("update")
    graph.branch("doors", graph.member("HandedSwitchedOn"))
    graph.branch("light_on")
    graph.label("doors")
    car = graph.member("MyCar")
    graph.branch("light_off", graph.call("IsValid", car))
    graph.emit(graph.on(car, "GetAttachedActors", graph.local(attached), TRUE))
    count = graph.array_call("Array_Length", graph.local(attached), result=graph.local_field(length))
    graph.emit(graph.assign(length, count))
    graph.emit(graph.assign(index, integer(0)))
    graph.label("check_door")
    graph.branch("light_off", graph.call("Less_IntInt", graph.local(index), graph.local(length)))
    graph.emit(graph.array_call("Array_Get", graph.local(attached), graph.local(index), graph.local(attachment)))
    graph.emit(op(0x5f, graph.local(door), graph.cast("_ITEM_CarDoor_parent_C", graph.local(attachment))))
    graph.branch("next_door", graph.call("IsValid", graph.local(door)))
    # Despite its name, the stock flag is true while the door is commanded
    # open (timeline Play). False is the closed state (timeline Reverse).
    door_open = field(package, "IsClosed", package.ref("_ITEM_CarDoor_parent_C"))
    graph.branch("next_door", peek(package, graph.local(door), door_open))
    graph.branch("light_on")
    graph.label("next_door")
    graph.emit(graph.assign(index, graph.call("Add_IntInt", graph.local(index), integer(1))))
    graph.branch("check_door")

    graph.label("light_on")
    graph.branch("apply_on", graph.local(lamp_on))
    graph.emit(jump(0x362))
    graph.label("apply_on")
    graph.emit(op(0x14, graph.local(lamp_on), TRUE))
    graph.emit(jump(0x17A))  # Stock glow and light intensity.
    graph.label("light_off")
    graph.labels["done"] = 0x362
    graph.branch("done", graph.local(lamp_on))
    graph.emit(op(0x14, graph.local(lamp_on), FALSE))
    graph.emit(jump(0x200))  # Stock glow and light intensity reset.

    on_begin = graph.label("begin")
    graph.emit(graph.assign(timer, graph.call("K2_SetTimer", SELF, string("UpdateLighting"),
                                             scalar(0.2), TRUE, scalar(0), scalar(0))))
    graph.emit(virtual_call(package, "UpdateLighting"))
    graph.emit(jump(0x362))
    graph.redirect(2434, 0x237, update, token=0x1D)
    graph.redirect(2166, 0x362, on_begin)
    graph.finish()


def patch_door(package):
    graph = Graph(package, "_ITEM_CarDoor_parent", 2895, 11)
    import_native(package, graph.name, [],
                  [("Array_Length", "KismetArrayLibrary"), ("Less_IntInt", "KismetMathLibrary")])
    graph.labels["done"] = 0xC57
    attachment = graph.member("AttachedInCar", package.ref("_ITEM_AttachedComp_parent_C"))
    update = graph.label("update")
    graph.branch("done", graph.call("IsValid", attachment))
    graph.emit(copied(package, 4597, 4689, 0x506 - 0x4BE))  # Find tagged ceiling fixtures.
    components = graph.local("CallFunc_GetComponentsByTag_ReturnValue")
    graph.branch("done", graph.call("Less_IntInt", integer(0), graph.array_call("Array_Length", components)))
    graph.emit(copied(package, 4689, 4752, 0x53D - 0x506))
    graph.emit(jump(0x5E7))  # Cast the child actor and call its existing UpdateLighting.

    on_toggle = graph.label("door_toggled")
    graph.emit(virtual_call(package, "UpdateCeilLamp"))
    graph.emit(jump(0xA))  # Continue into the original door sound and rotation.
    graph.redirect(7916, 0x493, update, token=0x1D)
    graph.redirect(4003, 0xA, on_toggle)
    graph.finish()


def build_cabin_lights(assets):
    lamp = CookedBlueprint(assets[LAMP + ".uasset"], assets[LAMP + ".uexp"])
    door = CookedBlueprint(assets[DOOR + ".uasset"], assets[DOOR + ".uexp"])
    patch_lamp(lamp)
    patch_door(door)
    return {
        LAMP + ".uasset": lamp.header, LAMP + ".uexp": lamp.exports,
        DOOR + ".uasset": door.header, DOOR + ".uexp": door.exports,
    }
