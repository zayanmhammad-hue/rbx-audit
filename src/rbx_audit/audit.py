"""Core auditing logic for Roblox XML files (.rbxmx / .rbxlx).

The auditor is deliberately dependency-free and read-only. It never modifies
the file it inspects. Bounding boxes are axis-aligned approximations built
from each part's CFrame position and Size, so rotated parts are reported
approximately -- this is a pre-import sanity check, not a physics engine.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

BASE_PART_CLASSES = {
    "Part", "MeshPart", "WedgePart", "CornerWedgePart", "TrussPart",
    "SpawnLocation", "Seat", "VehicleSeat", "SkateboardPlatform",
}
SCRIPT_CLASSES = {"Script", "LocalScript", "ModuleScript"}
TEXTURE_PROPS = ("TextureID", "Texture", "MeshId", "ColorMap", "NormalMap",
                 "RoughnessMap", "MetalnessMap", "Image")


@dataclass
class Instance:
    class_name: str
    name: str
    path: str
    props: dict = field(default_factory=dict)

    @property
    def position(self):
        return self.props.get("_position")

    @property
    def size(self):
        return self.props.get("_size")

    def bounds(self):
        """Axis-aligned (min, max) corners, or None if position/size unknown."""
        pos, size = self.position, self.size
        if pos is None or size is None:
            return None
        lo = tuple(pos[i] - abs(size[i]) / 2 for i in range(3))
        hi = tuple(pos[i] + abs(size[i]) / 2 for i in range(3))
        return lo, hi


@dataclass
class Finding:
    level: str  # "error" | "warning" | "info"
    code: str
    message: str
    path: str = ""


@dataclass
class AuditReport:
    source: str
    total_instances: int = 0
    class_counts: dict = field(default_factory=dict)
    part_count: int = 0
    script_count: int = 0
    bounds: tuple | None = None
    findings: list = field(default_factory=list)

    @property
    def errors(self):
        return [f for f in self.findings if f.level == "error"]

    @property
    def warnings(self):
        return [f for f in self.findings if f.level == "warning"]

    def to_dict(self):
        return {
            "source": self.source,
            "total_instances": self.total_instances,
            "class_counts": dict(sorted(self.class_counts.items())),
            "part_count": self.part_count,
            "script_count": self.script_count,
            "bounds": self.bounds,
            "findings": [vars(f) for f in self.findings],
        }


def _parse_properties(item_el):
    props = {}
    props_el = item_el.find("Properties")
    if props_el is None:
        return props
    for child in props_el:
        name = child.get("name", "")
        if child.tag == "Vector3":
            try:
                props[name] = tuple(float(child.findtext(axis, "0"))
                                    for axis in ("X", "Y", "Z"))
            except ValueError:
                pass
        elif child.tag == "CoordinateFrame":
            try:
                props["_position"] = tuple(float(child.findtext(axis, "0"))
                                           for axis in ("X", "Y", "Z"))
                # Rotation matters: spokes/petals share a centre and Size but
                # differ by rotation and are not duplicates.
                props["_rotation"] = tuple(
                    round(float(child.findtext(r, "0")), 3)
                    for r in ("R00", "R01", "R02", "R10", "R11", "R12",
                              "R20", "R21", "R22"))
            except ValueError:
                pass
        elif child.tag in ("string", "Content", "ProtectedString"):
            url = child.findtext("url")
            props[name] = (url if url is not None else (child.text or "")).strip()
        elif child.tag == "bool":
            props[name] = (child.text or "").strip().lower() == "true"
        elif child.tag in ("float", "double", "int", "int64", "token"):
            try:
                props[name] = float(child.text)
            except (TypeError, ValueError):
                pass
    if isinstance(props.get("Size"), tuple):
        props["_size"] = props["Size"]
    return props


def _walk(item_el, parent_path, out):
    class_name = item_el.get("class", "Unknown")
    props = _parse_properties(item_el)
    name = props.get("Name") or class_name
    path = f"{parent_path}/{name}" if parent_path else name
    out.append(Instance(class_name, name, path, props))
    for child in item_el.findall("Item"):
        _walk(child, path, out)


def parse_instances(xml_text):
    root = ET.fromstring(xml_text)
    instances = []
    for item_el in root.findall("Item"):
        _walk(item_el, "", instances)
    return instances


def _overlaps(a, b):
    (alo, ahi), (blo, bhi) = a, b
    return all(alo[i] < bhi[i] and blo[i] < ahi[i] for i in range(3))


def audit_instances(instances, source="<memory>", max_overlap_pairs=25):
    report = AuditReport(source=source)
    report.total_instances = len(instances)
    report.class_counts = dict(Counter(i.class_name for i in instances))
    parts = [i for i in instances if i.class_name in BASE_PART_CLASSES]
    scripts = [i for i in instances if i.class_name in SCRIPT_CLASSES]
    report.part_count = len(parts)
    report.script_count = len(scripts)

    bounded = [(p, p.bounds()) for p in parts]
    bounded = [(p, b) for p, b in bounded if b is not None]
    if bounded:
        lo = tuple(min(b[0][i] for _, b in bounded) for i in range(3))
        hi = tuple(max(b[1][i] for _, b in bounded) for i in range(3))
        report.bounds = (lo, hi)

    for inst in instances:
        for prop in TEXTURE_PROPS:
            value = inst.props.get(prop)
            if isinstance(value, str) and value:
                if not (value.startswith("rbxassetid://")
                        or value.startswith("rbxasset://")
                        or value.startswith("http")):
                    report.findings.append(Finding(
                        "warning", "local-texture-path",
                        f"{prop} points at a local path ({value!r}); it will "
                        "not load for other players until uploaded to Roblox "
                        "and replaced with an asset id.", inst.path))

    # Character rigs and accessories are supposed to be unanchored: a
    # Humanoid's parts are held by Motor6D joints and welded details, and an
    # Accessory's Handle is welded on equip. Warning on every rig part
    # (31 warnings on a clean R6 model) would bury the real findings.
    rig_roots = set()
    for inst in instances:
        if inst.class_name == "Humanoid" and "/" in inst.path:
            rig_roots.add(inst.path.rsplit("/", 1)[0])
        elif inst.class_name == "Accessory":
            rig_roots.add(inst.path)

    def _in_rig(path):
        return any(path == root or path.startswith(root + "/")
                   for root in rig_roots)

    for part in parts:
        if (part.props.get("Anchored") is False
                and part.name != "HumanoidRootPart"
                and not _in_rig(part.path)):
            report.findings.append(Finding(
                "warning", "unanchored-part",
                "Part is not Anchored; it will fall or be pushed in Play "
                "unless something holds it.", part.path))
        size = part.size
        if size is not None and any(s <= 0 for s in size):
            report.findings.append(Finding(
                "error", "non-positive-size",
                f"Part Size {size} has a zero or negative axis.", part.path))

    # Exact duplicates: same centre and size usually means two faces fighting
    # (z-fighting / flicker) when the camera moves.
    seen = {}
    for part, bounds in bounded:
        key = (tuple(round(v, 3) for v in part.position),
               tuple(round(v, 3) for v in part.size),
               part.props.get("_rotation"))
        if key in seen:
            report.findings.append(Finding(
                "warning", "duplicate-part",
                f"Same position and Size as {seen[key]!r}; overlapping faces "
                "like this flicker when the camera moves.", part.path))
        else:
            seen[key] = part.path

    # Overlapping volumes (sweep on X so big models stay fast).
    ordered = sorted(bounded, key=lambda pb: pb[1][0][0])
    pairs = 0
    for idx, (part, bounds) in enumerate(ordered):
        if pairs >= max_overlap_pairs:
            break
        for other, other_bounds in ordered[idx + 1:]:
            if other_bounds[0][0] >= bounds[1][0]:
                break
            if _overlaps(bounds, other_bounds):
                # Containment of a small detail inside a big part is normal
                # in builds; only flag near-equal volumes as clipping risk.
                vol = lambda b: max(0.0, (b[1][0]-b[0][0]) * (b[1][1]-b[0][1])
                                    * (b[1][2]-b[0][2]))
                va, vb = vol(bounds), vol(other_bounds)
                if va and vb and min(va, vb) / max(va, vb) > 0.5:
                    report.findings.append(Finding(
                        "info", "overlapping-parts",
                        f"Volume overlaps {other.path!r} by a similar size; "
                        "check for clipping or buried geometry.", part.path))
                    pairs += 1
                    if pairs >= max_overlap_pairs:
                        break

    for script in scripts:
        report.findings.append(Finding(
            "info", "script-present",
            f"{script.class_name} will run when imported; review it before "
            "publishing, especially in models from other people.", script.path))

    if not instances:
        report.findings.append(Finding(
            "error", "empty-file", "No instances found; is this a Roblox "
            "XML file (.rbxmx/.rbxlx)?"))
    return report


def audit_xml(xml_text, source="<memory>"):
    return audit_instances(parse_instances(xml_text), source=source)


def audit_file(path):
    path = Path(path)
    return audit_xml(path.read_text(encoding="utf-8", errors="replace"),
                     source=str(path))
