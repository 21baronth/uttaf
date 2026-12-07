"""Add the Gear selector to the garage appearance editor."""

from PakKit import branch_false, field, jump, op, pack, raw
from GarageAppearance import CORE, UMG, Graph, boolean, integer

COSTUME_FIELD = "CharCostumeName_49_78C6255C46BDF8AED761C6A4BBCD6C58"
COMMON_COSTUMES = (
    ("Biker", "Biker"),
    ("Soldier", "Soldier"),
    ("Bunker Dweller", "BunkerDweller"),
    ("Wanderer", "Wanderer"),
    ("Scavenger", "Looter"),
    ("Sherif", "Sherif"),
    ("Racer", "Racer"),
    ("Mechanic", "Mechanic"),
    ("Desert Pirate", "DesertPirate"),
    ("Trader", "Trader"),
    ("Punk", "Punk"),
)
# Male DesertPirate and Custom use the same mesh. Female Custom is distinct.
GEAR_COSTUMES = (
    (*COMMON_COSTUMES, ("Priest", "Priest")),
    (*COMMON_COSTUMES, ("Explorer", "Custom")),
)


def patch_appearance_outfits(package):
    graph = Graph(package, "WBP_CharacterCreator", 6401)
    selector_class = "WBP_SettingRow_Selector_C"
    gear_name = "GarageGearSelector"
    graph.imports([("Class", CORE, "PanelWidget", UMG), ("Class", CORE, "SizeBox", UMG)], [
        ("EqualEqual_IntInt", "KismetMathLibrary"), ("SetText", "TextBlock"),
        ("GetParent", "Widget"), ("GetChildAt", "PanelWidget"),
        ("SetIsEnabled", "Widget"), ("ClearWidthOverride", "SizeBox"),
    ])
    package.append_names([gear_name, "txtRowText", "sboxValue", "RowText",
                          *dict.fromkeys(key for costumes in GEAR_COSTUMES for _, key in costumes)])
    preview = graph.local("GarageAppearancePreview")
    in_editor = graph.call("IsValid", preview)
    selector = graph.local(gear_name)
    selector_ready = graph.call("IsValid", selector)
    gender = graph.local("CallFunc_Conv_StringToInt_ReturnValue", 7)
    key_name = "CallFunc_Conv_IntToString_ReturnValue"
    text_name = "CallFunc_Format_ReturnValue"
    key = graph.local(key_name)
    text = graph.local(text_name)
    values = graph.get(selector, "Values", selector_class)
    map_library = graph.obj("Default__BlueprintMapLibrary")
    save = graph.local("GarageAppearanceSave")
    saved_hero = graph.get(save, "SavedHero", "SG_GameSave_C")

    def saved_member(name):
        return op(0x42, graph.prop(name, "STR_SaveHero"), saved_hero)

    def text_string(value):
        return op(0x1f, raw(value.encode("ascii") + b"\0"))

    def text_literal(value):
        return op(0x29, raw(bytes([2])), text_string(value))

    def assign_local(name, value):
        return op(0x0f, field(package, name, 1), graph.local(name), value)

    def when(condition, body, start):
        return branch_false(start + 5 + condition.vm + body.vm, condition) + body

    def entry(key_index, name):
        return (assign_local(key_name, text_string(str(key_index)))
                + assign_local(text_name, text_literal(name))
                + graph.on(map_library, "Map_Add", values, key, text))

    def pad(count):
        return raw(key.disk * count, key.vm * count)

    # The checked widget tree places Skin Color immediately after Gender.
    # The editor-only preview exists before this first UpdateArrays call.
    populate_at = graph.end + 5 + in_editor.vm
    first_setup_at = populate_at + 5 + selector_ready.vm + 5
    parent = graph.on(graph.member("rowGender"), "GetParent", result=field(package, gear_name, 1))
    child = graph.on(parent, "GetChildAt", integer(1), result=field(package, gear_name, 1))
    cast = op(0x2e, raw(pack("i", package.ref(selector_class)), 8), child)
    setup = graph.store_obj(gear_name, cast)
    delegate = graph.get(selector, "ValueChanged", selector_class)
    binding = op(0x4b, raw(package.fname("ChangeHead"), 12))
    setup += when(selector_ready, op(0x5c, delegate, binding), first_setup_at + setup.vm)
    populate = branch_false(first_setup_at, selector_ready) + jump(first_setup_at + setup.vm) + setup
    options_at = populate_at + populate.vm + 5 + selector_ready.vm
    options = graph.on(map_library, "Map_Clear", values) + entry(0, "Current outfit")
    for gender_index, costumes in enumerate(GEAR_COSTUMES):
        entries = raw(b"")
        for index, (label, _) in enumerate(costumes, 1):
            entries += entry(index, label)
        options += when(graph.call("EqualEqual_IntInt", gender, integer(gender_index)),
                        entries, options_at + options.vm)
    label = graph.get(selector, "txtRowText", selector_class)
    row_text = graph.prop("RowText", selector_class)
    options += op(0x0f, row_text, graph.get(selector, "RowText", selector_class), text_literal("Gear"))
    options += graph.on(label, "SetText", text_literal("Gear"))
    options += graph.on(selector, "SetIsEnabled", boolean(True))
    options += graph.on(selector, "SetNewValue", integer(0))
    options += graph.on(graph.get(selector, "sboxValue", selector_class), "ClearWidthOverride")
    populate += when(selector_ready, options, populate_at + populate.vm)
    graph.redirect(14209, 14289, 72, populate, resume=0x13E4, pad=key, guard=in_editor)

    # Both rows can use ChangeHead. Apply Gear first, then run the original
    # head handler, which reads its separate selector.
    apply_at = graph.end + graph.program.vm + 5 + selector_ready.vm
    out_name = "CallFunc_ReturnCurrentValue_Value"
    out_value = graph.local(out_name, 5)
    apply = graph.on(selector, "ReturnCurrentValue", out_value)
    apply += op(0x0f, field(package, "CallFunc_Conv_StringToInt_ReturnValue", 1, 5),
                graph.local("CallFunc_Conv_StringToInt_ReturnValue", 5),
                graph.call("Conv_StringToInt", out_value))
    index_value = graph.local("CallFunc_Conv_StringToInt_ReturnValue", 5)
    apply += when(graph.call("EqualEqual_IntInt", index_value, integer(0)),
                  graph.on(preview, "SetCostume", saved_member(COSTUME_FIELD)),
                  apply_at + apply.vm)
    for gender_index, costumes in enumerate(GEAR_COSTUMES):
        gender_match = graph.call("EqualEqual_IntInt", gender, integer(gender_index))
        choices = raw(b"")
        choices_at = apply_at + apply.vm + 5 + gender_match.vm
        for index, (_, costume_key) in enumerate(costumes, 1):
            selected = graph.on(preview, "SetCostume", graph.literal_name(costume_key))
            choices += when(graph.call("EqualEqual_IntInt", index_value, integer(index)),
                            selected, choices_at + choices.vm)
        apply += when(gender_match, choices, apply_at + apply.vm)
    graph.redirect(14905, 15077, 128, apply, resume=0x1634,
                   pad=pad(6) + graph.literal_name("None"), guard=selector_ready)

    # Preserve the stock head assignment and save the preview outfit.
    costume_field = graph.prop(COSTUME_FIELD, "STR_SaveHero")
    apply_save = op(0x0f, costume_field, saved_member(COSTUME_FIELD),
                    graph.get(preview, "MyCostume", "_CHAR_Base_C"))
    graph.redirect(20506, 20718, 0x26AD - 0x2639, apply_save, resume=0x26AD, pad=pad(12))
    graph.finish([(gear_name, selector_class, "CallFunc_GetPlayerPawn_ReturnValue")])
