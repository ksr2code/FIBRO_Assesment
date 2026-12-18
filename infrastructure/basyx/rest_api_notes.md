# BaSyx REST API notes

These notes were checked against the local BaSyx Java V2 environment
(`2.0.0-milestone-17`) at `http://localhost:8081` on 2026-12-18.

## Common request details

- Base URL: `http://localhost:8081`
- Header: `Accept: application/json`
- Response format: `application/json`
- API documentation: `GET /v3/api-docs`
- Swagger UI: `http://localhost:8081/swagger-ui/index.html`

## Identifier encoding

BaSyx path identifiers are Base64URL encoded:

1. UTF-8 encode the identifier.
2. Base64 encode it.
3. Replace `+` with `-` and `/` with `_`.
4. Remove trailing `=`.

Example identifiers from the temporary test package:

| Identifier | Encoded path value |
| --- | --- |
| `urn:fibro:aas:4-815-911-0155:0` | `dXJuOmZpYnJvOmFhczo0LTgxNS05MTEtMDE1NTow` |
| `urn:fibro:aas:4-815-911-0155:0/submodels/technical_data/0` | `dXJuOmZpYnJvOmFhczo0LTgxNS05MTEtMDE1NTowL3N1Ym1vZGVscy90ZWNobmljYWxfZGF0YS8w` |

A raw URN in the path is rejected with `400`. An encoded identifier that is
not deployed returns `404`; that is expected before Phase 4 deployment.

Encode an identifier with:

```powershell
python -c "import base64; print(base64.urlsafe_b64encode('YOUR_ID'.encode()).decode().rstrip('='))"
```

## Endpoints

| Operation | Method and URL | Expected status |
| --- | --- | --- |
| Check server/API docs | `GET /v3/api-docs` | `200` |
| List shells | `GET /shells` | `200` |
| Get one shell | `GET /shells/{aasIdentifier}` | `200` after deployment, `404` before |
| List shell submodel references | `GET /shells/{aasIdentifier}/submodel-refs` | `200` after deployment, `404` before |
| List submodels | `GET /submodels` | `200` |
| Get one submodel | `GET /submodels/{submodelIdentifier}` | `200` after deployment, `404` before |

The shell and submodel list endpoints also accept filters such as `idShort`
and `limit`. The submodel endpoint additionally accepts `semanticId`, `level`,
and `extent`.

BaSyx does not provide a direct GET that retrieves a submodel by shell ID and
submodel ID together. Use this flow:

1. `GET /shells/{aasIdentifier}/submodel-refs`
2. Read the submodel identifier from the returned reference.
3. `GET /submodels/{submodelIdentifier}`

The specific endpoint
`DELETE /shells/{aasIdentifier}/submodel-refs/{submodelIdentifier}` supports
`DELETE` only.

## Upload endpoint

`POST /upload` accepts `multipart/form-data` with the AASX file in the binary
`file` field. Send `Accept: application/json`; no authentication is required
in the minimal stack. A successful upload returns HTTP `200` with body `true`.
Use `?ignore-duplicates=true` when redeploying identifiers that already exist.

The local OpenAPI lists the request body as `application/json` with a binary
`file` property, but the live rehearsal succeeded with a multipart request.

```powershell
uv run python infrastructure/basyx/scripts/deploy_aasx.py --package output/product.aasx
uv run python infrastructure/basyx/scripts/deploy_aasx.py --package output/product.aasx --ignore-duplicates
```

## Reusable commands

The helper script uses only the Python standard library and encodes IDs for
you:

```powershell
python infrastructure/basyx/scripts/verify_aas.py connect
python infrastructure/basyx/scripts/verify_aas.py shells
python infrastructure/basyx/scripts/verify_aas.py submodel-refs --aas-id "<AAS_ID>"
python infrastructure/basyx/scripts/verify_aas.py shell --aas-id "<AAS_ID>"
python infrastructure/basyx/scripts/verify_aas.py submodel --submodel-id "<SUBMODEL_ID>"
```

`--base-url` is a top-level option, so it must appear before the command:

```powershell
python infrastructure/basyx/scripts/verify_aas.py --base-url "http://host:8081" shells
```

A `404` before deployment is expected; a `400` means the identifier was not
encoded correctly. The script exits `0` for `200`, `1` for other HTTP statuses
(including the expected pre-deployment `404`), and `2` for invalid arguments
or connection failures.
