"""Correct the artist name on the Late Night Luxury cassette."""

import re
import struct

from MainMenuMods import localization_entries, parse_fstring
from PakKit import read_base_assets, unpack


CONTENT = "UnderTheSandREDUX/Content/"
CASSETTES = CONTENT + "_ITEMS/Cassettes/"
ARTIST = re.compile(r"\b(The )(One )(Top )(Percent)\b", re.IGNORECASE | re.ASCII)
ARTIST_BYTES = tuple(
    (codec, re.compile("The One Top Percent".encode(codec), re.IGNORECASE))
    for codec in ("utf-8", "utf-16-le")
)


def cassette_asset(path):
    if not path.startswith(CONTENT):
        return False
    stem, _, extension = path.lower().rpartition(".")
    if extension == "locres":
        return True
    return extension in {"uasset", "uexp"} and (
        path.startswith(CASSETTES) or any(name in stem.rsplit("/", 1)[-1] for name in (
            "cassette", "magnitola", "recordplayer", "soundtrack", "latenightluxury",
        ))
    )


def patch_cassette_export(data):
    """Patch complete Unreal strings in place to preserve export and payload offsets."""
    changed = bytearray(data)
    for codec, pattern in ARTIST_BYTES:
        for match in pattern.finditer(data):
            start, end = match.span()
            if start < 4:
                continue
            length, = unpack("i", data, start - 4)
            if (length < 0) != (codec == "utf-16-le"):
                continue
            try:
                value, _ = parse_fstring(data, start - 4)
            except (UnicodeError, ValueError):
                continue
            if ARTIST.match(value):
                artist = data[start:end].decode(codec)
                changed[start:end] = ARTIST.sub(r"\1\3\2\4", artist).encode(codec)
    return bytes(changed)


def patch_cassette_localization(data):
    if not any(pattern.search(data) for _, pattern in ARTIST_BYTES):
        return data
    changed = bytearray(data)
    for start, end, value in localization_entries(data) or ():
        if ARTIST.search(value):
            length, = unpack("i", data, start)
            codec = "utf-16-le" if length < 0 else "utf-8"
            fixed = ARTIST.sub(r"\1\3\2\4", value)
            changed[start + 4:end] = (fixed + "\0").encode(codec)
    return bytes(changed)


def build_cassette_names(base_pak):
    assets = read_base_assets(base_pak, {}, select=cassette_asset)
    patches = {}
    for path, data in assets.items():
        if path.lower().endswith(".locres"):
            try:
                corrected = patch_cassette_localization(data)
            except (UnicodeError, ValueError, struct.error):
                continue
            if corrected != data:
                patches[path] = corrected
        if path.lower().endswith(".uexp"):
            header = path[:-5] + ".uasset"
            if header not in assets:
                continue
            corrected = patch_cassette_export(data)
            if corrected != data:
                patches[header] = assets[header]
                patches[path] = corrected
    return patches
