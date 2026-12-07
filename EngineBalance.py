"""Sidegrade profiles for the stock UNDER the SAND engine Blueprints."""

import struct

from PakKit import CookedBlueprint, pack, tag_header, unpack


ENGINE_DIRECTORY = "UnderTheSandREDUX/Content/_ITEMS/Engine/"
ENGINE_PARENT = ENGINE_DIRECTORY + "_ITEM_Engine_parent"
STAT_FIELDS = (
    "EnginePower", "EngineAcceleration", "EngineEndurance",
    "EngineFuelConsumption", "EngineOilConsumption",
)

# Power, acceleration, endurance, fuel use, oil use, target MPH.
# The cooked display names map SATAMA_1, _3 and _4 to 300, 500 and 600.
PROFILES = {
    "VRUM421": (0.95, 0.85, 1.02, 0.80, 0.88, 110),
    "VRUM470": (1.04, 0.94, 1.07, 0.92, 0.80, 120),
    "VRUM550": (1.18, 0.87, 1.18, 1.08, 0.98, 115),
    "VRUM550M": (1.13, 1.10, 0.91, 1.02, 1.03, 135),
    "SATAMA_1": (1.23, 1.16, 0.81, 1.22, 1.16, 128),
    "SATAMA_3": (1.40, 1.01, 0.96, 1.33, 1.15, 140),
    "SATAMA_4": (1.47, 1.05, 0.79, 1.50, 1.32, 160),
}

HASHES = {
    "VRUM421": ("ec24221f4f1cbb8f5f6ac4b6949c990e55d537cf5ba18c2e84bcab2a052c5f04",
                "9ca5ef062cbfbc6c1db482a718e00cede1dca93345fb30001dbcf32388db3106"),
    "VRUM470": ("5321fd6c78ae48677039718308438edd5f1eb840a827bb42c9037d6fba7f6478",
                "0c54e38649d71b75a7e92b286c4c5959fbbd76c5b4f107e336e31036883da826"),
    "VRUM550": ("12dd799fab1cc56c48a8fffbccb532ef73e3b895837b57f5171df0230ea4c8ff",
                "f191bfc2ad9698d2a9a95fa722a8eb74899baae2c3b75de91583d800037d1950"),
    "VRUM550M": ("c2f46b0a4f94337928b3830642aae1aa8a06a82b95e255bc031f1bc5737f4444",
                 "b50d7cc39423dbe01bac78d0477ca6cd8650aaa0683bcb2abd85b2293a6f8687"),
    "SATAMA_1": ("654992b5ddb3b4e525359d0521822af2aa681ac3cffb3b6265254d7a3c3d8bec",
                 "ad07efa055cfe730933f230623541d343adc75574ed4cb3451b9a5a0e4562cfa"),
    "SATAMA_3": ("2bf3f793bc013e98dd62acecf0424bd7f259ac385eeb0c60ba25f4c7cc3d1ebc",
                 "9a27e3e4f0e658e625c35d994d7eb3d154b7813644f523c596348a60eda33ca4"),
    "SATAMA_4": ("2c0339be732dd4729552e776f772239289b7d26af3cfd48032ac3f1f6f6c4296",
                 "72322560eba18d04740f75126ae16b32bfdf6858eb7cf48f9704bfbd06bb3dab"),
}
ENGINE_SOURCE_HASHES = {
    ENGINE_DIRECTORY + "ITEM_Engine_" + model + ext: digest
    for model, pair in HASHES.items()
    for ext, digest in zip((".uasset", ".uexp"), pair)
}
ENGINE_SOURCE_HASHES.update({
    ENGINE_PARENT + ".uasset": "ccc4df61e334d0167a5d67cf6acd6f4417c5c2a2881df981d3a45d212eae435e",
    ENGINE_PARENT + ".uexp": "3bea324ba2ee03f0fbfcd5631f4913bc93b298b3824ef6a4ddff7a97f03e6baa",
})

GEAR_FIELDS = ("EndSpeed", "StartSpeed", "UpShift", "DownShift", "HighRPM", "LowRPM", "MaxTorque", "MinTorque")
SPEED_FIELDS = frozenset(("EndSpeed", "StartSpeed", "UpShift", "DownShift"))
FIRST_ENGINE_STAT = 57  # CDO offset after its serialized UberGraphFrame.
FLOAT_TAG_SIZE = 29


def gear_headers(package, count):
    gear_size = FLOAT_TAG_SIZE * len(GEAR_FIELDS) + 8  # FName(None) terminator.
    value_size = count * gear_size
    inner = tag_header(package, "GearsSettings", "StructProperty", value_size,
                       package.fname("VehicleGear") + bytes(16))
    outer = tag_header(package, "GearsSettings", "ArrayProperty", 4 + len(inner) + value_size,
                       package.fname("StructProperty"))
    return outer + pack("i", count) + inner


def read_stock_gears(parent):
    _, _, start = parent.export_entry("Default___ITEM_Engine_parent_C")
    start += FIRST_ENGINE_STAT
    count = 4  # The inherited array includes reverse and three forward gears.
    header = gear_headers(parent, count)
    if parent.exports[start:start + len(header)] != header:
        raise ValueError("Unexpected engine gear array in the stock parent")
    cursor = start + len(header)
    rows = []
    for _ in range(count):
        gear = {}
        for name in GEAR_FIELDS:
            expected = tag_header(parent, name, "FloatProperty", 4)
            value = cursor + len(expected)
            if parent.exports[cursor:value] != expected:
                raise ValueError(f"Unexpected stock gear field {name}")
            gear[name] = unpack("f", parent.exports, value)[0]
            cursor = value + 4
        if parent.exports[cursor:cursor + 8] != parent.fname("None"):
            raise ValueError("Missing stock gear terminator")
        cursor += 8
        rows.append(gear)
    return rows


def speed_factor(target_mph):
    # Calibrate the gear speed ranges between the two stock observations in
    # the comparison table: VRUM-421 at 110 MPH and SATAMA 600 at 160 MPH.
    return 0.95 + (target_mph - 110) * (1.47 - 0.95) / (160 - 110)


def gear_override(package, stock_gears, pre_scale):
    data = bytearray(gear_headers(package, len(stock_gears)))
    none = package.fname("None")
    for gear in stock_gears:
        for name, value in gear.items():
            data.extend(tag_header(package, name, "FloatProperty", 4))
            data.extend(pack("f", value * pre_scale if name in SPEED_FIELDS else value))
        data.extend(none)
    return data


def tune_engine(package, class_name, profile, stock_gears):
    name = f"Default__{class_name}_C"
    _, size, start = package.export_entry(name)
    defaults = package.exports[start:start + size]
    if defaults[-8:] != package.fname("None"):
        raise ValueError(f"Missing class defaults terminator in {class_name}")
    for index, (field, new_value) in enumerate(zip(STAT_FIELDS, profile)):
        tag = FIRST_ENGINE_STAT + index * FLOAT_TAG_SIZE
        header = tag_header(package, field, "FloatProperty", 4)
        value = tag + len(header)
        if defaults[tag:value] != header:
            raise ValueError(f"Unexpected {field} in {class_name}")
        struct.pack_into("<f", defaults, value, new_value)

    power, target_mph = profile[0], profile[-1]
    # BeginPlay multiplies gear speed ranges by EnginePower. Pre-scale just
    # the speed fields to decouple the gearing from the displayed power stat.
    # The stock graph still handles RPM, torque, and feedback as before.
    desired_factor = speed_factor(target_mph)
    if desired_factor != power:
        defaults[FIRST_ENGINE_STAT:FIRST_ENGINE_STAT] = gear_override(package, stock_gears, desired_factor / power)
    package.replace_export(name, defaults)


def build_engine_balance(assets, *, models=PROFILES):
    if not models:
        return {}
    parent = CookedBlueprint(assets[ENGINE_PARENT + ".uasset"], assets[ENGINE_PARENT + ".uexp"])
    stock_gears = read_stock_gears(parent)
    result = {}
    for model, profile in PROFILES.items():
        if model not in models:
            continue
        class_name = "ITEM_Engine_" + model
        path = ENGINE_DIRECTORY + class_name
        header, exports = path + ".uasset", path + ".uexp"
        package = CookedBlueprint(assets[header], assets[exports])
        tune_engine(package, class_name, profile, stock_gears)
        result[header], result[exports] = package.header, package.exports
    return result
