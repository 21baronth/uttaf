"""Installed battery loads, alternator charging, and the battery inspection readout."""

from BlueprintKit import FALSE, SELF, TRUE, Graph, import_native, integer, scalar, string
from PakKit import CookedBlueprint, context, copied, field, jump, op, pack, peek, raw, unpack, virtual_call
from LootBatteryCharge import BATTERY_PATH, CHARGE_STEPS
from ReverseStart import ASSET, BASE, GRAPH


HUD = "UnderTheSandREDUX/Content/_HUD/WBP_GameMain"
HUD_SOURCE_HASHES = {
    HUD + ".uasset": "015adc55d8ce955dc8279ab6cf79a4062ef9bae18ae1552f6829e666ddf73cd9",
    HUD + ".uexp": "35ae907d8dfdc0a89156e2f5378d100af1c2e4e0c5701164afef6b0dcdac7140",
}
AVS = "Engine/Plugins/Marketplace/VehicleSystemPlugin/Content/AVS_Vehicle"
LIGHT_LOADS = {"HeadlightOn": 1.75, "AdditionalLightOn": 2.0, "BlinklightsIsOn": 0.15}
FLAT_DISCHARGE = 0.25
CHARGE = "Charge"


def rpm_property(assets):
    """Resolve a serialized live RPM field on this build's AVS base class."""
    header, exports = (assets.get(AVS + ext) for ext in (".uasset", ".uexp"))
    if header is None or exports is None:
        return None
    avs = CookedBlueprint(header, exports)
    if "FloatProperty" not in avs.names:
        return None
    _, size, start = avs.export_entry("AVS_Vehicle_C")
    class_data = avs.exports[start:start + size]
    names = {name.replace(" ", "").replace("_", "").casefold(): name for name in avs.names}
    for candidate in ("currentenginerpm", "currentrpm", "enginerpm", "rpm", "simulatedrpm",
                      "calculatedrpm", "actualrpm", "effectiverpm", "activerpm", "enginerpmcurrent"):
        name = names.get(candidate)
        if name is None:
            continue
        signature = avs.fname("FloatProperty") + avs.fname(name)
        at = class_data.find(signature)
        if at >= 0 and unpack("ii", class_data, at + 20) == (1, 4):
            return name
    return None


def patch_vehicle_battery(car, rpm, *, discharge=True, alternator=True):
    _, size, start = car.export_entry(GRAPH)
    prefix = pack("BI", 0x4C, 0xC061) + op(0x4E, op(0x00, field(car, "EntryPoint", 3))).disk
    script = car.exports.find(prefix, start + 8, start + size)
    if script < 0:
        raise ValueError("Could not locate the battery update graph")
    graph = Graph(car, ASSET, script, 124)
    import_native(car, graph.name, ["LightComponentBase", "RectLightComponent"],
                  [("GetGameTimeInSeconds", "KismetSystemLibrary")])
    car.append_names(["CeilLamp", "Intensity", "ChangeParameterCurrent"])
    if rpm:
        car.append_names([rpm])
    now, previous, elapsed = ("BaronBattery" + name for name in ("Time", "LastTime", "Elapsed"))
    rate, carry = "BaronBatteryRate", "BaronBatteryFraction"
    battery, last_battery = "BaronBatteryInstalled", "BaronBatteryLastInstalled"
    current, maximum, delta = "BaronBatteryCurrent", "BaronBatteryCapacity", "BaronBatteryDelta"
    is_zero, missing, running = "BaronBatteryEmpty", "BaronBatteryMissing", "BaronBatteryEngineRunning"
    lamps, fixture, lamp = "BaronBatteryLamps", "BaronBatteryFixture", "BaronBatteryLamp"
    graph.declarations = [
        *(graph.declare(name, "FloatProperty", 4) for name in (now, previous, elapsed, rate, carry)),
        *(graph.declare(name, "IntProperty", 4) for name in (current, maximum, delta)),
        *(graph.declare_bool(name) for name in (is_zero, missing, running)),
        *(graph.declare(name, "ObjectProperty", 8, suffix=pack("i", car.ref(kind))) for name, kind in (
            (battery, "__ITEM_Parent_C"), (last_battery, "__ITEM_Parent_C"),
            (fixture, "ActorComponent"), (lamp, "ActorComponent"),
        )),
        graph.declare(lamps, "ArrayProperty", 16, 0x80000,
                      graph.declare(lamps, "ObjectProperty", 8, suffix=pack("i", car.ref("ActorComponent")))),
    ]

    # The stock one-second timer reaches this entry even with the engine off.
    stock_timer = 0x6A1B
    graph.labels["stock_timer"] = stock_timer
    update = graph.label("battery_tick")
    b, local = graph.call, graph.local
    graph.emit(graph.assign(now, b("GetGameTimeInSeconds", SELF)))
    graph.emit(graph.assign(elapsed, b("Subtract_FloatFloat", local(now), local(previous))))
    graph.emit(graph.assign(previous, local(now)))
    graph.emit(op(0x5F, local(battery), op(0x2A)))
    graph.emit(virtual_call(car, "FindAttachedCarComponent", graph.object("_ITEM_Accum_parent_C"),
                            op(0x21, raw(car.fname("socAccum"), 12)), local(battery)))
    graph.branch("battery_changed", b("EqualEqual_ObjectObject", local(battery), local(last_battery)))
    graph.branch("stock_timer", b("IsValid", local(battery)))
    graph.branch("stock_timer", b("Greater_FloatFloat", local(elapsed), scalar(0)))
    graph.emit(context(car, local(battery), virtual_call(
        car, "GetParameterCurrent", string(CHARGE), local(current), local(is_zero), local(maximum), local(missing),
    )))
    graph.branch("stock_timer", b("Less_IntInt", integer(0), local(maximum)))

    graph.emit(graph.assign(rate, scalar(-FLAT_DISCHARGE if discharge else 0)))
    if discharge:
        light_loads = [(graph.member(name), load) for name, load in LIGHT_LOADS.items()]
        light_loads += [(b("Greater_FloatFloat", graph.member("TempBrakeInput"), scalar(0)), 0.10),
                        (local("K2Node_CustomEvent_IsBackdrive"), 0.10)]
        for condition, load in light_loads:
            draw = b("SelectFloat", scalar(load), scalar(0), condition)
            graph.emit(graph.assign(rate, b("Subtract_FloatFloat", local(rate), draw)))

        # The game tags its factory lamp child component CeilLamp. Read its actual
        # emitted light, which covers both the manual button and door operation.
        tag = op(0x21, raw(car.fname("CeilLamp"), 12))
        fixtures = graph.on(SELF, "GetComponentsByTag", graph.object("ChildActorComponent"), tag,
                            result=graph.local_field(lamps))
        graph.emit(graph.assign(lamps, fixtures))
        graph.branch("alternator", b("Less_IntInt", integer(0), graph.array_call("Array_Length", local(lamps))))
        graph.emit(graph.array_call("Array_Get", local(lamps), integer(0), local(fixture)))
        child = peek(car, local(fixture), field(car, "ChildActor", car.ref("ChildActorComponent")))
        rect = graph.on(child, "GetComponentByClass", graph.object("RectLightComponent"), result=graph.local_field(lamp))
        graph.emit(op(0x5F, local(lamp), rect))
        graph.branch("alternator", b("IsValid", local(lamp)))
        intensity = peek(car, local(lamp), field(car, "Intensity", car.ref("LightComponentBase")))
        graph.branch("alternator", b("Greater_FloatFloat", intensity, scalar(0)))
        graph.emit(graph.assign(rate, b("Subtract_FloatFloat", local(rate), scalar(0.25))))

    graph.label("alternator")
    if alternator:
        graph.emit(virtual_call(car, "GetEngineRunning", local(running)))
        graph.branch("accumulate", local(running))
        output = scalar(1)
        if rpm:
            # 1 at idle, 2 at 1500 RPM, 4 at 2500 RPM, and a cap of 5 at 3000 RPM.
            revs = graph.member(rpm, car.ref("AVS_Vehicle_C"))
            output = b("FClamp", b("Divide_FloatFloat", b("Subtract_FloatFloat", revs, scalar(500)), scalar(500)),
                       scalar(1), scalar(5))
        graph.emit(graph.assign(rate, b("Add_FloatFloat", local(rate), output)))

    graph.label("accumulate")
    # Rates are percentage points per minute. Preserve sub-unit changes and
    # drop surplus at either boundary so it cannot be banked for later.
    per_tick = b("Multiply_FloatFloat", local(rate), b("Multiply_FloatFloat", local(elapsed),
                 b("Divide_FloatFloat", b("Conv_IntToFloat", local(maximum)), scalar(6000))))
    graph.emit(graph.assign(carry, b("Add_FloatFloat", local(carry), per_tick)))
    graph.branch("check_full", b("LessEqual_IntInt", local(current), integer(0)))
    graph.branch("check_full", b("Less_FloatFloat", local(carry), scalar(0)))
    graph.branch("reset_fraction")
    graph.label("check_full")
    graph.branch("apply_charge", b("LessEqual_IntInt", local(maximum), local(current)))
    graph.branch("apply_charge", b("Greater_FloatFloat", local(carry), scalar(0)))
    graph.branch("reset_fraction")
    graph.label("apply_charge")
    graph.emit(graph.assign(delta, b("FTrunc", local(carry))))
    graph.branch("stock_timer", b("NotEqual_IntInt", local(delta), integer(0)))
    graph.emit(graph.assign(carry, b("Subtract_FloatFloat", local(carry), b("Conv_IntToFloat", local(delta)))))
    graph.emit(context(car, local(battery), virtual_call(car, "ChangeParameterCurrent", string(CHARGE), local(delta))))
    # Refresh the existing light gates as a battery runs empty.
    graph.branch("stock_timer", b("LessEqual_IntInt", b("Add_IntInt", local(current), local(delta)), integer(0)))
    graph.emit(virtual_call(car, "UpdateHeadlight"))
    graph.emit(virtual_call(car, "UpdateBrakeLight"))
    graph.emit(virtual_call(car, "SetAdditionalLight", FALSE))
    graph.emit(virtual_call(car, "SetBackdriveLighting", FALSE))
    graph.branch("stock_timer", graph.member("BlinklightsIsOn"))
    graph.emit(virtual_call(car, "SwitchBlinkLights"))
    graph.branch("stock_timer")

    graph.label("battery_changed")
    graph.emit(op(0x5F, local(last_battery), local(battery)))
    graph.label("reset_fraction")
    graph.emit(graph.assign(carry, scalar(0)))
    graph.branch("stock_timer")

    _, _, wrapper = car.export_entry("timerDriving")
    graph.redirect(wrapper + 37, stock_timer, update, token=0x1D)
    graph.finish()


def patch_battery_hud(hud):
    graph = Graph(hud, "WBP_GameMain", 6939, 20)
    import_native(hud, graph.name, [], [
        ("GetPathName", "KismetSystemLibrary"), ("StartsWith", "KismetStringLibrary"),
        ("Left", "KismetStringLibrary"), ("FindSubstring", "KismetStringLibrary"),
        ("Concat_StrStr", "KismetStringLibrary"), ("Conv_IntToString", "KismetStringLibrary"),
        ("Conv_IntToFloat", "KismetMathLibrary"), ("FTrunc", "KismetMathLibrary"),
        ("Multiply_FloatFloat", "KismetMathLibrary"), ("Add_FloatFloat", "KismetMathLibrary"),
        ("Add_IntInt", "KismetMathLibrary"), ("Clamp", "KismetMathLibrary"),
        ("Less_IntInt", "KismetMathLibrary"), ("LessEqual_IntInt", "KismetMathLibrary"),
        ("IsValid", "KismetSystemLibrary"),
    ])
    hud.append_names(["GetParameterCurrent"])
    current, maximum, step, colon = ("BaronTooltip" + name for name in ("Charge", "Max", "Step", "Delimiter"))
    empty, missing = "BaronTooltipEmpty", "BaronTooltipMissing"
    line = "BaronTooltipLine"
    graph.declarations = [
        *(graph.declare(name, "IntProperty", 4) for name in (current, maximum, step, colon)),
        graph.declare_bool(empty), graph.declare_bool(missing), graph.declare(line, "StrProperty", 16),
    ]

    # These stock calls format both the targeted item and its in-hand stats.
    # For the Thor battery, keep the localized prefix and replace the charge
    # fraction after the final colon in its Durability | Charge stat line.
    sites = ((10570, 10634, 0x95F, 0x997), (11074, 11138, 0xAD7, 0xB0F),
             (11578, 11642, 0xC4F, 0xC87), (14194, 14258, 0x12E7, 0x131F),
             (17001, 17081, 0x1AA2, 0x1AE2), (17187, 17267, 0x1B34, 0x1B74))
    b, local = graph.call, graph.local
    for index, (start, end, entry, resume) in enumerate(sites):
        on_ground = index >= 4
        item = local("K2Node_CustomEvent_ItemRef") if on_ground else op(0x00, field(hud, "CallFunc_Array_Get_Item", 1, 3))
        output = field(hud, "CallFunc_GetItemInfo_ParametersString_ParametersString", 1, 0 if on_ground else 2)
        original = copied(hud, start, end, resume - entry)
        if original.disk[0] != 0x19 or b"\x45" + hud.fname("GetItemInfo_ParametersString") not in original.disk:
            raise ValueError("Unexpected stock item tooltip call")
        hook = graph.label(f"charge_tooltip_{index}")
        done = f"tooltip_done_{index}"
        full = f"tooltip_full_{index}"
        write = f"tooltip_write_{index}"
        graph.labels[done] = resume
        graph.emit(original)
        graph.branch(done, b("IsValid", item))
        class_path = b("GetPathName", b("GetObjectClass", item))
        graph.branch(done, b("StartsWith", class_path, string(BATTERY_PATH), op(0x24, raw(b"\x01"))))
        graph.emit(context(hud, item, virtual_call(hud, "GetParameterCurrent", string(CHARGE),
                                                  local(current), local(empty), local(maximum), local(missing))))
        graph.branch(done, b("Less_IntInt", integer(0), local(maximum)))
        graph.emit(graph.assign(line, b("Conv_TextToString", op(0x00, output))))
        graph.emit(graph.assign(colon, b("FindSubstring", local(line), string(":"), TRUE, TRUE, integer(-1))))
        graph.branch(done, b("Less_IntInt", integer(0), local(colon)))
        graph.emit(graph.assign(step, integer(0)))
        graph.branch(write, b("Less_IntInt", integer(0), local(current)))
        graph.branch(full, b("Less_IntInt", local(current), local(maximum)))
        ratio = b("Divide_FloatFloat", b("Conv_IntToFloat", local(current)), b("Conv_IntToFloat", local(maximum)))
        rounded = b("FTrunc", b("Add_FloatFloat", b("Multiply_FloatFloat", ratio, scalar(CHARGE_STEPS)), scalar(0.5)))
        graph.emit(graph.assign(step, b("Clamp", rounded, integer(1), integer(CHARGE_STEPS - 1))))
        graph.branch(write)
        graph.label(full)
        graph.emit(graph.assign(step, integer(CHARGE_STEPS)))
        graph.label(write)
        prefix = b("Left", local(line), b("Add_IntInt", local(colon), integer(1)))
        value = b("Concat_StrStr", string(" "), b("Conv_IntToString", local(step)))
        suffix = b("Concat_StrStr", value, string(f"/{CHARGE_STEPS}"))
        display = b("Conv_StringToText", b("Concat_StrStr", prefix, suffix))
        graph.emit(op(0x0F, output, op(0x00, output), display))
        graph.branch(done)

        # Keep the surrounding Blueprint VM addresses at their original offsets.
        filler = local(step)
        slots = (len(original.disk) - original.vm) // (len(filler.disk) - filler.vm)
        replacement = jump(hook)
        for _ in range(slots):
            replacement += filler
        replacement += raw(bytes([0x0B]) * (original.vm - replacement.vm))
        if (len(replacement.disk), replacement.vm) != (end - start, resume - entry):
            raise ValueError("Could not preserve item tooltip bytecode layout")
        hud.exports[start:end] = replacement.disk
    graph.finish()


def build_battery_hud(assets):
    header, exports = HUD_SOURCE_HASHES
    hud = CookedBlueprint(assets[header], assets[exports])
    patch_battery_hud(hud)
    return {header: hud.header, exports: hud.exports}


def build_vehicle_battery(patches, rpm, *, discharge=True, alternator=True):
    header, exports = BASE + ".uasset", BASE + ".uexp"
    vehicle = CookedBlueprint(patches[header], patches[exports])
    patch_vehicle_battery(vehicle, rpm, discharge=discharge, alternator=alternator)
    return {header: vehicle.header, exports: vehicle.exports}
