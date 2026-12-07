"""Roll the initial charge of batteries created by the world loot generator."""

from BlueprintKit import FALSE, SELF, TRUE, Graph, import_native, integer, string
from GarageWorkshop import ITEM
from PakKit import CookedBlueprint, jump, op, raw, virtual_call


BATTERY_PATH = "/Game/_ITEMS/Accum/"
CHARGE_STEPS = 14


def patch_loot_battery_charge(item):
    graph = Graph(item, "__ITEM_Parent", 13331, 66)
    import_native(item, graph.name, [], [
        ("GetPathName", "KismetSystemLibrary"),
        ("StartsWith", "KismetStringLibrary"),
        ("Subtract_IntInt", "KismetMathLibrary"),
    ])
    maximum = "BaronLootChargeMaximum"
    current = "BaronLootChargeCurrent"
    zero = "BaronLootChargeIsZero"
    missing = "BaronLootChargeMissing"
    assigned = "BaronLootChargeAssigned"
    roll = "BaronLootChargeRoll"
    step = "BaronLootChargeStep"
    quotient = "BaronLootChargeQuotient"
    remainder = "BaronLootChargeRemainder"
    charge = "BaronLootChargeValue"
    graph.declarations = [
        *(graph.declare(name, "IntProperty", 4)
          for name in (maximum, current, roll, step, quotient, remainder, charge)),
        *(graph.declare_bool(name) for name in (zero, missing, assigned)),
    ]

    # The non-starter GenerateRandomStats path pops this continuation after
    # randomizing stock parameters. Shop generation and save restoration have
    # their own entries and never use this continuation.
    continue_spawn = 0x1340
    graph.labels["continue_spawn"] = continue_spawn
    graph.redirect(19202, continue_spawn, graph.end, token=0x4C)
    graph.branch("check_battery", graph.local(assigned))
    graph.emit(jump(continue_spawn))

    graph.label("check_battery")
    class_path = graph.call("GetPathName", graph.call("GetObjectClass", SELF))
    ignore_case = op(0x24, raw(b"\x01"))
    graph.branch("continue_spawn", graph.call("StartsWith", class_path, string(BATTERY_PATH), ignore_case))
    parameter = string("Charge")
    graph.emit(virtual_call(item, "GetParameterCurrent", parameter, graph.local(current), graph.local(zero),
                            graph.local(maximum), graph.local(missing)))
    graph.branch("continue_spawn", graph.call("Less_IntInt", integer(0), graph.local(maximum)))
    graph.branch("roll_charge", graph.local(missing))
    graph.emit(jump(continue_spawn))

    graph.label("roll_charge")
    graph.emit(graph.assign(roll, graph.call("RandomIntegerInRange", integer(1), integer(100))))
    graph.branch("check_middle", graph.call("LessEqual_IntInt", graph.local(roll), integer(10)))
    graph.emit(graph.assign(step, graph.call("RandomIntegerInRange", integer(1), integer(3))))
    graph.branch("scale")
    graph.label("check_middle")
    graph.branch("high_charge", graph.call("LessEqual_IntInt", graph.local(roll), integer(75)))
    graph.emit(graph.assign(step, graph.call("RandomIntegerInRange", integer(4), integer(10))))
    graph.branch("scale")
    graph.label("high_charge")
    graph.emit(graph.assign(step, graph.call("RandomIntegerInRange", integer(11), integer(CHARGE_STEPS))))

    # Convert the chosen step to native units with integer rounding. Dividing
    # the capacity first avoids overflowing a Blueprint int on large capacities.
    graph.label("scale")
    steps = integer(CHARGE_STEPS)
    graph.emit(graph.assign(quotient, graph.call("Divide_IntInt", graph.local(maximum), steps)))
    base = graph.call("Multiply_IntInt", graph.local(quotient), steps)
    graph.emit(graph.assign(remainder, graph.call("Subtract_IntInt", graph.local(maximum), base)))
    fraction = graph.call("Multiply_IntInt", graph.local(remainder), graph.local(step))
    rounded = graph.call("Divide_IntInt", graph.call("Add_IntInt", fraction, integer(CHARGE_STEPS // 2)), steps)
    whole = graph.call("Multiply_IntInt", graph.local(quotient), graph.local(step))
    graph.emit(graph.assign(charge, graph.call("Add_IntInt", whole, rounded)))
    graph.branch("minimum_charge", graph.call("Less_IntInt", integer(0), graph.local(charge)))
    graph.branch("store_charge")
    graph.label("minimum_charge")
    graph.emit(graph.assign(charge, integer(1)))
    graph.label("store_charge")
    graph.emit(op(0x14, graph.local(assigned), TRUE))
    graph.emit(virtual_call(item, "SetParameterCurrent", parameter, graph.local(charge), FALSE, integer(0)))
    graph.emit(jump(continue_spawn))
    graph.finish()


def build_loot_battery_charge(patches):
    header, exports = ITEM + ".uasset", ITEM + ".uexp"
    item = CookedBlueprint(patches[header], patches[exports])
    patch_loot_battery_charge(item)
    return {header: item.header, exports: item.exports}
