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
