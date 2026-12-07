"""Garage Workshop v0.8.5 patches for the player's home garage."""
from __future__ import annotations

import math as geometry
import re
import struct

from AppearanceOutfits import patch_appearance_outfits
from GarageAppearance import add_imports, append_level_actor, bp_class, patch_controller, patch_creator, patch_table
from VehicleHandling import property_list

from PakKit import (
    CookedBlueprint,
    EXPORT_RECORD_SIZE,
    branch_false,
    context,
    copied,
    field,
    final_call,
    jump,
    op,
    pack,
    peek,
    raw,
    unpack,
    virtual_call,
)

PROJECT = "UnderTheSandREDUX"
# Recognize previous combined builds so they can be backed up on upgrade.
GARAGE_FEATURE_PAK = re.compile(
    r"UnderTheSand_(?:GarageHoist(?:WithWheelRack)?|EngineHoist|GarageWheelRack|SteeringWheelRack|GarageDisplays|GarageWorkshop)(?:_v[0-9]+\.[0-9]+\.[0-9]+)?_[0-9]+_P\.pak",
    re.IGNORECASE,
)
GARAGE = f"{PROJECT}/Content/_MAPS/HeroHouse/CHUNK_HeroHouse_New"
ITEM = f"{PROJECT}/Content/_ITEMS/__ITEM_Parent"
CONTROLLER = f"{PROJECT}/Content/_HERO/CONT_Hero"
APPEARANCE = f"{PROJECT}/Content/_HUD/CharacterScreen/WBP_CharacterCreator"
GARAGE_SOURCE_HASHES = {
    CONTROLLER + ".uasset": "1c56adcc78a89a08cf91fc372ed79ca4c2fe67f84f787d55823880673bb3fdff",
    CONTROLLER + ".uexp": "96e24bda5123ddeadf824b8723a0eabf185b6737190b6d2cec4cad9e875fe5a9",
    APPEARANCE + ".uasset": "31f55e616726818f234ea9019a5b8e6ff817082f9629c5c4e13715fcdeb093c8",
    APPEARANCE + ".uexp": "9adb81b99778c3adade24a33c881cda83ec7299b5b591c71730ecde5cf9df5dc",
    GARAGE + ".umap": "0cf05e4b941689742f10765c0776a523122422e9fd18bd3b177d6371a779c2fe",
    GARAGE + ".uexp": "55cfc0cb3267e4dcf937ae6a0eba8112cb09aed59968fa500b45cd9528bd32d3",
    ITEM + ".uasset": "7fce3437546b64af1b9239e40519e8695c779d836de9da092a7577c66e266901",
    ITEM + ".uexp": "e09c13a72ed7813e7beeaceaa5c2565939139a4a730bb3478fb58fdca9a359a6",
}
SOCKET = "socEngine"
HOIST_TAG = "UTS_GarageEngineHoist"
GRAPH = "ExecuteUbergraph___ITEM_Parent"
RESTORE_RADIUS_CM = 20.0
RESTORE_ANGLE_DEGREES = 2.0
LEGACY_RESTORE_RADIUS_CM = 2.0
CREATE_ZONES = "CreateInteractiveZones"
LOAD_CALLBACKS = ("Loaded", "ActorLoaded")
CRANE_MESH = "SM_Prop_EngineCrane_01_Preset"
# Both cranes use this socket offset. The home garage uses the crane near the
# player's saved position and the steering wheel rack.
CRANE_SOCKET_OFFSET = (0.0, 65.373, 62.8859)
GARAGE_SOCKET_POSITION = (4933.61, -696286.89, 210.33)
# Align with the SIERRA bays, halfway along the row from the ’98 to the trailer.
HAMSTER_BAY = (3759.95, -696415.56, 105.0)
HAMSTER_FACING = (0.0, -180.0, 0.0)
# Saved engine positions before v0.1.6 and after its snap to the other crane.
LEGACY_ENGINE_POSITIONS = (
    (3554.05713, -691707.0, 182.97603),
    (3553.11548, -691708.375, 170.32693),
)


WHEEL_SOCKET = "socSteeringWheel"
RACK_TAG = "UTS_GarageWheelRack"
SLOT_TAG = "UTS_GarageWheelSlot"
RACK_RESTORE_RADIUS_CM = 2.0
# Display the reference three-spoke wheel with its single spoke down.
RACK_ROTATION = (90.0, 0.0, 90.0)
RACK_POSITIONS = tuple(
    (x, 21.0, z)
    for z, columns in ((61.0, (-136, -68, 0, 68, 136)),
                       (0.0, (-102, -34, 34, 102)),
                       (-61.0, (-136, -68, 0, 68, 136)))
    for x in columns
)


def replace_export_payload(package, index, payload):
    record = package.export_offset + (index - 1) * EXPORT_RECORD_SIZE
    size, absolute = unpack("qq", package.header, record + 28)
    start = absolute - len(package.header)
    growth = len(payload) - size
    package.exports[start:start + size] = payload
    struct.pack_into("<q", package.header, record + 28, len(payload))
    for index in range(package.export_count):
        offset_field = package.export_offset + index * EXPORT_RECORD_SIZE + 36
        offset = unpack("q", package.header, offset_field)[0]
        if offset > absolute:
            struct.pack_into("<q", package.header, offset_field, offset + growth)
    bulk_offset = unpack("q", package.header, 169)[0]
    struct.pack_into("<q", package.header, 169, bulk_offset + growth)


def append_preview_component(garage, actor_index, root_index, label, mesh, payload):
    """Clone the map's native instance-component export layout and preload dependencies."""
    donor_index = 2157  # A map-authored instance StaticMeshComponent on BP_Door_Universal5.
    donor = garage.export_offset + (donor_index - 1) * EXPORT_RECORD_SIZE
    header = garage.header
    record = bytearray(header[donor:donor + EXPORT_RECORD_SIZE])
    mesh_class, _, template = unpack("iii", record)
    if (mesh_class, template) != (garage.ref("StaticMeshComponent"), garage.ref("Default__StaticMeshComponent")):
        raise ValueError("The map instance component template changed")

    actor = garage.export_offset + (actor_index - 1) * EXPORT_RECORD_SIZE
    dep_count, dep_start = unpack("ii", header, 185)
    actor_first, serialize_first, create_group, _, _ = unpack("5i", header, actor + 84)
    depends_map = unpack("i", header, 73)[0]
    if depends_map != garage.export_offset + garage.export_count * EXPORT_RECORD_SIZE:
        raise ValueError("Unexpected map export table")
    if dep_start + dep_count * 4 != len(header):
        raise ValueError("Unexpected map preload table")

    new_index = garage.export_count + 1
    dependency_slot = actor_first + serialize_first + create_group
    header[dep_start + dependency_slot * 4:dep_start + dependency_slot * 4] = pack("i", new_index)
    struct.pack_into("<i", header, actor + 92, create_group + 1)

    component_deps = pack("6i", mesh, garage.ref("MAT_Trans_Green"),
                          root_index, mesh_class, template, actor_index)
    header.extend(component_deps)
    struct.pack_into("<i", header, 185, dep_count + 1 + len(component_deps) // 4)
    extra_header = EXPORT_RECORD_SIZE + 4 + 4 + len(component_deps)
    for i in range(garage.export_count):
        old_record = garage.export_offset + i * EXPORT_RECORD_SIZE
        size, absolute = unpack("qq", header, old_record + 28)
        struct.pack_into("<q", header, old_record + 36, absolute + extra_header)
        old_dep = unpack("i", header, old_record + 84)[0]
        if old_dep >= dependency_slot and old_record != actor:
            struct.pack_into("<i", header, old_record + 84, old_dep + 1)

    payload_offset = len(header) + EXPORT_RECORD_SIZE + 4 + len(garage.exports) - 4
    struct.pack_into("<i", record, 12, actor_index)
    record[16:24] = garage.fname(label)
    struct.pack_into("<qq", record, 28, len(payload), payload_offset)
    struct.pack_into("<5i", record, 84, dep_count + 1, 0, 3, 2, 1)

    # DependsMap contains one empty array per export in this map.
    auxiliary_start = unpack("i", header, 165)[0]
    if auxiliary_start != depends_map + garage.export_count * 4:
        raise ValueError("Unexpected map dependency layout")
    header[auxiliary_start:auxiliary_start] = bytes(4)
    header[depends_map:depends_map] = record
    struct.pack_into("<i", header, 73, depends_map + EXPORT_RECORD_SIZE)
    for field_at in (165, 189):
        struct.pack_into("<i", header, field_at, unpack("i", header, field_at)[0] + EXPORT_RECORD_SIZE + 4)
    struct.pack_into("<i", header, 24, len(header))
    struct.pack_into("<q", header, 169, payload_offset + len(payload))
    for count_at in (57, 113):
        struct.pack_into("<i", header, count_at, new_index)
    garage.export_count = new_index
    garage.exports[-4:-4] = payload


def export_payload(package, index):
    record = package.export_offset + (index - 1) * EXPORT_RECORD_SIZE
    size, absolute = unpack("qq", package.header, record + 28)
    start = absolute - len(package.header)
    if not 0 <= start <= start + size <= len(package.exports):
        raise ValueError(f"Invalid garage export {index}")
    return bytes(package.exports[start:start + size])


def find_garage_hoist(garage):
    """Resolve the root and actor of the home garage crane."""
    mesh_tag = garage.fname("StaticMesh") + garage.fname("ObjectProperty") + pack("iiB", 4, 0, 0)
    mesh_tag += pack("i", garage.ref(CRANE_MESH))
    mesh_component = garage.ref("StaticMeshComponent")
    root_tag = garage.fname("RootComponent") + garage.fname("ObjectProperty") + pack("iiB", 4, 0, 0)

    def transform_property(payload, prop, kind, default):
        tag = garage.fname(prop) + garage.fname("StructProperty") + pack("ii", 12, 0)
        tag += garage.fname(kind) + bytes(17)
        start = payload.find(tag)
        if start < 0:
            return default
        return unpack("fff", payload, start + len(tag))

    candidates = []
    for root in range(1, garage.export_count + 1):
        record = garage.export_offset + (root - 1) * EXPORT_RECORD_SIZE
        class_ref, _, _, actor = unpack("iiii", garage.header, record)
        if class_ref != mesh_component or not 0 < actor <= garage.export_count:
            continue
        payload = export_payload(garage, root)
        if mesh_tag not in payload or root_tag + pack("i", root) not in export_payload(garage, actor):
            continue
        location = transform_property(payload, "RelativeLocation", "Vector", None)
        if location is None:
            continue
        pitch, yaw, roll = transform_property(payload, "RelativeRotation", "Rotator", (0., 0., 0.))
        if abs(pitch) > 0.01 or abs(roll) > 0.01:
            continue
        scale = transform_property(payload, "RelativeScale3D", "Vector", (1., 1., 1.))
        x, y, z = (offset * axis for offset, axis in zip(CRANE_SOCKET_OFFSET, scale))
        radians = geometry.radians(yaw)
        cs, sn = geometry.cos(radians), geometry.sin(radians)
        position = (location[0] + cs*x - sn*y, location[1] + sn*x + cs*y, location[2] + z)
        candidates.append((geometry.dist(position, GARAGE_SOCKET_POSITION), actor, root, position))

    matches = [entry for entry in candidates if entry[0] <= RESTORE_RADIUS_CM]
    if len(matches) != 1:
        locations = ", ".join(
            f"root {root} at {tuple(round(v, 2) for v in position)} ({distance:.1f} cm away)"
            for distance, _, root, position in sorted(candidates)
        )
        raise ValueError(f"Expected one crane at the home garage socket, found {len(matches)}. "
                         f"Candidate sockets: {locations or 'none found'}")
    _, actor, root, position = matches[0]
    print(f"Matched garage hoist root {root} at {tuple(round(v, 2) for v in position)}")
    return actor, root


def patch_hoist(garage):
    """Add a hidden stock-material preview on the original crane socket."""
    garage.append_names(["ComponentTags", SOCKET, HOIST_TAG, "Interaction", "ECR_Block",
                         "GarageHoistPreview", "Tags", "ECollisionEnabled::NoCollision"])
    name = garage.fname
    none = name("None")

    def tag(prop, typ, payload, extra=b""):
        return name(prop) + name(typ) + pack("ii", len(payload), 0) + extra + bytes(1) + payload

    def structure(prop, typ, payload):
        return tag(prop, "StructProperty", payload, name(typ) + bytes(16))

    def array(prop, typ, payload):
        return tag(prop, "ArrayProperty", payload, name(typ))

    def collision(channels, disabled=False):
        entries = b""
        for channel, response in channels:
            entries += tag("Channel", "NameProperty", name(channel))
            entries += tag("Response", "ByteProperty", name(response), name("ECollisionResponse")) + none
        responses = array("ResponseArray", "StructProperty", pack("i", len(channels)) +
                          structure("ResponseArray", "ResponseChannel", entries))
        profile = tag("CollisionProfileName", "NameProperty", name("Custom"))
        enabled = tag("CollisionEnabled", "ByteProperty", name("ECollisionEnabled::NoCollision"),
                      name("ECollisionEnabled")) if disabled else b""
        return structure("BodyInstance", "BodyInstance",
                         enabled + profile + structure("CollisionResponses", "CollisionResponse",
                                                       responses + none) + none)

    actor, root = find_garage_hoist(garage)
    root_payload = export_payload(garage, root)
    actor_payload = export_payload(garage, actor)
    # Both stock exports end in a None tag followed by native trailing data.
    root_end = len(root_payload) - 16
    actor_end = len(actor_payload) - 12
    if actor_payload[actor_end:actor_end+8] != none or root_payload[root_end:root_end+8] != none:
        raise ValueError("Unexpected property terminator on the matched garage hoist")

    tags = array("ComponentTags", "NameProperty", pack("i", 2) + name(SOCKET) + name(HOIST_TAG))
    use_component_collision = tag("bUseDefaultCollision", "BoolProperty", b"", bytes(1))
    root_props = collision([("Interaction", "ECR_Block")]) + tags + use_component_collision
    replace_export_payload(garage, root, root_payload[:root_end] + root_props + root_payload[root_end:])

    new_index = garage.export_count + 1
    actor_props = array("InstanceComponents", "ObjectProperty", pack("ii", 1, new_index))
    actor_props += array("Tags", "NameProperty", pack("i", 1) + name(HOIST_TAG))
    replace_export_payload(garage, actor, actor_payload[:actor_end] + actor_props + actor_payload[actor_end:])

    mesh = garage.ref("SM_Item_Engine_VRUM_1_NEW")
    material = garage.ref("MAT_Trans_Green")
    preview = tag("StaticMesh", "ObjectProperty", pack("i", mesh))
    preview += array("OverrideMaterials", "ObjectProperty", pack("i", 8) + pack("i", material) * 8)
    preview += tag("Mobility", "ByteProperty", name("EComponentMobility::Movable"),
                   name("EComponentMobility"))
    preview += use_component_collision
    preview += collision([("Interaction", "ECR_Block"), ("Visibility", "ECR_Ignore"),
                          ("Camera", "ECR_Ignore")], disabled=True)
    preview += tag("AttachParent", "ObjectProperty", pack("i", root))
    preview += tag("AttachSocketName", "NameProperty", name(SOCKET))
    preview += tag("bVisible", "BoolProperty", b"", bytes(1))
    preview += tags
    preview += tag("CreationMethod", "EnumProperty", name("EComponentCreationMethod::Instance"),
                   name("EComponentCreationMethod"))
    preview += none + root_payload[-8:]
    append_preview_component(garage, actor, root, "GarageHoistPreview", mesh, preview)


# Rack mesh rail tops are at local Z 17.9, 93.2 and 165.0 cm.
# The largest stock tire collision hull is 97.79 cm across. Raise the shelf
# pitch above that diameter and preserve the starter tire's rail offset.
TIRE_FRAME_Z_SCALE = 1.42
TIRE_CLEARANCE_Z = 279.870575 - 147.274109 - 93.2
TIRE_ROWS = (17.9, 93.2, 165.0)
TIRE_COLUMNS = (-70., -35., 0., 35., 70.)
TIRE_SOCKET = "socTire"
TIRE_RACK_TAG = "UTS_GarageTireRack"
TIRE_SLOT_TAG = "UTS_GarageTireSlot"
TIRE_RACK_ROOTS = (2958, 2957, 2956)
TIRE_START_ROOTS = (2414, 2417, 2418)
# Old starter centers relative to the left rack root, before the taller frame.
TIRE_START_X = (-62.623047, -29.893555, 7.239746)
TIRE_START_TAGS = tuple(f"UTS_StarterTire{i+1}" for i in range(3))


def patch_rack(garage, tires=False):
    """Add the rack displays to the original garage map."""
    rack, rack_root = (2071, TIRE_RACK_ROOTS[0]) if tires else (253, 1360)
    socket, rack_tag, slot_tag = ((TIRE_SOCKET, TIRE_RACK_TAG, TIRE_SLOT_TAG)
                                  if tires else (WHEEL_SOCKET, RACK_TAG, SLOT_TAG))
    label_prefix = "GarageTirePreview" if tires else "GarageWheelPreview"
    slot_labels = [f"{label_prefix}{i+1:02d}" for i in range(45 if tires else len(RACK_POSITIONS))]
    garage.append_names(["ComponentTags", "Interaction", "ECR_Block", "Tags", "ECollisionEnabled::NoCollision",
                         "bAbsoluteScale", socket, rack_tag, slot_tag, *TIRE_START_TAGS, *slot_labels])
    name = garage.fname
    none = name("None")

    def tag(prop, typ, payload, extra=b""):
        return name(prop) + name(typ) + pack("ii", len(payload), 0) + extra + bytes(1) + payload

    def structure(prop, typ, payload):
        return tag(prop, "StructProperty", payload, name(typ) + bytes(16))

    def array(prop, typ, payload):
        return tag(prop, "ArrayProperty", payload, name(typ))

    def collision(channels, disabled=False):
        entries = b""
        for channel, response in channels:
            entries += tag("Channel", "NameProperty", name(channel))
            entries += tag("Response", "ByteProperty", name(response), name("ECollisionResponse")) + none
        responses = array("ResponseArray", "StructProperty", pack("i", len(channels)) +
                          structure("ResponseArray", "ResponseChannel", entries))
        profile = tag("CollisionProfileName", "NameProperty", name("Custom"))
        enabled = tag("CollisionEnabled", "ByteProperty", name("ECollisionEnabled::NoCollision"),
                      name("ECollisionEnabled")) if disabled else b""
        return structure("BodyInstance", "BodyInstance",
                         enabled + profile + structure("CollisionResponses", "CollisionResponse",
                                                       responses + none) + none)

    def original_payload(index, expected_size):
        record = garage.export_offset + (index - 1) * EXPORT_RECORD_SIZE
        size, absolute = unpack("qq", garage.header, record + 28)
        if size != expected_size:
            raise ValueError("Unexpected garage map export size")
        start = absolute - len(garage.header)
        return bytes(garage.exports[start:start + size])

    # Reuse the serialization trailer of a stock map-authored mesh component.
    component_trailer = original_payload(2700, 167)[-8:]
    use_component_collision = tag("bUseDefaultCollision", "BoolProperty", b"", bytes(1))
    material = garage.ref("MAT_Trans_Green")
    interaction_collision = collision([("Interaction", "ECR_Block")] + [
        (channel, "ECR_Ignore") for channel in
        ("Visibility", "Camera", "Pawn", "Vehicle", "WorldStatic", "WorldDynamic", "PhysicsBody", "Destructible")
    ], disabled=True)
    positions = RACK_POSITIONS
    rotation = RACK_ROTATION
    if tires:
        location_tag = structure("RelativeLocation", "Vector", bytes(12))[:-12]

        def location(payload):
            if payload.count(location_tag) != 1:
                raise ValueError("The tire rack transform changed")
            return unpack("fff", payload, payload.index(location_tag) + len(location_tag))

        roots = [original_payload(index, 106) for index in TIRE_RACK_ROOTS]
        origins = [location(payload) for payload in roots]
        ox, oy, oz = origins[0]
        for index, payload in zip(TIRE_RACK_ROOTS, roots):
            if payload[-16:-8] != none or name("StaticMesh") not in payload:
                raise ValueError("Unexpected tire rack component")
            scale = structure("RelativeScale3D", "Vector", pack("fff", 1, 1, TIRE_FRAME_Z_SCALE))
            replace_export_payload(garage, index, payload[:-16] + scale + payload[-16:])
        positions = [(x - ox + column, y - oy - 0.25,
                      (z - oz + TIRE_CLEARANCE_Z) / TIRE_FRAME_Z_SCALE + rail)
                     for x, y, z in origins for rail in TIRE_ROWS for column in TIRE_COLUMNS]
        rotation = (0., -90., 0.)
        # Move only the three upright starter spawners to the matching seats.
        for index, column in zip(TIRE_START_ROOTS, TIRE_COLUMNS):
            payload = original_payload(index, 837)
            x, y, z = location(payload)
            if abs(y - oy + 0.25) > 0.1 or abs(z - 279.870575) > 0.1:
                raise ValueError("Unexpected starter tire placement")
            at = payload.index(location_tag) + len(location_tag)
            xyz = pack("fff", ox + column, y, oz + TIRE_ROWS[1] * TIRE_FRAME_Z_SCALE + TIRE_CLEARANCE_Z)
            replace_export_payload(garage, index, payload[:at] + xyz + payload[at+12:])
    rack_payload = original_payload(rack, 70 if tires else 309)
    if rack_payload[-12:-4] != none:
        raise ValueError("The original garage wall stand properties changed")
    first_slot = garage.export_count + 1
    slots = range(first_slot, first_slot + len(slot_labels))
    rack_props = array("InstanceComponents", "ObjectProperty", pack("i", len(slots)) +
                       b"".join(pack("i", slot) for slot in slots))
    rack_props += array("Tags", "NameProperty", pack("i", 1) + name(rack_tag))
    replace_export_payload(garage, rack, rack_payload[:-12] + rack_props + rack_payload[-12:])

    # This numbered import is the stock #01 wheel. The runtime swaps in the held mesh.
    wheel_mesh = -1071
    import_base = unpack("i", garage.header, 69)[0]
    wheel_name, wheel_number = unpack("ii", garage.header, import_base + (-wheel_mesh - 1) * 28 + 20)
    if (garage.names[wheel_name], wheel_number) != ("SM_Item_SteeringWheel", 2):
        raise ValueError("The default steering wheel mesh import changed")
    if tires:
        wheel_mesh = garage.ref("SM_Item_WheelTire_1_new")
    wheel_tags = array("ComponentTags", "NameProperty", pack("i", 2) + name(socket) + name(slot_tag))
    for index, (label, position) in enumerate(zip(slot_labels, positions)):
        preview = tag("StaticMesh", "ObjectProperty", pack("i", wheel_mesh))
        preview += array("OverrideMaterials", "ObjectProperty", pack("i", 8) + pack("i", material) * 8)
        preview += tag("Mobility", "ByteProperty", name("EComponentMobility::Movable"), name("EComponentMobility"))
        if tires:
            preview += tag("bAbsoluteScale", "BoolProperty", b"", bytes([1]))
        preview += use_component_collision + interaction_collision
        preview += tag("AttachParent", "ObjectProperty", pack("i", rack_root))
        preview += structure("RelativeLocation", "Vector", pack("fff", *position))
        preview += structure("RelativeRotation", "Rotator", pack("fff", *rotation))
        preview += tag("bVisible", "BoolProperty", b"", bytes(1))
        if tires and 5 <= index < 8:
            preview += array("ComponentTags", "NameProperty", pack("i", 3) + name(socket) +
                             name(slot_tag) + name(TIRE_START_TAGS[index-5]))
        else:
            preview += wheel_tags
        preview += tag("CreationMethod", "EnumProperty", name("EComponentCreationMethod::Instance"),
                       name("EComponentCreationMethod"))
        preview += none + component_trailer
        append_preview_component(garage, rack, rack_root, label, wheel_mesh, preview)


def patch_hamster_parking(garage):
    """Use a stock car-start actor so the last-driven Hamster uses the garage."""
    label = "BP_Car_Start_Hamster"
    car_class = "CAR_Hamster_C"
    add_imports(garage, bp_class("/Game/_CARS/Hamster/CAR_Hamster", car_class))
    garage.append_names([label])
    level_record, _, _ = garage.export_entry("PersistentLevel")
    donor_record, _, _ = garage.export_entry("BP_Car_Start2")
    level = (level_record - garage.export_offset) // EXPORT_RECORD_SIZE + 1
    donor = (donor_record - garage.export_offset) // EXPORT_RECORD_SIZE + 1
    if unpack("i", garage.header, donor_record)[0] != garage.ref("BP_Car_Start_C"):
        raise ValueError("Unexpected garage parking marker class")

    marker = bytearray(export_payload(garage, donor))
    marker_props, _ = property_list(garage, marker)
    donor_root, = unpack("i", marker, marker_props["RootComponent"].value)
    donor_ghost, = unpack("i", marker, marker_props["meshGhost"].value)
    actor, root, ghost = range(garage.export_count + 1, garage.export_count + 4)
    car = garage.ref(car_class)
    old_car, = unpack("i", marker, marker_props["CarClass"].value)
    for prop, ref in (("meshGhost", ghost), ("DefaultSceneRoot", root), ("RootComponent", root), ("CarClass", car)):
        struct.pack_into("<i", marker, marker_props[prop].value, ref)
    components = marker_props["BlueprintCreatedComponents"].value
    if unpack("3i", marker, components) != (2, donor_root, donor_ghost):
        raise ValueError("Unexpected garage parking marker components")
    struct.pack_into("<2i", marker, components + 4, root, ghost)

    placement = bytearray(export_payload(garage, donor_root))
    placement_props, _ = property_list(garage, placement)
    struct.pack_into("<3f", placement, placement_props["RelativeLocation"].value, *HAMSTER_BAY)
    struct.pack_into("<3f", placement, placement_props["RelativeRotation"].value, *HAMSTER_FACING)

    preview = bytearray(export_payload(garage, donor_ghost))
    preview_props, _ = property_list(garage, preview)
    old_mesh, = unpack("i", preview, preview_props["StaticMesh"].value)
    # Retain the stock component layout without showing the donor car's mesh.
    struct.pack_into("<i", preview, preview_props["StaticMesh"].value, 0)
    struct.pack_into("<i", preview, preview_props["AttachParent"].value, root)

    preload = unpack("i", garage.header, 189)[0]
    remap = {donor: actor, donor_root: root, donor_ghost: ghost, old_car: car}
    entries = []
    for source, outer, name, payload in (
        (donor, level, label, marker),
        (donor_root, actor, "DefaultSceneRoot", placement),
        (donor_ghost, actor, "meshGhost", preview),
    ):
        record = garage.export_offset + (source - 1) * EXPORT_RECORD_SIZE
        first, *groups = unpack("5i", garage.header, record + 84)
        deps = list(unpack(f"{sum(groups)}i", garage.header, preload + first * 4))
        if source == donor_ghost:
            if deps[0] != old_mesh or groups[0] != 0 or groups[1] < 1:
                raise ValueError("Unexpected garage parking preview dependencies")
            deps.pop(0)
            groups[1] -= 1
        entries.append((source, outer, name, payload, groups, tuple(remap.get(dep, dep) for dep in deps)))
    append_level_actor(garage, level, entries, export_payload, replace_export_payload)


def patch_map(garage, *, hoist=True, wheels=True, tires=True, appearance=True, hamster=True):
    if wheels:
        patch_rack(garage)
    if tires:
        patch_rack(garage, tires=True)
    if hoist:
        patch_hoist(garage)
    if appearance:
        patch_table(garage, export_payload, replace_export_payload)
    if hamster:
        patch_hamster_parking(garage)


def add_native_imports(blueprint, functions, existing_dependencies):
    """Append native function imports and their graph serialization dependencies."""
    reused = [name for name, _ in functions if name in blueprint.imports]
    functions = [(name, owner) for name, owner in functions if name not in blueprint.imports]
    blueprint.append_names([name for name, _ in functions])
    import_offset = unpack("i", blueprint.header, 69)[0]
    template = import_offset + (-blueprint.ref("K2_GetActorLocation") - 1) * 28
    function_type = blueprint.header[template:template + 16]
    records = b"".join(function_type + pack("i", blueprint.ref(owner)) + blueprint.fname(name)
                       for name, owner in functions)
    dependencies = [blueprint.ref(name) for name in (*existing_dependencies, *reused)]
    dependencies.extend(-len(blueprint.imports) - index - 1 for index in range(len(functions)))
    graph, _, _ = blueprint.export_entry(GRAPH)
    dep_count, dep_offset = unpack("ii", blueprint.header, 185)
    first, serialize, _, _, _ = unpack("5i", blueprint.header, graph + 84)
    if first != 0 or dep_offset + dep_count * 4 != len(blueprint.header):
        raise ValueError("The item Blueprint dependencies changed")
    existing = set(unpack("i" * serialize, blueprint.header, dep_offset))
    dependencies = list(dict.fromkeys(ref for ref in dependencies if ref not in existing))
    refs = pack("i" * len(dependencies), *dependencies)
    insert_at = dep_offset + serialize * 4
    blueprint.header[insert_at:insert_at] = refs
    struct.pack_into("<i", blueprint.header, 185, dep_count + len(dependencies))
    struct.pack_into("<i", blueprint.header, graph + 88, serialize + len(dependencies))
    for index in range(blueprint.export_count):
        record = blueprint.export_offset + index * EXPORT_RECORD_SIZE
        offset = unpack("q", blueprint.header, record + 36)[0]
        struct.pack_into("<q", blueprint.header, record + 36, offset + len(records) + len(refs))
        dep = unpack("i", blueprint.header, record + 84)[0]
        if dep >= serialize and record != graph:
            struct.pack_into("<i", blueprint.header, record + 84, dep + len(dependencies))
    for at in (61, 73, 165, 189):
        struct.pack_into("<i", blueprint.header, at, unpack("i", blueprint.header, at)[0] + len(records))
    struct.pack_into("<i", blueprint.header, 24, len(blueprint.header) + len(records))
    struct.pack_into("<q", blueprint.header, 169,
                     unpack("q", blueprint.header, 169)[0] + len(records) + len(refs))
    struct.pack_into("<i", blueprint.header, 65, len(blueprint.imports) + len(functions))
    blueprint.header[blueprint.export_offset:blueprint.export_offset] = records
    blueprint.export_offset += len(records)
    blueprint.imports.extend(name for name, _ in functions)


def add_graph_dependency(blueprint, function):
    """Make the receiver's Ubergraph available for a new cooked function call."""
    record, _, _ = blueprint.export_entry(function)
    dep_count, dep_start = unpack("ii", blueprint.header, 185)
    first, serialization = unpack("ii", blueprint.header, record + 84)
    if first < 0 or dep_start + dep_count * 4 != len(blueprint.header):
        raise ValueError(f"The {function} preload table changed")
    existing = unpack("i" * serialization, blueprint.header, dep_start + first * 4)
    if 1 in existing:
        return
    insertion = first + serialization
    at = dep_start + insertion * 4
    blueprint.header[at:at] = pack("i", 1)
    struct.pack_into("<i", blueprint.header, record + 88, serialization + 1)
    struct.pack_into("<i", blueprint.header, 185, dep_count + 1)
    struct.pack_into("<i", blueprint.header, 24, len(blueprint.header))
    struct.pack_into("<q", blueprint.header, 169, unpack("q", blueprint.header, 169)[0] + 4)
    for i in range(blueprint.export_count):
        item = blueprint.export_offset + i * EXPORT_RECORD_SIZE
        struct.pack_into("<q", blueprint.header, item + 36, unpack("q", blueprint.header, item + 36)[0] + 4)
        index = unpack("i", blueprint.header, item + 84)[0]
        if item != record and index >= insertion:
            struct.pack_into("<i", blueprint.header, item + 84, index + 1)


def add_graph_bridge(blueprint, function, script_relative, *entry_points):
    add_graph_dependency(blueprint, function)
    _, _, start = blueprint.export_entry(function)
    script = start + script_relative
    size = unpack("i", blueprint.exports, script - 4)[0]
    terminal = script + size - 3
    if blueprint.exports[terminal:terminal + 3] != bytes([0x04, 0x0B, 0x53]):
        raise ValueError(f"The {function} function terminator changed")
    # Existing branches still land here and pass through to the new call.
    blueprint.exports[terminal:terminal + 2] = bytes([0x0B, 0x0B])
    calls = raw(b"")
    for entry_point in entry_points:
        calls += op(0x46, raw(pack("i", 1), 8), op(0x1D, raw(pack("i", entry_point))), op(0x16))
    blueprint.extend_ubergraph(function, script, calls + op(0x04, op(0x0B)))


def patch_mount(blueprint, *, hoist_enabled=True, wheels=True, tires=True):
    """Patch the interactions for the enabled garage displays."""
    add_native_imports(blueprint, [
        ("ComponentHasTag", "ActorComponent"),
        ("ActorHasTag", "Actor"),
        ("GetSocketLocation", "SceneComponent"),
        ("Vector_Distance", "KismetMathLibrary"),
        ("LessEqual_FloatFloat", "KismetMathLibrary"),
        ("BooleanOR", "KismetMathLibrary"),
        ("BooleanAND", "KismetMathLibrary"),
        ("Add_VectorVector", "KismetMathLibrary"),
        ("Not_PreBool", "KismetMathLibrary"),
        ("GetAllActorsWithTag", "GameplayStatics"),
        ("GetChildComponent", "SceneComponent"),
        ("SetStaticMesh", "StaticMeshComponent"),
        ("SetCollisionEnabled", "PrimitiveComponent"),
        ("IsSimulatingPhysics", "SceneComponent"),
        ("SetSimulatePhysics", "PrimitiveComponent"),
        ("GetSocketRotation", "SceneComponent"),
        ("K2_GetActorRotation", "Actor"),
        ("EqualEqual_RotatorRotator", "KismetMathLibrary"),
        ("DoesSocketExist", "SceneComponent"),
        ("K2_GetComponentLocation", "SceneComponent"),
    ], ("GetAllActorsOfClass", "SetVisibility", "K2_AttachToComponent", "SetCastShadow", "EqualEqual_ObjectObject"))
    blueprint.append_names([SOCKET, HOIST_TAG, WHEEL_SOCKET, RACK_TAG, SLOT_TAG, TIRE_SOCKET, TIRE_RACK_TAG, TIRE_SLOT_TAG, *TIRE_START_TAGS])
    item_class = 66  # __ITEM_Parent_C is a local export.
    class_record, _, _ = blueprint.export_entry("__ITEM_Parent_C")
    if (class_record - blueprint.export_offset) // EXPORT_RECORD_SIZE + 1 != item_class:
        raise ValueError("The parent item class index changed")

    script_offset = 13331
    _, _, graph_start = blueprint.export_entry(GRAPH)
    declarations = blueprint.exports[graph_start:script_offset - 8]

    def graph_field(name, number=0):
        name_record = pack("ii", blueprint.names.index(name), number)
        offset = declarations.find(name_record, 8)
        while offset != -1:
            kind, instance = unpack("ii", declarations, offset - 8)
            if instance == 0 and 0 <= kind < len(blueprint.names):
                if blueprint.names[kind].endswith("Property"):
                    return field(blueprint, name, 1, number)
            offset = declarations.find(name_record, offset + 1)
        raise ValueError(f"The item graph does not declare {name} (FName instance {number})")

    def local(name, number=0):
        return op(0x00, graph_field(name, number))

    def set_local(name, value, number=0):
        prop = graph_field(name, number)
        return op(0x0F, prop, op(0x00, prop), value)

    def integer(value):
        return op(0x1D, raw(pack("i", value)))

    def literal_name(name):
        return op(0x21, raw(blueprint.fname(name), 12))

    def member(name):
        return field(blueprint, name, item_class)

    def math(name, *args):
        return final_call(blueprint, 0x68, name, *args)

    def array_call(name, *args, result=None):
        library = op(0x20, raw(pack("i", blueprint.ref("Default__KismetArrayLibrary")), 8))
        return context(blueprint, library, final_call(blueprint, 0x1C, name, *args), result)

    def on(source, name, *args, result=None):
        return context(blueprint, source, final_call(blueprint, 0x1C, name, *args), result)

    component = local("K2Node_CustomEvent_ToComponent", 2)
    hoist = local("K2Node_CustomEvent_ToActor", 2)
    position_name = "CallFunc_K2_GetActorLocation_ReturnValue"
    count_name = "CallFunc_Array_Length_ReturnValue"
    counter_name = "Temp_int_Loop_Counter_Variable"
    candidate = local("CallFunc_Array_Get_Item", 2)
    socket_name = literal_name(SOCKET)
    # The graph already declares this TArray<AActor*> for its stock actor scans.
    actors = local("CallFunc_GetAttachedActors_OutActors")
    counter = local(counter_name)
    count = local(count_name)
    socket_position = local(position_name)
    source_class = op(0x20, raw(pack("i", item_class), 8))

    root_name = "CallFunc_K2_GetRootComponent_ReturnValue"
    zone = local(root_name)

    def read_socket(root):
        return set_local(position_name, on(root, "GetSocketLocation", socket_name,
                                           result=graph_field(position_name)))

    init = op(0x31, actors, op(0x32))
    init += math("GetAllActorsOfClass", op(0x17), source_class, actors)
    init += set_local(count_name, array_call("Array_Length", actors,
                                            result=graph_field(count_name)))
    rewind = set_local(counter_name, integer(0))
    gather_items = init
    init = gather_items + rewind
    is_hoist = on(component, "ComponentHasTag", literal_name(HOIST_TAG),
                  result=graph_field("CallFunc_IsValid_ReturnValue"))

    end_vm = unpack("i", blueprint.exports, script_offset - 8)[0] - 1
    continue_vm = 0x10D8
    always_mount = copied(blueprint, 19106, 19167, 41)
    stock_path = always_mount + jump(continue_vm)
    query_collision = copied(blueprint, 27467, 27509, 38)
    # The save controller omits items with a named attachment socket from
    # SavedItems. The map crane has no saved parent item to store them under.
    attach_parent = final_call(blueprint, 0x1C, "GetAttachParentActor")
    attached_socket = member("NowAttachedToSocket")
    clear_socket = op(0x0F, attached_socket, op(0x01, attached_socket), literal_name("None"))
    save_as_world_item = clear_socket + query_collision + copied(blueprint, 30609, 30653, 40)
    attached_to_hoist = math("EqualEqual_ObjectObject", attach_parent, hoist)
    custom_mount = always_mount + branch_false(continue_vm, attached_to_hoist)
    custom_mount += save_as_world_item + jump(continue_vm)

    has_next = math("Less_IntInt", counter, count)
    get_candidate = array_call("Array_Get", actors, counter, candidate)
    find_name = "CallFunc_Array_Find_ReturnValue"
    engine_socket = local("CallFunc_Array_Get_Item")
    def slot_blockers(owner):
        parent = on(candidate, "GetAttachParentActor", result=graph_field("K2Node_CustomEvent_ToActor", 2))
        return [
            (raw(b""), math("IsValid", candidate)),
            (raw(b""), math("EqualEqual_ObjectObject", parent, owner)),
        ]

    zone_owner_name = "CallFunc_GetAttachParentActor_ReturnValue"
    zone_owner = local(zone_owner_name)

    def scan_slot(start_vm, if_open, if_occupied, checks, setup=init):
        test_vm = start_vm + setup.vm
        advance_vm = test_vm + 5 + has_next.vm + get_candidate.vm
        advance_vm += sum(before.vm + 5 + test.vm for before, test in checks) + if_occupied.vm
        advance = set_local(counter_name, math("Add_IntInt", counter, integer(1))) + jump(test_vm)
        open_vm = advance_vm + advance.vm
        check = setup + branch_false(open_vm, has_next) + get_candidate
        for before, test in checks:
            check += before + branch_false(advance_vm, test)
        return check + if_occupied + advance + if_open

    check = raw(b"")
    if hoist_enabled:
        mount_start = end_vm + 5 + is_hoist.vm
        mount_slot = scan_slot(mount_start, custom_mount, jump(continue_vm), slot_blockers(hoist))
        check = branch_false(mount_start + mount_slot.vm, is_hoist) + mount_slot

    def visibility(show):
        return on(zone, "SetCollisionEnabled", op(0x24, raw(bytes([int(show)])))) + on(
            zone, "SetVisibility", op(0x27 if show else 0x28), op(0x28),
        )

    def locate_hoist():
        set_socket = set_local("CallFunc_Array_Get_Item", socket_name)
        own_sockets = op(0x01, member("CanAttachTo_Sockets"))
        find_in_item = set_local(find_name, array_call("Array_Find", own_sockets, engine_socket,
                                                       result=graph_field(find_name)))
        accepts_socket = math("NotEqual_IntInt", local(find_name), integer(-1))
        gather = op(0x31, actors, op(0x32)) + math("GetAllActorsWithTag", op(0x17),
                                                 literal_name(HOIST_TAG), actors)
        gather += set_local(count_name, array_call("Array_Length", actors, result=graph_field(count_name)))
        get_root = array_call("Array_Get", actors, integer(0), candidate)
        get_root += set_local(zone_owner_name, candidate)
        get_root += set_local(root_name, on(zone_owner, "K2_GetRootComponent", result=graph_field(root_name)))
        return [
            (set_socket + find_in_item, accepts_socket),
            (gather, math("Less_IntInt", integer(0), count)),
            (get_root, math("IsValid", zone)),
        ]

    def guarded_size(phases):
        return sum(before.vm + 5 + condition.vm for before, condition in phases)

    def guarded(phases, exit_vm):
        program = raw(b"")
        for before, condition in phases:
            program += before + branch_false(exit_vm, condition)
        return program

    def garage_preview(start_vm, show):
        exit_early = op(0x04, op(0x0B))
        get_child = set_local(root_name, on(zone, "GetChildComponent", integer(0), result=graph_field(root_name)))
        phases = locate_hoist()
        phases.append((get_child, math("IsValid", zone)))
        prefix_vm = guarded_size(phases)
        hide = visibility(False)
        if show:
            mesh = peek(blueprint, op(0x01, member("StaticMesh")),
                        field(blueprint, "StaticMesh", blueprint.ref("StaticMeshComponent")))
            success_name = "CallFunc_DoesSocketExist_ReturnValue"
            install_mesh = set_local(success_name, on(zone, "SetStaticMesh", mesh,
                                                       result=graph_field(success_name)))
            slot = scan_slot(start_vm + prefix_vm + hide.vm,
                             install_mesh + visibility(True) + exit_early, exit_early, slot_blockers(zone_owner))
        else:
            slot = raw(b"")
        exit_vm = start_vm + prefix_vm + hide.vm + slot.vm
        return guarded(phases, exit_vm) + hide + slot + exit_early

    def restore_mount(start_vm):
        """Restore a saved engine or recover one displaced by an older build."""
        finish = op(0x04, op(0x0B))
        no_code = raw(b"")
        false = op(0x28)
        mesh = op(0x01, member("StaticMesh"))
        had_physics = "CallFunc_IsValid_ReturnValue"
        attached = "CallFunc_DoesSocketExist_ReturnValue"

        def float_value(value):
            return op(0x1E, raw(pack("f", value)))

        def byte_value(value):
            return op(0x24, raw(bytes([value])))

        actor_position = final_call(blueprint, 0x1C, "K2_GetActorLocation")

        def near_position(position, radius):
            distance = math("Vector_Distance", position, actor_position)
            return math("LessEqual_FloatFloat", distance, float_value(radius))

        should_restore = near_position(socket_position, RESTORE_RADIUS_CM)
        for position in LEGACY_ENGINE_POSITIONS:
            saved_position = op(0x23, raw(pack("fff", *position)))
            should_restore = math("BooleanOR", should_restore,
                                  near_position(saved_position, LEGACY_RESTORE_RADIUS_CM))
        angle_matches = math("EqualEqual_RotatorRotator",
                             final_call(blueprint, 0x1C, "K2_GetActorRotation"),
                             on(zone, "GetSocketRotation", socket_name),
                             float_value(RESTORE_ANGLE_DEGREES))
        phases = [
            (no_code, math("Not_PreBool", op(0x01, member("InHand")))),
            (no_code, math("Not_PreBool", math("IsValid", attach_parent))),
            *locate_hoist(),
            (no_code, on(zone, "DoesSocketExist", socket_name, result=graph_field(attached))),
            (read_socket(zone), should_restore),
            (no_code, angle_matches),
            (no_code, math("IsValid", mesh)),
        ]

        blockers = slot_blockers(zone_owner)
        item_root = final_call(blueprint, 0x1C, "K2_GetRootComponent")
        phases.append((no_code, math("IsValid", item_root)))

        restore = set_local(had_physics, on(mesh, "IsSimulatingPhysics", literal_name("None"),
                                           result=graph_field(had_physics)))
        restore += on(mesh, "SetSimulatePhysics", false)
        # Snap location and rotation, preserve the original world scale, and
        # leave the physics bodies unwelded so normal pickup can detach it.
        restore += set_local(attached, on(item_root, "K2_AttachToComponent", zone, socket_name,
                                         byte_value(2), byte_value(2), byte_value(1), false,
                                         result=graph_field(attached)))
        success = save_as_world_item + finish
        rollback = on(mesh, "SetSimulatePhysics", local(had_physics)) + finish

        scan_at = start_vm + guarded_size(phases)
        # Measure the scan with an empty success body to locate the attach code.
        restore_at = scan_at + scan_slot(scan_at, no_code, finish, blockers).vm
        rollback_at = restore_at + restore.vm + 5 + local(attached).vm + success.vm
        restore += branch_false(rollback_at, local(attached)) + success + rollback
        scan = scan_slot(scan_at, restore, finish, blockers)
        end = scan_at + scan.vm
        return guarded(phases, end) + scan + finish

    socket_local = local("CallFunc_Array_Get_Item")
    find_socket = set_local(find_name, array_call(
        "Array_Find", peek(blueprint, candidate, member("CanAttachTo_Sockets")),
        socket_local, result=graph_field(find_name),
    ))
    candidate_position = on(candidate, "K2_GetActorLocation", result=graph_field(position_name))
    def boolean(value):
        return op(0x27 if value else 0x28)

    def byte(value):
        return op(0x24, raw(bytes([value])))

    def rack_visibility(show):
        return on(zone, "SetCollisionEnabled", byte(show)) + on(
            zone, "SetVisibility", boolean(show), boolean(False),
        )

    exit_early = op(0x04, op(0x0B))
    mesh_component = op(0x01, member("StaticMesh"))
    held_mesh = peek(blueprint, mesh_component, field(blueprint, "StaticMesh", blueprint.ref("StaticMeshComponent")))

    def set_preview_mesh():
        success_name = "CallFunc_DoesSocketExist_ReturnValue"
        return set_local(success_name, on(zone, "SetStaticMesh", held_mesh,
                                          result=graph_field(success_name)))

    # Rack slots are independent movable components. Mount to their origins so the
    # original actor transform is saved as an ordinary world item by the stock game.
    own_sockets = op(0x01, member("CanAttachTo_Sockets"))
    find_wheel_socket = set_local(find_name, array_call("Array_Find", own_sockets, socket_local,
                                                        result=graph_field(find_name)))
    accepts_wheel = math("NotEqual_IntInt", local(find_name), integer(-1))
    self_actor = op(0x17)

    def has_tag(target, tag_name):
        return on(target, "ComponentHasTag", tag_name, result=graph_field("CallFunc_IsValid_ReturnValue"))

    def remember_slot_position(target):
        return set_local(position_name, on(target, "K2_GetComponentLocation",
                                           result=graph_field(position_name)))

    def within_slot(other_position, radius):
        return math("LessEqual_FloatFloat", math("Vector_Distance", socket_position, other_position),
                    op(0x1E, raw(pack("f", radius))))

    def occupancy_tests(radius):
        return [
            (raw(b""), math("IsValid", candidate)),
            (raw(b""), math("Not_PreBool", math("EqualEqual_ObjectObject", candidate, self_actor))),
            (raw(b""), math("Not_PreBool", peek(blueprint, candidate, member("InHand")))),
            (find_socket, math("NotEqual_IntInt", local(find_name), integer(-1))),
            (raw(b""), within_slot(candidate_position, radius)),
        ]

    def attach_wheel(target):
        item_root = final_call(blueprint, 0x1C, "K2_GetRootComponent")
        return (
            on(mesh_component, "SetSimulatePhysics", boolean(False)) +
            on(item_root, "K2_AttachToComponent", target, literal_name("None"),
               byte(2), byte(2), byte(1), boolean(False)) +
            on(mesh_component, "SetCollisionEnabled", byte(1)) +
            copied(blueprint, 30609, 30653, 40) +  # Block the stock Interaction trace.
            on(mesh_component, "SetCastShadow", boolean(True))
        )

    def mount_slot_type(socket, slot_tag, radius):
        set_wheel_socket = set_local("CallFunc_Array_Get_Item", literal_name(socket))
        wheel_tests = occupancy_tests(radius)
        clicked_slot = has_tag(component, literal_name(slot_tag))
        rack_mount_start = end_vm + check.vm + 5 + clicked_slot.vm
        wheel_slot_setup = set_wheel_socket + remember_slot_position(component)
        rack_mount = scan_slot(
            rack_mount_start + wheel_slot_setup.vm,
            virtual_call(blueprint, "DetachFromHand", boolean(False)) + attach_wheel(component) + jump(continue_vm),
            jump(continue_vm),
            wheel_tests,
        )
        stock_at = rack_mount_start + wheel_slot_setup.vm + rack_mount.vm
        return branch_false(stock_at, clicked_slot) + wheel_slot_setup + rack_mount

    racks = []
    if wheels:
        racks.append((WHEEL_SOCKET, RACK_TAG, SLOT_TAG, 22.))
    if tires:
        racks.append((TIRE_SOCKET, TIRE_RACK_TAG, TIRE_SLOT_TAG, 31.))
    for socket, _, slot_tag, radius in racks:
        check += mount_slot_type(socket, slot_tag, radius)
    check += stock_path

    def rack_lifecycle(start_vm, action, socket, owner_tag, slot_tag, radius):
        set_wheel_socket = set_local("CallFunc_Array_Get_Item", literal_name(socket))
        wheel_tests = occupancy_tests(radius)
        rack_name, slot_name = literal_name(owner_tag), literal_name(slot_tag)
        rack_root_name = "CallFunc_GetComponentByClass_ReturnValue"
        rack_root = local(rack_root_name)
        slot_index = local(counter_name, 2)
        gather_rack = op(0x31, actors, op(0x32)) + math("GetAllActorsWithTag", self_actor, rack_name, actors)
        gather_rack += set_local(count_name, array_call("Array_Length", actors, result=graph_field(count_name)))
        get_rack_root = array_call("Array_Get", actors, integer(0), candidate) + set_local(
            rack_root_name, on(candidate, "K2_GetRootComponent", result=graph_field(rack_root_name)),
        )
        phases = [(set_wheel_socket + find_wheel_socket, accepts_wheel)]
        if action == "restore":
            can_restore = math("Not_PreBool", op(0x01, member("InHand")))
            phases.extend([
                (raw(b""), can_restore),
                (raw(b""), math("Not_PreBool", op(0x01, member("IsSelling")))),
                (raw(b""), math("Not_PreBool",
                                math("IsValid", final_call(blueprint, 0x1C, "GetAttachParentActor")))),
            ])
        phases.extend([
            (gather_rack, math("Less_IntInt", integer(0), count)),
            (get_rack_root, math("IsValid", rack_root)),
        ])
        reset_slot = set_local(counter_name, integer(0), 2)
        if action in ("restore", "show"):
            reset_slot += gather_items
        prefix_vm = sum(before.vm + 5 + condition.vm for before, condition in phases)
        loop_at = start_vm + prefix_vm + reset_slot.vm
        get_slot = set_local(root_name, on(rack_root, "GetChildComponent", slot_index,
                                           result=graph_field(root_name)))
        valid = math("IsValid", zone)
        tagged = has_tag(zone, slot_name)
        body_at = loop_at + get_slot.vm + 5 + valid.vm + 5 + tagged.vm

        hide = rack_visibility(False)
        position = remember_slot_position(zone)
        if action == "show":
            body_head = hide + position
            available = set_preview_mesh() + rack_visibility(True)
            snapshot = scan_slot(body_at + body_head.vm, available, jump(0), wheel_tests, setup=rewind)
            next_at = body_at + body_head.vm + snapshot.vm
            body = body_head + scan_slot(body_at + body_head.vm, available, jump(next_at), wheel_tests, setup=rewind)
        elif action == "restore":
            at_saved_position = within_slot(final_call(blueprint, 0x1C, "K2_GetActorLocation"), RACK_RESTORE_RADIUS_CM)
            if socket == TIRE_SOCKET:
                # Recognize an unchanged upright starter in an older save only
                # at the corresponding seat, relative to the streamed map.
                actor_pos = final_call(blueprint, 0x1C, "K2_GetActorLocation")
                upright = math("EqualEqual_RotatorRotator",
                               final_call(blueprint, 0x1C, "K2_GetActorRotation"),
                               op(0x22, raw(pack("fff", 0., -90., 0.))), op(0x1E, raw(pack("f", 2.))))
                for tag_name, old_x, column in zip(TIRE_START_TAGS, TIRE_START_X, TIRE_COLUMNS):
                    delta = (old_x - column, 0., TIRE_ROWS[1] * (1. - TIRE_FRAME_Z_SCALE))
                    old_pos = math("Add_VectorVector", socket_position, op(0x23, raw(pack("fff", *delta))))
                    near = math("LessEqual_FloatFloat", math("Vector_Distance", old_pos, actor_pos),
                                op(0x1E, raw(pack("f", 2.))))
                    match = math("BooleanAND", has_tag(zone, literal_name(tag_name)), near)
                    at_saved_position = math("BooleanOR", at_saved_position, math("BooleanAND", upright, match))
            scan_at = body_at + position.vm + 5 + at_saved_position.vm
            recover = attach_wheel(zone) + exit_early
            next_at = scan_at + scan_slot(scan_at, recover, jump(0), wheel_tests, setup=rewind).vm
            body = position + branch_false(next_at, at_saved_position)
            body += scan_slot(scan_at, recover, jump(next_at), wheel_tests, setup=rewind)
        else:
            body = hide
            next_at = body_at + body.vm

        advance = set_local(counter_name, math("Add_IntInt", slot_index, integer(1)), 2) + jump(loop_at)
        finish_at = next_at + advance.vm
        prefix = raw(b"")
        for before, condition in phases:
            prefix += before + branch_false(finish_at, condition)
        if body_at + body.vm != next_at:
            raise ValueError("Unexpected wheel rack loop size")
        return (prefix + reset_slot + get_slot + branch_false(finish_at, valid) +
                branch_false(next_at, tagged) + body + advance + exit_early)

    program = check

    def append_section(section, **kwargs):
        nonlocal program
        entry = end_vm + program.vm
        program += section(entry, **kwargs)
        return entry

    show_calls, hide_calls, restore_calls, load_calls = [], [], [], []
    if hoist_enabled:
        show_calls.append(append_section(garage_preview, show=True))
        hide_calls.append(append_section(garage_preview, show=False))
        restore_calls.append(append_section(restore_mount))
        load_calls.extend(restore_calls)

    def rack_callbacks(action, entries):
        for socket, owner, slot, radius in racks:
            entry = append_section(rack_lifecycle, action=action, socket=socket, owner_tag=owner,
                                   slot_tag=slot, radius=radius)
            entries.append(entry)
            if action == "restore" and socket == TIRE_SOCKET:
                load_calls.append(entry)

    rack_callbacks("show", show_calls)
    rack_callbacks("hide", hide_calls)
    rack_callbacks("restore", restore_calls)

    def tagged_display(actor, tags):
        tests = [on(actor, "ActorHasTag", literal_name(tag),
                    result=graph_field("CallFunc_IsValid_ReturnValue")) for tag in tags]
        test = tests[0]
        for other in tests[1:]:
            test = math("BooleanOR", test, other)
        return test

    rack_tags = [owner for _, owner, _, _ in racks]

    # Keep both bytecode sizes so all stock jump targets stay valid.
    filler = local(counter_name)

    def redirect(start, stop, vm_size, target, padding):
        replacement = jump(target) + padding
        remaining = vm_size - replacement.vm
        replacement += raw(bytes([0x0B]) * remaining)
        if (len(replacement.disk), replacement.vm) != (stop - start, vm_size):
            raise ValueError("Unexpected hoist interaction hook size")
        blueprint.exports[start:stop] = replacement.disk

    redirect(19106, 19167, 41, end_vm, filler + filler + filler + op(0x20, raw(pack("i", 0), 8)))

    def allow_display_removal(start_vm, start, stop, vm_size, resume):
        # Keep the stock inventory checks, shake and detachment. Only the
        # condition that recognizes a mounted item differs for the hoist.
        get_parent = set_local(zone_owner_name, attach_parent)
        on_display = tagged_display(zone_owner, rack_tags) if racks else None
        if hoist_enabled:
            on_hoist = tagged_display(zone_owner, [HOIST_TAG])
            on_display = math("BooleanOR", on_hoist, on_display) if racks else on_hoist
        phases = [(get_parent, math("IsValid", zone_owner)), (raw(b""), on_display)]
        proceed = jump(resume)
        stock_at = start_vm + guarded_size(phases) + proceed.vm
        stock = copied(blueprint, start, stop, vm_size)
        redirect(start, stop, vm_size, start_vm, filler + filler)
        return guarded(phases, stock_at) + proceed + stock + jump(resume)

    append_section(allow_display_removal, start=29265, stop=29333, vm_size=52, resume=0x2C72)
    append_section(allow_display_removal, start=29584, stop=29652, vm_size=52, resume=0x2D75)

    parent_name = "CallFunc_GetAttachParentActor_ReturnValue"
    parent = local(parent_name)
    has_parent = math("IsValid", parent)

    def rack_pickup(start_vm, stock_start, stock_end, stock_vm, resume_vm, detach):
        get_parent = set_local(parent_name, final_call(blueprint, 0x1C, "GetAttachParentActor"))
        is_rack = tagged_display(parent, rack_tags)
        stock_at = start_vm + get_parent.vm + 10 + has_parent.vm + is_rack.vm + detach.vm
        return (get_parent + branch_false(stock_at, has_parent) + branch_false(stock_at, is_rack) +
                detach + copied(blueprint, stock_start, stock_end, stock_vm) + jump(resume_vm))

    # A short interaction also removes a displayed wheel when inventory has room.
    if racks:
        inventory_check = copied(blueprint, 15467, 15570, 0x65F - 0x604)
        free_inventory = local("CallFunc_Get_Inventory_Is_NotFull_NotFull")
        finish = jump(0x3CAD)
        detach = inventory_check + branch_false(0x3CAD, free_inventory)
        detach += virtual_call(blueprint, "DetachItemFrom") + finish
        tap_at = append_section(rack_pickup, stock_start=15203, stock_end=15268, stock_vm=49,
                                resume_vm=0x571, detach=detach)
        redirect(15203, 15268, 49, tap_at, filler + filler)

    blueprint.extend_ubergraph(GRAPH, script_offset, program)
    add_graph_bridge(blueprint, "ShowInteractiveZones", 3410, *show_calls)
    add_graph_bridge(blueprint, "HideInteractiveZones", 2096, *hide_calls)
    add_graph_bridge(blueprint, CREATE_ZONES, 763, *restore_calls)
    # Loose-item reconstruction and the save interface have separate callbacks.
    # Run after each callback's stock code, when the engine state can be ready.
    if load_calls:
        for callback in LOAD_CALLBACKS:
            add_graph_bridge(blueprint, callback, 32, *load_calls)



def build_garage_workshop(assets, *, hoist=True, wheels=True, tires=True, appearance=True,
                          appearance_gear=False, hamster=True):
    patches = {}
    work = []
    if hoist or wheels or tires or appearance or hamster:
        work.append((GARAGE, ".umap", patch_map, dict(hoist=hoist, wheels=wheels, tires=tires,
                                                    appearance=appearance, hamster=hamster)))
    if hoist or wheels or tires:
        work.append((ITEM, ".uasset", patch_mount, dict(hoist_enabled=hoist, wheels=wheels, tires=tires)))
    if appearance:
        work.extend(((CONTROLLER, ".uasset", patch_controller, {}), (APPEARANCE, ".uasset", patch_creator, {})))
    for stem, extension, patch, options in work:
        header, exports = stem + extension, stem + ".uexp"
        package = CookedBlueprint(assets[header], assets[exports])
        patch(package, **options)
        if stem == APPEARANCE and appearance_gear:
            patch_appearance_outfits(package)
        patches[header], patches[exports] = package.header, package.exports
    return patches
