"""Allow the trailer to pivot at the hitch after attachment."""

from BlueprintKit import import_native, scalar
from PakKit import CookedBlueprint, context, field, final_call, jump, op, pack, unpack


HITCH = "Engine/Plugins/Marketplace/VehicleSystemPlugin/Content/VehicleAssets/Components/Vehicle_Hitch"
HITCH_SOURCE_HASHES = {
    HITCH + ".uasset": "5f515201b7d6618401efeeacc405f3429fb4c126f053ceaa919081647d6a2155",
    HITCH + ".uexp": "9b93fcb95ebd7fe1e7c69b888ba640ea48977f4615cb053385b2d0d9b24a0690",
}
APPLY_CONSTRAINT = "ApplyHitchConstraint"
SCRIPT = 11619


def patch_hitch(hitch):
    import_native(hitch, APPLY_CONSTRAINT, [], [("SetAngularDriveParams", "PhysicsConstraintComponent")])

    # The stock Swing1 (Z) limit chooses Limited below 180 degrees. Both
    # branches now select the same Free mode already used by the stock graph.
    yaw_limited = 12786
    if hitch.exports[yaw_limited - 1:yaw_limited + 2] != bytes((0x24, 1, 0x14)):
        raise ValueError("Unexpected trailer hitch yaw setup")
    hitch.exports[yaw_limited] = 0

    # The position and velocity drives can resist articulation independently
    # of the angular limit modes. Clear their strengths on the actual joint
    # after the attach animation and reference-frame setup have completed.
    constraint = op(0x01, field(hitch, "HitchConstraint", 33))
    release_angle = context(hitch, constraint, final_call(
        hitch, 0x1C, "SetAngularDriveParams", scalar(0), scalar(0), scalar(0),
    ))
    success = 13118
    stock_return = jump(0x40E)
    if hitch.exports[success:success + 5] != stock_return.disk:
        raise ValueError("Unexpected trailer hitch success path")
    vm_end = unpack("i", hitch.exports, SCRIPT - 8)[0] - 1
    hitch.exports[success:success + 5] = pack("BI", 0x06, vm_end)
    hitch.extend_ubergraph(APPLY_CONSTRAINT, SCRIPT, release_angle + stock_return)


def build_trailer_hitch(assets):
    header, exports = HITCH_SOURCE_HASHES
    hitch = CookedBlueprint(assets[header], assets[exports])
    patch_hitch(hitch)
    return {header: hitch.header, exports: hitch.exports}
