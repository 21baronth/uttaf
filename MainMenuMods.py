"""Show the installed UNDER the SAND PAK mods above the main menu's update title."""
from __future__ import annotations

import re
import struct
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PakKit import CookedBlueprint, EXPORT_RECORD_SIZE, disk_string, pack, read_base_assets, tag_header, unpack
from VehicleHandling import property_list, typed


PROJECT = "UnderTheSandREDUX"
MAIN_MENU_WIDGET = PROJECT + "/Content/_HUD/MainMenu/WBP_MainMenu.uasset"
PREVIEW_PAK = "UnderTheSand_MainMenuMods_9_P.pak"
LEGACY_MOD_MENU_EXE = "UnderTheSandModMenu.exe"
LEGACY_MOD_MENU_PAK = re.compile(
    r"(?:UnderTheSand[ _-]*)?(?:Pause[ _-]*)?Mod[ _-]*Menu"
    r"(?:[ _-]+v?\d+(?:\.\d+)+)?(?:_\d+)?(?:_P)?\.pak", re.IGNORECASE,
)
DIAGNOSTICS = "UnderTheSand_MainMenuAssets.zip"
HEADING = re.compile(r"UPDATE\s*#\s*35\s*[-–—]\s*IMPROVEMENTS(?:\s+31\s+JULY\s+2026)?", re.IGNORECASE)
SEARCH_WORDS = ("IMPROVEMENTS", "31 JULY 2026", "UPDATE #35")
LOCRES_MAGIC = bytes.fromhex("0e147475674a03fc4a15909dc3377f1b")
UI_PATH = re.compile(r"/_(?:HUD|HERO|WORK)/|/(?:UI|Widgets?|Menus?|Localization)/|main.?menu|(?:update|patch).?(?:notes|info)", re.I)
MENU_PATH = re.compile(r"main.?menu|(?:main|start|front).?(?:screen|page)|(?:update|patch|version).?(?:notes|info|news)", re.I)
PRIORITY_SUFFIX = re.compile(r"(?:_\d+)?_P$", re.IGNORECASE)
VERSION_SUFFIX = re.compile(r"[-_ ]v?(\d+\.\d+(?:\.\d+)*(?:[-+][a-z0-9.-]+)?)$", re.IGNORECASE)
STOCK_PAK = re.compile(r"(?:pakchunk\d+(?:sub\d+)?|UnderTheSandREDUX)-WindowsNoEditor(?:_\d+_P)?", re.IGNORECASE)
MOD_NAMES = {
    "baronsunderthetweaksandfixes": "Baron’s Tweaks and Fixes",
    "sierra98": "SIERRA",
    "garageworkshop": "Garage Workshop",
    "trailer carryover": "Trailer Carryover",
    "trailercarryover": "Trailer Carryover",
}


def installed_mods(filenames):
    mods = set()
    for filename in filenames:
        path = Path(filename)
        if path.suffix.casefold() != ".pak":
            continue
        if (STOCK_PAK.fullmatch(path.stem) or path.name.casefold() == PREVIEW_PAK.casefold()
                or LEGACY_MOD_MENU_PAK.fullmatch(path.name)):
            continue
        stem = re.sub(r"^UnderTheSand[_ -]+", "", PRIORITY_SUFFIX.sub("", path.stem), flags=re.I)
        if re.fullmatch(r"BaronsUnderTheTweaksAndFixes_SIERRA_Compat_v[\d.]+_for_v[\d.]+", stem, re.I):
            continue
        version = VERSION_SUFFIX.search(stem)
        if version:
            name = stem[:version.start()]
            suffix = f"v{version[1]}"
        else:
            name = stem
            suffix = "version unknown"
        label = MOD_NAMES.get(name.casefold())
        if not label:
            parts = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
            label = " ".join(parts.replace("_", " ").split())
        mods.add((label or path.stem, suffix))
    return sorted(mods, key=lambda mod: (mod[0].casefold(), mod[1]))


def with_mods(heading, mods, *, blank_lines=1):
    lines = [f"{name} {version}" for name, version in mods] or ["None"]
    return "\n".join(["INSTALLED MODS", *lines, *([""] * blank_lines), heading])


def fstring(value):
    if value.isascii():
        return disk_string(value)
    body = value.encode("utf-16-le") + b"\0\0"
    return pack("i", -(len(body) // 2)) + body


def parse_fstring(data, offset):
    (count,) = unpack("i", data, offset)
    offset += 4
    width = 2 if count < 0 else 1
    end = offset + abs(count) * width
    if end > len(data):
        raise ValueError("Truncated Unreal string")
    if not count:
        return "", end
    blob = data[offset:end]
    if blob[-width:] != bytes(width):
        raise ValueError("Missing Unreal string terminator")
    encoding = "utf-16-le" if width == 2 else "utf-8"
    return blob[:-width].decode(encoding), end


def candidate_asset(path):
    suffix = path.lower().rsplit(".", 1)[-1]
    return path.startswith(PROJECT + "/Content/") and (
        suffix == "locres" or suffix in {"uasset", "uexp"} and UI_PATH.search(path) is not None
    )


def has_heading_bytes(data):
    return any(encoded in data for text in SEARCH_WORDS
               for form in (text.upper(), text.title(), text.lower())
               for encoded in (form.encode(), form.encode("utf-16-le")))


def localization_entries(data):
    """Read the UE4 localization string table, without traversing the keys."""
    if not data.startswith(LOCRES_MAGIC) or len(data) < 29 or data[16] not in (1, 2, 3):
        return None
    (table,) = unpack("q", data, 17)
    if not 29 <= table <= len(data) - 4:
        return None
    (count,) = unpack("i", data, table)
    if not 0 <= count <= (len(data) - table - 4) // 4:
        raise ValueError("Invalid localization string count")
    extra = 4 if data[16] >= 2 else 0
    offset = table + 4
    entries = []
    for _ in range(count):
        start = offset
        value, end = parse_fstring(data, offset)
        entries.append((start, end, value))
        offset = end + extra
    if offset != len(data):
        raise ValueError("Unexpected end of localization table")
    return entries


def patch_localization(data, mods):
    """Replace the matching LUT entry without disturbing localization keys or indices."""
    matches = [(start, end, value) for start, end, value in localization_entries(data) or ()
               if HEADING.fullmatch(value.strip())]
    if len(matches) > 1:
        raise ValueError("Unexpected or ambiguous main menu localization table")
    if matches:
        start, end, value = matches[0]
        return data[:start] + fstring(with_mods(value, mods)) + data[end:]
    return None


def text_property_value(kind, body):
    if kind == "StrProperty":
        return parse_fstring(body, 0)
    # The v4.27 FText layouts for localized base text and culture-invariant text.
    (_, history) = unpack("Ib", body)
    if history == 0:
        _, offset = parse_fstring(body, 5)
        _, offset = parse_fstring(body, offset)
        return parse_fstring(body, offset)
    if history == -1 and unpack("i", body, 5)[0] == 1:
        return parse_fstring(body, 9)
    return None


def fit_update_panel(widget, text_record):
    record = text_record
    # Follow TextBlock -> VerticalBoxSlot -> VerticalBox -> CanvasPanelSlot.
    for link in ("Slot", "Parent", "Slot"):
        size, offset = unpack("qq", widget.header, record + 28)
        start = offset - len(widget.header)
        data = widget.exports[start:start + size]
        prop = typed(property_list(widget, data)[0], link, "ObjectProperty")
        ref, = unpack("i", data, prop.value)
        if prop.end - prop.value != 4 or not 0 < ref <= widget.export_count:
            raise ValueError("Unexpected update panel hierarchy")
        record = widget.export_offset + (ref - 1) * EXPORT_RECORD_SIZE

    class_ref, = unpack("i", widget.header, record)
    if not -len(widget.imports) <= class_ref < 0 or widget.imports[-class_ref - 1] != "CanvasPanelSlot":
        raise ValueError("The update panel is not in a canvas slot")
    size, offset = unpack("qq", widget.header, record + 28)
    start = offset - len(widget.header)
    data = widget.exports[start:start + size]
    fields, terminator = property_list(widget, data)
    layout = typed(fields, "LayoutData", "StructProperty", "AnchorData")
    layout_fields, _ = property_list(widget, data, layout.value, layout.end)
    anchors = typed(layout_fields, "Anchors", "StructProperty", "Anchors")
    anchor_fields, _ = property_list(widget, data, anchors.value, anchors.end)
    for props, name in ((anchor_fields, "Minimum"), (anchor_fields, "Maximum"), (layout_fields, "Alignment")):
        field = typed(props, name, "StructProperty", "Vector2D")
        if field.end - field.value != 8 or unpack("ff", data, field.value) != (1.0, 1.0):
            raise ValueError("The update panel is not aligned to the lower-right anchor")

    # Size to content so the list and its extra spacing grow upward from the
    # existing bottom-right anchor. With a fixed height, the title can overflow.
    if "bAutoSize" in fields:
        auto_size = typed(fields, "bAutoSize", "BoolProperty")
        data[auto_size.start + 24] = 1
    else:
        data[terminator:terminator] = tag_header(widget, "bAutoSize", "BoolProperty", 0, b"\1")
    widget.replace_export_at(record, data)


def patch_widget(header, exports, mods, *, fit_panel=False):
    widget = CookedBlueprint(header, exports)
    matches = []
    for i in range(widget.export_count):
        record = widget.export_offset + i * EXPORT_RECORD_SIZE
        size, saved_offset = unpack("qq", header, record + 28)
        start = saved_offset - len(header)
        if size <= 0 or not 0 <= start < start + size <= len(exports):
            continue
        original = exports[start:start + size]
        if not has_heading_bytes(original):
            continue
        for kind in ("TextProperty", "StrProperty"):
            if kind not in widget.names:
                continue
            tag = widget.fname(kind)
            cursor = 8
            while (at := original.find(tag, cursor)) != -1:
                cursor = at + len(tag)
                if len(original) < at + 17:
                    break
                name, number = unpack("ii", original, at - 8)
                size, array_index, guid = unpack("iiB", original, at + 8)
                begin = at + 17 + (16 if guid else 0)
                end = begin + size
                if not (0 <= name < len(widget.names) and number == array_index == 0
                        and guid in (0, 1) and begin < end <= len(original)):
                    continue
                body = original[begin:end]
                try:
                    parsed = text_property_value(kind, body)
                except (UnicodeError, ValueError, struct.error):
                    continue
                if parsed is None:
                    continue
                value, consumed = parsed
                if consumed == len(body) and HEADING.fullmatch(value.strip()):
                    text = fstring(with_mods(value, mods, blank_lines=2 if fit_panel else 1))
                    replacement = (pack("IbI", 2, -1, 1) if kind == "TextProperty" else b"") + text
                    payload = (original[:at + 8] + pack("i", len(replacement))
                               + original[at + 12:begin] + replacement + original[end:])
                    matches.append((record, payload))
    if len(matches) > 1:
        raise ValueError("More than one update title was found in the menu package")
    if not matches:
        return None
    record, payload = matches[0]
    widget.replace_export_at(record, payload)
    if fit_panel:
        fit_update_panel(widget, record)
    return widget.header, widget.exports


def menu_assets(assets, mods):
    localized = {}
    widgets = {}
    for name, data in sorted(assets.items()):
        if name.endswith(".locres") and has_heading_bytes(data):
            updated = patch_localization(data, mods)
            if updated is not None:
                localized[name] = updated
        if name.endswith(".uexp") and has_heading_bytes(data):
            header = name.removesuffix(".uexp") + ".uasset"
            if header not in assets:
                continue
            patched = patch_widget(assets[header], data, mods, fit_panel=header == MAIN_MENU_WIDGET)
            if patched:
                widgets[header] = {header: patched[0], name: patched[1]}
    if len(widgets) > 1:
        menus = [patch for name, patch in widgets.items() if MENU_PATH.search(name)]
        if len(menus) == 1:
            return menus[0]
        raise ValueError("More than one menu package contains the same update title")
    if widgets:
        # Use the menu field when the quoted title is present there, so the
        # installed list renders regardless of the game's localization lookup.
        return next(iter(widgets.values()))
    if localized:
        return localized
    raise ValueError("Could not locate the update heading in a supported menu text field")


def write_diagnostics(assets, destination):
    stems = {name.rsplit(".", 1)[0] for name, data in assets.items()
             if not name.endswith(".locres") and (MENU_PATH.search(name) or has_heading_bytes(data))}
    selected = sorted(name for name in assets if name.rsplit(".", 1)[0] in stems
                      or name.endswith(".locres") and has_heading_bytes(assets[name]))
    with ZipFile(destination, "w", ZIP_DEFLATED) as output:
        output.writestr("asset-index.txt", "\n".join(sorted(assets)))
        for name in selected:
            output.writestr(name, assets[name])



def build_main_menu(base_pak, filenames, current_patches, diagnostics):
    assets = read_base_assets(base_pak, {}, select=candidate_asset)
    for path in assets.keys() & current_patches.keys():
        assets[path] = current_patches[path]
    try:
        return menu_assets(assets, installed_mods(filenames))
    except (ValueError, struct.error) as error:
        write_diagnostics(assets, diagnostics)
        raise ValueError(f"{error}. Menu assets were collected in {diagnostics}") from error
