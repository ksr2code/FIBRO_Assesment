"""ER15: preview normalized PDF properties. Use --write to export technical_data.json."""
# Here we turn PDF text into values we can use. For example, '0,37 kW' becomes
# the number 0.37 and the unit kW. We keep the original text for comparison.


import argparse
import json
import re
import sys

from extract_pdf import PDF, ROOT, read_template

# Read the rows from extract_pdf.py and prepare the file that map_aas.py uses.
RAW = ROOT / "raw_properties.json"
OUTPUT = ROOT / "technical_data.json"

# Expected unit spellings on this sheet. Values always come from raw_lines.
MEASUREMENTS = {
    "height": "mm", "center_hole": "mm", "weight": "kg", "diameter": "mm",
    "runout_of_centre_bore": "mm", "runout_of_table_top_face": "mm",
    "parallelism_table_top_housing": "mm", "indexing_time_ts": "s",
    "dwell_time_th": "s", "rotating_diameter": "mm",
    "mass_moment_of_inertia": "kgm²", "additional_tangential_moment": "Nm",
    "motor_speed": "min-1", "power": "kW", "current": "A",
}
# Allow whole numbers and decimals written with either a comma or a dot.
NUMBER = r"\d+(?:[.,]\d+)?"


def number(text):
    """Preserve integers, including zero, and convert German decimals."""
    # For example, 150 stays an integer and 4,08 becomes 4.08.
    return int(text) if text.isdigit() else float(text.replace(",", "."))


def match(pattern, text):
    # Check the entire cell so we don't accidentally ignore a wrong unit at the end.
    # Return just the parts we asked for in parentheses.
    found = re.fullmatch(pattern, text)
    if not found:
        raise ValueError(f"Unexpected PDF cell {text!r}")
    return found.groups()


def normalize(key, row):
    """Keep the original row alongside the parsed result for traceability."""
    # Skip blank lines but keep the line breaks available for codes and translations.
    lines = [line.strip() for line in row["raw_lines"] if line.strip()]
    text = " ".join(lines)
    if not text or text.casefold() in {"none", "null", "-", "n/a"}:
        raise ValueError("Missing source value")

    # Start with a copy of the source details. Use plain text unless a rule below applies.
    result = {**row, "unit": None, "notes": []}
    value = text
    if key in MEASUREMENTS:
        unit = MEASUREMENTS[key]
        # For diameter measurements, check the diameter symbol before reading the number.
        prefix = r"Ø\s*" if key in {"center_hole", "diameter", "rotating_diameter"} else ""
        digits, = match(prefix + rf"({NUMBER})\s*" + re.escape(unit), text)
        value = number(digits)
        result["unit"] = unit
        # The clue that this is an estimate is in the German label.
        if key == "weight":
            result["approximate"] = True
            result["notes"].append("The German label 'Gewicht ca.' indicates approximate weight.")
    elif key in {"division", "drive_arrangement", "speed_n2"}:
        # These rows should contain only whole numbers.
        digits, = match(r"(\d+)", text)
        value = int(digits)
        if key == "speed_n2":
            result["notes"].append("No unit printed for n2. The unit of n1 was not assumed.")
    elif key == "indexing_accuracy":
        # For a reading like ±20 seconds of arc, keep the 20 and the sign separately.
        digits, = match(r'±\s*(\d+)\s*["″]', text)
        value = int(digits)
        result.update(unit="arcsec", tolerance_sign="±")
        result["notes"].append("Symmetric angular tolerance. The value is its magnitude.")
    elif key == "centring_ring":
        # In a marking like Ø170 k6, 170 is the diameter and k6 describes the fit.
        digits, fit = match(r"Ø\s*(\d+)\s*([a-zA-Z]+\d+)", text)
        value = int(digits)
        result["tolerance_class"] = fit
        result["notes"].append(f"Diameter with tolerance class {fit}. No unit printed.")
    elif key == "gear_reduction":
        # Read the ratio after the equals sign and handle the decimal comma.
        ratio, = match(rf"i\s*=\s*({NUMBER})", text)
        value = number(ratio)
    elif key in {"type_drive_data", "position_switch"}:
        # The PDF wraps these codes across lines. Adding a space would change the code.
        value = "".join(lines)
    elif key == "direction_of_rotation":
        # Take the last line and make the spacing consistent, as in CW - CCW.
        value = re.sub(r"\s*-\s*", " - ", lines[-1])
    elif key == "working_position":
        # The last two lines describe the table and its turning axis in English.
        value = ", ".join(lines[-2:])
    elif key in {"boring_pattern", "type_gearbox"}:
        # The English description comes last on these rows.
        value = lines[-1]
    elif key == "plug":
        # For the plug, the English answer comes after the slash.
        value = text.split("/")[-1].strip()
    elif key == "voltage_frequency":
        # Keep one readable supply rating for the template and split out both voltages
        # and the frequency so we can also use them as numbers.
        volts, hz = match(r"(\d+/\d+)\s*V\s*(\d+)\s*Hz", text)
        value = f"{volts} V {hz} Hz"
        result["components"] = {
            "voltage": {"value": [int(v) for v in volts.split("/")], "unit": "V"},
            "frequency": {"value": int(hz), "unit": "Hz"},
        }
    elif key == "brake_voltage_moment":
        # The brake has two readings in one cell. Keep the voltage and torque with their own units.
        volts, torque = match(rf"(\d+)\s*VAC\s*({NUMBER})\s*Nm", text)
        value = f"{volts} VAC {torque.replace(',', '.')} Nm"
        result["components"] = {
            "brake_voltage": {"value": int(volts), "unit": "VAC"},
            "brake_moment": {"value": number(torque), "unit": "Nm"},
        }
    # Keep brand, design and protection class as text.
    result["value"] = value
    return result


def build_data():
    # Compare the extracted rows with the template before cleaning them one by one.
    raw = json.loads(RAW.read_text(encoding="utf-8-sig"))
    shell, groups = read_template()
    expected = {key: section for section, labels in groups.items() for key in labels.values()}
    if raw.keys() != expected.keys():
        raise ValueError(f"Missing or unexpected properties: {sorted(raw.keys() ^ expected.keys())}")

    properties = {}
    for key, section in expected.items():
        row = raw[key]
        # Even if the name matches, the property still needs to be in the right section.
        if row["section"] != section:
            raise ValueError(f"{key} belongs to {section}")
        try:
            properties[key] = normalize(key, row)
        except ValueError as exc:
            # Include the property and page so we know where to look in the PDF.
            raise ValueError(f"{key} on page {row['page']}: {exc}") from exc
    # Keep the source file and article number with the values for the mapping step.
    return {"source_pdf": PDF.name, "article_number": shell.removeprefix("Fibro_"),
            "properties": properties}


def main():
    # Show a preview by default. Add --write when we want to save the cleaned data.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Save the checked preview to technical_data.json")
    args = parser.parse_args()
    data = build_data()
    properties = data["properties"]
    # Print each note next to the value it explains.
    for key, p in properties.items():
        print(f"{key:32} {p['value']} {p['unit'] or ''}".rstrip())
        for note in p["notes"]:
            print("  Note:", note)
    print(f"Normalized properties: {len(properties)}")
    print("Properties with notes:", sum(bool(p["notes"]) for p in properties.values()))
    if args.write:
        OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                          encoding="utf-8")
        print(f"Saved {OUTPUT.name}")
    else:
        print("Preview only. No JSON files changed.")


if __name__ == "__main__":
    # Escape symbols the terminal can't print so the preview can still finish.
    sys.stdout.reconfigure(errors="backslashreplace")
    main()
