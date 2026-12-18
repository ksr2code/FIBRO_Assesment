"""Convert an Asset Administration Shell JSON file into an AASX package.

Usage:
    uv run generate_aasx.py [--input PATH] [--output PATH]

Loads the input with the BaSyx JSON adapter in strict mode and writes every
AssetAdministrationShell of the input together with its referenced submodels
into a single AASX package.
"""

import argparse
import sys

from basyx.aas import model
from basyx.aas.adapter import aasx
from basyx.aas.adapter.json import read_aas_json_file

DEFAULT_INPUT = "completed_aas.json"
DEFAULT_OUTPUT = "product.aasx"


def load_aas_json(path: str) -> model.DictIdentifiableStore:
    """Load an AAS JSON file in strict mode and return its object store.

    Raises ValueError if the file contains no AssetAdministrationShell.
    """
    objects = read_aas_json_file(path, failsafe=False)
    if not any(isinstance(o, model.AssetAdministrationShell) for o in objects):
        raise ValueError(f"no AssetAdministrationShell found in '{path}'")
    return objects


def write_aasx(objects: model.DictIdentifiableStore, output_path: str) -> tuple[int, int]:
    """Write all shells and their submodels to an AASX package.

    Returns the (number of shells, number of submodels) written.
    """
    shell_ids = [o.id for o in objects
                 if isinstance(o, model.AssetAdministrationShell)]
    submodel_count = sum(isinstance(o, model.Submodel) for o in objects)
    with aasx.AASXWriter(output_path) as writer:
        writer.write_aas(shell_ids, objects,
                         aasx.DictSupplementaryFileContainer())
    return len(shell_ids), submodel_count


def main() -> int:
    """Parse arguments, convert the input file, report the result."""
    parser = argparse.ArgumentParser(
        description="Convert an Asset Administration Shell JSON file "
        "into an AASX package."
    )
    parser.add_argument(
        "--input", default=DEFAULT_INPUT,
        help=f"input AAS JSON file (default: {DEFAULT_INPUT})")
    parser.add_argument(
        "--output", default=DEFAULT_OUTPUT,
        help=f"output AASX package (default: {DEFAULT_OUTPUT})")
    args = parser.parse_args()

    try:
        objects = load_aas_json(args.input)
        shells, submodels = write_aasx(objects, args.output)
    except (OSError, ValueError, TypeError, KeyError,
            model.AASConstraintViolation) as exc:
        print(
            f"error: converting '{args.input}' failed: "
            f"{type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1
    print(
        f"Wrote {shells} AssetAdministrationShell(s) and {submodels} "
        f"Submodel(s) to '{args.output}'."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
