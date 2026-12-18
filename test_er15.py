"""Regression tests for the supplied ER15 sheet. Run: python -m pytest -q test_er15.py"""
# Here we check the full journey from the PDF to the finished AAS.
# We also try a few wrong inputs to make sure the mapping stops when it should.


import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from map_aas import map_aas

# Use the same product files for the saved results and the fresh test run.
ROOT = Path(__file__).resolve().parent
TEMPLATE = "Fibro_4-815-911-0155.json"
PDF = "data/product_technical_data_ER15.pdf"

# Reference values transcribed from the two PDF pages for testing only.
# Each tuple gives the expected normalized value and its unit.
PAGE_1 = {
            "division": (2, None),
            "direction_of_rotation": ("CW - CCW", None),
            "working_position": ("table top horizontal, turning axis vertical", None),
            "height": (220, "mm"),
            "center_hole": (70, "mm"),
            "weight": (150, "kg"),
            "diameter": (410, "mm"),
            "boring_pattern": ("standard", None),
            "runout_of_centre_bore": (0.03, "mm"),
            "runout_of_table_top_face": (0.03, "mm"),
            "parallelism_table_top_housing": (0.06, "mm"),
            "indexing_accuracy": (20, "arcsec"),
            "indexing_time_ts": (4.08, "s"),
            "dwell_time_th": (0.32, "s"),
            "rotating_diameter": (2000, "mm"),
            "mass_moment_of_inertia": (260, "kgm²"),
            "additional_tangential_moment": (0, "Nm"),
}
PAGE_2 = {
            "drive_arrangement": (142, None),
            "motor_brand": ("SEW", None),
            "type_drive_data": ("SA57DRN80MK6BE1/HR/IS/TF", None),
            "motor_speed": (935, "min-1"),
            "design": ("M3B-0°", None),
            "voltage_frequency": ("230/400 V 50 Hz", None),
            "power": (0.37, "kW"),
            "current": (1.13, "A"),
            "protection_class": ("F / IP54", None),
            "brake_voltage_moment": ("400 VAC 5 Nm", None),
            "type_gearbox": ("worm gear unit", None),
            "gear_reduction": (69.39, None),
            "speed_n2": (13, None),
            "position_switch": ("BES M12MI-PSC20B-S04G Balluff", None),
            "plug": ("without", None),
            "centring_ring": (170, None),
}
# Keep the pages separate above so we can check where each value came from.
EXPECTED = PAGE_1 | PAGE_2


def load(path):
    # Read the JSON as text, skipping the optional byte order mark at the start.
    return path.read_text(encoding="utf-8-sig")


def properties(document):
    # Collect the properties from every section into one list for easy comparison.
    model = next(m for m in document["submodels"] if m["idShort"] == "TechnicalData")
    areas = next(e for e in model["submodelElements"] if e["idShort"] == "TechnicalPropertyAreas")
    return [p for group in areas["value"] for p in group["value"]]


class TestER15(unittest.TestCase):
    def setUp(self):
        # Start each test with fresh data so a change in one test can't affect the next.
        self.template = json.loads(load(ROOT / TEMPLATE))
        self.output = json.loads(load(ROOT / "completed_aas.json"))
        self.data = json.loads(load(ROOT / "technical_data.json"))
        self.rows = self.data["properties"]

    def test_document_and_coverage(self):
        # Check the product, the nine sections and the property names in both outputs.
        self.assertEqual(self.data["article_number"], "4-815-911-0155")
        self.assertEqual(self.data["source_pdf"], Path(PDF).name)
        self.assertEqual(set(self.rows), set(EXPECTED))
        self.assertEqual(len({r["section"] for r in self.rows.values()}), 9)
        self.assertCountEqual([p["idShort"] for p in properties(self.output)], list(EXPECTED))

    def test_values_units_and_source_pages(self):
        # Compare each reading with the sheet and make sure we can trace it back to its page.
        for key, (value, unit) in EXPECTED.items():
            row = self.rows[key]
            self.assertEqual(row["page"], 1 if key in PAGE_1 else 2, key)
            self.assertTrue(row["raw_lines"], key)
            # Python considers 2 and 2.0 equal, so check the type separately.
            self.assertIs(type(row["value"]), type(value), key)
            self.assertEqual((row["value"], row["unit"]), (value, unit), key)

    def test_approximation_and_tolerances(self):
        # Make sure we kept details that a number alone can't tell us, like the fit k6.
        self.assertTrue(self.rows["weight"]["approximate"])
        self.assertEqual(self.rows["indexing_accuracy"]["tolerance_sign"], "±")
        self.assertEqual(self.rows["centring_ring"]["tolerance_class"], "k6")
        for key in ("weight", "indexing_accuracy", "speed_n2", "centring_ring"):
            self.assertTrue(self.rows[key]["notes"], key)

    def test_combined_measurements(self):
        # Check that readings printed together still have their own values and units.
        supply = self.rows["voltage_frequency"]["components"]
        self.assertEqual(supply["voltage"], {"value": [230, 400], "unit": "V"})
        self.assertEqual(supply["frequency"], {"value": 50, "unit": "Hz"})
        brake = self.rows["brake_voltage_moment"]["components"]
        self.assertEqual(brake["brake_voltage"], {"value": 400, "unit": "VAC"})
        self.assertEqual(brake["brake_moment"], {"value": 5, "unit": "Nm"})

    def test_shell_reference(self):
        # Follow the link from the product shell to the actual TechnicalData ID.
        shell = self.output["assetAdministrationShells"][0]
        self.assertEqual(shell["id"], "urn:fibro:aas:4-815-911-0155:0")
        target = next(m for m in self.output["submodels"] if m["idShort"] == "TechnicalData")
        self.assertIn({"type": "ModelReference", "keys": [{"type": "Submodel", "value": target["id"]}]},
                      shell["submodels"])

    def test_mapped_values_and_qualifiers(self):
        # The AAS stores values as text. Check the unit separately wherever one is expected.
        count = 0
        for prop in properties(self.output):
            key = prop["idShort"]
            value, unit = EXPECTED[key]
            self.assertEqual(prop["value"], str(value), key)
            units = [q["value"] for q in prop.get("qualifiers", []) if q["type"] == "Unit"]
            self.assertEqual(units, [] if unit is None else [unit], key)
            count += len(units)
        self.assertEqual(count, 16)

    def test_only_permitted_fields_changed(self):
        # Remove the allowed differences, then compare the entire JSON trees.
        restored = deepcopy(self.output)
        for before, after in zip(properties(self.template), properties(restored), strict=True):
            after["value"] = before["value"]
            for i, qualifier in enumerate(before.get("qualifiers", [])):
                if qualifier["type"] == "Unit":
                    after["qualifiers"][i]["value"] = qualifier["value"]
        # Any difference left here means we changed something else in the template.
        self.assertEqual(restored, self.template)

    def test_missing_property_rejected(self):
        # Simulate a missed PDF row and check that mapping fails.
        del self.rows["height"]
        with self.assertRaises(ValueError):
            map_aas(self.template, self.data)

    def test_fractional_integer_rejected(self):
        # Height must be a whole number here. We shouldn't silently round it.
        self.rows["height"]["value"] = 220.5
        with self.assertRaises(ValueError):
            map_aas(self.template, self.data)

    def test_invented_unit_rejected(self):
        # The sheet gives no unit for n2. Check that a guessed unit gets rejected.
        self.rows["speed_n2"]["unit"] = "rpm"
        with self.assertRaises(ValueError):
            map_aas(self.template, self.data)

    def test_missing_required_unit_rejected(self):
        # Power needs a unit, so a number on its own should fail.
        self.rows["power"]["unit"] = None
        with self.assertRaises(ValueError):
            map_aas(self.template, self.data)

    def test_pipeline_from_pdf_in_temporary_folder(self):
        # Regenerate both deliverables without overwriting the team's working files.
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder)
            (temp / "data").mkdir()
            # Copy only the inputs and scripts so an old result can't hide a missing step.
            for name in (TEMPLATE, PDF, "extract_pdf.py", "normalize_properties.py", "map_aas.py"):
                shutil.copyfile(ROOT / name, temp / name)
            # Run the three scripts in order and show the script's output if a step fails.
            for args in (["extract_pdf.py"], ["normalize_properties.py", "--write"], ["map_aas.py"]):
                run = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=temp,
                                     capture_output=True, encoding="utf-8", timeout=90)
                self.assertEqual(run.returncode, 0, run.stderr or run.stdout)
            # Check both inputs byte for byte to catch even small edits.
            for name in (PDF, TEMPLATE):
                self.assertEqual((temp / name).read_bytes(), (ROOT / name).read_bytes())
            # Compare the JSON contents so differences in indentation don't affect the test.
            for name in ("technical_data.json", "completed_aas.json"):
                self.assertEqual(json.loads(load(temp / name)), json.loads(load(ROOT / name)), name)


# Running this file directly starts the whole test class.
if __name__ == "__main__":
    unittest.main()
