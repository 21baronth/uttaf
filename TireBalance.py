"""Per-wheel Road and Offroad profiles for the stock tire items."""
import struct
from math import isfinite

from BlueprintKit import CORE, FALSE, SELF, Graph, import_native, integer, string
from PakKit import CookedBlueprint, context, copied, field, jump, op, pack, peek, raw, tag_header, unpack, virtual_call
from VehicleHandling import property_list


TIRE = "UnderTheSandREDUX/Content/_ITEMS/Wheels/_ITEM_WheelTire_Parent"
MATERIAL_DIRECTORY = "Engine/Plugins/Marketplace/VehicleSystemPlugin/Content/VehicleAssets/PhysMat"
MATERIAL_MOUNT = "/VehicleSystemPlugin/VehicleAssets/PhysMat"
PHYSICS_CORE = "/Script/PhysicsCore"
STOCK_MATERIAL = f"{MATERIAL_DIRECTORY}/Tire"
TIRE_SOURCE_HASHES = {
    TIRE + ".uasset": "e85ab93575619fb725594b427c755e04770f5fab87eb1b3cdd5c62f8837f3b02",
    TIRE + ".uexp": "a7767ef8cc40ecee90f206e5826e7b7dedc5149a55cd41d3ec443ab32cd3782d",
    # The installer reads this template from the player's base PAK and checks
    # its export type and tagged layout before cloning it.
    STOCK_MATERIAL + ".uasset": None,
    STOCK_MATERIAL + ".uexp": None,
}

# The stock car uses default-surface wheel effects for pavement, SurfaceType1
# for the dirt effects and InSand audio, and SurfaceType2 for the ice effects.
ROAD_SURFACE = 0
LOOSE_SURFACE = 1

# Values are stock tire friction and stock wear percentages, independently.
PROFILES = {
    "ITEM_WheelTire_1_C": {ROAD_SURFACE: ("RoadPavement", 108, 90), LOOSE_SURFACE: ("RoadLoose", 88, 115)},
    "ITEM_WheelTire_2_C": {ROAD_SURFACE: ("OffroadPavement", 95, 110), LOOSE_SURFACE: ("OffroadLoose", 110, 90)},
}


def material_name(label):
    return "BaronTire_" + label


def stock_material(assets):
    package = CookedBlueprint(assets[STOCK_MATERIAL + ".uasset"], assets[STOCK_MATERIAL + ".uexp"])
    if package.export_count != 1 or package.exports[-4:] != package.header[:4]:
        raise ValueError("Unexpected stock Tire material package")
    at, size, start = package.export_entry("Tire")
    if (unpack("i", package.header, at)[0] != package.ref("PhysicalMaterial")
            or unpack("i", package.header, at + 12)[0] != 0
            or unpack("i", package.header, at + 20)[0] != 0
            or start != 0 or size != len(package.exports) - 4):
        raise ValueError("Unexpected stock Tire material export")
    return package


def tune_material(assets, label, friction):
    package = stock_material(assets)
    name = material_name(label)
    package.append_names([name, "Friction", "FloatProperty"])
    record, size, start = package.export_entry("Tire")
    data = package.exports[start:start + size]
    fields, terminator = property_list(package, data)
    for key in ("Friction", "StaticFriction"):
        prop = fields.get(key)
        if prop is None:
            continue
        if prop.kind != "FloatProperty" or prop.end - prop.value != 4:
            raise ValueError(f"Unexpected stock Tire {key}")
        value = unpack("f", data, prop.value)[0]
        if not isfinite(value) or value < 0:
            raise ValueError(f"Invalid stock Tire {key}")
        struct.pack_into("<f", data, prop.value, value * friction / 100)
    if "Friction" not in fields:
        # Unreal 4.27 omits native defaults from tagged exports.
        tag = tag_header(package, "Friction", "FloatProperty", 4)
        data[terminator:terminator] = tag + pack("f", 0.7 * friction / 100)
    package.replace_export("Tire", data)
    struct.pack_into("<i", package.header, record + 16, package.names.index(name))
    return {
        f"{MATERIAL_DIRECTORY}/{name}.uasset": package.header,
        f"{MATERIAL_DIRECTORY}/{name}.uexp": package.exports,
    }


def patch_tire_timer(package, friction=PROFILES, wear=PROFILES):
    graph = Graph(package, "_ITEM_WheelTire_Parent", 1699, 19)
    materials = ["Tire", *(material_name(profile[0]) for tire, surfaces in PROFILES.items()
                           if tire in friction for profile in surfaces.values())]
    imports = [(CORE, "Package", PHYSICS_CORE, None), (CORE, "Class", "PhysicalMaterial", PHYSICS_CORE)]
    for material in materials:
        path = f"{MATERIAL_MOUNT}/{material}"
        imports.extend([(CORE, "Package", path, None), (PHYSICS_CORE, "PhysicalMaterial", material, path)])
    methods = {
        "KismetSystemLibrary": ("GetObjectName",),
        "GameplayStatics": ("GetObjectClass", "GetSurfaceType"),
        "KismetStringLibrary": ("EqualEqual_StrStr",),
        "KismetMathLibrary": ("EqualEqual_ByteByte", "EqualEqual_ObjectObject", "Not_PreBool",
                              "Multiply_IntInt", "Add_IntInt", "Divide_IntInt", "Subtract_IntInt",
                              "NotEqual_IntInt"),
        "PrimitiveComponent": ("SetPhysMaterialOverride",),
    }
    import_native(package, graph.name, ["KismetStringLibrary", "PrimitiveComponent"],
                  [(function, owner) for owner, functions in methods.items() for function in functions],
                  struct_types=["HitResult"], assets=imports)
    package.append_names(["MyTire", "JammedInCar", "GetLastTouch", "GetIsTouching", "GetWheelMesh"])

    hit = "BaronTireContact"
    wheel = "BaronMountedWheel"
    touching = "BaronWheelTouching"
    mesh = "BaronWheelMesh"
    material = "BaronWheelMaterial"
    tire_class = "BaronTireClass"
    percent = "BaronTireWearPercent"
    carry = "BaronTireWearRemainder"
    total = "BaronTireWearTotal"
    graph.declarations = [
        graph.declare(hit, "StructProperty", 144, suffix=pack("i", package.ref("HitResult"))),
        graph.declare(wheel, "ObjectProperty", 8, suffix=pack("i", package.ref("Vehicle_Wheel_C"))),
        graph.declare_bool(touching),
        graph.declare(mesh, "ObjectProperty", 8, suffix=pack("i", package.ref("PrimitiveComponent"))),
        graph.declare(material, "ObjectProperty", 8, suffix=pack("i", package.ref("PhysicalMaterial"))),
        graph.declare(tire_class, "StrProperty", 16),
        *(graph.declare(name, "IntProperty", 4) for name in (percent, carry, total)),
    ]
    # Preserve the vanilla setup, wheel/vehicle checks, and return addresses.
    start = graph.label("timer")
    graph.labels.update(stock_wear=0x44E, done=0x668)
    graph.emit(copied(package, 2820, 3085, 0x44E - 0x3A1))
    selected = [tire for tire in PROFILES if tire in friction or tire in wear]
    read_class = graph.assign(tire_class, graph.call("GetObjectName", graph.call("GetObjectClass", SELF)))
    if len(selected) == 1:
        graph.emit(read_class)
        graph.branch("stock_wear", graph.call("EqualEqual_StrStr", graph.local(tire_class), string(selected[0])))
    rim = graph.member("MyWheelBody")
    rim_class = package.ref("_ITEM_WheelBody_Parent_C")
    current_tire = peek(package, rim, field(package, "MyTire", rim_class))
    graph.branch("done", graph.call("EqualEqual_ObjectObject", current_tire, SELF))
    jammed = peek(package, rim, field(package, "JammedInCar", rim_class))
    graph.branch("stock_wear", graph.call("Not_PreBool", jammed))

    if len(selected) != 1:
        graph.emit(read_class)
    # The selected stock tire owns this wheel. The last contact and its surface
    # are the same data the stock wheel uses for skids and driving audio.
    wheel_ref = peek(package, rim, field(package, "MyWheelReference", rim_class))
    graph.emit(op(0x5f, graph.local(wheel), wheel_ref))
    graph.emit(op(0x14, graph.local(touching), FALSE))
    graph.emit(wheel_output(graph, wheel, "GetIsTouching", touching))
    graph.branch("stock_wear", graph.local(touching))
    graph.emit(wheel_output(graph, wheel, "GetLastTouch", hit))
    surface = graph.call("GetSurfaceType", graph.local(hit))
    for stock_class, surfaces in PROFILES.items():
        use_friction = stock_class in friction
        use_wear = stock_class in wear
        if not (use_friction or use_wear):
            continue
        apply = "apply" if use_friction else "wear"
        next_class = stock_class + "_next"
        graph.branch(next_class, graph.call("EqualEqual_StrStr", graph.local(tire_class), string(stock_class)))
        for surface_id, (label, _, wear_percent) in surfaces.items():
            next_surface = label + "_next"
            is_surface = graph.call("EqualEqual_ByteByte", surface, op(0x24, raw(bytes([surface_id]))))
            graph.branch(next_surface, is_surface)
            if use_friction:
                graph.emit(op(0x5f, graph.local(material), graph.object(material_name(label))))
            graph.emit(graph.assign(percent, integer(wear_percent if use_wear else 100)))
            graph.branch(apply)
            graph.label(next_surface)
        if use_friction:
            graph.emit(op(0x5f, graph.local(material), graph.object("Tire")))
        graph.emit(graph.assign(percent, integer(100)))
        graph.branch(apply)
        graph.label(next_class)
    graph.emit(jump(0x44E))

    graph.label("apply")
    graph.emit(wheel_output(graph, wheel, "GetWheelMesh", mesh))
    graph.branch("wear", graph.call("IsValid", graph.local(mesh)))
    graph.emit(graph.on(graph.local(mesh), "SetPhysMaterialOverride", graph.local(material)))

    graph.label("wear")
    graph.branch("stock_wear", graph.call("NotEqual_IntInt", graph.local(percent), integer(100)))
    graph.emit(copied(package, 3202, 3484, 0x561 - 0x49F))  # Stock speed gate and integer wear.
    # Carry fractional changes between checks so a small wear rate still
    # reflects the profile after the game's whole-unit durability update.
    loss = "CallFunc_FTrunc_ReturnValue"
    scaled = graph.call("Multiply_IntInt", graph.local(loss), graph.local(percent))
    graph.emit(graph.assign(total, graph.call("Add_IntInt", scaled, graph.local(carry))))
    graph.emit(graph.assign(loss, graph.call("Divide_IntInt", graph.local(total), integer(100))))
    applied = graph.call("Multiply_IntInt", graph.local(loss), integer(100))
    graph.emit(graph.assign(carry, graph.call("Subtract_IntInt", graph.local(total), applied)))
    graph.emit(jump(0x561))  # Stock durability update and puncture path.
    graph.redirect(4234, 1446, start, token=0x1D)
    graph.finish()


def wheel_output(graph, wheel, method, output):
    package = graph.package
    return context(package, graph.local(wheel), virtual_call(package, method, graph.local(output)))


def build_tire_balance(assets, *, friction=PROFILES, wear=PROFILES):
    if not (friction or wear):
        return {}
    package = CookedBlueprint(assets[TIRE + ".uasset"], assets[TIRE + ".uexp"])
    patch_tire_timer(package, friction, wear)
    patches = {TIRE + ".uasset": package.header, TIRE + ".uexp": package.exports}
    for tire, surfaces in PROFILES.items():
        if tire in friction:
            for label, coefficient, _ in surfaces.values():
                patches.update(tune_material(assets, label, coefficient))
    return patches
