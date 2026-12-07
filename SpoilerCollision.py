"""Replace oversized stock spoiler boxes with fitted box sets for UE 4.27."""
import struct

from PakKit import CookedBlueprint, pack, unpack
from SpoilerCollisionProfiles import PROFILES, STOCK_HASHES
from VehicleHandling import name_at, property_at, property_list, typed

MESH_DIRECTORY = "UnderTheSandREDUX/Content/_ITEMS/Spoilers/Meshes"
SPOILER_SOURCE_HASHES = {
    f"{MESH_DIRECTORY}/{mesh}{extension}": digest
    for mesh, hashes in STOCK_HASHES.items()
    for extension, digest in zip((".uasset", ".uexp"), hashes)
}


def replace_box_array(package, shapes):
    _, length, start = package.export_entry("BodySetup")
    original = package.exports[start:start + length]
    fields, tag_end = property_list(package, original)
    aggregate = typed(fields, "AggGeom", "StructProperty", "KAggregateGeom")
    arrays, _ = property_list(package, original, aggregate.value, aggregate.end)
    boxes = typed(arrays, "BoxElems", "ArrayProperty", "StructProperty")
    _, inner = property_at(package, original, boxes.value + 4, boxes.end)
    if set(arrays) != {"BoxElems"} or (inner.kind, inner.subtype) != ("StructProperty", "KBoxElem"):
        raise ValueError("Unexpected spoiler collision aggregate")
    if unpack("i", original, boxes.value)[0] != 1 or inner.end != boxes.end:
        raise ValueError("Expected a single stock spoiler collision box")
    template = original[inner.value:inner.end]
    properties, terminator = property_list(package, template)
    mode = typed(properties, "CollisionEnabled", "ByteProperty")
    if terminator + 8 != len(template) or name_at(package, template, mode.value) != "ECollisionEnabled::QueryAndPhysics":
        raise ValueError("Unexpected stock spoiler box flags")
    center = typed(properties, "Center", "StructProperty", "Vector").value
    rotation = typed(properties, "Rotation", "StructProperty", "Rotator").value
    dimensions = [typed(properties, axis, "FloatProperty").value for axis in "XYZ"]

    parts = bytearray()
    for location, size, angles in shapes:
        box = bytearray(template)
        struct.pack_into("<3f", box, center, *location)
        struct.pack_into("<3f", box, rotation, *angles)
        for offset, value in zip(dimensions, size):
            struct.pack_into("<f", box, offset, value)
        parts += box

    # The physics bulk payload is inline, with an absolute file offset in the
    # header. Move its pointer along with the array; copy the cooked data verbatim.
    bulk = tag_end + 48
    flag, count, stored, offset = unpack("IIIq", original, bulk)
    payload = bulk + struct.calcsize("<IIIq")
    if (flag != 0x48 or count != stored or payload + stored != len(original)
            or offset != len(package.header) + start + payload
            or original[payload + 13:payload + 21] != b"NXS\x01MESH"):
        raise ValueError("Unexpected inline PhysX layout in spoiler BodySetup")

    growth = len(parts) - len(template)
    body = bytearray(original)
    struct.pack_into("<q", body, bulk + 12, offset + growth)
    # Tagged property size fields follow the two serialized FNames. The
    # aggregate and inner struct have a 49-byte header, the array has 33.
    for tag, size_header in ((aggregate, 49), (boxes, 33), (inner, 49)):
        struct.pack_into("<i", body, tag.value - size_header + 16, tag.end - tag.value + growth)
    body[boxes.value:boxes.value + 4] = pack("i", len(shapes))
    body[inner.value:inner.end] = parts
    package.replace_export("BodySetup", body)


def build_spoiler_collision(assets, *, meshes=PROFILES):
    patches = {}
    for mesh, shapes in PROFILES.items():
        if mesh not in meshes:
            continue
        header, exports = (f"{MESH_DIRECTORY}/{mesh}{extension}" for extension in (".uasset", ".uexp"))
        package = CookedBlueprint(assets[header], assets[exports])
        replace_box_array(package, shapes)
        patches[header], patches[exports] = package.header, package.exports
    return patches
