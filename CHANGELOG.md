# Changelog

## 0.1.0

- First release: audit `.rbxmx` / `.rbxlx` files for unanchored parts,
  duplicate (flickering) geometry, local texture paths, non-positive part
  sizes, and embedded scripts.
- Human-readable and `--json` reports, `--fail-on` exit codes for CI.
- Library API: `audit_file` / `audit_xml`.
- Character rigs (models with a Humanoid) and Accessories no longer get
  unanchored-part warnings — rig parts are held by joints/welds, so a clean
  R6 model audits with 0 warnings instead of one per part.
