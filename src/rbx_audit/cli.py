"""Command-line interface: rbx-audit MODEL.rbxmx [--json] [--fail-on warning]"""

from __future__ import annotations

import argparse
import json
import sys

from .audit import audit_file


def format_report(report):
    lines = [f"rbx-audit: {report.source}",
             f"  instances: {report.total_instances}  "
             f"parts: {report.part_count}  scripts: {report.script_count}"]
    if report.bounds:
        lo, hi = report.bounds
        size = tuple(round(hi[i] - lo[i], 2) for i in range(3))
        lines.append(f"  size (studs, approx): {size[0]} x {size[1]} x {size[2]}")
        lines.append(f"  lowest point Y: {round(lo[1], 2)}")
    top = sorted(report.class_counts.items(), key=lambda kv: -kv[1])[:8]
    if top:
        lines.append("  top classes: " + ", ".join(f"{k}={v}" for k, v in top))
    if not report.findings:
        lines.append("  no findings -- clean.")
    for finding in report.findings:
        where = f" [{finding.path}]" if finding.path else ""
        lines.append(f"  {finding.level.upper()} {finding.code}{where}: "
                     f"{finding.message}")
    lines.append(f"  summary: {len(report.errors)} errors, "
                 f"{len(report.warnings)} warnings, "
                 f"{len(report.findings) - len(report.errors) - len(report.warnings)} info")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="rbx-audit",
        description="Audit a Roblox XML model/place file (.rbxmx/.rbxlx) "
                    "for unanchored parts, duplicate/flickering geometry, "
                    "local texture paths, scripts, and size before import.")
    parser.add_argument("files", nargs="+", help="model/place XML files")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--fail-on", choices=("error", "warning", "never"),
                        default="error",
                        help="exit non-zero at this severity (default: error)")
    args = parser.parse_args(argv)

    reports, failed = [], False
    for name in args.files:
        try:
            report = audit_file(name)
        except Exception as exc:  # unreadable / not XML
            print(f"rbx-audit: cannot audit {name}: {exc}", file=sys.stderr)
            failed = True
            continue
        reports.append(report)
        if args.fail_on == "error" and report.errors:
            failed = True
        if args.fail_on == "warning" and (report.errors or report.warnings):
            failed = True

    if args.json:
        print(json.dumps([r.to_dict() for r in reports], indent=2))
    else:
        for report in reports:
            print(format_report(report))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
