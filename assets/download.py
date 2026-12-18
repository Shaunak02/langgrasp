"""Download the robot and object models used by the simulator.

Needs only the standard library: python assets/download.py
Both sources are pinned to a commit, so every machine gets the same files.
"""

import argparse
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

MENAGERIE = (
    "https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/"
    "c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda"
)
SCANNED_OBJECTS = (
    "https://raw.githubusercontent.com/kevinzakka/mujoco_scanned_objects/"
    "6ff8d275cebfd5b47e49685e3cfbe64b20e49a3c"
)
OBJECT_MODELS = [
    "Cole_Hardware_Bowl_Scirocco_YellowBlue",
    "Cole_Hardware_Hammer_Black",
    "Cole_Hardware_Mug_Classic_Blue",
    "Craftsman_Grip_Screwdriver_Phillips_Cushion",
    "Diamond_Visions_Scissors_Red",
    "Dino_5",
    "FIRE_TRUCK",
    "HeavyDuty_Flashlight",
    "JarroDophilusFOS_Value_Size",
    "Nescafe_Tasters_Choice_Instant_Coffee_Decaf_House_Blend_Light_7_oz",
    "OXO_Soft_Works_Can_Opener_SnapLock",
    "Room_Essentials_Mug_White_Yellow",
    "Schleich_African_Black_Rhino",
    "Schleich_Lion_Action_Figure",
    "Shurtape_Gaffers_Tape_Silver_2_x_60_yd",
]


def fetch(url: str, target: Path, attempts: int = 4) -> None:
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                content = response.read()
            break
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(2**attempt)
    # Rename at the end so that an interrupted download is not mistaken for a complete file.
    partial = target.with_name(target.name + ".part")
    partial.write_bytes(content)
    partial.replace(target)


def referenced_files(model_xml: Path) -> list[str]:
    """Mesh and texture paths used by an MJCF file, relative to that file."""
    root = ET.parse(model_xml).getroot()
    compiler = root.find("compiler")
    mesh_dir = compiler.get("meshdir", "") if compiler is not None else ""
    files = {str(PurePosixPath(mesh_dir, e.attrib["file"])) for e in root.iter("mesh")}
    files |= {e.attrib["file"] for e in root.iter("texture") if "file" in e.attrib}
    return sorted(files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    out: Path = parser.parse_args().out

    models = [(MENAGERIE, out / "panda", "panda.xml")]
    models += [
        (f"{SCANNED_OBJECTS}/models/{name}", out / "objects" / name, "model.xml")
        for name in OBJECT_MODELS
    ]
    jobs = [
        (f"{MENAGERIE}/LICENSE", out / "panda" / "LICENSE"),
        (f"{SCANNED_OBJECTS}/LICENSE", out / "objects" / "LICENSE"),
    ]
    with ThreadPoolExecutor(max_workers=16) as pool:
        list(pool.map(lambda m: fetch(f"{m[0]}/{m[2]}", m[1] / m[2]), models))
        for url, folder, xml in models:
            jobs += [(f"{url}/{name}", folder / name) for name in referenced_files(folder / xml)]
        list(pool.map(lambda job: fetch(*job), jobs))
    print(f"{len(jobs) + len(models)} files in {out}")


if __name__ == "__main__":
    main()
