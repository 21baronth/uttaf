"""Vehicle-specific forward gear torque from launch to road speed."""

from dataclasses import dataclass

from BlueprintKit import FALSE, SELF, Graph, import_native, integer, scalar, string
from PakKit import EXPORT_RECORD_SIZE, CookedBlueprint, field, jump, op, pack, peek, raw, virtual_call
from ReverseStart import ASSET, AXIS_CONTINUE, BASE, GRAPH, STOCK_SCRIPT


CM_PER_SECOND_PER_MPH = 44.704


@dataclass(frozen=True)
class TorqueProfile:
    setting: str
    label: str
    asset: str
    launch: float
    full_mph: int

    @property
    def class_path(self):
        return f"{self.asset}.{self.asset.rsplit('/', 1)[-1]}_C"


# Light cars get a longer ramp. Utility trucks retain more torque near rest
# for loaded starts and climbs. These are initial gameplay tuning values.
STOCK_PROFILES = (
    TorqueProfile("badger_launch_torque", "Badger", "/Game/_CARS/Pickup/CAR_Pickup", 0.65, 42),
    TorqueProfile("buffalo_launch_torque", "Buffalo", "/Game/_CARS/Farmer/CAR_Farmer", 0.78, 35),
    TorqueProfile("rhino_launch_torque", "Rhino", "/Game/_CARS/Wrangel/CAR_Wrangel", 0.82, 30),
    TorqueProfile("cobra_launch_torque", "C0-BR4", "/Game/_CARS/Cobra/CAR_Cobra", 0.35, 65),
    TorqueProfile("varan_launch_torque", "Varan", "/Game/_CARS/Varan/CAR_Varan", 0.58, 50),
    TorqueProfile("sparrow_launch_torque", "Sparrow", "/Game/_CARS/Sparrow/CAR_Sparrow", 0.55, 48),
    TorqueProfile("bear_launch_torque", "Bear", "/Game/_CARS/Bear/CAR_Bear", 0.88, 30),
    TorqueProfile("hamster_launch_torque", "Hamster", "/Game/_CARS/Hamster/CAR_Hamster", 0.74, 38),
)
SIERRA_PROFILES = (
    TorqueProfile("sierra98_launch_torque", "SIERRA ’98", "/Game/_CARS/Bear/CAR_Silv", 0.80, 38),
    TorqueProfile("sierra99_launch_torque", "SIERRA ’99", "/Game/_CARS/Bear/CAR_Sierra99", 0.76, 42),
)


def patch_vehicle_torque(car, profiles):
    record, size, start = car.export_entry(GRAPH)
    graph_ref = (record - car.export_offset) // EXPORT_RECORD_SIZE + 1
    record, _, _ = car.export_entry(ASSET + "_C")
    class_ref = (record - car.export_offset) // EXPORT_RECORD_SIZE + 1
    entry = op(0x4C, raw(pack("I", 0xC061))) + op(0x4E, op(0x00, field(car, "EntryPoint", graph_ref)))
    script = car.exports.find(entry.disk, start + 8, start + size)
    if script < 0:
        raise ValueError("Could not locate the vehicle torque hook")
    # Reproduce the stock push after tuning so the original throttle call and
    # pop work with either the stock or the Backward ignition entry path.
    resume = script + (109595 - STOCK_SCRIPT)
    stock_call = AXIS_CONTINUE + 5
    push = op(0x4C, raw(pack("I", 0xBA91)))
    axis = op(0x00, field(car, "K2Node_InputAxisEvent_AxisValue", graph_ref))
    expected = push + virtual_call(car, "SetThrottleAndBrakeInput", axis) + op(0x4D)
    if car.exports[resume:resume + len(expected.disk)] != expected.disk:
        raise ValueError("Unexpected stock throttle continuation")

    graph = Graph(car, ASSET, script, class_ref)
    import_native(car, graph.name, ["KismetStringLibrary"], [
        ("GetPathName", "KismetSystemLibrary"),
        ("EqualEqual_StrStr", "KismetStringLibrary"),
        ("GetVelocity", "Actor"),
        ("VSizeXY", "KismetMathLibrary"),
        ("Array_Set", "KismetArrayLibrary"),
    ])
    factor = "BaronTorqueScale"
    count, index = "BaronTorqueGearCount", "BaronTorqueGearIndex"
    source, live = "BaronTorqueEngineGear", "BaronTorqueDriveGear"
    vehicle_class, initial, full_speed = "BaronTorqueVehicleClass", "BaronTorqueInitial", "BaronTorqueFullSpeed"
    gear_ref = car.ref("VehicleGear")
    graph.declarations = [
        *(graph.declare(name, "FloatProperty", 4) for name in (factor, initial, full_speed)),
        graph.declare(vehicle_class, "StrProperty", 16),
        *(graph.declare(name, "IntProperty", 4) for name in (count, index)),
        *(graph.declare(name, "StructProperty", 32, suffix=pack("i", gear_ref)) for name in (source, live)),
    ]

    call, local = graph.call, graph.local
    engine = graph.member("Attached_Engine")
    engine_gears = peek(car, engine, field(car, "GearsSettings", car.ref("_ITEM_Engine_parent_C")))
    drive_gears = graph.member("Gears", car.ref("VehicleSystemBase"))
    graph.branch("drive", call("IsValid", engine))
    graph.emit(graph.assign(vehicle_class, call("GetPathName", call("GetObjectClass", SELF))))
    for profile in profiles:
        otherwise = profile.setting + "_next"
        graph.branch(otherwise, call("EqualEqual_StrStr", local(vehicle_class), string(profile.class_path)))
        graph.emit(graph.assign(initial, scalar(profile.launch)))
        graph.emit(graph.assign(full_speed, scalar(profile.full_mph * CM_PER_SECOND_PER_MPH)))
        graph.branch("scale")
        graph.label(otherwise)
    graph.branch("drive")

    graph.label("scale")
    graph.emit(graph.assign(count, graph.array_call("Array_Length", drive_gears)))
    graph.branch("drive", call("EqualEqual_IntInt", local(count), graph.array_call("Array_Length", engine_gears)))

    speed = call("VSizeXY", graph.on(SELF, "GetVelocity"))
    progress = call("FClamp", call("Divide_FloatFloat", speed, local(full_speed)), scalar(0), scalar(1))
    graph.emit(graph.assign(factor, call("Lerp", local(initial), scalar(1), progress)))
    graph.emit(graph.assign(index, integer(1)))  # Gear zero is reverse.
    graph.label("gear")
    graph.branch("drive", call("Less_IntInt", local(index), local(count)))
    graph.emit(graph.array_call("Array_Get", engine_gears, local(index), local(source)))
    graph.emit(graph.array_call("Array_Get", drive_gears, local(index), local(live)))
    for name in ("MaxTorque", "MinTorque"):
        torque = field(car, name, gear_ref)
        base = op(0x42, torque, local(source))
        # Read the engine's original torque each time. Only change the live
        # vehicle's torque fields, including when full torque is restored.
        graph.emit(op(0x0F, torque, op(0x42, torque, local(live)),
                      call("Multiply_FloatFloat", base, local(factor))))
    graph.emit(graph.array_call("Array_Set", drive_gears, local(index), local(live), FALSE))
    graph.emit(graph.assign(index, call("Add_IntInt", local(index), integer(1))))
    graph.branch("gear")

    graph.label("drive")
    graph.emit(push + jump(stock_call))
    car.exports[resume:resume + 5] = jump(graph.end).disk
    graph.finish()


def build_vehicle_torque(patches, profiles):
    header, exports = BASE + ".uasset", BASE + ".uexp"
    car = CookedBlueprint(patches[header], patches[exports])
    patch_vehicle_torque(car, profiles)
    return {header: car.header, exports: car.exports}
