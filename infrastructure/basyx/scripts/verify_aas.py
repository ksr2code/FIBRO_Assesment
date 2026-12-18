"""Reusable REST checks for the local BaSyx AAS Environment."""

import argparse
import base64
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_BASE_URL = "http://localhost:8081"
TIMEOUT_SECONDS = 10


def encode_identifier(identifier: str) -> str:
    """Return a BaSyx-compatible Base64URL encoding of an identifier."""
    encoded = base64.b64encode(identifier.encode("utf-8")).decode("ascii")
    return encoded.replace("+", "-").replace("/", "_").rstrip("=")


def request_json(base_url: str, path: str) -> tuple[int, Any]:
    """GET a JSON endpoint and return its status code and decoded body."""
    url = f"{base_url.rstrip('/')}{path}"
    request = Request(url, headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            status = response.status
            body = response.read()
    except HTTPError as error:
        status = error.code
        body = error.read()

    text = body.decode("utf-8", errors="replace")
    if not text:
        return status, None
    try:
        return status, json.loads(text)
    except json.JSONDecodeError:
        return status, text


def path_for_command(args: argparse.Namespace) -> str:
    """Return the endpoint path for the selected command."""
    if args.command == "connect":
        return "/v3/api-docs"
    if args.command == "shells":
        return "/shells"
    if args.command in {"shell", "submodel-refs"}:
        aas_id = args.aas_id.strip()
        if not aas_id:
            raise ValueError("AAS identifier must not be empty")
        encoded = encode_identifier(aas_id)
        if args.command == "submodel-refs":
            return f"/shells/{encoded}/submodel-refs"
        return f"/shells/{encoded}"
    if args.command == "submodel":
        submodel_id = args.submodel_id.strip()
        if not submodel_id:
            raise ValueError("Submodel identifier must not be empty")
        return f"/submodels/{encode_identifier(submodel_id)}"
    if args.command == "verify":
        aas_id = args.aas_id.strip()
        submodel_id = args.submodel_id.strip()
        if not aas_id:
            raise ValueError("AAS identifier must not be empty")
        if not submodel_id:
            raise ValueError("Submodel identifier must not be empty")
        return f"/submodels/{encode_identifier(submodel_id)}"
    raise ValueError(f"Unknown command: {args.command}")


def find_property(elements: Any, property_id: str) -> dict[str, Any] | None:
    """Find a submodel property by idShort in nested element collections."""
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


def property_unit(property_data: dict[str, Any]) -> str | None:
    """Return the Unit qualifier value for a submodel property."""
    for qualifier in property_data.get("qualifiers", []):
        if qualifier.get("type") == "Unit":
            value = qualifier.get("value")
            return str(value) if value is not None else None
    return None


def verify_property(
    base_url: str,
    aas_id: str,
    submodel_id: str,
    property_id: str,
    expected_value: str,
    expected_unit: str,
) -> tuple[bool, dict[str, Any]]:
    """Retrieve and compare a shell, submodel, property value, and unit."""
    shell_status, shell = request_json(base_url, f"/shells/{encode_identifier(aas_id)}")
    submodel_status, submodel = request_json(
        base_url, f"/submodels/{encode_identifier(submodel_id)}"
    )
    if shell_status != 200 or submodel_status != 200:
        return False, {
            "result": "FAIL",
            "shell_status": shell_status,
            "submodel_status": submodel_status,
        }
    if shell.get("id") != aas_id:
        return False, {
            "result": "FAIL",
            "reason": "Returned shell identifier does not match the expected identifier",
            "aas_id": aas_id,
            "returned_aas_id": shell.get("id"),
        }
    if submodel.get("id") != submodel_id:
        return False, {
            "result": "FAIL",
            "reason": "Returned submodel identifier does not match the expected identifier",
            "submodel_id": submodel_id,
            "returned_submodel_id": submodel.get("id"),
        }

    property_data = find_property(submodel.get("submodelElements"), property_id)
    if property_data is None:
        return False, {
            "result": "FAIL",
            "reason": "Property was not found",
            "property_id": property_id,
        }

    actual_value = str(property_data.get("value", ""))
    actual_unit = property_unit(property_data)
    passed = actual_value == expected_value and actual_unit == expected_unit
    return passed, {
        "result": "PASS" if passed else "FAIL",
        "aas_id": aas_id,
        "submodel_id": submodel_id,
        "property_id": property_id,
        "expected_value": expected_value,
        "actual_value": actual_value,
        "expected_unit": expected_unit,
        "actual_unit": actual_unit,
    }


def main() -> None:
    """Run the selected REST check and exit with its status result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url", default=DEFAULT_BASE_URL, help="BaSyx REST base URL"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("connect", help="check the API documentation endpoint")
    commands.add_parser("shells", help="list all shells")

    shell_command = commands.add_parser("shell", help="get one shell by identifier")
    shell_command.add_argument("--aas-id", required=True, help="AAS identifier")

    refs_command = commands.add_parser(
        "submodel-refs", help="list one shell's submodel references"
    )
    refs_command.add_argument("--aas-id", required=True, help="AAS identifier")

    submodel_command = commands.add_parser(
        "submodel", help="get one submodel by identifier"
    )
    submodel_command.add_argument(
        "--submodel-id", required=True, help="Submodel identifier"
    )

    verify_command = commands.add_parser(
        "verify", help="verify a submodel property against an expected value and unit"
    )
    verify_command.add_argument("--aas-id", required=True, help="AAS identifier")
    verify_command.add_argument(
        "--submodel-id", required=True, help="Submodel identifier"
    )
    verify_command.add_argument(
        "--property-id", required=True, help="Submodel property idShort"
    )
    verify_command.add_argument(
        "--expected-value", required=True, help="Expected PDF value"
    )
    verify_command.add_argument(
        "--expected-unit", required=True, help="Expected PDF unit"
    )

    args = parser.parse_args()
    if args.command == "verify":
        try:
            passed, summary = verify_property(
                args.base_url,
                args.aas_id,
                args.submodel_id,
                args.property_id,
                args.expected_value,
                args.expected_unit,
            )
        except ValueError as error:
            parser.error(f"invalid --base-url {args.base_url!r}: {error}")
        except URLError as error:
            print(f"BaSyx verification failed: {error.reason}")
            raise SystemExit(2) from error
        print(json.dumps(summary, indent=2, sort_keys=True))
        raise SystemExit(0 if passed else 1)

    try:
        path = path_for_command(args)
    except ValueError as error:
        parser.error(str(error))

    url = f"{args.base_url.rstrip('/')}{path}"
    try:
        status, body = request_json(args.base_url, path)
    except ValueError as error:
        parser.error(f"invalid --base-url {args.base_url!r}: {error}")
    except URLError as error:
        print(f"GET {url} failed: {error.reason}")
        raise SystemExit(2) from error

    print(f"GET {url} -> {status}")
    print(json.dumps(body, indent=2, sort_keys=True) if body is not None else "")
    raise SystemExit(0 if status == 200 else 1)


if __name__ == "__main__":
    main()
