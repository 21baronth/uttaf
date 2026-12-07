"""Chassis tuning for stock vehicles and the optional SIERRA pair."""

import struct
from dataclasses import dataclass
from math import isclose, isfinite

from PakKit import CookedBlueprint, pack, tag_header, unpack


CAR_DIRECTORY = "UnderTheSandREDUX/Content/_CARS"
RHINO_CHASSIS = f"{CAR_DIRECTORY}/Wrangel/CAR_Wrangel"
WHEEL_PARENT = "Engine/Plugins/Marketplace/VehicleSystemPlugin/Content/VehicleAssets/Components/Vehicle_Wheel"
STOCK_HASHES = {
    "Pickup": ("59766bcde16307dec1e65bc8388a60435b021f6f8d2b2831587810064f6f35e7",
               "c88aaea82a9e641c56f17372a8ce7f881a581ff9be782d9423dcb5d9339cb907"),
    "Farmer": ("f1f01978243478ed748923a0f271438a2b78858824dbfc8e0d1090bf410b4545",
               "27e0a8ae6cd7447334600d53eac833776ce801a59b88b11a49f7d9d136fc512e"),
    "Wrangel": ("aaffe66318c26dec8423dc2a0135b4cbf00b60e3471f4a602afa54c072fa2179",
                "b0a836137d53f379b397ff367be3a9c13cbbfd05e0aeee0bd47e3146478a5d95"),
    "Cobra": ("19950ec67642c3d12bbde726231d69ae8c7c123787d6ae1536257750a2e51297",
              "dfad57f9192d3d4ccf0446717bf6718296583cbadad6194b2df1265f088847d6"),
    "Varan": ("5d02718535b2cd8d8d99ff85e09dc324afcd4bc178ed58e4e48bb54efd9285c9",
              "3356031e709f68d185f42d4b3367167a41d3d7c01a1c89ea0c164cf8e9ca6884"),
    "Sparrow": ("da66b6abd1eb58ea23155cfb5b4dbd1bdbcfb41a248d0091ea629a6e24a32ea4",
                "207de7d66c97e8774715a3bdfb94a60dbbb2fca45c98393f1c5abbc758776cf4"),
    "Bear": ("55f8a5ca5fdc029fbc862027bd6ae94e8bc3c658bc32481b11c595a1c736b91e",
             "82a1c17c27a6f1a2eb81325421591436df7c334262d0e252e2200885db632b5a"),
    "Hamster": ("af96d51c4b508b60b54be95657a5c9bd0980099e3f4bfdbb3b47a3fad63e7476",
                "ba66f84498e93760448385904ba96947e292a67f4a43a975872242190c047b11"),
}
VEHICLE_SOURCE_HASHES = {
    f"{CAR_DIRECTORY}/{car}/CAR_{car}{ext}": digest
    for car, pair in STOCK_HASHES.items()
    for ext, digest in zip((".uasset", ".uexp"), pair)
}
VEHICLE_SOURCE_HASHES.update({
    WHEEL_PARENT + ".uasset": "519bb1e40ec062d20a8219f5c6448b9e738a7ea4de7ad89b0d0c9b14a96c6b3a",
    WHEEL_PARENT + ".uexp": "dba2dab690bdb0cb8d218caa006d4a65ba339b4653039a0667fea716ff1bafad",
})

# Speed, steering gain and cubic slope. The first segment matches the shared
# stock curve through speed 20; later knots limit steering on faster runs.
HAMSTER_STEERING_KEYS = (
    (0, 1.0, 0.0),
    (20, 0.954840003, -0.005383),
    (35, 0.64, -0.024),
    (50, 0.245, -0.017),
    (65, 0.105, -0.005),
    (85, 0.061, -0.0015),
    (105, 0.042, -0.00072),
    (130, 0.027, -0.00045),
    (160, 0.018, 0.0),
)

# Wheel settings are (source, target) and apply to both sides of an axle.
# Center-of-mass adjustments are (fore/aft, vertical) offsets in centimeters.
PROFILES = {
    "Pickup": {
        "all": {"ShockAbsorption": (2, 4)},
        "front": {"SpringStrength": (60, 76), "BrakePressure": (100, 94)},
        "rear": {"SpringStrength": (60, 72), "BrakePressure": (75, 73)},
        "center": (0, -4),
    },
    "Farmer": {
        "all": {"WheelTravel": (10, 12), "ShockAbsorption": (7, 8)},
        "front": {"SpringStrength": (150, 156), "BrakePressure": (50, 64)},
        "rear": {"SpringStrength": (150, 153), "BrakePressure": (10, 33)},
        "center": (-8, -6), "steering": (0.10, 0.14),
    },
    "Wrangel": {
        "all": {"WheelTravel": (12, 15)},
        "front": {"SpringStrength": (125, 124), "ShockAbsorption": (7, 9), "BrakePressure": (100, 92)},
        "rear": {"SpringStrength": (125, 115), "ShockAbsorption": (7, 8), "BrakePressure": (75, 68)},
        "center": (0, -8),
    },
    "Cobra": {
        "all": {"ShockAbsorption": (7, 9)},
        "front": {"SpringStrength": (100, 116), "BrakePressure": (100, 98)},
        "rear": {"SpringStrength": (100, 112), "BrakePressure": (75, 72)},
        "center": (0, -2),
    },
    "Varan": {
        "all": {"ShockAbsorption": (7, 9)},
        "front": {"SpringStrength": (200, 180), "BrakePressure": (100, 95)},
        "rear": {"SpringStrength": (200, 170), "BrakePressure": (75, 72)},
        "center": (0, -4),
    },
    "Sparrow": {
        "all": {"WheelTravel": (10, 9)},
        "front": {"SpringStrength": (150, 158), "ShockAbsorption": (7, 9), "BrakePressure": (100, 94)},
        "rear": {"SpringStrength": (150, 152), "ShockAbsorption": (7, 8), "BrakePressure": (75, 68)},
        "center": (-12, -7), "steering": (0.25, 0.20, "Default__CAR_Pickup_C_ExternalCurve"),
    },
    "Bear": {
        "all": {"ShockAbsorption": (5, 8)},
        "front": {"SpringStrength": (100, 150), "BrakePressure": (100, 95), "MaxSteeringAngle": (15, 18)},
        "rear": {"SpringStrength": (100, 140), "BrakePressure": (75, 73), "WheelTravel": (10, 11)},
        "center": (-12, -8),
    },
    "Hamster": {
        "front": {"SpringStrength": (150, 180), "ShockAbsorption": (7, 10),
                  "WheelTravel": (10, 11), "BrakePressure": (100, 88)},
        "rear": {"SpringStrength": (150, 165), "ShockAbsorption": (7, 11),
                 "WheelTravel": (10, 9), "BrakePressure": (75, 70)},
        "center": (-35, -13), "steering_keys": HAMSTER_STEERING_KEYS,
    },
}

SIERRA_CHASSIS = {
    "CAR_Silv": {
        "front": {"SpringStrength": (None, 145), "ShockAbsorption": (None, 8.5),
                  "WheelTravel": (None, 11), "BrakePressure": (None, 63)},
        "rear": {"SpringStrength": (None, 140), "ShockAbsorption": (None, 8.3),
                 "WheelTravel": (None, 12), "BrakePressure": (None, 28)},
        "center": (-5, -3),
    },
    "CAR_Sierra99": {
        "front": {"SpringStrength": (None, 149), "ShockAbsorption": (None, 8.5),
                  "WheelTravel": (None, 11), "BrakePressure": (None, 65)},
        "rear": {"SpringStrength": (None, 148), "ShockAbsorption": (None, 8.6),
                 "WheelTravel": (None, 11), "BrakePressure": (None, 31)},
        "center": (-7, -4),
    },
}
SIERRA_CAR_DIRECTORY = CAR_DIRECTORY + "/Bear"

TAG_INFO = {"StructProperty": 24, "BoolProperty": 1, "ByteProperty": 8, "EnumProperty": 8,
            "ArrayProperty": 8, "SetProperty": 8, "MapProperty": 16}
RICH_CURVE_KEY = struct.Struct("<BBB6f")


@dataclass(frozen=True)
class Property:
    kind: str
    subtype: str
    start: int
    value: int
    end: int
    boolean: bool = False


def name_at(package, data, offset):
    index, number = unpack("ii", data, offset)
    if not 0 <= index < len(package.names) or number < 0:
        raise ValueError("Invalid cooked property name")
    name = package.names[index]
    return f"{name}_{number - 1}" if number else name


def property_at(package, data, start, limit):
    name = name_at(package, data, start)
    if name == "None":
        return name, None
    kind = name_at(package, data, start + 8)
    size, index = unpack("ii", data, start + 16)
    info = start + 24
    guid = info + TAG_INFO.get(kind, 0)
    if not kind.endswith("Property") or min(size, index) < 0 or guid >= limit or data[guid] > 1:
        raise ValueError(f"Invalid cooked property {name}")
    value = guid + 1 + 16 * data[guid]
    if value + size > limit:
        raise ValueError(f"Truncated cooked property {name}")
    subtype = name_at(package, data, info) if kind in ("StructProperty", "ArrayProperty") else ""
    boolean = kind == "BoolProperty" and data[info] == 1
    return name, Property(kind, subtype, start, value, value + size, boolean)


def property_list(package, data, start=0, limit=None):
    limit = len(data) if limit is None else limit
    fields = {}
    while start + 8 <= limit:
        name, prop = property_at(package, data, start, limit)
        if prop is None:
            return fields, start
        if name in fields:
            raise ValueError(f"Ambiguous cooked property {name}")
        fields[name] = prop
        start = prop.end
    raise ValueError("Missing cooked property terminator")


def typed(fields, name, kind, subtype=""):
    prop = fields.get(name)
    if prop is None or (prop.kind, prop.subtype) != (kind, subtype):
        raise ValueError(f"Unexpected cooked layout for {name}")
    return prop


def export_data(package, name):
    _, size, offset = package.export_entry(name)
    return package.exports[offset:offset + size]


def float_value(data, prop):
    if prop.kind != "FloatProperty" or prop.end - prop.value != 4:
        raise ValueError("Unexpected wheel float layout")
    return unpack("f", data, prop.value)[0]


def tune_wheel(package, export, changes, inherited):
    data = export_data(package, export)
    fields, terminator = property_list(package, data)
    added = bytearray()
    for name, (stock, target) in changes.items():
        prop = fields.get(name)
        original = inherited.get(name) if prop is None else float_value(data, prop)
        if stock is None:
            if original is None or not isfinite(original) or original <= 0:
                raise ValueError(f"{export}: invalid source {name} {original}")
        elif original != stock:
            raise ValueError(f"{export}: expected stock {name} {stock}, got {original}")
        if prop is None:
            added.extend(tag_header(package, name, "FloatProperty", 4) + pack("f", target))
        else:
            struct.pack_into("<f", data, prop.value, target)
    data[terminator:terminator] = added
    package.replace_export(export, data)


def steering_curve_fields(package, data, external_name):
    curve = typed(property_list(package, data)[0], "SteeringCurve", "StructProperty", "RuntimeFloatCurve")
    runtime, _ = property_list(package, data, curve.value, curve.end)
    external = runtime.get("ExternalCurve")
    if external_name:
        if (external is None or external.kind != "ObjectProperty" or external.end - external.value != 4
                or unpack("i", data, external.value)[0] != package.ref(external_name)):
            raise ValueError("Unexpected external steering curve")
        # Switch this vehicle to its embedded curve without touching the shared asset.
        struct.pack_into("<i", data, external.value, 0)
    elif external and unpack("i", data, external.value)[0]:
        raise ValueError("Unexpected external steering curve")
    editor = typed(runtime, "EditorCurveData", "StructProperty", "RichCurve")
    rich, _ = property_list(package, data, editor.value, editor.end)
    keys = typed(rich, "Keys", "ArrayProperty", "StructProperty")
    count = unpack("i", data, keys.value)[0]
    _, inner = property_at(package, data, keys.value + 4, keys.end)
    size = RICH_CURVE_KEY.size
    if (count < 2 or inner is None or (inner.kind, inner.subtype) != ("StructProperty", "RichCurveKey")
            or inner.end != keys.end or inner.end - inner.value != count * size):
        raise ValueError("Unexpected steering key layout")
    return curve, editor, keys, inner


def tune_steering(package, export, stock, target, external_name=None):
    data = export_data(package, export)
    _, _, _, inner = steering_curve_fields(package, data, external_name)
    size = RICH_CURVE_KEY.size

    previous_at, last_at = inner.end - 2 * size, inner.end - size
    previous = list(RICH_CURVE_KEY.unpack_from(data, previous_at))
    last = list(RICH_CURVE_KEY.unpack_from(data, last_at))
    if (last[3] != 100 or not isclose(last[4], stock, abs_tol=1e-6)
            or previous[4] <= max(stock, target) or previous[2] or last[2]):
        raise ValueError("Unexpected steering curve endpoint")

    # Rescale the final segment and keep its cubic handles ordered so the gain
    # cannot dip below the new endpoint. Earlier segments use their stock tangents.
    ratio = (target - previous[4]) / (stock - previous[4])
    previous[7] *= ratio  # Outgoing tangent of the previous key.
    last[5] *= ratio      # Incoming tangent of the endpoint.
    tangent_limit = 3 * (previous[4] - target) / (last[3] - previous[3])
    tangent_sum = -(previous[7] + last[5])
    if tangent_sum > tangent_limit:
        previous[7] *= tangent_limit / tangent_sum
        last[5] *= tangent_limit / tangent_sum
    last[4] = target
    RICH_CURVE_KEY.pack_into(data, previous_at, *previous)
    RICH_CURVE_KEY.pack_into(data, last_at, *last)
    package.replace_export(export, data)


def replace_steering_keys(package, export, points):
    data = export_data(package, export)
    curve, editor, keys, inner = steering_curve_fields(package, data, "Default__CAR_Pickup_C_ExternalCurve")
    # Use unweighted cubic keys with equal incoming and outgoing slopes.
    payload = b"".join(RICH_CURVE_KEY.pack(2, 1, 0, speed, gain, slope, 0.0, slope, 0.0)
                       for speed, gain, slope in points)
    delta = len(payload) - (inner.end - inner.value)
    for prop in (curve, editor, keys, inner):
        struct.pack_into("<i", data, prop.start + 16, prop.end - prop.value + delta)
    struct.pack_into("<i", data, keys.value, len(points))
    data[inner.value:inner.end] = payload
    package.replace_export(export, data)


def tune_center_of_mass(package, export, shift_x, shift_z):
    data = export_data(package, export)
    fields, _ = property_list(package, data)
    override = typed(fields, "OverrideCenterOfMass", "BoolProperty")
    center = typed(fields, "CenterOfMass", "StructProperty", "Vector")
    if not override.boolean or center.end - center.value != 12:
        raise ValueError(f"{export}: expected an active center-of-mass override")
    x, y, z = unpack("fff", data, center.value)
    if not all(isfinite(value) for value in (x, y, z)) or z + shift_z <= 0:
        raise ValueError(f"{export}: invalid center of mass")
    struct.pack_into("<fff", data, center.value, x + shift_x, y, z + shift_z)
    package.replace_export(export, data)


def wheel_defaults(assets):
    parent = CookedBlueprint(assets[WHEEL_PARENT + ".uasset"], assets[WHEEL_PARENT + ".uexp"])
    wheel = export_data(parent, "Default__Vehicle_Wheel_C")
    return {name: float_value(wheel, prop) for name, prop in property_list(parent, wheel)[0].items()
            if prop.kind == "FloatProperty"}


def chassis_patch(assets, path, profile, inherited):
    stem = path.rsplit("/", 1)[-1]
    header, exports = path + ".uasset", path + ".uexp"
    package = CookedBlueprint(assets[header], assets[exports])
    common = profile.get("all", {})
    wheel_fields = sorted(set(common) | set(profile["front"]) | set(profile["rear"]))
    package.append_names(wheel_fields)
    for axle, corners in (("front", ("FL", "FR")), ("rear", ("RL", "RR"))):
        changes = {**common, **profile[axle]}
        for corner in corners:
            tune_wheel(package, f"Vehicle_Wheel_{corner}_GEN_VARIABLE", changes, inherited)
    default = f"Default__{stem}_C"
    tune_center_of_mass(package, default, *profile["center"])
    if "steering" in profile:
        tune_steering(package, default, *profile["steering"])
    if "steering_keys" in profile:
        replace_steering_keys(package, default, profile["steering_keys"])
    return {header: package.header, exports: package.exports}


def build_vehicle_handling(assets, *, vehicles=PROFILES):
    if not vehicles:
        return {}
    inherited = wheel_defaults(assets)
    patches = {}
    for car in sorted(vehicles):
        patches.update(chassis_patch(assets, f"{CAR_DIRECTORY}/{car}/CAR_{car}", PROFILES[car], inherited))
    return patches


def build_rhino_first_person_camera(assets, patches):
    header, exports = RHINO_CHASSIS + ".uasset", RHINO_CHASSIS + ".uexp"
    package = CookedBlueprint(patches.get(header, assets[header]), patches.get(exports, assets[exports]))
    export = "armInside_GEN_VARIABLE"
    data = export_data(package, export)
    location = typed(property_list(package, data)[0], "RelativeLocation", "StructProperty", "Vector")
    if location.end - location.value != 12:
        raise ValueError("Unexpected Rhino first-person camera location layout")
    x, y, z = unpack("fff", data, location.value)
    # Unreal coordinates are in cm. Keep the factory height and lateral alignment.
    struct.pack_into("<fff", data, location.value, x - 6, y, z)
    package.replace_export(export, data)
    return {header: package.header, exports: package.exports}
