"""Bundle the verified Dashboard Warnings v1.0.1 Blueprint."""

from hashlib import sha256
from pathlib import Path
import re


DASHBOARD_PAK = re.compile(r"UnderTheSand_DashboardWarnings(?:_v\d+\.\d+\.\d+)?_\d+_P\.pak", re.IGNORECASE)
DASHBOARD = "UnderTheSandREDUX/Content/_CARS/_Components/DashboarsLamps/BP_CarDashboardLamps"
DASHBOARD_PAYLOADS = {
    ".uasset": "66263b50ed9e705992092786416bdefea63ebac72f0461a52a8d8ddce9d0345b",
    ".uexp": "2900f66f8191c9fbdb69729b8975601ee11cf42a4b904616407cf85b8e3ce121",
}


def build_dashboard_warnings():
    assets = {}
    bundled = Path(__file__).with_name("assets")
    for extension, expected in DASHBOARD_PAYLOADS.items():
        name = "BP_CarDashboardLamps" + extension
        data = (bundled / name).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"The bundled Dashboard Warnings asset {name} failed its integrity check")
        assets[DASHBOARD + extension] = data
    return assets
