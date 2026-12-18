# AASX handover checklist

## Status

**Phase 7 verification package ready:** `output/product.aasx` has been
regenerated from the template with the PDF-backed `diameter = 410 mm` value.
The remaining teammate values are not part of this focused verification.
The full handover package should still be supplied if the team expects all
technical values to be populated.

## Requested from Kaisar

| Item | Status |
| --- | --- |
| `output/product.aasx` | Present; PDF-backed diameter verification package |
| Completed AAS JSON used to generate the package | `output/completed_aas.json` |
| AAS identifier | Known from template: `urn:fibro:aas:4-815-911-0155:0` |
| Technical Data submodel identifier | Known from template: `urn:fibro:aas:4-815-911-0155:0/submodels/technical_data/0` |
| Short note describing how the package was generated | Missing |
| Known limitations or missing values | Missing |

Ask Kaisar to replace `output/product.aasx` with the validated package and supply the missing handover items before Phase 4 is marked complete.

## Current preflight result

`inspect_aasx.py` was run on the temporary package:

```text
exists: true
size_bytes: 3570
sha256: d28a292e2d205c6180f5e3aee670b0fc3750d300cdacaa26da8bb086a0a4df2e
zip_valid: true
shell_ids: urn:fibro:aas:4-815-911-0155:0
submodel_ids: urn:fibro:aas:4-815-911-0155:0/submodels/technical_data/0
ok: true
```

The package reopens with the BaSyx SDK and contains the expected shell and Technical Data submodel structure. Its property values are still template placeholders (`0`, `"None"`, `"Standard standard"`), so value verification against the PDF is not meaningful yet.

## Completed checks

- `output/product.aasx` exists.
- The file is not empty.
- File size and SHA-256 are recorded above.
- The package passed ZIP integrity checking.
- The package was reopened with the team's BaSyx SDK validation method.
- The expected AAS and Technical Data submodel identifiers are present.

## Pending checks

- Receive the final teammate-generated package if all product values must be
  populated.
- Keep an unchanged backup of the final package.
- Compare all final identifiers with the completed AAS JSON.
- Review the generation note and known limitations.
- Verify additional populated values against
  `data/product_technical_data_ER15.pdf`.

## Command for the final package

```powershell
uv run --with basyx-python-sdk python infrastructure/basyx/scripts/inspect_aasx.py `
  --package output/product.aasx `
  --expected-aas-id "<AAS_ID>" `
  --expected-submodel-id "<SUBMODEL_ID>" `
  --backup output/product.aasx.received
```
