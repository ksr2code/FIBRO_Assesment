"""Upload an AASX package to the BaSyx AAS Environment REST API."""

import argparse
import json
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def build_multipart_body(package: Path, boundary: str) -> tuple[bytes, str]:
    """Build a multipart request body carrying the AASX package."""
    prefix = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{package.name}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    suffix = f"\r\n--{boundary}--\r\n".encode()
    return prefix + package.read_bytes() + suffix, "application/octet-stream"


def upload_package(
    base_url: str, package: Path, ignore_duplicates: bool = False
) -> tuple[int, str]:
    """Upload a package and return its HTTP status and decoded response body."""
    if not package.is_file():
        raise ValueError(f"package does not exist: {package}")
    if package.stat().st_size == 0:
        raise ValueError(f"package is empty: {package}")

    boundary = uuid.uuid4().hex
    body, _ = build_multipart_body(package, boundary)
    url = f"{base_url.rstrip('/')}/upload"
    if ignore_duplicates:
        url += "?ignore-duplicates=true"
    request = Request(
        url,
        data=body,
        method="POST",
        headers={
            "Accept": "application/json",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )

    try:
        with urlopen(request) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")


def main() -> None:
    """Upload the selected package and exit with its HTTP result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=Path("output/product.aasx"))
    parser.add_argument("--base-url", default="http://localhost:8081")
    parser.add_argument(
        "--ignore-duplicates",
        action="store_true",
        help="ignore identifiers that are already deployed",
    )
    args = parser.parse_args()

    url = f"{args.base_url.rstrip('/')}/upload"
    if args.ignore_duplicates:
        url += "?ignore-duplicates=true"
    try:
        status, body = upload_package(
            args.base_url, args.package, ignore_duplicates=args.ignore_duplicates
        )
    except ValueError as error:
        parser.error(str(error))
    except URLError as error:
        parser.exit(2, f"POST {url} failed: {error.reason}\n")

    summary = {
        "package": str(args.package),
        "url": url,
        "status": status,
        "body": body,
        "ok": status == 200,
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    raise SystemExit(0 if status == 200 else 1)


if __name__ == "__main__":
    main()
