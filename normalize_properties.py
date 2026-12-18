"""ER15: preview normalized PDF properties. Use --write to export technical_data.json."""
import argparse
import json
import re
import sys

from extract_pdf import PDF, ROOT, read_template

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
NUMBER = r"\d+(?:[.,]\d+)?"


def number(text):
    """Preserve integers, including zero, and convert German decimals."""
    return int(text) if text.isdigit() else float(text.replace(",", "."))


def match(pattern, text):
    found = re.fullmatch(pattern, text)
    if not found:
        raise ValueError(f"Unexpected PDF cell {text!r}")
    return found.groups()


def normalize(key, row):
    """Keep the original row alongside the parsed result for traceability."""
    lines = [line.strip() for line in row["raw_lines"] if line.strip()]
    text = " ".join(lines)
    if not text or text.casefold() in {"none", "null", "-", "n/a"}:
        raise ValueError("Missing source value")

    result = {**row, "unit": None, "notes": []}
    value = text
    if key in MEASUREMENTS:
        unit = MEASUREMENTS[key]
        prefix = r"Ø\s*" if key in {"center_hole", "diameter", "rotating_diameter"} else ""
        digits, = match(prefix + rf"({NUMBER})\s*" + re.escape(unit), text)
        value = number(digits)
        result["unit"] = unit
        if key == "weight":
            result["approximate"] = True
            result["notes"].append("The German label 'Gewicht ca.' indicates approximate weight.")
    elif key in {"division", "drive_arrangement", "speed_n2"}:
        digits, = match(r"(\d+)", text)
        value = int(digits)
        if key == "speed_n2":
            result["notes"].append("No unit printed for n2. The unit of n1 was not assumed.")
    elif key == "indexing_accuracy":
        digits, = match(r'±\s*(\d+)\s*["″]', text)
        value = int(digits)
        result.update(unit="arcsec", tolerance_sign="±")
        result["notes"].append("Symmetric angular tolerance. The value is its magnitude.")
    elif key == "centring_ring":
        digits, fit = match(r"Ø\s*(\d+)\s*([a-zA-Z]+\d+)", text)
        value = int(digits)
        result["tolerance_class"] = fit
        result["notes"].append(f"Diameter with tolerance class {fit}. No unit printed.")
    elif key == "gear_reduction":
        ratio, = match(rf"i\s*=\s*({NUMBER})", text)
        value = number(ratio)
    elif key in {"type_drive_data", "position_switch"}:
        value = "".join(lines)
    elif key == "direction_of_rotation":
        value = re.sub(r"\s*-\s*", " - ", lines[-1])
    elif key == "working_position":
        value = ", ".join(lines[-2:])
    elif key in {"boring_pattern", "type_gearbox"}:
        value = lines[-1]
    elif key == "plug":
        value = text.split("/")[-1].strip()
    elif key == "voltage_frequency":
        volts, hz = match(r"(\d+/\d+)\s*V\s*(\d+)\s*Hz", text)
        value = f"{volts} V {hz} Hz"
        result["components"] = {
            "voltage": {"value": [int(v) for v in volts.split("/")], "unit": "V"},
            "frequency": {"value": int(hz), "unit": "Hz"},
        }
    elif key == "brake_voltage_moment":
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
    raw = json.loads(RAW.read_text(encoding="utf-8-sig"))
    shell, groups = read_template()
    expected = {key: section for section, labels in groups.items() for key in labels.values()}
    if raw.keys() != expected.keys():
        raise ValueError(f"Missing or unexpected properties: {sorted(raw.keys() ^ expected.keys())}")

    properties = {}
    for key, section in expected.items():
        row = raw[key]
        if row["section"] != section:
            raise ValueError(f"{key} belongs to {section}")
        try:
            properties[key] = normalize(key, row)
        except ValueError as exc:
            raise ValueError(f"{key} on page {row['page']}: {exc}") from exc
    return {"source_pdf": PDF.name, "article_number": shell.removeprefix("Fibro_"),
            "properties": properties}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Save the checked preview to technical_data.json")
    args = parser.parse_args()
    data = build_data()
    properties = data["properties"]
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
    sys.stdout.reconfigure(errors="backslashreplace")
    main()
