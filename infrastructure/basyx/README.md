# BaSyx Deployment and Verification

## Phase 1 status

- BaSyx Java V2 (`BaSyxMinimal` reference configuration) was selected for Task 4.
- Prerequisites verified locally: Docker 28.3.3, Docker Compose v2.39.2, Git 2.51.0, Python 3.11.9.
- Source inputs: `data/product_technical_data_ER15.pdf` and `Fibro_4-815-911-0155.json`.
- Agreed package path: `output/product.aasx`.
- A temporary test package is available at `output/product.aasx`. It was generated from the AAS JSON template using the Eclipse BaSyx Python SDK so the deployment flow can be exercised before the team's real AASX is handed over.
- The temporary package was checked as a valid ZIP and reopened with the BaSyx SDK; it contains:
  - AAS ID: `urn:fibro:aas:4-815-911-0155:0`
  - Technical Data submodel ID: `urn:fibro:aas:4-815-911-0155:0/submodels/technical_data/0`

Replace `output/product.aasx` with the real teammate-generated package before final verification.

## Phase 2 setup

The local stack is based on the Eclipse BaSyx Java V2 `BaSyxMinimal` example. Image tags are pinned so the environment is repeatable:

- `eclipsebasyx/aas-environment:2.0.0-milestone-17`
- `eclipsebasyx/aas-registry-log-mongodb:2.0.0-milestone-17`
- `eclipsebasyx/submodel-registry-log-mongodb:2.0.0-milestone-17`
- `eclipsebasyx/aas-discovery:2.0.0-milestone-17`
- `eclipsebasyx/aas-gui:24d65e89`
- `mongo:8.2.12`
- `eclipse-mosquitto:2.0.15`

Configuration files live in `config/`. The `aas/` directory is intentionally empty because deployment is performed through the REST upload endpoint.

Local ports:

| Service | Port |
| --- | --- |
| AAS Environment REST API | `8081` |
| AAS Registry | `8082` |
| Submodel Registry | `8083` |
| AAS Discovery | `8084` |
| Web UI | `3000` |
| MQTT | `1884` |

The MongoDB username and password come from `infrastructure/basyx/.env` via `MONGO_INITDB_ROOT_USERNAME` and `MONGO_INITDB_ROOT_PASSWORD`. The real `.env` is gitignored; copy `.env.example` and replace the placeholder values if you need to recreate it. Do not commit the real `.env`.

Start from this directory:

```powershell
docker compose up -d
docker compose ps
```

Stop with:

```powershell
docker compose down
```

To remove local database state as well:

```powershell
docker compose down -v
```

The AAS REST API base URL is `http://localhost:8081`. API documentation is available at `http://localhost:8081/v3/api-docs` and Swagger UI at `http://localhost:8081/swagger-ui/index.html`.

## Phase 2 verification

After `docker compose up -d`, all seven containers started. The AAS Environment, registries, discovery, MongoDB, and MQTT containers reported healthy; the web UI returned HTTP 200.

Successful connectivity checks:

```powershell
Invoke-WebRequest http://localhost:8081/v3/api-docs   # 200
Invoke-WebRequest http://localhost:8081/shells        # 200, empty result list
Invoke-WebRequest http://localhost:8081/submodels     # 200, empty result list
Invoke-WebRequest http://localhost:3000               # 200
```

The saved evidence is in `connectivity_check.txt`. Recent container logs contained no errors.

## Phase 3 REST helpers

`rest_api_notes.md` records the BaSyx REST endpoints, identifier encoding, and expected status codes. `scripts/verify_aas.py` is a standard-library CLI that builds encoded paths and sends the requests:

```powershell
python infrastructure/basyx/scripts/verify_aas.py connect
python infrastructure/basyx/scripts/verify_aas.py shells
python infrastructure/basyx/scripts/verify_aas.py submodel-refs --aas-id "<AAS_ID>"
python infrastructure/basyx/scripts/verify_aas.py shell --aas-id "<AAS_ID>"
python infrastructure/basyx/scripts/verify_aas.py submodel --submodel-id "<SUBMODEL_ID>"
```

`--base-url` is a top-level option and must appear before the command, for example `python infrastructure/basyx/scripts/verify_aas.py --base-url "http://host:8081" shells`.

A `404` is expected until the AASX package is deployed in Phase 4. A `400` means the identifier was not Base64URL encoded. The script exits `0` for `200`, `1` for other HTTP statuses, and `2` for invalid arguments or connection failures. The helper tests run with:

```powershell
uv run --with pytest pytest tests/test_verify_aas.py
```

## Phase 4 AASX preflight

`handover_checklist.md` records what is still required from the AASX-generation teammate. The current `output/product.aasx` is temporary, so it can be inspected but must not be treated as final. `scripts/inspect_aasx.py` checks file existence, size, SHA-256, ZIP integrity, SDK reopen, shell/submodel IDs, and an optional unchanged backup:

```powershell
uv run --with basyx-python-sdk python infrastructure/basyx/scripts/inspect_aasx.py `
  --package output/product.aasx `
  --expected-aas-id "<AAS_ID>" `
  --expected-submodel-id "<SUBMODEL_ID>" `
  --backup output/product.aasx.received
```

The command prints JSON and exits `0` only when every check passes. The full test suite requires both `pytest` and the BaSyx SDK:

```powershell
uv run --with pytest --with basyx-python-sdk pytest -q
```

## Phase 5 deployment

`scripts/deploy_aasx.py` uploads an AASX package to `POST /upload`:

```powershell
uv run python infrastructure/basyx/scripts/deploy_aasx.py --package output/product.aasx
```

Add `--ignore-duplicates` when redeploying identifiers that already exist. The command prints a JSON summary with `package`, `url`, `status`, `body`, and `ok`. It exits `0` for HTTP `200`, `1` for other HTTP statuses, and `2` for invalid arguments, unreadable packages, or connection failures.

The rehearsal on 2026-12-18 uploaded the temporary package successfully: HTTP `200`, body `true`, and the shell was retrievable. Evidence is in `deployment_rehearsal.txt`. The final teammate-generated package is still pending; repeat the same command after replacing `output/product.aasx`.

## Phase 6 and 7 retrieval and verification

The live BaSyx server returned the expected shell and Technical Data submodel
with HTTP `200`. Their identifiers and submodel reference are:

- AAS: `urn:fibro:aas:4-815-911-0155:0`
- Technical Data submodel: `urn:fibro:aas:4-815-911-0155:0/submodels/technical_data/0`

Run the phase 6/7 retrieval and PDF comparison helper with:

```powershell
python infrastructure/basyx/scripts/verify_aas.py verify `
  --aas-id "urn:fibro:aas:4-815-911-0155:0" `
  --submodel-id "urn:fibro:aas:4-815-911-0155:0/submodels/technical_data/0" `
  --property-id "diameter" `
  --expected-value "410" `
  --expected-unit "mm"
```

The command exits `0` only for a value-and-unit match and `1` for a retrieval or
comparison failure. The PDF-backed package now returns `diameter = 410` and unit `mm`, matching
PDF page 1. Verification therefore returns `PASS`.

To regenerate this PDF-backed verification package:

```powershell
uv run --with basyx-python-sdk python infrastructure/basyx/scripts/generate_verified_aasx.py
uv run python infrastructure/basyx/scripts/deploy_aasx.py --package output/product.aasx
```
