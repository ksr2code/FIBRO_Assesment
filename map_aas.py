"""Map ER15 technical_data.json into a copy of the supplied AAS template."""
# This is where we fill in the product values and save the finished copy as completed_aas.json.
import json
import math
from copy import deepcopy
from pathlib import Path

# Find the template, cleaned data and output beside this script.
ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT / "Fibro_4-815-911-0155.json"
DATA = ROOT / "technical_data.json"
OUTPUT = ROOT / "completed_aas.json"


def read_json(path):
    # Check the file is there before we read it. utf-8-sig also handles a leading byte order mark.
    if not path.is_file():
        raise ValueError(f"Missing {path.name}. Check the folder or run Phase 5 first.")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def find_one(items, name):
    # We need one exact match. Picking the first of two matches could update the wrong item.
    matches = [item for item in items if item.get("idShort") == name]
    if len(matches) != 1:
        raise ValueError(f"Expected one {name}, found {len(matches)}")
    return matches[0]


def aas_value(prop, value):
    """Check the declared type, then encode the AAS property value as text."""
    kind = prop["valueType"]
    key = prop["idShort"]
    # Check the exact type because Python also treats True and False as integers.
    if kind == "xs:integer" and type(value) is int:
        return str(value)  # Zero is valid.
    # A double can hold a whole number or a decimal. Reject infinity and NaN.
    if kind == "xs:double" and type(value) in (float, int) and math.isfinite(value):
        return str(value)
    if kind == "xs:string":
        # A placeholder like 'null' would look filled in even though the value is missing.
        if isinstance(value, str) and value.strip().lower() not in ("", "none", "null"):
            return value
        # The PDF gives a number, but the original motor_speed property is xs:string.
        if key == "motor_speed" and type(value) is int:
            return str(value)
    raise ValueError(f"{key}: {value!r} is missing or incompatible with {kind}")


def map_aas(template, data):
    # Make a separate copy all the way down to the nested properties.
    result = deepcopy(template)
    # Find the shell for this article and check that it links to our technical data.
    shell = find_one(result["assetAdministrationShells"], "Fibro_" + data["article_number"])
    model = find_one(result["submodels"], "TechnicalData")
    if not any(ref["keys"] == [{"type": "Submodel", "value": model["id"]}]
               for ref in shell["submodels"]):
        raise ValueError("Shell does not reference the TechnicalData submodel.")

    areas = find_one(model["submodelElements"], "TechnicalPropertyAreas")
    rows = data["properties"]
    seen = set()
    unit_count = 0

    # Walk through the template and use each idShort to find its cleaned PDF row.
    for group in areas["value"]:
        section = next(d["text"] for d in group["displayName"] if d["language"] == "en")
        for prop in group["value"]:
            key = prop["idShort"]
            if key in seen or key not in rows or prop["modelType"] != "Property":
                raise ValueError(f"Duplicate, missing or invalid property: {key}")
            row = rows[key]
            # Double-check the section so a value can't end up under the wrong heading.
            if row["section"] != section:
                raise ValueError(f"{key}: expected section {section}")

            # Only the property value and the existing Unit qualifier may change.
            prop["value"] = aas_value(prop, row.get("value"))
            units = [q for q in prop.get("qualifiers", []) if q["type"] == "Unit"]
            unit = row["unit"]
            # If the template has a unit field, we need exactly one field and a real unit.
            if units:
                if len(units) != 1 or not isinstance(unit, str) or unit.strip().lower() in ("", "none", "null"):
                    raise ValueError(f"{key}: missing or ambiguous unit")
                units[0]["value"] = unit
                unit_count += 1
            elif unit is not None:
                # Stop if the data supplies a unit that the template has nowhere to store.
                raise ValueError(f"{key}: no existing Unit qualifier for {unit!r}")
            seen.add(key)

    # Check for leftover rows, then compare the totals with this ER15 template.
    if seen != set(rows):
        raise ValueError(f"Unmapped properties: {sorted(set(rows) - seen)}")
    if len(seen) != 33 or unit_count != 16:
        raise ValueError("Unexpected ER15 template coverage. Check the template version.")
    return result, len(seen), unit_count


def main():
    # Load both inputs and fill the copy before we touch the output file.
    original = read_json(TEMPLATE)
    data = read_json(DATA)
    result, count, units = map_aas(original, data)
    # Write only after all checks pass. Replace the output in one step.
    temp = OUTPUT.with_suffix(".json.tmp")
    temp.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8")
    # Read the saved copy back and make sure the original file still matches what we loaded.
    if read_json(temp) != result or read_json(TEMPLATE) != original:
        raise ValueError("Output verification failed or the template changed.")
    temp.replace(OUTPUT)
    print("Shell reference: OK")
    print(f"Mapped properties: {count}")
    print(f"Unit qualifiers populated: {units}")
    print("Original template unchanged: OK")
    print(f"Saved {OUTPUT.name}")


if __name__ == "__main__":
    # If a check fails, warn the reader that a previous output might still be on disk.
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, StopIteration) as error:
        raise SystemExit(f"Mapping stopped: {error}. Do not use any older output.") from error
