# rbx-audit

Audit a Roblox XML model or place file (`.rbxmx` / `.rbxlx`) **before** you
import it into Studio — catch the stuff that only shows up in Play:

- **Unanchored parts** that will fall or get pushed around
- **Duplicate parts** at the same position/size — the overlapping faces that
  flicker when you move the camera
- **Local texture paths** (`textures/wood.jpg`) that load on your PC but show
  blank for everyone else until uploaded and replaced with an asset id
- **Scripts** hiding in a model, listed so you can review them before publish
- Instance/part/script counts, approximate size in studs, and lowest point
  (handy for checking a model is not floating or buried)

No dependencies. Python 3.10+. Read-only: it never modifies your file.

## Install

```bash
pip install rbx-audit
```

Or run it straight from a clone:

```bash
PYTHONPATH=src python3 -m rbx_audit examples/sample.rbxmx
```

## Use

```bash
rbx-audit MyIsland.rbxmx
rbx-audit MyIsland.rbxmx --fail-on warning   # CI gate
rbx-audit MyIsland.rbxmx --json              # machine-readable report
```

Example output:

```text
rbx-audit: examples/sample.rbxmx
  instances: 5  parts: 3  scripts: 1
  size (studs, approx): 20.0 x 10.5 x 16.25
  lowest point Y: 0.0
  top classes: Part=2, Model=1, MeshPart=1, Script=1
  WARNING unanchored-part [SampleHouse/LooseRoof]: Part is not Anchored; ...
  WARNING local-texture-path [SampleHouse/Sign]: TextureID points at a local path ...
  INFO script-present [SampleHouse/DoorScript]: Script will run when imported; ...
  summary: 0 errors, 2 warnings, 1 info
```

## Library use

```python
from rbx_audit import audit_file

report = audit_file("MyIsland.rbxmx")
for finding in report.warnings:
    print(finding.code, finding.path, finding.message)
```

## Notes and limits

- Works on the XML formats (`.rbxmx`, `.rbxlx`). Binary `.rbxm` / `.rbxl`
  files are not parsed — save/export as XML from Studio, or convert first.
- Bounding boxes are axis-aligned approximations from CFrame position + Size,
  so rotated parts are approximate. This is a pre-import sanity check, not a
  replacement for a Play test in Studio.

## Contributing

Issues and pull requests welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Run the tests with:

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
