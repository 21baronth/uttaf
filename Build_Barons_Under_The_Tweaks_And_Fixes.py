"""Build Baron's Under the Tweaks and Fixes for UNDER the SAND on Windows Steam."""
from __future__ import annotations

import argparse
import json
import re
import struct
import tempfile
import zlib
from collections import ChainMap
from pathlib import Path

from BatterySystem import AVS, HUD_SOURCE_HASHES, build_battery_hud, build_vehicle_battery, rpm_property
from CabinLights import CABIN_LIGHT_SOURCE_HASHES, build_cabin_lights
from CassetteNames import build_cassette_names
from DashboardWarnings import DASHBOARD_PAK, build_dashboard_warnings
from EngineBalance import ENGINE_DIRECTORY, ENGINE_PARENT, ENGINE_SOURCE_HASHES, build_engine_balance
from Flashlight import FLASHLIGHT_SOURCE_HASHES, build_flashlight, build_flashlight_hotkey
from GarageWorkshop import APPEARANCE, CONTROLLER as WORKSHOP_CONTROLLER
from GarageWorkshop import GARAGE, GARAGE_FEATURE_PAK, GARAGE_SOURCE_HASHES, ITEM, build_garage_workshop
from LootBatteryCharge import patch_loot_battery_charge
from MainMenuMods import DIAGNOSTICS, LEGACY_MOD_MENU_EXE, LEGACY_MOD_MENU_PAK, PREVIEW_PAK, build_main_menu
from PakKit import (
    EXPORT_RECORD_SIZE, CookedBlueprint, branch_false, field, final_call, jump, make_patch_pak,
    op, pack, peek, read_base_assets, read_patch_assets, unpack, virtual_call,
)
from ReverseStart import BASE as VEHICLE_BASE
from ReverseStart import REVERSE_START_SOURCE_HASHES, patch_reverse_start
from SpoilerCollision import MESH_DIRECTORY, SPOILER_SOURCE_HASHES, build_spoiler_collision
from TireBalance import TIRE_SOURCE_HASHES, build_tire_balance
from TirePatchingKit import TIRE_KIT_SOURCE_HASHES, build_tire_kit, build_tire_kit_hotkey
from TrailerCarryover import HERO, LEVEL, TRAILER_SOURCE_HASHES, build_trailer_carryover
from TrailerHitch import HITCH_SOURCE_HASHES, build_trailer_hitch
from TrailerStability import STABILITY_PAK, build_trailer_stability, patch_held_item_contacts
from TweakSettings import (
    ENGINES, SETTINGS_PATH, SIERRA_VEHICLES, SPOILERS, TIRES, VEHICLES, catalog_json, load_settings,
    save_settings, settings_json, toggle_argument,
)
from VehicleHandling import (
    CAR_DIRECTORY, RHINO_CHASSIS, SIERRA_CAR_DIRECTORY, SIERRA_CHASSIS, VEHICLE_SOURCE_HASHES,
    WHEEL_PARENT, build_rhino_first_person_camera, build_vehicle_handling, chassis_patch, wheel_defaults,
)
from VehicleTorque import SIERRA_PROFILES, STOCK_PROFILES, build_vehicle_torque


VERSION = "1.23.1"
MOD_NAME = "Baron's Under the Tweaks and Fixes"
GAME_FOLDER = "UNDER the SAND"
PROJECT = "UnderTheSandREDUX"
PAK_DIRECTORY = Path(PROJECT, "Content", "Paks")
BASE_PAK = f"{PROJECT}-WindowsNoEditor.pak"
PAK_PREFIX = "UnderTheSand_BaronsUnderTheTweaksAndFixes"
PATCH_PAK = f"{PAK_PREFIX}_v{VERSION}_1_P.pak"
COMPAT_PREFIX = f"{PAK_PREFIX}_SIERRA_Compat"
SIERRA_PAK = re.compile(r"UnderTheSand_SIERRA98_v([0-9]+(?:\.[0-9]+)+)_([0-9]+)_P\.pak", re.IGNORECASE)
TIRE_KIT_PAK = re.compile(r"UnderTheSand_TirePatchingKit_v\d+\.\d+\.\d+(?:_\d+)?_P\.pak", re.IGNORECASE)
FLASHLIGHT_PAK = re.compile(r"UnderTheSand_Flashlight_v[0-9]+\.[0-9]+\.[0-9]+_[0-9]+_P\.pak", re.IGNORECASE)
APPEARANCE_OUTFITS_PAK = re.compile(
    r"UnderTheSand_TweaksAppearanceOutfits_(?:Compat_)?v[0-9]+\.[0-9]+\.[0-9]+_[0-9]+_P\.pak",
    re.IGNORECASE,
)
PRIOR_PATCH = re.compile(
    rf"(?:(?:UnderTheSand_TunnelRecordFix|{PAK_PREFIX})_v[0-9]+\.[0-9]+\.[0-9]+_[0-9]+"
    rf"|{COMPAT_PREFIX}_v[0-9]+\.[0-9]+\.[0-9]+_for_v[0-9]+(?:\.[0-9]+)+_[0-9]+"
    r"|UnderTheSand_TrailerCarryover_(?:v[0-9]+\.[0-9]+\.[0-9]+_)?1)_P\.pak",
    re.IGNORECASE,
)
BACKUP_FOLDER = "BaronsUnderTheTweaksAndFixesBackups"
CONTROLLER = f"{PROJECT}/Content/_WORK/UnrealSaves/BP_SaveController"
SOURCE_HASHES = {
    CONTROLLER + ".uasset": "a3e637d439ef483574ab8dde3fab642bc4343a70d3674f1c68f584b8ee388cda",
    CONTROLLER + ".uexp": "f2a3e4db4190e22bdd9fac2bbc81735fb0a8485abf341393546614a0fa53c912",
}

GRAPH = "ExecuteUbergraph_BP_SaveController"
GRAPH_SCRIPT = 15081
UPDATE_EVENT = "UpdateStatisticRecords"
STOCK_ASSIGNMENT = 0x67DF
RETURN_FROM_UPDATE = 0x6826
LOAD_COUNT_CONTINUATION = 0x65AB
LOAD_COUNT_JUMP_DISK = 54613


def patch_controller(blueprint):
    # The pause menu already reads the slot's record. Guard the stock assignment
    # and reuse it when the live trip count exceeds that record.
    _, _, wrapper = blueprint.export_entry(UPDATE_EVENT)
    entry_operand = wrapper + 38
    callback = blueprint.exports[wrapper + 32:wrapper + 44]
    if callback != pack("BiBiBB", 0x46, 1, 0x1D, STOCK_ASSIGNMENT, 0x16, 0x04):
        raise ValueError("Unexpected record update event")
    if blueprint.exports[LOAD_COUNT_JUMP_DISK:LOAD_COUNT_JUMP_DISK + 5] != jump(LOAD_COUNT_CONTINUATION).disk:
        raise ValueError("Unexpected tunnel count load path")

    controller_class = 24  # BP_SaveController_C export.
    class_entry, _, _ = blueprint.export_entry("BP_SaveController_C")
    if class_entry != blueprint.export_offset + (controller_class - 1) * EXPORT_RECORD_SIZE:
        raise ValueError("Unexpected save controller class export")
    save_object = op(0x01, field(blueprint, "SaveGameObject", controller_class))
    level_controller = op(0x01, field(blueprint, "refContLevel", controller_class))
    record = peek(blueprint, save_object, field(blueprint, "WorldLoopNumber_Record", blueprint.ref("SG_GameSave_C")))
    current = peek(blueprint, level_controller, field(blueprint, "WorldLoopNumber", blueprint.ref("CONT_Level_C")))
    improves_record = final_call(blueprint, 0x68, "Less_IntInt", record, current)
    guarded_update = branch_false(RETURN_FROM_UPDATE, improves_record) + jump(STOCK_ASSIGNMENT)

    # Also consider the active trip restored from an older save, before another
    # tunnel crossing or a garage return can change its current count.
    update_after_load = virtual_call(blueprint, UPDATE_EVENT) + jump(LOAD_COUNT_CONTINUATION)
    guard_entry = unpack("i", blueprint.exports, GRAPH_SCRIPT - 8)[0] - 1
    struct.pack_into("<I", blueprint.exports, entry_operand, guard_entry)
    struct.pack_into("<I", blueprint.exports, LOAD_COUNT_JUMP_DISK + 1, guard_entry + guarded_update.vm)
    blueprint.extend_ubergraph(GRAPH, GRAPH_SCRIPT, guarded_update + update_after_load)


def detect_game():
    import winreg

    for hive, subkey, name in (
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
    ):
        try:
            with winreg.OpenKey(hive, subkey) as key:
                steam = Path(winreg.QueryValueEx(key, name)[0])
        except OSError:
            continue
        libraries = [steam]
        config = steam / "steamapps" / "libraryfolders.vdf"
        if config.is_file():
            paths = re.findall(r'^\s*"path"\s+"([^"]+)"', config.read_text(encoding="utf-8-sig"), re.MULTILINE)
            libraries.extend(Path(path.replace(r"\\", "\\")) for path in paths)
        for library in libraries:
            game = library / "steamapps" / "common" / GAME_FOLDER
            if (game / PAK_DIRECTORY / BASE_PAK).is_file():
                return game
    return None


def find_sierra_pak(pak_dir):
    candidates = []
    for path in pak_dir.rglob("*.pak"):
        match = SIERRA_PAK.fullmatch(path.name)
        if match and path.is_file():
            version, priority = match.groups()
            candidates.append((int(priority), tuple(map(int, version.split("."))), path, version))
    if candidates:
        priority, _, path, version = max(candidates)
        compat_priority = max(1, priority) + 1
        return path, f"{COMPAT_PREFIX}_v{VERSION}_for_v{version}_{compat_priority}_P.pak"


def replaces_pak(name):
    return bool(PRIOR_PATCH.fullmatch(name) or GARAGE_FEATURE_PAK.fullmatch(name) or STABILITY_PAK.fullmatch(name)
                or DASHBOARD_PAK.fullmatch(name) or LEGACY_MOD_MENU_PAK.fullmatch(name) or TIRE_KIT_PAK.fullmatch(name)
                or APPEARANCE_OUTFITS_PAK.fullmatch(name) or FLASHLIGHT_PAK.fullmatch(name)
                or name.casefold() == PREVIEW_PAK.casefold())


def write_paks(folder, payloads, install, *, legacy_overlay=None):
    previous = []
    if install:
        previous = [(path, path.relative_to(folder)) for path in sorted(folder.rglob("*"))
                    if path not in payloads and replaces_pak(path.name) and path.is_file()]
        if legacy_overlay is not None and legacy_overlay.is_file():
            previous.append((legacy_overlay, Path("GameRoot", legacy_overlay.name)))

    # Stage every replacement before moving any installed package.
    with tempfile.TemporaryDirectory(prefix="barons-", dir=folder) as work:
        staging = Path(work)
        pending = {}
        originals = {}
        for index, (destination, payload) in enumerate(payloads.items()):
            if destination.is_file():
                original_bytes = destination.read_bytes()
                if original_bytes == payload:
                    continue
                original = staging / f"{index}.original"
                original.write_bytes(original_bytes)
                originals[destination] = original
            source = staging / f"{index}.pending"
            source.write_bytes(payload)
            pending[destination] = source

        backup_dir = None
        if previous:
            # Unreal scans Paks recursively, so retire packages outside that directory.
            backup_root = folder.parent / BACKUP_FOLDER
            backup_root.mkdir(exist_ok=True)
            backup_dir = Path(tempfile.mkdtemp(prefix="upgrade-", dir=backup_root))

        retired, written = [], []
        try:
            for source, relative in previous:
                backup = backup_dir / relative
                backup.parent.mkdir(parents=True, exist_ok=True)
                source.rename(backup)
                retired.append((source, backup))
            for destination, source in pending.items():
                source.replace(destination)
                written.append(destination)
        except OSError:
            for destination in reversed(written):
                if destination in originals:
                    originals[destination].replace(destination)
                else:
                    destination.unlink()
            for source, backup in reversed(retired):
                backup.rename(source)
            raise
        return backup_dir


def package_entries(assets, *stems):
    return {name: data for name, data in assets.items() if name.rsplit(".", 1)[0] in stems}


def selected_profiles(profiles, enabled):
    return {profile for profile, (key, _) in profiles.items() if key in enabled}


VEHICLE_TWEAKS = {"reverse_start", "battery_discharge", "battery_alternator"}
VEHICLE_TWEAKS.update(profile.setting for profile in STOCK_PROFILES)
SIERRA_VEHICLE_TWEAKS = VEHICLE_TWEAKS | {profile.setting for profile in SIERRA_PROFILES}
GARAGE_DISPLAYS = {"garage_hoist", "garage_wheel_rack", "garage_tire_rack"}
TIRE_TWEAKS = {key for options in TIRES.values() for key in options}


def required_hashes(enabled, engines, vehicles, spoilers, sierra, sierra_chassis):
    hashes = {}
    if "tunnel_records" in enabled:
        hashes.update(SOURCE_HASHES)
    if engines:
        hashes.update(package_entries(ENGINE_SOURCE_HASHES, ENGINE_PARENT,
                                      *(ENGINE_DIRECTORY + "ITEM_Engine_" + model for model in engines)))
    if vehicles or sierra_chassis:
        hashes.update(package_entries(VEHICLE_SOURCE_HASHES, WHEEL_PARENT,
                                      *(f"{CAR_DIRECTORY}/{car}/CAR_{car}" for car in vehicles)))
    if "rhino_first_person_camera" in enabled:
        hashes.update(package_entries(VEHICLE_SOURCE_HASHES, RHINO_CHASSIS))
    if "door_cabin_lights" in enabled:
        hashes.update(CABIN_LIGHT_SOURCE_HASHES)
    if enabled & TIRE_TWEAKS:
        hashes.update(TIRE_SOURCE_HASHES)
    if "tire_patching_kit" in enabled:
        hashes.update(TIRE_KIT_SOURCE_HASHES)
    if "flashlight" in enabled:
        hashes.update(FLASHLIGHT_SOURCE_HASHES)
        hashes.update(package_entries(GARAGE_SOURCE_HASHES, WORKSHOP_CONTROLLER))
    if enabled & VEHICLE_TWEAKS:
        hashes.update(REVERSE_START_SOURCE_HASHES)
    if "battery_readout" in enabled:
        hashes.update(HUD_SOURCE_HASHES)
    trailer_stems = [stem for key, stem in (("trailer_carryover", LEVEL), ("trailer_test_spawn", HERO))
                     if sierra or key in enabled]
    hashes.update(package_entries(TRAILER_SOURCE_HASHES, *trailer_stems))
    workshop = []
    if enabled & (GARAGE_DISPLAYS | {"garage_appearance", "hamster_parking"}):
        workshop.append(GARAGE)
    if enabled & (GARAGE_DISPLAYS | {"trailer_item_contacts", "loot_battery_charge"}):
        workshop.append(ITEM)
    if "garage_appearance" in enabled:
        workshop.extend((WORKSHOP_CONTROLLER, APPEARANCE))
    hashes.update(package_entries(GARAGE_SOURCE_HASHES, *workshop))
    hashes.update(package_entries(SPOILER_SOURCE_HASHES, *(f"{MESH_DIRECTORY}/{mesh}" for mesh in spoilers)))
    if "trailer_hitch" in enabled:
        hashes.update(HITCH_SOURCE_HASHES)
    return hashes


def sierra_chassis_patches(stock, sierra, vehicles):
    if not vehicles:
        return {}
    stems = {car: f"{SIERRA_CAR_DIRECTORY}/{car}" for car in sorted(vehicles)}
    keys = {car: {stem + ext for ext in (".uasset", ".uexp")} for car, stem in stems.items()}
    assets = read_patch_assets(sierra, set().union(*keys.values()), require_all=False)
    inherited = wheel_defaults(stock)
    patches = {}
    for car, stem in stems.items():
        if not keys[car] <= assets.keys():
            print(f"{SIERRA_VEHICLES[car][1]} handling skipped: no complete chassis Blueprint in {sierra.name}.")
            continue
        try:
            patches.update(chassis_patch(assets, stem, SIERRA_CHASSIS[car], inherited))
        except (ValueError, IndexError, struct.error) as error:
            print(f"{SIERRA_VEHICLES[car][1]} handling skipped: {error}")
    return patches


def vehicle_patches(assets, enabled, rpm, *, sierra_compat=False):
    vehicle_tweaks = SIERRA_VEHICLE_TWEAKS if sierra_compat else VEHICLE_TWEAKS
    if not enabled & vehicle_tweaks:
        return {}
    header, exports = VEHICLE_BASE + ".uasset", VEHICLE_BASE + ".uexp"
    vehicle = CookedBlueprint(assets[header], assets[exports])
    if "reverse_start" in enabled:
        patch_reverse_start(vehicle)
    patches = {header: vehicle.header, exports: vehicle.exports}
    discharge = "battery_discharge" in enabled
    alternator = "battery_alternator" in enabled
    if discharge or alternator:
        patches.update(build_vehicle_battery(patches, rpm, discharge=discharge, alternator=alternator))
    candidates = (*STOCK_PROFILES, *SIERRA_PROFILES) if sierra_compat else STOCK_PROFILES
    torque_profiles = [profile for profile in candidates if profile.setting in enabled]
    if torque_profiles:
        patches.update(build_vehicle_torque(patches, torque_profiles))
    return patches


def gameplay_patches(assets, enabled, engines, vehicles, spoilers, rpm, trailer):
    patches = {}
    if "tunnel_records" in enabled:
        header, exports = SOURCE_HASHES
        blueprint = CookedBlueprint(assets[header], assets[exports])
        patch_controller(blueprint)
        patches.update({header: blueprint.header, exports: blueprint.exports})
    patches.update(build_engine_balance(assets, models=engines))
    patches.update(build_vehicle_handling(assets, vehicles=vehicles))
    if "rhino_first_person_camera" in enabled:
        patches.update(build_rhino_first_person_camera(assets, patches))
    if "door_cabin_lights" in enabled:
        patches.update(build_cabin_lights(assets))
    if "dashboard_warnings" in enabled:
        patches.update(build_dashboard_warnings())
    friction = {tire for tire, (key, _) in TIRES.items() if key in enabled}
    wear = {tire for tire, (_, key) in TIRES.items() if key in enabled}
    patches.update(build_tire_balance(assets, friction=friction, wear=wear))
    patches.update(vehicle_patches(assets, enabled, rpm))
    if "battery_readout" in enabled:
        patches.update(build_battery_hud(assets))
    patches.update(build_trailer_carryover(assets, **trailer))
    if "tire_patching_kit" in enabled:
        patches.update(build_tire_kit(assets))
        patches.update(build_tire_kit_hotkey(package_entries(assets, HERO) | package_entries(patches, HERO)))
    patches.update(build_garage_workshop(
        assets, hoist="garage_hoist" in enabled, wheels="garage_wheel_rack" in enabled,
        tires="garage_tire_rack" in enabled, appearance="garage_appearance" in enabled,
        appearance_gear="garage_appearance_gear" in enabled, hamster="hamster_parking" in enabled,
    ))
    if "trailer_stability" in enabled:
        patches.update(build_trailer_stability())
    if "trailer_hitch" in enabled:
        patches.update(build_trailer_hitch(assets))
    if enabled & {"trailer_item_contacts", "loot_battery_charge"}:
        header, exports = ITEM + ".uasset", ITEM + ".uexp"
        item = CookedBlueprint(patches.get(header, assets[header]), patches.get(exports, assets[exports]))
        if "trailer_item_contacts" in enabled:
            patch_held_item_contacts(item)
        if "loot_battery_charge" in enabled:
            patch_loot_battery_charge(item)
        patches.update({header: item.header, exports: item.exports})
    if "flashlight" in enabled:
        patches.update(build_flashlight(ChainMap(patches, assets)))
    patches.update(build_spoiler_collision(assets, meshes=spoilers))
    return patches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--game", type=Path, help="Steam game folder, if autodetection is unavailable")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--install", action="store_true", help="Write the PAK to the game's Paks folder")
    target.add_argument("--output", type=Path, help="Write the standalone PAK at a specified path")
    target.add_argument("--list-tweaks", action="store_true", help="Print the toggle catalog as JSON")
    target.add_argument("--show-tweaks", action="store_true", help="Print the saved choices as JSON")
    target.add_argument("--set-tweak", metavar="ID=on|off", action="append",
                        help="Save a choice for the next install. Repeat to save several choices.")
    parser.add_argument("--sierra-compat", action="store_true",
                        help="Also export a separate compatibility PAK for an installed SIERRA")
    args = parser.parse_args()

    config_only = args.list_tweaks or args.show_tweaks or args.set_tweak
    if config_only and args.sierra_compat:
        parser.error("--sierra-compat requires a build")
    if args.list_tweaks:
        print(json.dumps(catalog_json(), indent=2))
        return
    try:
        game = args.game or detect_game()
        if game is None:
            parser.exit(1, "Could not find UNDER the SAND. Pass its Steam installation folder as --game.\n")
        pak_dir = game / PAK_DIRECTORY
        if not (pak_dir / BASE_PAK).is_file():
            raise ValueError(f"Could not find {BASE_PAK} under {game}")
        config_path = game / SETTINGS_PATH
        settings = load_settings(config_path)
        if args.set_tweak:
            settings.update(toggle_argument(argument) for argument in args.set_tweak)
            save_settings(config_path, settings)
        if config_only:
            print(json.dumps(settings_json(settings), indent=2))
            return

        enabled = {key for key, value in settings.items() if value}
        destination = pak_dir / PATCH_PAK if args.install else args.output or Path(PATCH_PAK)
        destination = destination.absolute()
        compatibility = find_sierra_pak(pak_dir) if args.install or args.sierra_compat else None
        if args.sierra_compat and compatibility is None:
            raise ValueError("No SIERRA PAK detected in the game's Paks folder")
        engines = selected_profiles(ENGINES, enabled)
        vehicles = selected_profiles(VEHICLES, enabled)
        sierra_chassis = selected_profiles(SIERRA_VEHICLES, enabled) if compatibility else set()
        spoilers = selected_profiles(SPOILERS, enabled)
        source = required_hashes(enabled, engines, vehicles, spoilers, compatibility is not None, sierra_chassis)
        avs_assets = (AVS + ".uasset", AVS + ".uexp") if "battery_alternator" in enabled else ()
        assets = read_base_assets(pak_dir / BASE_PAK, source, select=avs_assets.__contains__) if source else {}
        rpm = rpm_property(assets)
        trailer = dict(carryover="trailer_carryover" in enabled, hotkey="trailer_test_spawn" in enabled)
        patches = gameplay_patches(assets, enabled, engines, vehicles, spoilers, rpm, trailer)
        cassette_patches = {}
        if "cassette_credit" in enabled:
            try:
                cassette_patches = build_cassette_names(pak_dir / BASE_PAK)
                patches.update(cassette_patches)
                if not cassette_patches:
                    print("Cassette name fix skipped: no matching typo found in the game assets.")
            except (OSError, ValueError, struct.error, zlib.error) as error:
                print(f"Cassette name fix skipped: {error}")
        menu_patches = {}
        if args.install and "installed_mods_list" in enabled:
            filenames = [
                path.name for path in pak_dir.rglob("*")
                if path.suffix.casefold() == ".pak" and path.is_file() and not replaces_pak(path.name)
            ]
            filenames.append(PATCH_PAK)
            try:
                menu_patches = build_main_menu(
                    pak_dir / BASE_PAK, filenames, patches, Path(__file__).resolve().with_name(DIAGNOSTICS),
                )
            except (OSError, ValueError, struct.error, zlib.error) as error:
                print(f"Main menu mod list skipped: {error}")
            patches.update(menu_patches)
        payloads = {destination: make_patch_pak(patches)} if patches or not args.install else {}

        if compatibility is not None:
            sierra, compat_name = compatibility
            compat_path = destination.with_name(compat_name)
            if destination.name.casefold() == compat_path.name.casefold():
                raise ValueError("The standalone output and SIERRA compatibility PAK need different filenames")
            shared = {}
            if enabled & SIERRA_VEHICLE_TWEAKS:
                sierra_vehicle = read_patch_assets(sierra, REVERSE_START_SOURCE_HASHES)
                shared.update(vehicle_patches(sierra_vehicle, enabled, rpm, sierra_compat=True))
            shared.update(sierra_chassis_patches(assets, sierra, sierra_chassis))
            shared.update(build_trailer_carryover(assets, sierra, **trailer))
            if enabled & {"tire_patching_kit", "flashlight"}:
                hero_pair = package_entries(shared, HERO)
                if not hero_pair:
                    hero_pair = read_patch_assets(sierra, package_entries(assets, HERO), require_all=False)
                if hero_pair:
                    if len(hero_pair) != 2:
                        raise ValueError(f"Incomplete SIERRA player Blueprint in {sierra.name}")
                    if "tire_patching_kit" in enabled:
                        hero_pair = build_tire_kit_hotkey(hero_pair)
                    if "flashlight" in enabled:
                        hero_pair = build_flashlight_hotkey(hero_pair)
                    shared.update(hero_pair)
            if shared:
                payloads[compat_path] = make_patch_pak(shared)

        if args.install and not config_path.exists():
            save_settings(config_path, settings)
        backup_dir = write_paks(destination.parent, payloads, args.install,
                                legacy_overlay=game / LEGACY_MOD_MENU_EXE)
    except (OSError, ValueError, struct.error, zlib.error) as error:
        parser.exit(1, f"{MOD_NAME} build failed: {error}\n")
    if destination in payloads:
        print(f"Built standalone PAK: {destination}")
    else:
        print("No Baron gameplay or interface PAK was needed for the selected settings.")
    if "battery_alternator" in enabled:
        if rpm:
            print(f"Battery recharge uses AVS engine RPM ({rpm}).")
        else:
            print("Battery recharge uses the idle rate because this build's live RPM field could not be identified.")
    if cassette_patches:
        print("Corrected the cassette artist name to The Top One Percent.")
    if menu_patches:
        print("Added the Installed Mods list to the main menu.")
    if compatibility is not None and compat_path in payloads:
        print(f"Built SIERRA compatibility PAK: {compat_path}")
        print(f"SIERRA compatibility source: {sierra.name}")
    if backup_dir is not None:
        print(f"Previous versions moved to {backup_dir.resolve()}")


if __name__ == "__main__":
    main()
