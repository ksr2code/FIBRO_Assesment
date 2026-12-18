"""Convert an Asset Administration Shell JSON file into a validated AASX package.

Usage:
    uv run generate_aasx.py [--input PATH] [--output PATH]

Loads the input with the BaSyx JSON adapter in strict mode, writes an AASX
package to a temporary file next to the output, reads the package back and
compares it against the original input JSON. The output is published (renamed
from the temporary file) only if the package reproduces the input; otherwise
it fails with a clear error and any existing output is left untouched.
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Iterable

from basyx.aas import model
from basyx.aas.adapter import aasx
from basyx.aas.adapter.json import read_aas_json_file

DEFAULT_INPUT = "completed_aas.json"
DEFAULT_OUTPUT = "product.aasx"


def load_json_document(path: str) -> dict[str, Any]:
    """Load the raw input JSON; it is the reference for the comparison."""
    with open(path, "r", encoding="utf-8") as file:
        document = json.load(file)
    if not isinstance(document, dict):
        raise ValueError(f"input '{path}' does not contain a JSON object")
    return document


def load_aas_json(path: str) -> model.DictIdentifiableStore:
    """Load an AAS JSON file in strict mode and return its object store."""
    objects = read_aas_json_file(path, failsafe=False)
    if not any(isinstance(o, model.AssetAdministrationShell) for o in objects):
        raise ValueError(f"no AssetAdministrationShell found in '{path}'")
    return objects


def write_aasx(objects: model.DictIdentifiableStore, output_path: str) -> None:
    """Write all shells and their submodels to an AASX package."""
    shell_ids = [o.id for o in objects
                 if isinstance(o, model.AssetAdministrationShell)]
    with aasx.AASXWriter(output_path) as writer:
        writer.write_aas(shell_ids, objects,
                         aasx.DictSupplementaryFileContainer())


def read_aasx(path: str) -> model.DictIdentifiableStore:
    """Read an AASX package back into a fresh object store."""
    store: model.DictIdentifiableStore = model.DictIdentifiableStore()
    with aasx.AASXReader(path) as reader:
        reader.read_into(store, aasx.DictSupplementaryFileContainer())
    return store


def normalize(type_name: str) -> str:
    """Normalize a type name so JSON 'Submodel' matches SDK 'SUBMODEL'."""
    return type_name.replace("_", "").lower()


def referenced_id(reference: model.Reference) -> str:
    """Return the id string a reference points to (its last key value)."""
    return reference.key[-1].value


def display_name(element: dict[str, Any], fallback: str) -> str:
    """Pick a readable name: idShort, English displayName text, or fallback."""
    if "idShort" in element:
        return element["idShort"]
    for language_string in element.get("displayName", []):
        if language_string.get("language", "en").lower().startswith("en"):
            return language_string.get("text", fallback)
    return fallback


def compare_references(expected: list[dict[str, Any]], actual: list[Any],
                       label: str, differences: list[str]) -> None:
    """Compare JSON references against SDK references, order-sensitively."""
    if len(expected) != len(actual):
        differences.append(f"{label}: input has {len(expected)} reference(s), "
                           f"package has {len(actual)}")
    for index, (ref_json, ref) in enumerate(zip(expected, actual)):
        ref_label = f"{label} reference #{index}"
        if normalize(ref_json.get("type", "")) != normalize(type(ref).__name__):
            differences.append(f"{ref_label}: type is {type(ref).__name__}, "
                               f"input has '{ref_json.get('type')}'")
        keys_json = ref_json.get("keys", [])
        keys = list(ref.key)
        if len(keys_json) != len(keys):
            differences.append(f"{ref_label}: input has {len(keys_json)} key(s), "
                               f"package has {len(keys)}")
        for key_index, (key_json, key) in enumerate(zip(keys_json, keys)):
            key_label = f"{ref_label} key #{key_index}"
            if normalize(key_json.get("type", "")) != normalize(key.type.name):
                differences.append(f"{key_label}: type is {key.type.name}, "
                                   f"input has '{key_json.get('type')}'")
            if key.value != key_json.get("value"):
                differences.append(f"{key_label}: value is '{key.value}', "
                                   f"input has '{key_json.get('value')}'")


def compare_value(json_object: dict[str, Any], aas_object: Any,
                  label: str, differences: list[str]) -> None:
    """Compare a valueType/value pair (Property or Qualifier) with the input.

    Values are compared as parsed datatypes, so equivalent lexical forms
    ('1.50' and 1.5, '007' and 7) match.
    """
    expected_type = model.datatypes.XSD_TYPE_CLASSES.get(
        json_object.get("valueType"))
    if expected_type is not aas_object.value_type:
        actual_name = model.datatypes.XSD_TYPE_NAMES.get(
            aas_object.value_type, str(aas_object.value_type))
        differences.append(f"{label}: valueType is {actual_name}, "
                           f"input has '{json_object.get('valueType')}'")
        return
    expected_value = None
    if json_object.get("value") is not None:
        expected_value = model.datatypes.from_xsd(json_object["value"],
                                                  expected_type)
    if expected_value != aas_object.value:
        differences.append(f"{label}: value is {aas_object.value!r}, "
                           f"input has {json_object.get('value')!r}")


def compare_qualifiers(expected: list[dict[str, Any]],
                       actual: Iterable[model.Qualifier],
                       path: str, differences: list[str]) -> None:
    """Compare qualifiers independent of order, sorted by qualifier type."""
    expected_sorted = sorted(expected, key=lambda q: q.get("type", ""))
    actual_sorted = sorted(actual, key=lambda qualifier: qualifier.type)
    if len(expected_sorted) != len(actual_sorted):
        differences.append(f"{path}: input has {len(expected_sorted)} "
                           f"qualifier(s), package has {len(actual_sorted)}")
    for qualifier_json, qualifier in zip(expected_sorted, actual_sorted):
        label = f"{path}/qualifier {qualifier_json.get('type')}"
        if qualifier.type != qualifier_json.get("type"):
            differences.append(f"{label}: qualifier type is {qualifier.type}, "
                               f"input has '{qualifier_json.get('type')}'")
            continue
        compare_value(qualifier_json, qualifier, label, differences)


def compare_elements(expected: list[dict[str, Any]], actual: list[Any],
                     path: str, differences: list[str],
                     counts: dict[str, int]) -> None:
    """Compare submodel elements recursively, position by position."""
    if len(expected) != len(actual):
        differences.append(f"{path}: input has {len(expected)} element(s), "
                           f"package has {len(actual)}")
    for index, (element_json, element) in enumerate(zip(expected, actual)):
        element_path = f"{path}/{display_name(element_json, f'#{index}')}"
        if type(element).__name__ != element_json.get("modelType"):
            differences.append(f"{element_path}: element type is "
                               f"{type(element).__name__}, input has "
                               f"'{element_json.get('modelType')}'")
            continue
        counts["elements"] += 1
        if "idShort" in element_json and element.id_short != element_json["idShort"]:
            differences.append(f"{element_path}: idShort is '{element.id_short}', "
                               f"input has '{element_json['idShort']}'")
        compare_qualifiers(element_json.get("qualifiers", []),
                           element.qualifier, element_path, differences)
        if element_json.get("modelType") == "Property":
            counts["properties"] += 1
            compare_value(element_json, element, element_path, differences)
        elif isinstance(element, (model.SubmodelElementCollection,
                                 model.SubmodelElementList)):
            compare_elements(element_json.get("value", []),
                             list(element.value), element_path,
                             differences, counts)


def compare_shell(shell_json: dict[str, Any],
                  shell: model.AssetAdministrationShell,
                  package_store: model.DictIdentifiableStore,
                  differences: list[str], counts: dict[str, int]) -> None:
    """Compare one packaged shell against its input JSON."""
    counts["shells"] += 1
    shell_id = shell_json["id"]
    if shell.id_short != shell_json.get("idShort"):
        differences.append(f"shell {shell_id}: idShort is '{shell.id_short}', "
                           f"input has '{shell_json.get('idShort')}'")
    asset_json = shell_json.get("assetInformation", {})
    asset_kind = shell.asset_information.asset_kind.name
    if "assetKind" in asset_json and asset_kind.lower() \
            != str(asset_json["assetKind"]).lower():
        differences.append(f"shell {shell_id}: assetKind is '{asset_kind}', "
                           f"input has '{asset_json['assetKind']}'")
    if shell.asset_information.global_asset_id != asset_json.get("globalAssetId"):
        differences.append(f"shell {shell_id}: globalAssetId is "
                           f"'{shell.asset_information.global_asset_id}', "
                           f"input has '{asset_json.get('globalAssetId')}'")
    refs_json = shell_json.get("submodels", [])
    refs = list(shell.submodel)
    compare_references(refs_json, refs, f"shell {shell_id}", differences)
    for ref in refs:
        submodel_id = referenced_id(ref)
        if package_store.get(submodel_id) is None:
            differences.append(f"shell {shell.id} references submodel "
                               f"{submodel_id}, which is not in the package")


def compare_submodel(submodel_json: dict[str, Any], submodel: model.Submodel,
                     differences: list[str], counts: dict[str, int]) -> None:
    """Compare one packaged submodel against its input JSON."""
    counts["submodels"] += 1
    path = display_name(submodel_json, submodel_json["id"])
    if submodel.id_short != submodel_json.get("idShort"):
        differences.append(f"submodel {submodel_json['id']}: idShort is "
                           f"'{submodel.id_short}', input has "
                           f"'{submodel_json.get('idShort')}'")
    semantic_json = submodel_json.get("semanticId")
    expected_refs = [semantic_json] if semantic_json else []
    actual_refs = ([submodel.semantic_id]
                   if submodel.semantic_id is not None else [])
    compare_references(expected_refs, actual_refs, f"{path}/semanticId",
                       differences)
    compare_elements(submodel_json.get("submodelElements", []),
                     list(submodel.submodel_element), path, differences, counts)


def compare_with_input(document: dict[str, Any],
                       package_store: model.DictIdentifiableStore,
                       ) -> tuple[list[str], dict[str, int]]:
    """Compare a read-back package against the input JSON document.

    Returns the list of differences and counts of the compared objects.
    """
    differences: list[str] = []
    counts = {"shells": 0, "submodels": 0, "elements": 0, "properties": 0}
    shells_json = document.get("assetAdministrationShells", [])
    submodels_json = document.get("submodels", [])
    concepts_json = document.get("conceptDescriptions", [])
    input_ids = {obj["id"] for obj in [*shells_json, *submodels_json,
                                       *concepts_json]}
    for shell_json in shells_json:
        shell = package_store.get(shell_json["id"])
        if shell is None:
            differences.append(f"shell {shell_json['id']} is missing "
                               f"from the package")
            continue
        compare_shell(shell_json, shell, package_store, differences, counts)
    for submodel_json in submodels_json:
        submodel = package_store.get(submodel_json["id"])
        if submodel is None:
            differences.append(f"submodel {submodel_json['id']} is missing "
                               f"from the package")
            continue
        compare_submodel(submodel_json, submodel, differences, counts)
    for obj in package_store:
        if obj.id not in input_ids:
            differences.append(f"package contains unexpected object "
                               f"{type(obj).__name__} {obj.id}")
    return differences, counts


def parse_args() -> argparse.Namespace:
    """Parse the command line arguments."""
    parser = argparse.ArgumentParser(
        description="Convert an Asset Administration Shell JSON file into "
        "a validated AASX package.")
    parser.add_argument(
        "--input", default=DEFAULT_INPUT,
        help=f"input AAS JSON file (default: {DEFAULT_INPUT})")
    parser.add_argument(
        "--output", default=DEFAULT_OUTPUT,
        help=f"output AASX package (default: {DEFAULT_OUTPUT})")
    return parser.parse_args()


def main() -> int:
    """Validate the generated package against the input, then publish it."""
    args = parse_args()
    output_path = Path(args.output)
    temp_path = output_path.with_name(output_path.name + ".tmp")
    input_resolved = Path(args.input).resolve()
    if input_resolved in {output_path.resolve(), temp_path.resolve()}:
        print(f"error: input and output paths must be different files, "
              f"got input '{args.input}' and output '{args.output}'",
              file=sys.stderr)
        return 1
    try:
        document = load_json_document(args.input)
        objects = load_aas_json(args.input)
        write_aasx(objects, str(temp_path))
        package_store = read_aasx(str(temp_path))
        differences, counts = compare_with_input(document, package_store)
        if differences:
            for difference in differences:
                print(f"error: package differs from the input: {difference}",
                      file=sys.stderr)
            if output_path.exists():
                print(f"error: existing output '{args.output}' was left "
                      f"untouched", file=sys.stderr)
            return 1
        os.replace(temp_path, output_path)
    except (OSError, ValueError, TypeError, KeyError,
            model.AASConstraintViolation) as exc:
        print(f"error: converting '{args.input}' failed: "
              f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        temp_path.unlink(missing_ok=True)
    print(f"Published '{args.output}' with {counts['shells']} "
          f"AssetAdministrationShell(s), {counts['submodels']} Submodel(s), "
          f"{counts['elements']} submodel element(s), "
          f"{counts['properties']} properties.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
