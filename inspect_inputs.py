# I start here to see what the PDF contains and what the AAS template expects.
# This script only prints the details. It leaves both files as they are.


import json
from pathlib import Path

import pymupdf


# Project paths
# Find the inputs relative to this script so we can run it from another folder.
BASE_DIR = Path(__file__).resolve().parent

PDF_PATH = BASE_DIR / "data" / "product_technical_data_ER15.pdf"

TEMPLATE_PATH = BASE_DIR / "Fibro_4-815-911-0155.json"


def inspect_pdf():
    # Show the text page by page so we can compare it with the original sheet.
    print("\n========== PDF INSPECTION ==========")

    with pymupdf.open(PDF_PATH) as pdf:
        print(f"PDF name: {PDF_PATH.name}")
        print(f"Total pages: {len(pdf)}")

        for page_number, page in enumerate(pdf, start=1):
            # Ask PyMuPDF to put the text in reading order using its position on the page.
            text = page.get_text("text", sort=True)

            print(f"\n========== PAGE {page_number} ==========")
            print(text)


def inspect_aas():
    # Check how the Asset Administration Shell (AAS) groups the product details.
    print("\n========== AAS INSPECTION ==========")

    with open(TEMPLATE_PATH, "r", encoding="utf-8-sig") as file:
        aas = json.load(file)

    # This template has the product shell and its technical data in separate lists.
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
        # Use the English heading if we have one. Otherwise show the group as Unknown.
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
            # idShort is the name we use to track this property through all the steps.
            property_name = prop["idShort"]
            value_type = prop["valueType"]
            current_value = prop.get("value")

            # The unit is stored in a separate list of extra details called qualifiers.
            # Some properties, like the motor brand, have no unit.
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

    # These totals give us a quick way to spot missing sections or properties later.
    print("\n========== SUMMARY ==========")
    print(f"Total technical sections: {len(groups)}")
    print(f"Total technical properties: {total_properties}")


# Run both checks only when we open this script directly.
if __name__ == "__main__":
    inspect_pdf()
    inspect_aas()
    