"""Add the bedside appearance editor to the cooked Garage Workshop packages."""

import struct

from PakKit import (
    EXPORT_RECORD_SIZE, branch_false, context, copied, field, final_call,
    jump, op, pack, peek, raw, unpack, virtual_call,
)

CORE = "/Script/CoreUObject"
ENGINE = "/Script/Engine"
UMG = "/Script/UMG"
CREATOR_PATH = "/Game/_HUD/CharacterScreen/WBP_CharacterCreator"
CREATOR = "WBP_CharacterCreator_C"
PICTURE = "SM_Prop_Art_Standing_01"
PICTURE_TAG = "UTS_GarageAppearancePicture"
PICTURE_LOCATION = (5965.0, -695611.0, 244.3869)


def add_imports(package, imports, graph_name=None):
    """Append verified UE4 import records and, for scripts, preload references."""
    package.append_names(list(dict.fromkeys(
        value for kind, script, name, owner in imports for value in (kind, script, name)
    )))
    records = bytearray()
    added = []
    for kind, script, name, owner in imports:
        if name in package.imports:
            continue
        outer = package.ref(owner) if owner else 0
        records += package.fname(script) + package.fname(kind) + pack("i", outer) + package.fname(name)
        package.imports.append(name)
        added.append(package.ref(name))

    header = package.header
    deps = bytes()
    if graph_name:
        graph, _, _ = package.export_entry(graph_name)
        count, offset = unpack("ii", header, 185)
        first, size = unpack("ii", header, graph + 84)
        if first != 0 or offset + count * 4 != len(header):
            raise ValueError("Unexpected appearance graph preload layout")
        deps = pack("i" * len(added), *added)
        at = offset + size * 4
        header[at:at] = deps
        struct.pack_into("<i", header, 185, count + len(added))
        struct.pack_into("<i", header, graph + 88, size + len(added))
        for index in range(package.export_count):
            record = package.export_offset + index * EXPORT_RECORD_SIZE
            first_dep = unpack("i", header, record + 84)[0]
            if record != graph and first_dep >= size:
                struct.pack_into("<i", header, record + 84, first_dep + len(added))

    for index in range(package.export_count):
        at = package.export_offset + index * EXPORT_RECORD_SIZE + 36
        struct.pack_into("<q", header, at, unpack("q", header, at)[0] + len(records) + len(deps))
    for at in (61, 73, 165, 189):
        struct.pack_into("<i", header, at, unpack("i", header, at)[0] + len(records))
    struct.pack_into("<q", header, 169, unpack("q", header, 169)[0] + len(records) + len(deps))
    struct.pack_into("<i", header, 65, len(package.imports))
    header[package.export_offset:package.export_offset] = records
    package.export_offset += len(records)
    struct.pack_into("<i", header, 24, len(header))


def bp_class(path, name):
    return [("Package", CORE, path, None), ("BlueprintGeneratedClass", ENGINE, name, path)]


def patch_table(garage, export_payload, replace_export):
    table = 1809   # SM_Prop_Clothes_Bench_01 beside the garage bed.
    label = "GarageAppearancePicture"
    add_imports(garage, [
        ("Package", CORE, f"/Game/PolygonTown/Meshes/Props/{PICTURE}", None),
        ("StaticMesh", ENGINE, PICTURE, f"/Game/PolygonTown/Meshes/Props/{PICTURE}"),
    ])
    garage.append_names([PICTURE_TAG, label, "Tags", "ECR_Block", "ECR_Ignore",
                         "ECollisionEnabled::QueryOnly"])
    name = garage.fname
    none = name("None")

    def tag(prop, typ, value, extra=b""):
        return name(prop) + name(typ) + pack("ii", len(value), 0) + extra + bytes(1) + value

    def array(prop, typ, value):
        return tag(prop, "ArrayProperty", value, name(typ))

    def structure(prop, typ, value):
        return tag(prop, "StructProperty", value, name(typ) + bytes(16))

    # Both the look and the interact traces use Visibility. Limit the
    # picture to that query channel so it stays clear of physics and movement.
    channels = ("WorldStatic", "WorldDynamic", "Pawn", "Camera", "PhysicsBody",
                "Vehicle", "Destructible", "Visibility")
    response_entries = b""
    for channel in channels:
        response_entries += tag("Channel", "NameProperty", name(channel))
        response = "ECR_Block" if channel == "Visibility" else "ECR_Ignore"
        response_entries += tag("Response", "ByteProperty", name(response), name("ECollisionResponse")) + none
    responses = array("ResponseArray", "StructProperty", pack("i", len(channels)) +
                      structure("ResponseArray", "ResponseChannel", response_entries))
    body = tag("CollisionProfileName", "NameProperty", name("Custom"))
    body += tag("CollisionEnabled", "ByteProperty", name("ECollisionEnabled::QueryOnly"), name("ECollisionEnabled"))
    body += structure("CollisionResponses", "CollisionResponse", responses + none) + none

    # Use the native StaticMeshActor layout. The level's actor array, rather
    # than the table's instance-component array, registers the picture.
    mesh = garage.ref(PICTURE)
    actor = garage.export_count + 1
    component = actor + 1
    picture = tag("StaticMesh", "ObjectProperty", pack("i", mesh))
    picture += structure("RelativeLocation", "Vector", pack("fff", *PICTURE_LOCATION))
    picture += structure("RelativeRotation", "Rotator", pack("fff", 0, 180, 0))
    picture += structure("RelativeScale3D", "Vector", pack("fff", .6154497, .6154497, .6154497))
    picture += tag("bUseDefaultCollision", "BoolProperty", b"", bytes([0]))
    picture += structure("BodyInstance", "BodyInstance", body) + none + bytes(8)
    actor_payload = tag("StaticMeshComponent", "ObjectProperty", pack("i", component))
    actor_payload += tag("RootComponent", "ObjectProperty", pack("i", component))
    actor_payload += array("Tags", "NameProperty", pack("i", 1) + name(PICTURE_TAG)) + none + bytes(4)

    level = 1312
    actor_class = garage.ref("StaticMeshActor")
    component_class = garage.ref("StaticMeshComponent")
    actor_template, component_template = (
        unpack("i", garage.header, garage.export_offset + (i - 1) * EXPORT_RECORD_SIZE + 8)[0]
        for i in (2067, 2954)
    )
    append_level_actor(garage, level, (
        (2067, level, label, actor_payload, (0, 1, 3, 1),
         (component, actor_class, actor_template, component_template, level)),
        (2954, actor, "StaticMeshComponent0", picture, (0, 2, 2, 1),
         (mesh, actor_template, component_class, component_template, actor)),
    ), export_payload, replace_export)


def append_level_actor(garage, level, entries, export_payload, replace_export):
    """Add one named level actor and its authored component exports to the garage."""
    actor = garage.export_count + 1
    level_payload = export_payload(garage, level)
    count_at = 970
    count = unpack("i", level_payload, count_at)[0]
    tail = count_at + 4 + count * 4
    refs = unpack(f"{count}i", level_payload, count_at + 4)
    if count not in (717, 718) or 1809 not in refs or 2067 not in refs:
        raise ValueError("Unexpected garage level actor array")
    replace_export(garage, level, level_payload[:count_at] + pack("i", count + 1)
                   + level_payload[count_at + 4:tail] + pack("i", actor) + level_payload[tail:])

    header = garage.header
    old_count = garage.export_count
    export_end = garage.export_offset + old_count * EXPORT_RECORD_SIZE
    depends_map = unpack("i", header, 73)[0]
    auxiliary = unpack("i", header, 165)[0]
    dep_count, dep_start = unpack("ii", header, 185)
    if (depends_map != export_end or auxiliary != depends_map + old_count * 4
            or dep_start + dep_count * 4 != len(header)):
        raise ValueError("Unexpected garage level export layout")

    level_record = garage.export_offset + (level - 1) * EXPORT_RECORD_SIZE
    first, serial, creates = unpack("3i", header, level_record + 84)
    slot = first + serial + creates
    dep_at = dep_start + slot * 4
    header[dep_at:dep_at] = pack("i", actor)
    struct.pack_into("<i", header, level_record + 92, creates + 1)
    first_new_dep = dep_count + 1

    table_growth = len(entries) * (EXPORT_RECORD_SIZE + 4)
    dependencies = tuple(dep for *_, refs in entries for dep in refs)
    header_growth = table_growth + 4 * (1 + len(dependencies))
    for i in range(old_count):
        record = garage.export_offset + i * EXPORT_RECORD_SIZE
        offset = unpack("q", header, record + 36)[0]
        struct.pack_into("<q", header, record + 36, offset + header_growth)
        original = unpack("i", header, record + 84)[0]
        if original >= slot and record != level_record:
            struct.pack_into("<i", header, record + 84, original + 1)

    payload_at = len(header) + 4 * len(dependencies) + table_growth + len(garage.exports) - 4
    records = bytearray()
    payloads = bytearray()
    for donor, outer, name, payload, groups, deps in entries:
        if sum(groups) != len(deps):
            raise ValueError("Unexpected garage actor preload dependencies")
        offset = garage.export_offset + (donor - 1) * EXPORT_RECORD_SIZE
        record = bytearray(header[offset:offset + EXPORT_RECORD_SIZE])
        struct.pack_into("<i", record, 12, outer)
        record[16:24] = garage.fname(name)
        struct.pack_into("<qq", record, 28, len(payload), payload_at)
        struct.pack_into("<5i", record, 84, first_new_dep, *groups)
        records += record
        payloads += payload
        first_new_dep += len(deps)
        payload_at += len(payload)

    header.extend(pack(f"{len(dependencies)}i", *dependencies))
    struct.pack_into("<i", header, 185, first_new_dep)
    header[auxiliary:auxiliary] = bytes(len(entries) * 4)
    header[depends_map:depends_map] = records
    struct.pack_into("<i", header, 73, depends_map + len(records))
    for at in (165, 189):
        struct.pack_into("<i", header, at, unpack("i", header, at)[0] + table_growth)
    struct.pack_into("<i", header, 24, len(header))
    struct.pack_into("<q", header, 169, payload_at)
    garage.export_count = old_count + len(entries)
    for at in (57, 113):
        struct.pack_into("<i", header, at, garage.export_count)
    garage.exports[-4:-4] = payloads


class Graph:
    def __init__(self, package, asset, script):
        self.package = package
        self.name = "ExecuteUbergraph_" + asset
        self.script = script
        self.class_name = asset + "_C"
        class_record, _, _ = package.export_entry(self.class_name)
        self.class_ref = (class_record - package.export_offset) // EXPORT_RECORD_SIZE + 1
        self.program = raw(b"")
        self.end = unpack("i", package.exports, script - 8)[0] - 1

    def imports(self, classes, functions):
        add_imports(self.package, classes + [("Function", CORE, name, owner)
                                            for name, owner in functions], self.name)

    def obj(self, name):
        return op(0x20, raw(pack("i", self.package.ref(name)), 8))

    def local(self, name, number=0):
        return op(0x00, field(self.package, name, 1, number))

    def prop(self, name, owner=None):
        return field(self.package, name, self.package.ref(owner) if owner else self.class_ref)

    def member(self, name, owner=None):
        return op(0x01, self.prop(name, owner))

    def call(self, name, *args):
        return final_call(self.package, 0x68, name, *args)

    def on(self, target, name, *args, result=None):
        function = final_call(self.package, 0x1c, name, *args) if name in self.package.imports else self.virtual(name, *args)
        return context(self.package, target, function, result)

    def virtual(self, name, *args):
        return virtual_call(self.package, name, *args)

    def local_final(self, name):
        record, _, _ = self.package.export_entry(name)
        ref = (record - self.package.export_offset) // EXPORT_RECORD_SIZE + 1
        return op(0x46, raw(pack("i", ref), 8), op(0x16))

    def get(self, target, name, owner):
        return peek(self.package, target, self.prop(name, owner))

    def store_obj(self, name, value):
        return op(0x5f, self.local(name), value)

    def literal_name(self, name):
        return op(0x21, raw(self.package.fname(name), 12))

    def redirect(self, start, stop, vm_size, body, resume=None, pad=None, guard=None):
        """Append a detour while leaving all original instruction addresses valid."""
        entry = self.end + self.program.vm
        old = copied(self.package, start, stop, vm_size)
        if guard is not None:
            self.program += branch_false(entry + 5 + guard.vm + body.vm, guard)
        self.program += body
        if resume is not None:
            self.program += old + jump(resume)
        code = jump(entry) + (pad or raw(b""))
        code += raw(bytes([0x0b]) * (vm_size - code.vm))
        if code.vm != vm_size or len(code.disk) != stop - start:
            raise ValueError("Appearance hook changed the stock instruction footprint")
        self.package.exports[start:stop] = code.disk

    def finish(self, extra_locals=(), actor_array=None, transform_local=None):
        package = self.package
        package.extend_ubergraph(self.name, self.script, self.program)
        if extra_locals:
            self.add_locals(extra_locals, actor_array, transform_local)

    def add_locals(self, locals_, actor_array, transform_local):
        package = self.package
        record, _, start = package.export_entry(self.name)
        # These graph UFunctions begin with the common field header and the
        # IntProperty EntryPoint as the first field. Copy the verified 51-byte
        # FObjectProperty template used for the stock graph's object locals.
        section = package.exports[start:self.script - 8]
        if section[24:40] != package.fname("IntProperty") + package.fname("EntryPoint"):
            raise ValueError("Unexpected appearance graph declaration header")
        donor = section.find(package.fname("ObjectProperty") + package.fname(locals_[0][2]))
        if donor < 0:
            raise ValueError("Missing appearance graph local template")
        template = bytes(section[donor:donor+51])
        new = b"".join(template[:8] + package.fname(name) + template[16:47] + pack("i", package.ref(typ))
                       for name, typ, _ in locals_)
        if transform_local:
            # FStructProperty header matches the game's FTransform graph local.
            new += package.fname("StructProperty") + package.fname(transform_local)
            new += pack("iiiqH", 1, 1, 48, 2, 0) + package.fname("None") + bytes(1)
            new += pack("i", package.ref("Transform"))
        if actor_array:
            donor = section.find(package.fname("ArrayProperty") + package.fname("CallFunc_GetAllActorsOfClass_OutActors"))
            template = bytes(section[donor:donor+98])
            if (donor < 0 or template[47:55] != package.fname("ObjectProperty")
                    or unpack("i", template, 94)[0] != package.ref("BP_MainMenu_Pawn_C")):
                raise ValueError("Unexpected appearance actor array template")
            new += (template[:8] + package.fname(actor_array) + template[16:55]
                    + package.fname(actor_array) + template[63:94] + pack("i", package.ref("Actor")))
        at = self.script - 8
        package.exports[at:at] = new
        struct.pack_into("<i", package.exports, start + 20, unpack("i", section, 20)[0] + len(locals_) + int(bool(actor_array)) + int(bool(transform_local)))
        struct.pack_into("<q", package.header, record + 28, unpack("q", package.header, record + 28)[0] + len(new))
        struct.pack_into("<q", package.header, 169, unpack("q", package.header, 169)[0] + len(new))
        for index in range(package.export_count):
            at = package.export_offset + index * EXPORT_RECORD_SIZE + 36
            offset = unpack("q", package.header, at)[0]
            if offset > len(package.header) + start:
                struct.pack_into("<q", package.header, at, offset + len(new))


def integer(value):
    return op(0x1d, raw(pack("i", value)))


def boolean(value):
    return op(0x27 if value else 0x28)


def byte(value):
    return op(0x24, raw(bytes([value])))


def scalar(value):
    return op(0x1e, raw(pack("f", value)))


def vector(x, y, z):
    return op(0x23, raw(pack("fff", x, y, z)))


SELF = op(0x17)
NULL = op(0x2a)
RETURN = op(0x04, op(0x0b))


def patch_controller(package):
    graph = Graph(package, "CONT_Hero", 12958)
    graph.imports([], [
        ("ActorHasTag", "Actor"), ("SetInputMode_UIOnlyEx", "WidgetBlueprintLibrary"),
        ("LoadAsset_Blocking", "KismetSystemLibrary"),
    ])
    widget_name = "GarageAppearanceWidget"
    package.append_names([PICTURE_TAG, widget_name, "UserWidget", "bShowMouseCursor"])
    if "UserWidget" not in package.imports:
        graph.imports([("Class", CORE, "UserWidget", UMG)], [])
    widget = graph.local(widget_name)
    actor = graph.local("CallFunc_BreakHitResult_HitActor")
    valid = graph.call("IsValid", actor)
    tagged = graph.on(actor, "ActorHasTag", graph.literal_name(PICTURE_TAG),
                      result=field(package, "CallFunc_DoesImplementInterface_ReturnValue", 1))
    library = graph.obj("Default__WidgetBlueprintLibrary")
    # The creator already imports gameplay classes through FUNC_Casts. Load
    # its class on demand to avoid a reciprocal cooked preload dependency.
    class_path = f"{CREATOR_PATH}.{CREATOR}".encode("ascii") + bytes(1)
    soft_class = op(0x67, op(0x1f, raw(class_path)))
    widget_class = graph.call("LoadAsset_Blocking", soft_class)
    create = graph.on(library, "Create", SELF, widget_class, SELF,
                      result=field(package, widget_name, 1))
    hud = graph.local("CallFunc_GetHud_AsHUD_Game", 4)
    hud_widget = graph.local("CallFunc_GetHud_widGameMain", 4)
    casts = graph.obj("Default__FUNC_Casts_C")
    open_screen = graph.store_obj(widget_name, create)
    activate = graph.on(widget, "AddToViewport", integer(1))
    activate += graph.on(casts, "GetHud", SELF, hud, hud_widget)
    activate += graph.on(hud, "SetVisibleMainHud", boolean(False))
    activate += op(0x14, graph.member("bShowMouseCursor", "PlayerController"), boolean(True))
    activate += graph.on(library, "SetInputMode_UIOnlyEx", SELF, widget, byte(2))
    # Invalid actors and normal interactions continue through the stock trace.
    start = graph.end
    stock_at = start + 5 + valid.vm + 5 + tagged.vm + open_screen.vm
    stock_at += 5 + graph.call("IsValid", widget).vm + activate.vm + RETURN.vm
    graph.program = branch_false(stock_at, valid) + branch_false(stock_at, tagged)
    graph.program += open_screen + branch_false(stock_at, graph.call("IsValid", widget)) + activate + RETURN
    graph.program += copied(package, 21217, 21263, 38) + jump(0x16d5)
    hook = jump(start) + graph.local("CallFunc_DoesImplementInterface_ReturnValue")
    hook += raw(bytes([0x0b]) * (38 - hook.vm))
    if len(hook.disk) != 46:
        raise ValueError("Unexpected garage use trace")
    package.exports[21217:21263] = hook.disk
    look_actor = graph.local("CallFunc_BreakHitResult_HitActor", 2)
    look_test = graph.local("CallFunc_DoesImplementInterface_ReturnValue", 2)
    look_tagged = graph.on(look_actor, "ActorHasTag", graph.literal_name(PICTURE_TAG),
                           result=field(package, "CallFunc_DoesImplementInterface_ReturnValue", 1, 2))
    look_at = graph.end + graph.program.vm
    stock_look = copied(package, 23360, 23406, 38)
    mark = op(0x14, look_test, boolean(True))
    graph.program += branch_false(look_at + 5 + look_tagged.vm + mark.vm + 5, look_tagged)
    graph.program += mark + jump(0x1c34) + stock_look + jump(0x1c34)
    hook = jump(look_at) + look_test
    hook += raw(bytes([0x0b]) * (38 - hook.vm))
    if len(hook.disk) != 46:
        raise ValueError("Unexpected appearance highlight trace")
    package.exports[23360:23406] = hook.disk

    highlight_hud = graph.local("CallFunc_GetHud_AsHUD_Game", 3)
    highlight_widget = graph.local("CallFunc_GetHud_widGameMain", 3)
    hint = op(0x29, raw(bytes([2])), op(0x1f, raw(b"Change Appearance" + bytes(1))))
    show_hint = graph.on(casts, "GetHud", SELF, highlight_hud, highlight_widget)
    show_hint += graph.on(highlight_widget, "HighlightCrosshair", boolean(True), hint)
    show_hint += copied(package, 25124, 25163, 23)
    copied_original = copied(package, 25124, 25163, 23)
    graph.redirect(25124, 25163, 23, show_hint, resume=None, pad=look_test + look_test, guard=look_tagged)
    graph.program += copied_original
    graph.finish([(widget_name, "UserWidget", "CallFunc_Create_ReturnValue")])
def patch_creator(package):
    graph = Graph(package, "WBP_CharacterCreator", 5895)
    classes = [
        ("Class", CORE, "Actor", ENGINE),
        ("Class", CORE, "CameraActor", ENGINE),
        ("Class", CORE, "KismetSystemLibrary", ENGINE),
        ("ScriptStruct", CORE, "Transform", CORE),
        ("Class", CORE, "SkeletalMeshComponent", ENGINE),
        ("Package", CORE, "/Game/ANIM_Char_Idle", None),
        ("AnimSequence", ENGINE, "ANIM_Char_Idle", "/Game/ANIM_Char_Idle"),
        ("WidgetBlueprintLibrary", UMG, "Default__WidgetBlueprintLibrary", "/Script/UMG"),
    ]
    classes += bp_class("/Game/_CHARACTERS/CHAR_Hero_Driver", "CHAR_Hero_Driver_C")
    classes += bp_class("/Game/_WORK/UnrealSaves/BP_SaveController", "BP_SaveController_C")
    classes += bp_class("/Game/_WORK/UnrealSaves/SG_GameSave", "SG_GameSave_C")
    classes += bp_class("/Game/_HERO/BP_Hero", "BP_Hero_C")
    graph.imports(classes, [
        ("IsValid", "KismetSystemLibrary"), ("Conv_BoolToInt", "KismetMathLibrary"),
        ("K2_GetActorLocation", "Actor"), ("K2_DestroyActor", "Actor"),
        ("GetAllActorsWithTag", "GameplayStatics"),
        ("Add_VectorVector", "KismetMathLibrary"), ("MakeTransform", "KismetMathLibrary"),
        ("PlayAnimation", "SkeletalMeshComponent"),
        ("BeginDeferredActorSpawnFromClass", "GameplayStatics"), ("FinishSpawningActor", "GameplayStatics"),
        ("SetInputMode_GameOnly", "WidgetBlueprintLibrary"),
        ("RemoveFromParent", "Widget"),
        ("GetCurrentLevelName", "GameplayStatics"),
        ("EqualEqual_StrStr", "KismetStringLibrary"), ("Not_PreBool", "KismetMathLibrary"),
    ])
    actor_name = "GarageAppearanceCamera"
    driver_name = "GarageAppearanceDriver"
    saver_name = "GarageAppearanceSaveController"
    save_name = "GarageAppearanceSave"
    preview_name = "GarageAppearancePreview"
    anchor_name = "GarageAppearanceAnchor"
    deferred_name = "GarageAppearancePendingActor"
    picture_array_name = "GarageAppearancePictures"
    transform_name = "GarageAppearanceSpawnTransform"
    costume_field = "CharCostumeName_49_78C6255C46BDF8AED761C6A4BBCD6C58"
    fields = [
        ("rowGender", "IsFemale_38_4C08BEAD4C8F7DA7B4696AAC88983DCF", "CallFunc_Conv_IntToBool_ReturnValue", 2, True),
        ("rowHead", "CharHeadIndex_40_E1FDBCFC49F048D291D025BC1FB7D515", "CallFunc_Conv_StringToInt_ReturnValue", 10, False),
        ("rowHairs", "CharHairIndex_44_8EE56A3844E1650BB131A6884DADF279", "CallFunc_Conv_StringToInt_ReturnValue", 9, False),
        ("rowEyebrows", "CharEyebrowIndex_46_E78D47F54948C20DE8811FBAEBE13BCE", "CallFunc_Conv_StringToInt_ReturnValue", 11, False),
        ("rowBeards", "CharBeardIndex_45_9ED0B0DE49BD973FC0D05C91CF313E5F", "CallFunc_Conv_StringToInt_ReturnValue", 0, False),
    ]
    package.append_names([actor_name, driver_name, saver_name, save_name, "refHeroChar", "SaveGameObject",
                          "SavedHero", "bShowMouseCursor", "Loaded", "SetVisibleMainHud",
                          PICTURE_TAG, picture_array_name, preview_name, anchor_name, deferred_name,
                          transform_name, "StructProperty", "skBase", "skHead", costume_field,
                          "SetButtonText", "Enter",
                          *(name for _, name, *rest in fields)])
    driver = graph.local(driver_name)
    camera = graph.local(actor_name)
    preview = graph.local(preview_name)
    anchor = graph.local(anchor_name)
    pictures = graph.local(picture_array_name)
    pending = graph.local(deferred_name)
    saver = graph.local(saver_name)
    save = graph.local(save_name)
    pc = graph.local("CallFunc_GetPlayerController_ReturnValue")
    pawn = graph.local("CallFunc_GetPlayerPawn_ReturnValue")
    get_pawn = graph.store_obj("CallFunc_GetPlayerPawn_ReturnValue", graph.call("GetPlayerPawn", SELF, integer(0)))
    get_pc = graph.store_obj("CallFunc_GetPlayerController_ReturnValue", graph.call("GetPlayerController", SELF, integer(0)))
    library = graph.obj("Default__WidgetBlueprintLibrary")
    casts = graph.obj("Default__FUNC_Casts_C")
    get_saver = graph.store_obj(saver_name, graph.call("GetActorOfClass", SELF, graph.obj("BP_SaveController_C")))
    get_save = graph.store_obj(save_name, graph.get(saver, "SaveGameObject", "BP_SaveController_C"))
    hero = op(0x2e, raw(pack("i", package.ref("BP_Hero_C")), 8), pawn)
    driver_ref = graph.get(hero, "refHeroChar", "BP_Hero_C")
    get_driver = graph.store_obj(driver_name, driver_ref)
    valid_driver = graph.call("IsValid", driver)
    valid_save = graph.call("IsValid", save)
    level = graph.call("GetCurrentLevelName", SELF, boolean(True))
    main_menu = graph.call("EqualEqual_StrStr", level, op(0x1f, raw(b"MAP_MainMenu" + bytes(1))))
    in_game = graph.call("Not_PreBool", main_menu)

    def when(condition, body, start):
        return branch_false(start + 5 + condition.vm + body.vm, condition) + body

    def saved_member(name):
        return op(0x42, graph.prop(name, "STR_SaveHero"), graph.get(save, "SavedHero", "SG_GameSave_C"))

    def select_value(row, value):
        return graph.on(graph.member(row), "SetNewValue", value)

    def view_target(actor):
        return graph.on(pc, "SetViewTargetWithBlend", actor, scalar(0), byte(0), scalar(0), boolean(False))

    initialize = op(0x5f, graph.member("refCharacterBase"), preview)
    initialize += graph.local_final("UpdateArrays")
    for row, name, _, _, is_bool in fields:
        value = saved_member(name)
        initialize += select_value(row, graph.call("Conv_BoolToInt", value) if is_bool else value)
        if is_bool:
            initialize += graph.local_final("ChangeGender")
    initialize += graph.local_final("ChangeHead") + graph.local_final("ChangeHairs")
    initialize += graph.local_final("ChangeEyebrows") + graph.local_final("ChangeBeards")
    initialize += graph.on(preview, "SetCostume", saved_member(costume_field))
    for mesh_name in ("skBase", "skHead"):
        mesh = graph.get(preview, mesh_name, "_CHAR_Base_C")
        initialize += graph.on(mesh, "PlayAnimation", graph.obj("ANIM_Char_Idle"), boolean(True))
    done_text = op(0x29, raw(bytes([2])), op(0x1f, raw(b"Done\x00")))
    initialize += graph.on(graph.member("cbtnNext"), "SetButtonText", done_text)

    array_lib = graph.obj("Default__KismetArrayLibrary")
    find_picture = op(0x31, pictures, op(0x32))
    find_picture += graph.call("GetAllActorsWithTag", SELF, graph.literal_name(PICTURE_TAG), pictures)
    find_picture += graph.on(array_lib, "Array_Get", pictures, integer(0), anchor)
    location = graph.on(anchor, "K2_GetActorLocation")

    def spawn_actor(name, actor_class, garage_position, yaw):
        # Use the picture's live location to account for world-origin shifts.
        offset = tuple(point - anchor for point, anchor in zip(garage_position, PICTURE_LOCATION))
        position = graph.call("Add_VectorVector", location, vector(*offset))
        rotation = op(0x22, raw(pack("fff", 0, yaw, 0)))
        transform = graph.local(transform_name)
        make_transform = graph.call("MakeTransform", position, rotation, vector(1, 1, 1))
        set_transform = op(0x0f, field(package, transform_name, 1), transform, make_transform)
        deferred = graph.call("BeginDeferredActorSpawnFromClass", SELF, graph.obj(actor_class),
                              transform, byte(1), NULL)
        return set_transform + graph.store_obj(deferred_name, deferred) + graph.store_obj(
            name, graph.call("FinishSpawningActor", pending, transform)
        )

    # Keep both actors on the bedroom side of the divider (Y = -696051).
    # The camera looks along -X, with the character on the right of the menu.
    spawn_preview = spawn_actor(preview_name, "_CHAR_Base_C", (5760.0, -695796.0, 147.45), -90)
    spawn_camera = spawn_actor(actor_name, "CameraActor", (5990.0, -695728.0, 250.0), 180)
    take_view = view_target(camera)
    camera_guard = graph.call("IsValid", camera)
    # Only the main menu can initialize in new-game mode. A garage load
    # without a ready player or save must never fall through to that mode.
    init_at = graph.end
    stock_init = copied(package, 12832, 12862, 30) + jump(0x10ff)
    graph.program = when(main_menu, stock_init, init_at)
    setup = get_saver + get_save
    phases = [
        (get_pawn, graph.call("IsValid", hero)),
        (get_driver, valid_driver),
        (setup, valid_save),
        (get_pc + find_picture, graph.call("IsValid", anchor)),
        (spawn_preview, graph.call("IsValid", preview)),
        (initialize + spawn_camera, camera_guard),
    ]
    finish_at = init_at + graph.program.vm + sum(
        before.vm + 5 + condition.vm for before, condition in phases
    ) + take_view.vm
    for before, condition in phases:
        graph.program += before + branch_false(finish_at, condition)
    graph.program += take_view + RETURN
    package.exports[12832:12862] = (jump(init_at) + raw(bytes([0x0b]) * 25)).disk

    def close_screen(start):
        hud = graph.local("CallFunc_GetHud_AsHUD_Game", 2)
        hud_widget = graph.local("CallFunc_GetHud_widGameMain", 2)
        result = get_pc + get_pawn
        restore_view = view_target(pawn) + graph.on(camera, "K2_DestroyActor")
        result += when(camera_guard, restore_view, start + result.vm)
        result += when(graph.call("IsValid", preview), graph.on(preview, "K2_DestroyActor"), start + result.vm)
        result += graph.on(casts, "GetHud", SELF, hud, hud_widget)
        result += graph.on(hud, "SetVisibleMainHud", boolean(True))
        result += op(0x14, context(package, pc, graph.member("bShowMouseCursor", "PlayerController"),
                                   graph.prop("bShowMouseCursor", "PlayerController")), boolean(False))
        result += graph.on(library, "SetInputMode_GameOnly", pc)
        result += graph.on(SELF, "RemoveFromParent")
        return result + RETURN

    apply = raw(b"")
    for _, name, local_name, number, is_bool in fields:
        dest = saved_member(name)
        value = graph.local(local_name, number)
        apply += op(0x14, dest, value) if is_bool else op(0x0f, graph.prop(name, "STR_SaveHero"), dest, value)
    reload_driver = graph.on(driver, "Loaded")

    def leave_game_editor(changes):
        start = graph.end + graph.program.vm + 5 + in_game.vm
        apply_if_ready = when(graph.call("IsValid", preview), changes + reload_driver, start + 5 + valid_save.vm)
        update = when(valid_save, apply_if_ready, start)
        return update + close_screen(start + update.vm)

    graph.redirect(15509, 15599, 50, leave_game_editor(apply),
                   resume=0x1928, pad=pc + pc + pc + pc + pc, guard=in_game)
    exit_at = graph.end + graph.program.vm + 5 + in_game.vm
    graph.redirect(17398, 17461, 55, close_screen(exit_at),
                   resume=0x1e3e, pad=pc, guard=in_game)
    # Guard the class-screen call itself even if another widget event
    # reaches the stock continuation.
    graph.redirect(16087, 16133, 46, RETURN, resume=0x1a76, guard=in_game)
    patch_enter_key(graph, in_game)
    graph.finish([
        (actor_name, "Actor", "CallFunc_GetPlayerPawn_ReturnValue"),
        (driver_name, "CHAR_Hero_Driver_C", "CallFunc_GetPlayerPawn_ReturnValue"),
        (saver_name, "BP_SaveController_C", "CallFunc_GetPlayerPawn_ReturnValue"),
        (save_name, "SG_GameSave_C", "CallFunc_GetPlayerPawn_ReturnValue"),
        (preview_name, "_CHAR_Base_C", "CallFunc_GetPlayerPawn_ReturnValue"),
        (anchor_name, "Actor", "CallFunc_GetPlayerPawn_ReturnValue"),
        (deferred_name, "Actor", "CallFunc_GetPlayerPawn_ReturnValue"),
    ], actor_array=picture_array_name, transform_local=transform_name)


def patch_enter_key(graph, in_game):
    package = graph.package
    key_record, _, key_up = package.export_entry("OnKeyUp")
    script_at = key_up + 442
    script_vm, script_size = unpack("ii", package.exports, script_at - 8)
    if (script_vm, script_size) != (317, 473):
        raise ValueError("Unexpected character creator key handler")

    # OnKeyUp's unhandled branch already runs for UI Accept. Handle Enter
    # there so it works when a selector owns focus, and only once per press.
    done_event = "BndEvt__WBP_CharacterCreator_cbtnDone_K2Node_ComponentBoundEvent_5_Clicked__DelegateSignature"
    ret = 0x132
    redirect_at = script_at + 348
    if package.exports[redirect_at:redirect_at + 5] != jump(ret).disk:
        raise ValueError("Unexpected character creator unhandled key branch")

    key_owner = (key_record - package.export_offset) // EXPORT_RECORD_SIZE + 1
    event = op(0x00, field(package, "InKeyEvent", key_owner))
    enter_key = op(0x2f, raw(pack("iI", package.ref("Key"), 32), 12), graph.literal_name("Enter"), op(0x30))
    enter_pressed = graph.call("EqualEqual_KeyKey", graph.call("GetKey", event), enter_key)
    handled = copied(package, script_at + 363, script_at + 454, ret - 0xfb)
    handler = branch_false(ret, in_game) + branch_false(ret, enter_pressed)
    handler += graph.local_final(done_event) + handled + jump(ret)
    package.exports[redirect_at:redirect_at + 5] = jump(script_vm - 1).disk
    package.extend_ubergraph("OnKeyUp", script_at, handler)


