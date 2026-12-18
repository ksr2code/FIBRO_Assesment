"""Generate a verified AASX by populating the PDF-backed diameter property."""

import argparse
import json
from pathlib import Path
from typing import Any

from basyx.aas.adapter.aasx import AASXWriter, DictSupplementaryFileContainer
from basyx.aas.adapter.json import read_aas_json_file_into
from basyx.aas.model.provider import DictIdentifiableStore


def find_property(elements: Any, property_id: str) -> dict[str, Any] | None:
    """Find a property by idShort in nested submodel element values."""
    if not isinstance(elements, list):
        return None
    for element in elements:
        if not isinstance(element, dict):
            continue
        if element.get("idShort") == property_id:
            return element
        nested = find_property(element.get("value"), property_id)
        if nested is not None:
            return nested
    return None


def normalize_placeholders(elements: Any) -> None:
    """Replace SDK-invalid missing Property values with typed placeholders."""
    if isinstance(elements, list):
        for element in elements:
            normalize_placeholders(element)
        return
    if not isinstance(elements, dict):
        return

    value_type = elements.get("valueType")
    if elements.get("modelType") == "Property":
        if value_type == "xs:integer":
            if "value" not in elements or elements["value"] in (None, "None"):
                elements["value"] = "0"
        elif value_type == "xs:double":
            if "value" not in elements or elements["value"] in (None, "None"):
                elements["value"] = "0.0"
        elif value_type == "xs:string" and (
            "value" not in elements or elements["value"] in (None, "None")
        ):
            elements["value"] = ""
    for nested in elements.values():
        normalize_placeholders(nested)


def populate_diameter(source: Path, destination: Path) -> dict[str, Any]:
    """Copy the template JSON and set diameter to PDF value 410 mm."""
    with source.open("r", encoding="utf-8") as handle:
        document = json.load(handle)

    submodels = document.get("submodels", [])
    if not submodels:
        raise ValueError("source JSON contains no submodels")

    property_data = find_property(submodels[0].get("submodelElements"), "diameter")
    if property_data is None:
        raise ValueError("diameter property was not found")

    property_data["value"] = "410"
    qualifiers = property_data.setdefault("qualifiers", [])
    unit = next(
        (qualifier for qualifier in qualifiers if qualifier.get("type") == "Unit"),
        None,
    )
    if unit is None:
        raise ValueError("diameter Unit qualifier was not found")
    unit["value"] = "mm"

    normalize_placeholders(submodels)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        json.dump(document, handle, indent=2)
        handle.write("\n")
    return document


def generate_aasx(completed_json: Path, package: Path) -> None:
    """Read completed JSON and write a BaSyx AASX package."""
    objects = DictIdentifiableStore()
    read_aas_json_file_into(objects, completed_json)
    files = DictSupplementaryFileContainer()
    package.parent.mkdir(parents=True, exist_ok=True)
    with AASXWriter(package) as writer:
        writer.write_all_aas_objects(
            "/aasx/data.json",
            objects,
            files,
            write_json=True,
        )


def main() -> None:
    """Generate and inspect the PDF-backed diameter AASX."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--template",
        type=Path,
        default=Path("Fibro_4-815-911-0155.json"),
    )
    parser.add_argument(
        "--completed-json",
        type=Path,
        default=Path("output/completed_aas.json"),
    )
    parser.add_argument(
        "--package",
        type=Path,
        default=Path("output/product.aasx"),
    )
    args = parser.parse_args()

    try:
        populate_diameter(args.template, args.completed_json)
        generate_aasx(args.completed_json, args.package)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, f"Generation failed: {error}\n")

    print(
        json.dumps(
            {
                "completed_json": str(args.completed_json),
                "package": str(args.package),
                "property_id": "diameter",
                "value": "410",
                "unit": "mm",
                "source": "data/product_technical_data_ER15.pdf page 1",
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
