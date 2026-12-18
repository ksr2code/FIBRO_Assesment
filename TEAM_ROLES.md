# FIBRO Digital Twin Challenge — Team roles

| Owner | Responsibility | Deliverables |
| --- | --- | --- |
| Devang Sarvaiya | Tasks 1 and 2 — Extract specifications and map them into the AAS | `technical_data.json` and `completed_aas.json` |
| Kaisar Smailov (team lead) | Task 3 — Generate and validate the AASX package, coordinate integration and lead the demo | `generate_aasx.py` and `product.aasx` |
| Mahabub Ahmed | Task 4 — Run the BaSyx Starter Kit, deploy the package and verify REST access | Local server, startup instructions and retrieval commands |

## Handoffs

Use the repository root for the files listed above. Keep the original PDF and template unchanged.

1. **Devang Sarvaiya** extracts values and units from [the ER15 PDF](data/product_technical_data_ER15.pdf). Populate a copy of [the template](Fibro_4-815-911-0155.json), preserving its structure, identifiers and property types. Flag missing or ambiguous values in the extraction notes. Treat template defaults as unverified until confirmed by the PDF.
2. **Kaisar** uses the Eclipse BaSyx Python SDK to convert `completed_aas.json` into `product.aasx`. Reopen the package and compare shell and submodel IDs, references and property values against the input. Tell Mahabub Ahmed when the validated package is ready.
3. **Mahabub Ahmed** deploys `product.aasx`, retrieves the shell and its Technical Data submodel through REST and checks a populated value against the PDF.

## Integration and demo

Start in parallel. Kaisar can test conversion with the original template while Devang Sarvaiya extracts the data and Mahabub Ahmed starts the server. Regenerate and redeploy the package when the completed JSON arrives.

Each owner documents how to run and verify their step and explains it during the demo. Kaisar coordinates a full rehearsal from PDF to REST response and checks that all required deliverables are in GitHub before submitting the repository link. Start bonuses only after the mandatory pipeline passes.
