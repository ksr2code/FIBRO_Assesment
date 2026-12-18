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
    raise ValueError(f"Unknown command: {args.command}")


def main() -> None:
    """Run the selected REST check and exit with its status result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="BaSyx REST base URL")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("connect", help="check the API documentation endpoint")
    commands.add_parser("shells", help="list all shells")

    shell_command = commands.add_parser("shell", help="get one shell by identifier")
    shell_command.add_argument("--aas-id", required=True, help="AAS identifier")

    refs_command = commands.add_parser("submodel-refs", help="list one shell's submodel references")
    refs_command.add_argument("--aas-id", required=True, help="AAS identifier")

    submodel_command = commands.add_parser("submodel", help="get one submodel by identifier")
    submodel_command.add_argument("--submodel-id", required=True, help="Submodel identifier")

    args = parser.parse_args()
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
