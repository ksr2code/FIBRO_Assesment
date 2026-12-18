"""Inspect an AASX package before deployment to BaSyx."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from basyx.aas.adapter.aasx import AASXReader, DictSupplementaryFileContainer
from basyx.aas.model import AssetAdministrationShell, Submodel
from basyx.aas.model.base import AASConstraintViolation
from basyx.aas.model.provider import DictIdentifiableStore

CHUNK_SIZE = 1024 * 1024


def file_sha256(path: Path) -> str:
    """Return the SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def zip_is_valid(path: Path) -> bool:
    """Return whether a file is a readable ZIP archive."""
    try:
        with ZipFile(path) as archive:
            return archive.testzip() is None
    except (BadZipFile, NotImplementedError, OSError, RuntimeError):
        return False


def make_backup(package: Path, backup: Path) -> str:
    """Copy a package unchanged and return the backup digest."""
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(package, backup)
    return file_sha256(backup)


def read_identifiers(path: Path) -> tuple[list[str], list[str]]:
    """Return shell and submodel identifiers found in an AASX package."""
    objects = DictIdentifiableStore()
    files = DictSupplementaryFileContainer()
    with AASXReader(path) as reader:
        reader.read_into(objects, files)

    shell_ids = []
    submodel_ids = []
    for obj in objects:
        if isinstance(obj, AssetAdministrationShell):
            shell_ids.append(str(obj.id))
        elif isinstance(obj, Submodel):
            submodel_ids.append(str(obj.id))
    return shell_ids, submodel_ids


def inspect_package(
    package: Path,
    expected_aas_id: str = "",
    expected_submodel_id: str = "",
    backup: Path | None = None,
) -> dict[str, Any]:
    """Check package structure, identifiers, and optional backup integrity."""
    summary: dict[str, Any] = {
        "ok": False,
        "package": str(package),
        "exists": package.is_file(),
        "size_bytes": 0,
        "sha256": "",
        "zip_valid": False,
        "shell_ids": [],
        "submodel_ids": [],
        "backup": str(backup) if backup is not None else None,
        "backup_sha256": "",
        "errors": [],
    }
    if not summary["exists"]:
        summary["errors"].append(f"package does not exist: {package}")
        return summary

    summary["size_bytes"] = package.stat().st_size
    if summary["size_bytes"] == 0:
        summary["errors"].append("package is empty")
        return summary

    summary["sha256"] = file_sha256(package)
    summary["zip_valid"] = zip_is_valid(package)
    if not summary["zip_valid"]:
        summary["errors"].append("package is not a valid ZIP archive")
        return summary

    try:
        shell_ids, submodel_ids = read_identifiers(package)
    except (
        AASConstraintViolation,
        BadZipFile,
        KeyError,
        OSError,
        ParseError,
        TypeError,
        ValueError,
    ) as error:
        summary["errors"].append(f"could not reopen AASX: {error}")
        return summary

    summary["shell_ids"] = shell_ids
    summary["submodel_ids"] = submodel_ids
    if expected_aas_id and expected_aas_id not in shell_ids:
        summary["errors"].append(f"expected AAS identifier not found: {expected_aas_id}")
    if expected_submodel_id and expected_submodel_id not in submodel_ids:
        summary["errors"].append(f"expected submodel identifier not found: {expected_submodel_id}")

    if backup is not None:
        try:
            backup_digest = make_backup(package, backup)
        except OSError as error:
            summary["errors"].append(f"could not create backup: {error}")
        else:
            summary["backup_sha256"] = backup_digest
            if backup_digest != summary["sha256"]:
                summary["errors"].append("backup digest does not match package digest")

    summary["ok"] = not summary["errors"]
    return summary


def main() -> None:
    """Print the inspection summary and exit with its result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=Path("output/product.aasx"))
    parser.add_argument("--expected-aas-id", default="")
    parser.add_argument("--expected-submodel-id", default="")
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args()

    summary = inspect_package(
        args.package,
        expected_aas_id=args.expected_aas_id,
        expected_submodel_id=args.expected_submodel_id,
        backup=args.backup,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    raise SystemExit(0 if summary["ok"] else 1)


if __name__ == "__main__":
    main()
