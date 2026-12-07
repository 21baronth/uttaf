"""Persistent toggle settings and the catalog used by configuration clients."""

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from VehicleTorque import SIERRA_PROFILES, STOCK_PROFILES


SCHEMA_VERSION = 1
SETTINGS_PATH = Path("UnderTheSandREDUX", "Saved", "Config", "BaronsTweaksSettings.json")


@dataclass(frozen=True)
class Tweak:
    id: str
    label: str
    category: str
    default: bool = True


ENGINES = {
    "VRUM421": ("engine_vrum421", "VRUM-421"),
    "VRUM470": ("engine_vrum470", "VRUM-470"),
    "VRUM550": ("engine_vrum550", "VRUM-550"),
    "VRUM550M": ("engine_vrum550m", "VRUM-550M"),
    "SATAMA_1": ("engine_satama300", "SATAMA 300"),
    "SATAMA_3": ("engine_satama500", "SATAMA 500"),
    "SATAMA_4": ("engine_satama600", "SATAMA 600"),
}
VEHICLES = {
    "Pickup": ("handling_badger", "Badger"),
    "Farmer": ("handling_buffalo", "Buffalo"),
    "Wrangel": ("handling_rhino", "Rhino"),
    "Cobra": ("handling_cobra", "C0-BR4"),
    "Varan": ("handling_varan", "Varan"),
    "Sparrow": ("handling_sparrow", "Sparrow"),
    "Bear": ("handling_bear", "Bear"),
    "Hamster": ("handling_hamster", "Hamster"),
}
SIERRA_VEHICLES = {
    "CAR_Silv": ("handling_sierra98", "SIERRA '98"),
    "CAR_Sierra99": ("handling_sierra99", "SIERRA '99"),
}
SPOILERS = {
    "ITEM_Spoiler_3_Pickup": ("spoiler_03", "#03 Badger variant"),
    "ITEM_Spoiler_4": ("spoiler_04", "#04"),
    "ITEM_Spoiler_5_Pickup": ("spoiler_05", "#05"),
    "ITEM_Spoiler_7": ("spoiler_07", "#07"),
    "ITEM_Spoiler_8": ("spoiler_08", "#08"),
    "ITEM_Spoiler_9": ("spoiler_09", "#09"),
    "ITEM_Spoiler_10": ("spoiler_10", "#10"),
    "ITEM_Spoiler_11": ("spoiler_11", "#11"),
    "ITEM_Spoiler_12": ("spoiler_12", "#12"),
}
TIRES = {
    "ITEM_WheelTire_1_C": ("road_tire_friction", "road_tire_wear"),
    "ITEM_WheelTire_2_C": ("offroad_tire_friction", "offroad_tire_wear"),
}

CATALOG = (
    *(Tweak(profile.setting, profile.label + " launch torque", "Launch torque")
      for profile in (*STOCK_PROFILES, *SIERRA_PROFILES)),
    Tweak("reverse_start", "Start the engine with Backward", "Driving"),
    Tweak("door_cabin_lights", "Door-activated cabin lights", "Driving"),
    Tweak("dashboard_warnings", "Low-level dashboard warnings", "Driving"),
    Tweak("flashlight", "Flashlight and flare loot", "Exploration"),
    Tweak("rhino_first_person_camera", "Rhino first-person camera position", "Driving"),
    Tweak("battery_discharge", "Installed battery discharge", "Battery"),
    Tweak("battery_alternator", "Alternator charging", "Battery"),
    Tweak("battery_readout", "Battery charge readout (0–14)", "Battery"),
    Tweak("loot_battery_charge", "Random starting charge for loot batteries", "Battery"),
    Tweak("trailer_carryover", "Trailer and cargo return to the garage", "Trailer"),
    Tweak("trailer_test_spawn", "Test trailer hotkey (Ctrl+F6)", "Trailer"),
    Tweak("trailer_stability", "Small trailer chassis and suspension", "Trailer"),
    Tweak("trailer_item_contacts", "Held-item contact with trailers", "Trailer"),
    Tweak("trailer_hitch", "Trailer hitch yaw fix", "Trailer"),
    Tweak("garage_hoist", "Garage engine hoist", "Garage"),
    Tweak("garage_wheel_rack", "Garage steering-wheel display", "Garage"),
    Tweak("garage_tire_rack", "Garage tire storage", "Garage"),
    Tweak("garage_appearance", "Garage appearance editor", "Garage"),
    Tweak("garage_appearance_gear", "Outfits in the garage appearance editor", "Garage"),
    Tweak("hamster_parking", "Hamster garage parking", "Garage"),
    Tweak("tunnel_records", "Preserve tunnel records", "Fixes and interface"),
    Tweak("cassette_credit", "Late Night Luxury Part 1 artist credit", "Fixes and interface"),
    Tweak("installed_mods_list", "Installed mods list at the main menu", "Fixes and interface"),
    Tweak("road_tire_friction", "Road Tire friction", "Tires"),
    Tweak("road_tire_wear", "Road Tire wear", "Tires"),
    Tweak("offroad_tire_friction", "Offroad Tire friction", "Tires"),
    Tweak("offroad_tire_wear", "Offroad Tire wear", "Tires"),
    Tweak("tire_patching_kit", "Tire Patching Kit", "Tires"),
    *(Tweak(key, label + " handling", "Vehicle profiles")
      for key, label in (*VEHICLES.values(), *SIERRA_VEHICLES.values())),
    *(Tweak(key, label + " balance", "Engine profiles") for key, label in ENGINES.values()),
    *(Tweak(key, "Spoiler " + label + " collision", "Spoilers") for key, label in SPOILERS.values()),
)
DEFAULTS = {tweak.id: tweak.default for tweak in CATALOG}


def catalog_json():
    return {
        "schema_version": SCHEMA_VERSION,
        "settings_path": SETTINGS_PATH.as_posix(),
        "apply": "rebuild_and_restart",
        "tweaks": [asdict(tweak) for tweak in CATALOG],
    }


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate settings field {key!r}")
        result[key] = value
    return result


def load_settings(path):
    try:
        with path.open(encoding="utf-8-sig") as source:
            data = json.load(source, object_pairs_hook=unique_fields)
    except FileNotFoundError:
        return DEFAULTS.copy()
    if not isinstance(data, dict) or set(data) != {"schema_version", "tweaks"}:
        raise ValueError(f"{path.name} must contain schema_version and tweaks")
    if type(data["schema_version"]) is not int or data["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"Unsupported settings schema in {path.name}")
    selected = data["tweaks"]
    if not isinstance(selected, dict):
        raise ValueError(f"The tweaks field in {path.name} must be an object")
    for key, value in selected.items():
        if key not in DEFAULTS:
            raise ValueError(f"Unknown tweak {key!r} in {path.name}")
        if type(value) is not bool:
            raise ValueError(f"Tweak {key!r} must be true or false")
    return {**DEFAULTS, **selected}


def settings_json(settings):
    return {"schema_version": SCHEMA_VERSION, "tweaks": settings}


def save_settings(path, settings):
    path.parent.mkdir(parents=True, exist_ok=True)
    file = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False)
    staged = Path(file.name)
    try:
        with file:
            json.dump(settings_json(settings), file, indent=2)
            file.write("\n")
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def toggle_argument(argument):
    key, _, state = argument.partition("=")
    if key not in DEFAULTS or state not in ("on", "off"):
        raise ValueError(f"Expected a known tweak ID followed by =on or =off, got {argument!r}")
    return key, state == "on"
