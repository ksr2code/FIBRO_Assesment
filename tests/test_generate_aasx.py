"""Tests for generate_aasx.py: conversion, validation and error handling."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterator

import pytest

from basyx.aas import model

import generate_aasx

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = REPO_ROOT / "Fibro_4-815-911-0155.json"


def valid_input(tmp_path: Path, name: str = "input.json") -> Path:
    """Write a valid input: the template with defective 'None' values omitted."""
    def fix(node: Any) -> None:
        if isinstance(node, dict):
            if (node.get("modelType") == "Property"
                    and isinstance(node.get("valueType"), str)
                    and node["valueType"].startswith("xs:")
                    and node["valueType"] != "xs:string"
                    and node.get("value") == "None"):
                node.pop("value", None)
            for child in node.values():
                fix(child)
        elif isinstance(node, list):
            for child in node:
                fix(child)

    document = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    fix(document)
    input_path = tmp_path / name
    input_path.write_text(json.dumps(document), encoding="utf-8")
    return input_path


def run_cli(*args: Any) -> subprocess.CompletedProcess:
    """Run generate_aasx.py as a subprocess from the repository root."""
    return subprocess.run(
        [sys.executable, "generate_aasx.py", *map(str, args)],
        cwd=REPO_ROOT, capture_output=True, text=True)


def walk_elements(element: Any) -> Iterator[Any]:
    """Iterate a submodel element and all its child elements."""
    yield element
    if isinstance(element, model.Submodel):
        children = element.submodel_element
    elif isinstance(element, (model.SubmodelElementCollection,
                              model.SubmodelElementList)):
        children = element.value
    else:
        children = ()
    for child in children:
        yield from walk_elements(child)


def elements(store: model.DictIdentifiableStore) -> list[Any]:
    """Return the submodel and all its elements from a package store."""
    submodel = next(o for o in store if isinstance(o, model.Submodel))
    return list(walk_elements(submodel))


def properties(store: model.DictIdentifiableStore) -> dict[str, model.Property]:
    """Map the packaged properties by idShort."""
    return {element.id_short: element for element in elements(store)
            if isinstance(element, model.Property)}


def set_numeric_example_values(document: dict[str, Any]) -> None:
    """Set one xs:double and one xs:integer property to unusual lexical forms."""
    state = {"double": False, "integer": False}

    def fix(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("modelType") == "Property":
                if node.get("valueType") == "xs:double" and not state["double"]:
                    node["value"] = "1.50"
                    state["double"] = True
                elif (node.get("valueType") == "xs:integer"
                        and not state["integer"]):
                    node["value"] = "007"
                    state["integer"] = True
            for child in node.values():
                fix(child)
        elif isinstance(node, list):
            for child in node:
                fix(child)

    fix(document)


def test_round_trip_preserves_the_input(tmp_path: Path) -> None:
    """A valid input converts, and the package reproduces the input."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "product.aasx"
    result = run_cli("--input", input_path, "--output", output_path)
    assert result.returncode == 0, result.stderr
    assert output_path.exists()
    assert not output_path.with_name(output_path.name + ".tmp").exists()
    document = json.loads(input_path.read_text(encoding="utf-8"))
    store = generate_aasx.read_aasx(str(output_path))
    shells = [o for o in store if isinstance(o, model.AssetAdministrationShell)]
    submodels = [o for o in store if isinstance(o, model.Submodel)]
    packaged = elements(store)
    assert len(shells) == 1
    assert len(submodels) == 1
    assert shells[0].id == document["assetAdministrationShells"][0]["id"]
    assert submodels[0].id == document["submodels"][0]["id"]
    assert sum(isinstance(e, model.SubmodelElementCollection)
               for e in packaged) == 9
    assert sum(isinstance(e, model.Property) for e in packaged) == 33
    assert sum(len(e.qualifier) for e in packaged) == 16
    differences, _ = generate_aasx.compare_with_input(document, store)
    assert differences == []


def test_invalid_numeric_value_is_reported(tmp_path: Path) -> None:
    """Strict mode rejects the template's defective value with a clear error."""
    output_path = tmp_path / "product.aasx"
    result = run_cli("--input", TEMPLATE, "--output", output_path)
    assert result.returncode == 1
    assert "ValueError" in result.stderr
    assert "'None'" in result.stderr
    assert not output_path.exists()
    assert not output_path.with_name(output_path.name + ".tmp").exists()


def test_missing_input_is_reported(tmp_path: Path) -> None:
    """A missing input file fails with an error naming the file."""
    missing = tmp_path / "missing.json"
    result = run_cli("--input", missing, "--output", tmp_path / "out.aasx")
    assert result.returncode == 1
    assert str(missing) in result.stderr


def test_same_input_and_output_path_is_rejected(tmp_path: Path) -> None:
    """Identical input and output paths are rejected; the existing file survives."""
    same = valid_input(tmp_path, name="same.aasx")
    before = same.read_bytes()
    result = run_cli("--input", same, "--output", same)
    assert result.returncode == 1
    assert "must be different files" in result.stderr
    assert same.read_bytes() == before


def test_equivalent_numeric_values_are_accepted(tmp_path: Path) -> None:
    """'1.50' (xs:double) and '007' (xs:integer) equal the packaged 1.5 and 7."""
    input_path = valid_input(tmp_path)
    document = json.loads(input_path.read_text(encoding="utf-8"))
    set_numeric_example_values(document)
    input_path.write_text(json.dumps(document), encoding="utf-8")
    result = run_cli("--input", input_path, "--output", tmp_path / "out.aasx")
    assert result.returncode == 0, result.stderr


def test_existing_output_is_preserved_on_failure(tmp_path: Path) -> None:
    """A failing run leaves an existing output byte-identical."""
    output_path = tmp_path / "keep.aasx"
    output_path.write_bytes(b"original bytes")
    result = run_cli("--input", TEMPLATE, "--output", output_path)
    assert result.returncode == 1
    assert output_path.read_bytes() == b"original bytes"
    assert not output_path.with_name(output_path.name + ".tmp").exists()


def test_temporary_file_is_removed_on_failure(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failure after writing the temporary package cleans it up."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "out.aasx"
    output_path.write_bytes(b"keep me")

    def failing_read(path: str) -> model.DictIdentifiableStore:
        raise ValueError("boom")

    monkeypatch.setattr(generate_aasx, "read_aasx", failing_read)
    monkeypatch.setattr(sys, "argv", ["generate_aasx.py", "--input",
                                      str(input_path), "--output",
                                      str(output_path)])
    assert generate_aasx.main() == 1
    assert not output_path.with_name(output_path.name + ".tmp").exists()
    assert output_path.read_bytes() == b"keep me"


def test_validation_failure_reports_each_difference(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture) -> None:
    """Each validation difference is reported and the output is preserved."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "out.aasx"
    output_path.write_bytes(b"untouched")

    def two_differences(document: dict, store: model.DictIdentifiableStore
                        ) -> tuple[list[str], dict[str, int]]:
        return ["difference one", "difference two"], {}

    monkeypatch.setattr(generate_aasx, "compare_with_input", two_differences)
    monkeypatch.setattr(sys, "argv", ["generate_aasx.py", "--input",
                                      str(input_path), "--output",
                                      str(output_path)])
    assert generate_aasx.main() == 1
    captured = capsys.readouterr()
    assert "difference one" in captured.err
    assert "difference two" in captured.err
    assert "left untouched" in captured.err
    assert not output_path.with_name(output_path.name + ".tmp").exists()


def test_changed_value_is_detected(tmp_path: Path) -> None:
    """A changed packaged property value is reported at its path."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "product.aasx"
    assert run_cli("--input", input_path, "--output", output_path).returncode == 0
    document = json.loads(input_path.read_text(encoding="utf-8"))
    store = generate_aasx.read_aasx(str(output_path))
    properties(store)["direction_of_rotation"].value = "detect-me-xyz"
    differences, _ = generate_aasx.compare_with_input(document, store)
    assert differences == [
        "TechnicalData/TechnicalPropertyAreas/Load Data/direction_of_rotation"
        ": value is 'detect-me-xyz', input has 'None'"]


def test_missing_referenced_submodel_is_detected(tmp_path: Path) -> None:
    """A package with the shell alone misses the submodel and its reference."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "product.aasx"
    assert run_cli("--input", input_path, "--output", output_path).returncode == 0
    document = json.loads(input_path.read_text(encoding="utf-8"))
    shell = next(o for o in generate_aasx.read_aasx(str(output_path))
                 if isinstance(o, model.AssetAdministrationShell))
    generate_aasx.write_aasx(model.DictIdentifiableStore([shell]),
                             str(tmp_path / "shell_only.aasx"))
    differences, _ = generate_aasx.compare_with_input(
        document, generate_aasx.read_aasx(str(tmp_path / "shell_only.aasx")))
    assert any("which is not in the package" in d for d in differences)
    assert any("is missing from the package" in d for d in differences)


def test_missing_collection_is_detected(tmp_path: Path) -> None:
    """A dropped collection is reported as an element count mismatch."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "product.aasx"
    assert run_cli("--input", input_path, "--output", output_path).returncode == 0
    document = json.loads(input_path.read_text(encoding="utf-8"))
    store = generate_aasx.read_aasx(str(output_path))
    submodel = next(o for o in store if isinstance(o, model.Submodel))
    top = list(submodel.submodel_element)[0]
    top.value.remove(list(top.value)[-1])
    differences, _ = generate_aasx.compare_with_input(document, store)
    assert len(differences) == 1
    assert "input has 9 element(s), package has 8" in differences[0]


def test_changed_unit_is_detected(tmp_path: Path) -> None:
    """A changed unit qualifier value is reported at the property's path."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "product.aasx"
    assert run_cli("--input", input_path, "--output", output_path).returncode == 0
    document = json.loads(input_path.read_text(encoding="utf-8"))
    store = generate_aasx.read_aasx(str(output_path))
    unit = next(q for q in properties(store)["height"].qualifier
                if q.type == "Unit")
    unit.value = "mm"
    differences, _ = generate_aasx.compare_with_input(document, store)
    assert differences == [
        "TechnicalData/TechnicalPropertyAreas/Load Data/height"
        "/qualifier Unit: value is 'mm', input has 'None'"]


def test_changed_value_type_is_detected(tmp_path: Path) -> None:
    """A changed qualifier value type is reported; the value is then skipped."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "product.aasx"
    assert run_cli("--input", input_path, "--output", output_path).returncode == 0
    document = json.loads(input_path.read_text(encoding="utf-8"))
    store = generate_aasx.read_aasx(str(output_path))
    unit = next(q for q in properties(store)["height"].qualifier
                if q.type == "Unit")
    unit.value_type = model.datatypes.XSD_TYPE_CLASSES["xs:integer"]
    differences, _ = generate_aasx.compare_with_input(document, store)
    assert len(differences) == 1
    assert ("height/qualifier Unit: valueType is xs:integer, "
            "input has 'xs:string'") in differences[0]


def test_missing_unit_is_detected(tmp_path: Path) -> None:
    """A removed unit qualifier is reported as a qualifier count mismatch."""
    input_path = valid_input(tmp_path)
    output_path = tmp_path / "product.aasx"
    assert run_cli("--input", input_path, "--output", output_path).returncode == 0
    document = json.loads(input_path.read_text(encoding="utf-8"))
    store = generate_aasx.read_aasx(str(output_path))
    height = properties(store)["height"]
    height.qualifier.remove(next(q for q in height.qualifier if q.type == "Unit"))
    differences, _ = generate_aasx.compare_with_input(document, store)
    assert len(differences) == 1
    assert "input has 1 qualifier(s), package has 0" in differences[0]


def test_input_file_is_not_modified(tmp_path: Path) -> None:
    """Neither the input copy nor the original template is ever modified."""
    input_path = valid_input(tmp_path)
    input_before = input_path.read_bytes()
    template_before = TEMPLATE.read_bytes()
    result = run_cli("--input", input_path, "--output", tmp_path / "out.aasx")
    assert result.returncode == 0
    assert input_path.read_bytes() == input_before
    assert TEMPLATE.read_bytes() == template_before


def test_multilanguageproperty_input_is_accepted(tmp_path: Path) -> None:
    """A MultiLanguageProperty is compared by type only and accepted."""
    document: dict[str, Any] = {
        "assetAdministrationShells": [{
            "modelType": "AssetAdministrationShell", "idShort": "S",
            "id": "urn:test:aas:1",
            "assetInformation": {"assetKind": "Instance",
                                 "globalAssetId": "urn:test:aas:1"},
            "submodels": [{"type": "ModelReference",
                           "keys": [{"type": "Submodel",
                                     "value": "urn:test:sm:1"}]}]}],
        "submodels": [{
            "modelType": "Submodel", "idShort": "SM", "id": "urn:test:sm:1",
            "submodelElements": [{
                "modelType": "MultiLanguageProperty", "idShort": "note",
                "value": [{"language": "en", "text": "hello"}]}]}],
        "conceptDescriptions": []}
    input_path = tmp_path / "mlp.json"
    input_path.write_text(json.dumps(document), encoding="utf-8")
    result = run_cli("--input", input_path, "--output", tmp_path / "mlp.aasx")
    assert result.returncode == 0, result.stderr
