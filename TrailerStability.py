"""Merge the Trailer Stability v0.2.0 patches into the main Baron PAK."""

from hashlib import sha256
from pathlib import Path
import re

from BlueprintKit import Graph, TRUE
from GarageAppearance import add_imports, bp_class
from GarageWorkshop import ITEM
from PakKit import CookedBlueprint, jump, op


STABILITY_PAK = re.compile(r"UnderTheSand_TrailerStability(?:_v\d+\.\d+\.\d+)?_\d+_P\.pak", re.IGNORECASE)
TRAILER = "UnderTheSandREDUX/Content/_CARS/Trailers/Trailer_Small"
TRAILER_BASE = "/Game/VehicleSystem/DemoAssets/Vehicle_Demo_TrailerBase"
TRAILER_CLASS = "Vehicle_Demo_TrailerBase_C"
TRAILER_PAYLOADS = {
    ".uasset": "12e09a338e323ed5061dda29a28f609188fab0acb80434fccf6d97fd9e9aa98a",
    ".uexp": "7dda2aed7409370e329c3920f7a0220d888483aac9e95a333bc5f9f7ddc5711e",
}


def patch_held_item_contacts(item):
    graph = Graph(item, "__ITEM_Parent", 13331, 66)
    add_imports(item, bp_class(TRAILER_BASE, TRAILER_CLASS), graph.name)
    other = graph.local("K2Node_ComponentBoundEvent_OtherActor")
    is_trailer = graph.call("IsValid", graph.cast(TRAILER_CLASS, other))

    # The stock event checks for contact with a car first. On a failed car
    # cast, recognize trailers before resuming the stock attached-part check.
    stock_attachment_check = 0x23b1
    graph.redirect(26298, stock_attachment_check, graph.end, token=0x07)
    graph.branch("check_attachment", is_trailer)
    graph.emit(op(0x14, graph.member("HittedToCar"), TRUE))
    graph.emit(op(0x4d))
    graph.label("check_attachment")
    graph.emit(jump(stock_attachment_check))
    graph.finish()


def build_trailer_stability(patches=None):
    """Add the donor trailer chassis and suspension."""
    assets = {}
    bundled = Path(__file__).with_name("assets")
    for extension, expected in TRAILER_PAYLOADS.items():
        data = (bundled / ("Trailer_Small" + extension)).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"The bundled Trailer Stability asset Trailer_Small{extension} failed its integrity check")
        assets[TRAILER + extension] = data
    if patches is not None:
        header, exports = ITEM + ".uasset", ITEM + ".uexp"
        item = CookedBlueprint(patches[header], patches[exports])
        patch_held_item_contacts(item)
        assets.update({header: item.header, exports: item.exports})
    return assets
