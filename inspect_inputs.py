import json
from pathlib import Path

import pymupdf


# Project paths
BASE_DIR = Path(__file__).resolve().parent

PDF_PATH = BASE_DIR / "data" / "product_technical_data_ER15.pdf"

TEMPLATE_PATH = BASE_DIR / "Fibro_4-815-911-0155.json"


def inspect_pdf():
    print("\n========== PDF INSPECTION ==========")

    with pymupdf.open(PDF_PATH) as pdf:
        print(f"PDF name: {PDF_PATH.name}")
        print(f"Total pages: {len(pdf)}")

        for page_number, page in enumerate(pdf, start=1):
            text = page.get_text("text", sort=True)

            print(f"\n========== PAGE {page_number} ==========")
            print(text)


def inspect_aas():
    print("\n========== AAS INSPECTION ==========")

    with open(TEMPLATE_PATH, "r", encoding="utf-8-sig") as file:
        aas = json.load(file)

    shell = aas["assetAdministrationShells"][0]
    submodel = aas["submodels"][0]

    print(f"Shell ID: {shell['id']}")
    print(f"Shell name: {shell['idShort']}")
    print(f"Submodel: {submodel['idShort']}")
    print(f"Submodel ID: {submodel['id']}")

    # Verify the shell references the correct submodel
    reference_id = shell["submodels"][0]["keys"][0]["value"]

    print(f"Reference matches: {reference_id == submodel['id']}")

    # Access technical property areas
    areas = next(
        element
        for element in submodel["submodelElements"]
        if element.get("idShort") == "TechnicalPropertyAreas"
    )

    groups = areas["value"]

    total_properties = 0

    print("\n========== TECHNICAL PROPERTIES ==========")

    for group in groups:
        group_name = next(
            (
                name["text"]
                for name in group.get("displayName", [])
                if name["language"] == "en"
            ),
            "Unknown"
        )

        print(f"\n--- {group_name} ---")

        for prop in group["value"]:
            property_name = prop["idShort"]
            value_type = prop["valueType"]
            current_value = prop.get("value")

            unit = next(
                (
                    qualifier.get("value")
                    for qualifier in prop.get("qualifiers", [])
                    if qualifier.get("type") == "Unit"
                ),
                None
            )

            print(
                f"{property_name:35} "
                f"Type: {value_type:12} "
                f"Value: {str(current_value):20} "
                f"Unit: {unit}"
            )

            total_properties += 1

    print("\n========== SUMMARY ==========")
    print(f"Total technical sections: {len(groups)}")
    print(f"Total technical properties: {total_properties}")


if __name__ == "__main__":
    inspect_pdf()
    inspect_aas()
    