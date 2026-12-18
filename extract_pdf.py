"""Phase 3: read raw ER15 cells without changing the PDF or the AAS template."""
import json
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent
PDF = ROOT / "data" / "product_technical_data_ER15.pdf"
TEMPLATE = ROOT / "Fibro_4-815-911-0155.json"
OUTPUT = ROOT / "raw_properties.json"


def english(element):
    return next(d["text"] for d in element["displayName"] if d["language"] == "en")


def read_template():
    aas = json.loads(TEMPLATE.read_text(encoding="utf-8-sig"))
    model = next(s for s in aas["submodels"] if s["idShort"] == "TechnicalData")
    areas = next(a for a in model["submodelElements"] if a["idShort"] == "TechnicalPropertyAreas")
    
    # Both the drive and gearbox have a row called "type". Keep the section.
    labels = {}
    for group in areas["value"]:
        section = english(group)
        labels[section] = {}
        for prop in group["value"]:
            key = prop["idShort"]
            # The current row has a separate symbol in the PDF's custom font.
            label = "current" if key == "current" else english(prop)
            labels[section][label] = key
    return aas["assetAdministrationShells"][0]["idShort"], labels


def read_rows(page):
    # ER15 layout in PDF points: German on left, values in middle, English on right.
    # Ignore the footer, margin markers and decorative symbols after the labels.
    pieces = []
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                x, y = span["origin"]
                text = span["text"].strip()
                if text and 240 <= x < 385 and y < 750:
                    pieces.append((y, x, text))

    rows = []
    for y, x, text in sorted(pieces):
        if not rows or y - rows[-1][0] > 3:
            rows.append((y, []))
        rows[-1][1].append((x, text))

    for y, pieces in rows:
        pieces.sort()
        value = " ".join(t for x, t in pieces if x < 365)
        label = " ".join(t for x, t in pieces if x >= 365)
        yield label, value


def extract_page(page, labels, result):
    section = None
    active = None
    pending = ""
    for label, value in read_rows(page):
        if label in labels:
            section = label
            active = None
            continue
        if section is None:
            continue

        # On this sheet, the first motor-code line is above its "type" label.
        if active == "motor_brand" and not label and value:
            if pending:
                raise ValueError("Multiple lines before the motor type. Check page 2.")
            pending = value
            continue
        if pending:
            if label != "type":
                raise ValueError("Unexpected line after the motor brand. Check page 2.")
            value = " ".join(filter(None, [pending, value]))
            pending = ""

        key = labels[section].get(label)
        if key:
            if key in result:
                raise ValueError(f"Duplicate row for {key}")
            active = key
            result[key] = dict(section=section, page=page.number + 1,
                               label=label, raw_lines=[])
        elif label and not (active == "position_switch" and label == '"table top in position"'):
            raise ValueError(f"Unexpected label on page {page.number + 1}: {label}")

        if value and active:
            result[active]["raw_lines"].append(value)


def main():
    shell, labels = read_template()
    expected = {key for props in labels.values() for key in props.values()}
    result = {}
    with pymupdf.open(PDF) as pdf:
        article = shell.removeprefix("Fibro_")
        if article not in pdf[0].get_text():
            raise ValueError("PDF article number does not match the template.")
        for page in pdf:
            extract_page(page, labels, result)

    missing = sorted(key for key in expected if not result.get(key, {}).get("raw_lines"))
    for key, row in result.items():
        print(f"p{row['page']} {key:33} {' | '.join(row['raw_lines'])}")
    if missing:
        raise ValueError(f"Missing PDF values: {missing}. Check the layout before continuing.")
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Extracted {len(result)}/{len(expected)} properties from {len(labels)} sections.")
    print(f"Saved {OUTPUT.name}")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    main()
