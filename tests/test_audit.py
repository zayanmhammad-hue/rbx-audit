import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rbx_audit import audit_file, audit_xml  # noqa: E402
from rbx_audit.cli import main  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample.rbxmx"

PART = """
<Item class="Part"><Properties>
  <string name="Name">{name}</string>
  <bool name="Anchored">{anchored}</bool>
  <Vector3 name="Size"><X>{sx}</X><Y>{sy}</Y><Z>{sz}</Z></Vector3>
  <CoordinateFrame name="CFrame"><X>{x}</X><Y>{y}</Y><Z>{z}</Z></CoordinateFrame>
</Properties></Item>"""


def model(*items):
    return ('<roblox version="4"><Item class="Model"><Properties>'
            '<string name="Name">M</string></Properties>'
            + "".join(items) + "</Item></roblox>")


def part(name="P", anchored="true", x=0, y=0, z=0, sx=4, sy=4, sz=4):
    return PART.format(name=name, anchored=anchored, x=x, y=y, z=z,
                       sx=sx, sy=sy, sz=sz)


class AuditTests(unittest.TestCase):
    def test_sample_file(self):
        report = audit_file(SAMPLE)
        self.assertEqual(report.part_count, 3)
        self.assertEqual(report.script_count, 1)
        codes = {f.code for f in report.findings}
        self.assertIn("unanchored-part", codes)
        self.assertIn("local-texture-path", codes)
        self.assertIn("script-present", codes)
        self.assertEqual(report.bounds[0][1], 0.0)  # floor bottom

    def test_clean_model_has_no_warnings(self):
        report = audit_xml(model(part()))
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.errors, [])

    def test_duplicate_part_flagged(self):
        report = audit_xml(model(part("A"), part("B")))
        self.assertIn("duplicate-part", {f.code for f in report.findings})

    def test_non_positive_size_is_error(self):
        report = audit_xml(model(part(sx=0)))
        self.assertTrue(report.errors)

    def test_empty_file_is_error(self):
        report = audit_xml('<roblox version="4"></roblox>')
        self.assertIn("empty-file", {f.code for f in report.findings})

    def test_humanoid_rig_parts_are_not_unanchored_warnings(self):
        humanoid = ('<Item class="Humanoid"><Properties>'
                    '<string name="Name">Humanoid</string>'
                    '</Properties></Item>')
        report = audit_xml(model(
            humanoid,
            part("Torso", anchored="false", x=0),
            part("Head", anchored="false", x=10),
        ))
        self.assertNotIn("unanchored-part",
                         {f.code for f in report.findings})

    def test_cli_json_and_fail_on(self):
        self.assertEqual(main([str(SAMPLE)]), 0)
        self.assertEqual(main(["--fail-on", "warning", str(SAMPLE)]), 1)
        self.assertEqual(main(["--json", str(SAMPLE)]), 0)


if __name__ == "__main__":
    unittest.main()
