"""Cook the consumable flashlight item and its weighted flare-pool entry."""
import struct

from BlueprintKit import CORE, ENGINE, Graph, SELF, add_imports, import_native, integer, scalar
from BytecodeDis import Dis
from FlashlightInput import ACTIVE_LIGHT_FUNCTIONS, ACTIVE_TAG, patch_hotkey, patch_toggle, visit_active_lights
from GarageAppearance import boolean, byte
from PakKit import (
    CookedBlueprint, context, disk_string, field,
    final_call, jump, op, pack, raw, unpack, virtual_call,
)
from TirePatchingKit import replace_names
from VehicleHandling import export_data, property_list, typed


ROOT="UnderTheSandREDUX/Content/_ITEMS/"
FLARE=ROOT+"Flare/_ITEM_Flare_Parent"
BODY=ROOT+"Flare/Meshes/SM_Item_Flare"
ITEM=ROOT+"Flare/ITEM_Flashlight"
MESH=ROOT+"Flare/Meshes/SM_Item_Flashlight"
HERO="UnderTheSandREDUX/Content/_HERO/BP_Hero"
CONTROLLER="UnderTheSandREDUX/Content/_HERO/CONT_Hero"
LOOT=ROOT+"_Work/FUNC_Items"
BATTERY_SECONDS = 300.0
SAVE_KEY = b"BaronFlashlightTime\0"
MILLISECONDS_PER_SECOND = 1000.0
PRICE_MULTIPLIER = 8
FLASHLIGHT_SOURCE_HASHES = {
'UnderTheSandREDUX/Content/_ITEMS/Flare/_ITEM_Flare_Parent.uasset': '0df05e6da8cadb4d7a876759ca3958f4e84d1a24cdf35709ea84ca48abb104e6',
'UnderTheSandREDUX/Content/_ITEMS/Flare/_ITEM_Flare_Parent.uexp': '0aa03361344380e7f148b0eaa448a511d6dd49412d5ab792a5d779472bc07446',
'UnderTheSandREDUX/Content/_HERO/BP_Hero.uasset': '516e441119a885e9d00410bbe8f17f650ef7fdc86fc8b025c15b44a6fcdfa0f5',
'UnderTheSandREDUX/Content/_HERO/BP_Hero.uexp': 'e7af7c1fbb75d23f47dc38cc8d88f08d355ac67a180d9da24c118ae9b8ff5650',
'UnderTheSandREDUX/Content/_ITEMS/Flare/Meshes/SM_Item_Flare.uasset': '07980e00e7f74a18780bcbae2ffd84a9c12405cd570c2d3276037bff626246e5',
'UnderTheSandREDUX/Content/_ITEMS/Flare/Meshes/SM_Item_Flare.uexp': 'a55a8b0ff4f9fc94bcfcb2f7085772bc903046d18b880afed4506d9de64cedca',
'UnderTheSandREDUX/Content/_ITEMS/_Work/FUNC_Items.uasset': 'f7a5310c5e79816e55d5f0ed2810e507532a1699329d5ade2706fd4bace42058',
'UnderTheSandREDUX/Content/_ITEMS/_Work/FUNC_Items.uexp': '9387b90f051a8b88712f172f4336e8f4a00027e4760f723dcb6f9eaf81549a46',
}

def package(assets,key):
    return CookedBlueprint(assets[key+".uasset"],assets[key+".uexp"])
def result(p,key):
    return {key+".uasset":bytes(p.header),key+".uexp":bytes(p.exports)}
def graph(p,name):
    _,s,a=p.export_entry(name)
    found=[]
    for i in range(a+12,a+s-8):
        vm,disk=unpack("ii",p.exports,i)
        if 0<vm<1000000 and 0<disk<a+s-i-8 and vm<3*disk and p.exports[i+7+disk]==0x53:
            d=Dis(p,i+8)
            try:
                while d.p<i+8+disk: d.expr()
                if d.p==i+8+disk and d.v==vm: found.append((i+8,vm,disk))
            except (IndexError, ValueError, struct.error):
                continue
    if len(found)!=1: raise ValueError(f"Unexpected script {name}: {found}")
    return found[0]
def statements(p,at,sz):
    d=Dis(p,at); out={}
    while d.p<at+sz:
        a,v=d.p,d.v
        out[v]=(a,d.expr())
    return out
def member(p,name,owner):
    return op(0x01,field(p,name,owner))
def obj(p,name):
    return op(0x20,raw(pack("i",p.ref(name)),8))
def fname(p,n):
    return op(0x21,raw(p.fname(n),12))
def native(p,n,*args):
    return final_call(p,0x1c,n,*args)
def math(p,n,*args):
    return final_call(p,0x68,n,*args)
def virt(p,n,*args):
    return virtual_call(p,n,*args)
def on(p,source,n,*args):
    return context(p,source,native(p,n,*args))
def add_functions(p,graph_name,classes,functions):
    add_imports(p, [(CORE, kind, name, owner) for kind, name, owner in classes]
                + [(CORE, "Function", name, owner) for name, owner in functions], graph_name)
def copy_span(p,rows,start,end):
    return raw(bytes(p.exports[rows[start][0]:rows[end][0]]),end-start)
def redirect(p,graph_name,at,rows,start,end,target):
    # A jump plus no-ops preserves every original VM address.
    a,b=rows[start][0],rows[end][0]
    code=jump(target)+raw(bytes([0x0b])*(end-start-5))
    rec,sz,pos=p.export_entry(graph_name)
    old=bytes(p.exports[pos:pos+sz]); off=a-pos; stop=b-pos
    vm,disk=unpack("ii",p.exports,at-8)
    edited=bytearray(old[:off]+code.disk+old[stop:])
    struct.pack_into("<ii",edited,at-pos-8,vm,disk+len(code.disk)-(b-a))
    p.replace_export(graph_name,edited)
def stub(p,name,old,new):
    _,size,at=p.export_entry(name)
    source=bytes(p.exports[at:at+size])
    key=b"\x1d"+pack("i",old)+b"\x16\x04\x0b\x53"
    assert source.count(key)==1,(name,old)
    p.exports[at:at+size]=source.replace(key,b"\x1d"+pack("i",new)+b"\x16\x04\x0b\x53")
def change_prop(p,name,key,kind,value):
    _,sz,at=p.export_entry(name); v=bytearray(p.exports[at:at+sz])
    prefix=p.fname(key)+p.fname(kind)
    i=v.find(prefix); assert i>=0 and v.count(prefix)==1,(name,key)
    s=unpack("i",v,i+16)[0]
    x=i+24
    if kind=="StructProperty": x+=24
    elif kind in ("ArrayProperty","ByteProperty"): x+=8
    elif kind=="MapProperty": x+=16
    assert v[x]==0; x+=1
    struct.pack_into("<i",v,i+16,len(value))
    p.replace_export(name,v[:x]+value+v[x+s:])
def patch_item(p):
    stock_default = export_data(p, "Default___ITEM_Flare_Parent_C")
    fields, _ = property_list(p, stock_default)
    price = typed(fields, "Price", "IntProperty")
    flare_price = unpack("i", stock_default, price.value)[0]
    replace_names(p,{"_ITEM_Flare_Parent":"ITEM_Flashlight","SM_Item_Flare": "SM_Item_Flashlight",
                     "PointLightComponent":"SpotLightComponent"})
    # Used-mesh references are unreachable by active flashlight code but must resolve.
    replace_names(p,{"SM_Item_Flashlight_Used":"SM_Item_Flare_Used"})
    graph_name="ExecuteUbergraph_ITEM_Flashlight"
    p.append_names(["Tags", "AttenuationRadius", "InnerConeAngle", "OuterConeAngle",
                    "SetParameterCurrent", "InHand"])
    add_functions(p,graph_name,[("Class","Actor",ENGINE),("Class","PlayerCameraManager",ENGINE)],
                  [("GetPlayerCameraManager","GameplayStatics"),("GetCameraLocation","PlayerCameraManager"),
                   ("GetCameraRotation","PlayerCameraManager"),("K2_TeleportTo","Actor"),
                   ("SetActorEnableCollision","Actor"),("SetCollisionEnabled","PrimitiveComponent"),
                   ("HideInteractiveZones","__ITEM_Parent_C"),
                   ("SetLifeSpan","Actor"),("GetLifeSpan","Actor"),("K2_DestroyActor","Actor"),
                   ("Greater_FloatFloat","KismetMathLibrary"),
                   ("SetSimulatePhysics","PrimitiveComponent"), *ACTIVE_LIGHT_FUNCTIONS])
    import_native(p, graph_name, ["BlueprintMapLibrary"], [
        ("Map_Add", "BlueprintMapLibrary"), ("Map_Find", "BlueprintMapLibrary"),
        ("FTrunc", "KismetMathLibrary"), ("Multiply_FloatFloat", "KismetMathLibrary"),
        ("Divide_FloatFloat", "KismetMathLibrary"), ("Greater_IntInt", "KismetMathLibrary"),
        ("LessEqual_IntInt", "KismetMathLibrary"), ("Abs_Int", "KismetMathLibrary"),
        ("Conv_IntToFloat", "KismetMathLibrary"), ("Subtract_IntInt", "KismetMathLibrary"),
    ], defaults=["BlueprintMapLibrary"])
    # Source Blueprint names and field indices are redirected, not changed in stock.
    at,vm,disk=graph(p,graph_name)
    owner=14
    mesh=member(p,"StaticMesh",p.ref("__ITEM_Parent_C"))
    light=member(p,"PointLight",owner)
    active=member(p,"IsProcess",owner)
    cam=math(p,"GetPlayerCameraManager",SELF,integer(0))
    rows=statements(p,at,disk)
    g=Graph(p,"ITEM_Flashlight",at,owner)
    enabled="FlashlightEnabled"
    remaining="FlashlightRemaining"
    saved="FlashlightSavedMilliseconds"
    found="FlashlightSaveFound"
    g.declarations = [g.declare_bool(enabled), g.declare(remaining, "FloatProperty", 4),
                      g.declare(saved, "IntProperty", 4), g.declare_bool(found)]
    params = member(p, "Parameters_Current", p.ref("__ITEM_Parent_C"))
    save_key = op(0x1f, raw(SAVE_KEY))
    map_library = g.object("Default__BlueprintMapLibrary")
    duration = g.local(remaining)
    save_value = g.local(saved)
    milliseconds = g.call("FTrunc", g.call("Multiply_FloatFloat", duration, scalar(MILLISECONDS_PER_SECOND)))

    def record_time(value):
        return g.on(map_library, "Map_Add", params, save_key, value)

    def set_enabled(value):
        return op(0x14, g.local(enabled), value)

    def hide_body():
        return (on(p, mesh, "SetSimulatePhysics", boolean(False))
                + on(p, mesh, "SetCollisionEnabled", byte(0))
                + native(p, "SetActorEnableCollision", boolean(False))
                + native(p, "HideInteractiveZones")
                + on(p, mesh, "SetVisibility", boolean(False), boolean(False)))

    g.label("use")
    g.branch("exit", member(p, "InHand", p.ref("__ITEM_Parent_C")))
    # Use the stock detach path to clear the selected toolbar slot.
    g.emit(virt(p, "DetachFromHand", boolean(False)))
    visit_active_lights(g, lambda actor: g.on(actor, "K2_DestroyActor"))
    g.emit(virt(p,"SetParameterCurrent",op(0x1f,raw(b"FireTime\0")),integer(0),boolean(False),integer(0)))
    g.emit(set_enabled(boolean(True)) + g.assign(remaining, scalar(BATTERY_SECONDS)))
    g.branch("start_beam")

    g.label("load")
    g.emit(copy_span(p,rows,0xdd7,0xe1d))
    zero=op(0x00,field(p,"CallFunc_GetParameterCurrent_IsZero",g.graph_ref,3))
    g.branch("exit", zero)
    g.emit(op(0x14, g.local(found), g.on(map_library, "Map_Find", params, save_key, save_value,
                                        result=g.local_field(found))))
    g.branch("discard", g.local(found))
    abs_saved = g.call("Abs_Int", save_value)
    g.branch("discard", g.call("Greater_IntInt", abs_saved, integer(0)))
    g.branch("discard", g.call("LessEqual_IntInt", abs_saved, integer(int(BATTERY_SECONDS * MILLISECONDS_PER_SECOND))))
    g.emit(set_enabled(g.call("Greater_IntInt", save_value, integer(0))))
    g.emit(g.assign(remaining, g.call("Divide_FloatFloat", g.call("Conv_IntToFloat", abs_saved),
                                      scalar(MILLISECONDS_PER_SECOND))))

    g.label("start_beam")
    # Only this consumed actor remains as the camera-following beam.
    g.emit(op(0x31, member(p, "Tags", p.ref("Actor")), fname(p, ACTIVE_TAG), op(0x32)))
    g.emit(hide_body() + op(0x14, active, boolean(True)))
    g.branch("start_paused", g.local(enabled))
    g.emit(on(p, light, "SetIntensity", scalar(40.0)) + native(p, "SetLifeSpan", duration))
    g.emit(record_time(milliseconds))
    g.branch("start_tracking")
    g.label("start_paused")
    g.emit(on(p, light, "SetIntensity", scalar(0.0)))
    g.label("start_tracking")
    # Start the stock flare timer delegate, repurposed solely for camera tracking.
    g.emit(copy_span(p,rows,0x61,0xad)+op(0x4d))

    g.label("track")
    g.branch("exit",active)
    g.branch("follow_camera", g.local(enabled))
    g.emit(g.assign(remaining, native(p, "GetLifeSpan")))
    g.emit(record_time(milliseconds))
    g.label("follow_camera")
    g.branch("exit",math(p,"IsValid",cam))
    g.emit(native(p,"K2_TeleportTo",on(p,cam,"GetCameraLocation"),on(p,cam,"GetCameraRotation"))+op(0x4d))

    g.label("discard")
    # Older saves have no timer data. Let stock restoration finish before removal.
    g.emit(hide_body() + on(p, light, "SetIntensity", scalar(0.0)) + native(p, "SetLifeSpan", scalar(0.1)) + op(0x4d))

    g.label("toggle")
    g.branch("exit",active)
    g.branch("switch_on",g.local(enabled))
    # Save the remaining duration before pausing the native lifespan.
    g.emit(g.assign(remaining,native(p,"GetLifeSpan")))
    g.branch("exit", math(p, "Greater_FloatFloat", duration, scalar(0.0)))
    g.emit(native(p, "SetLifeSpan", scalar(0.0)) + on(p, light, "SetIntensity", scalar(0.0))
           + set_enabled(boolean(False)))
    g.emit(record_time(g.call("Subtract_IntInt", integer(0), milliseconds)) + op(0x4d))
    g.label("switch_on")
    g.emit(native(p, "SetLifeSpan", duration) + on(p, light, "SetIntensity", scalar(40.0))
           + set_enabled(boolean(True)))
    g.emit(record_time(milliseconds) + op(0x4d))
    g.label("exit")
    g.emit(op(0x4d))
    g.finish()
    stub(p,"Loaded",0xdd7,g.labels["load"])
    stub(p, "DoUseFromHandToHero", 0xe81, g.labels["use"])
    stub(p,"StartProcess",0x268,g.labels["toggle"])
    stub(p,"timerFireBlink",0x269,g.labels["track"])
    # Keep the regular flare condition and trader pricing rules.
    cdo="Default__ITEM_Flashlight_C"
    _,sz,a=p.export_entry(cdo)
    old=bytes(p.exports[a:a+sz])
    text_key=p.fname("ItemType")+p.fname("TextProperty"); i=old.index(text_key)
    s=unpack("i",old,i+16)[0]; pos=i+25
    text=old[pos:pos+s]
    assert text.endswith(disk_string("Flare"))
    change_prop(p,cdo,"ItemType","TextProperty",text[:-len(disk_string("Flare"))].replace(b"096B4A0344F55D2733C33EBA6899B10A",b"5912F0534C4B572CABA302D32783A120")+disk_string("Flashlight"))
    change_prop(p, cdo, "Price", "IntProperty", pack("i", flare_price * PRICE_MULTIPLIER))
    # Retain the stock light's tag format while using a directional SpotLightComponent.
    change_prop(p,"PointLight_GEN_VARIABLE","LightColor","StructProperty",bytes([255,255,255,255]))
    change_prop(p,"PointLight_GEN_VARIABLE","RelativeLocation","StructProperty",pack("fff",14,0,0))
    # The component export includes an object serialization trailer. Insert new properties before None.
    _,sz,a=p.export_entry("PointLight_GEN_VARIABLE"); v=bytes(p.exports[a:a+sz])
    for prop,value in (("AttenuationRadius",1400.0),("InnerConeAngle",18.0),("OuterConeAngle",35.0)):
        marker=p.fname("None")
        # Find end of property sequence, rather than search arbitrary zero bytes.
        q=0
        while v[q:q+8]!=marker:
            t=unpack("i",v,q+8)[0]; typ=p.names[t]; z=unpack("i",v,q+16)[0]; q+=24
            if typ=="StructProperty": q+=24
            if typ in ("ArrayProperty","ByteProperty","EnumProperty","SetProperty"): q+=8
            if typ=="BoolProperty": q+=1
            assert v[q]==0; q+=1+z
        v=v[:q]+p.fname(prop)+p.fname("FloatProperty")+pack("ii",4,0)+b"\0"+pack("f",value)+v[q:]
    p.replace_export("PointLight_GEN_VARIABLE",v)
    return p

def patch_loot(p):
    """Weight the existing uniform flare roll with ten candidate slots."""
    name="ConvertParentClassToItemClass"
    path="/Game/_ITEMS/Flare/ITEM_Flashlight"
    cls="ITEM_Flashlight_C"
    # Match the native package/class import records used by the three stock flares.
    add_imports(p, [(CORE, "Package", path, None), (ENGINE, "BlueprintGeneratedClass", cls, path)], name)
    at,vm,disk=graph(p,name)
    rows=statements(p,at,disk)
    positions=list(rows)
    candidates=[v for v,(_,line) in rows.items()
                if all("object ITEM_Flare_"+color+"_C" in line for color in ("Blue","Green","Red"))
                and " = [" in line]
    if len(candidates)!=1: raise ValueError(f"Unexpected flare pool: {candidates}")
    start=candidates[0]
    end=positions[positions.index(start)+1]
    assert "Flares@ConvertParentClassToItemClass" in rows[end][1]
    original=copy_span(p,rows,start,end)
    assert original.disk[-1:]==b"\x32" and cls not in rows[start][1]
    colors = ("ITEM_Flare_Blue_C", "ITEM_Flare_Green_C", "ITEM_Flare_Red_C")
    expanded = raw(original.disk[:-1], original.vm-1)
    for color in colors:
        expanded += obj(p, color) + obj(p, color)
    expanded += obj(p, cls) + op(0x32)
    # An appended block avoids shifting existing Blueprint jump and switch targets.
    p.extend_ubergraph(name,at,expanded+jump(end))
    at,_,disk=graph(p,name)
    rows=statements(p,at,disk)
    redirect(p,name,at,rows,start,end,vm-1)
    at,_,disk=graph(p,name)
    rows=statements(p,at,disk)
    line = rows[vm-1][1]
    assert all(line.count("object "+color) == 3 for color in colors) and line.count("object "+cls) == 1
    return p

def build_flashlight_hotkey(assets):
    hero = package(assets, HERO)
    patch_hotkey(hero)
    return result(hero, HERO)


def build_flashlight(assets):
    item = patch_item(package(assets, FLARE))
    mesh = package(assets, BODY)
    replace_names(mesh, {"SM_Item_Flare": "SM_Item_Flashlight", "MAT_Red": "MAT_Black"})
    imports = unpack("i", mesh.header, 69)[0]
    if mesh.imports[6] != "MAT_Black" or not mesh.imports[10].endswith("/MAT_Black"):
        raise ValueError("Unexpected flashlight mesh material imports")
    struct.pack_into("<ii", mesh.header, imports + 6 * 28 + 8, mesh.names.index("Material"), 0)
    struct.pack_into("<i", mesh.header, imports + 6 * 28 + 24, 3)
    struct.pack_into("<i", mesh.header, imports + 10 * 28 + 24, 3)

    controller = package(assets, CONTROLLER)
    patch_toggle(controller)
    return {
        **result(item, ITEM), **result(mesh, MESH),
        **build_flashlight_hotkey(assets),
        **result(controller, CONTROLLER),
        **result(patch_loot(package(assets, LOOT)), LOOT),
    }
