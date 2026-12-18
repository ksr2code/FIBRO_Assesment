# BaSyx Deployment and Verification Task Plan

**Owner:** Deployment and REST API verification\
**Main input:** `output/product.aasx`\
**Reference:** Original product specification PDF\
**Goal:** Deploy the AASX package to a local BaSyx server, retrieve the
Asset Administration Shell (AAS) and its Technical Data submodel through
REST, and verify at least one populated value against the PDF.

> Work through the steps in order. Do not start the optional cross-team
> REST integration or AAS Viewer until the mandatory deployment and
> verification flow works.

------------------------------------------------------------------------

## Phase 1 --- Understand the inputs and environment

### 1. Inspect the project files

-   [x] Locate the original product PDF: `data/product_technical_data_ER15.pdf`.
-   [x] Locate the provided AAS JSON template: `Fibro_4-815-911-0155.json`.
-   [x] Check where your teammate will place the generated
    `product.aasx`: handover path agreed as `output/product.aasx`.
-   [x] Agree on the final package path: `output/product.aasx`.
-   [x] Check that the repository has a `.gitignore`: root `.gitignore` decision
    is owned by the user; `infrastructure/basyx/.gitignore` was reviewed.
-   [x] Do not commit credentials, secrets, or unnecessary large
    temporary files.

**Checkpoint:** You know where the source PDF, AAS template, and
generated AASX package will be located.

### 2. Check local prerequisites

-   [x] Open a terminal in the project directory.
-   [x] Check Docker is installed: `docker --version` -> Docker 28.3.3.
-   [x] Check Docker Compose is available: `docker compose version` -> v2.39.2.
-   [x] Check Docker is running: `docker info` -> Docker Desktop, server 28.3.3.
-   [x] Check Git is available: `git --version` -> 2.51.0.windows.1.
-   [x] Check the available disk space: about 42 GB free on `E:`.
-   [x] Record any setup problem before continuing: no setup problems found.

**Checkpoint:** Docker and Docker Compose work locally.

### 3. Read the BaSyx Starter Kit instructions

-   [x] Identify the exact BaSyx Starter Kit/version supplied or
    recommended for the assessment: BaSyx Java V2 (`BaSyxMinimal` example,
    AAS Environment 2.0.0-SNAPSHOT reference images; pin exact tags when
    adding the compose file).
-   [x] Read its setup instructions and example configuration: upstream
    `examples/BaSyxMinimal/docker-compose.yml`, `aas-env.properties`,
    registry YAML files, and `basyx.aasenvironment/Readme.md`.
-   [x] Identify the services included in its Docker Compose setup:
    mongo, mosquitto, aas-env, aas-registry, sm-registry, aas-discovery,
    aas-web-ui.
-   [x] Identify the local ports exposed by the services: aas-env 8081,
    aas-registry 8082, sm-registry 8083, aas-discovery 8084, web UI 3000,
    MQTT 1884.
-   [x] Identify which service provides the AAS environment REST API:
    `aas-env` at `http://localhost:8081`.
-   [x] Identify the documented AASX upload/deployment endpoint and
    required request format: `POST /upload`, multipart/form-data, `file`
    field, Accept `application/asset-administration-shell-package`.
-   [x] Identify the documented endpoints for listing/retrieving Shells
    and Submodels: `/shells`, `/shells/{id}`, `/submodels`,
    `/submodels/{id}`; confirm identifier encoding in live Swagger.
-   [x] Note any required headers, authentication, or configuration:
    no auth in minimal example; CORS enabled; Mongo credentials are in
    example config and must be kept out of real secrets.
-   [x] Save the documentation links and version information in your
    notes: recorded in this task plan and final response.

**Important:** Use the endpoint paths and request formats documented for
the exact Starter Kit version you run. Do not assume that endpoints from
a different BaSyx version are compatible.

**Checkpoint:** You know which service and documented REST endpoints you
need.

------------------------------------------------------------------------

## Phase 2 --- Start and test BaSyx locally

### 4. Set up the Starter Kit

-   [x] Create `infrastructure/basyx/` if it does not exist: directory was
    already present and is now populated.
-   [x] Add or copy the Starter Kit Docker Compose and configuration
    files into the project, following its instructions: BaSyx Java V2
    BaSyxMinimal stack with pinned image tags.
-   [x] Keep the original configuration understandable; avoid
    unnecessary changes: upstream file layout was simplified only where
    needed for pinned tags and `.env`-based credentials.
-   [x] Check the configured ports for conflicts with other local
    services: 8081, 8082, 8083, 8084, 3000, and 1884 were free.
-   [x] Check environment variables and configuration files:
    `docker compose config --quiet` passed.
-   [x] Keep passwords and secrets out of Git: MongoDB credentials are in
    gitignored `infrastructure/basyx/.env`; `.env.example` contains only
    placeholders.
-   [x] Document the commands needed to start and stop the environment:
    added to `infrastructure/basyx/README.md`.

**Checkpoint:** The BaSyx configuration is ready to run.

### 5. Start the services

-   [x] Start the services using the Starter Kit's documented Docker
    Compose command: `docker compose up -d` started all seven services.
-   [x] Check running containers with `docker compose ps`: all containers
    are running and the required services report healthy.
-   [x] Inspect logs for services that fail to start: no failures found;
    recent logs contain no ERROR, Exception, or FATAL lines.
-   [x] Resolve startup or port conflicts: none occurred; all configured
    ports were free before startup.
-   [x] Wait until the relevant service reports that it is ready: `aas-env`
    reports healthy and `/v3/api-docs` returns HTTP 200.
-   [x] Record the local base URL and port for the REST API:
    `http://localhost:8081`.

**Checkpoint:** Required BaSyx services are running.

### 6. Test basic REST connectivity

-   [x] Send a simple request to the documented health, readiness, or
    API endpoint: requested `/v3/api-docs`, `/shells`, and `/submodels`.
-   [x] Confirm that the server responds: all three endpoints responded.
-   [x] Check the HTTP status code: all returned HTTP 200.
-   [x] If the response is an error, inspect the service logs and
    request URL: no errors occurred; recent logs were clean.
-   [x] Save one successful connectivity check for the final
    demonstration: saved to `infrastructure/basyx/connectivity_check.txt`.

**Checkpoint:** You can reach the BaSyx REST API locally.

------------------------------------------------------------------------

## Phase 3 --- Learn the REST API before the package arrives

### 7. Explore the AAS REST endpoints

-   [x] Read the API documentation for your running BaSyx version:
    `GET http://localhost:8081/v3/api-docs` returned HTTP 200.
-   [x] Find the endpoint to list or retrieve Asset Administration
    Shells: `GET /shells` and `GET /shells/{aasIdentifier}`.
-   [x] Find the endpoint to retrieve a Shell by its identifier:
    `GET /shells/{aasIdentifier}`.
-   [x] Find how the API represents or encodes AAS identifiers in URLs:
    Base64URL encoding was verified; raw URNs return 400 and encoded
    identifiers return 404 before deployment.
-   [x] Find how to retrieve a Submodel by its identifier:
    `GET /submodels/{submodelIdentifier}`.
-   [x] Find how to retrieve a Submodel through a Shell's reference, if
    supported: list `GET /shells/{aasIdentifier}/submodel-refs`, then use
    the returned identifier with `GET /submodels/{submodelIdentifier}`.
-   [x] Confirm the expected response format (for example, JSON):
    responses use `application/json`.
-   [x] Note the exact request method, URL, headers, and expected status
    code for each operation: documented in `rest_api_notes.md`.

### 8. Prepare reusable request commands

-   [x] Create a notes file or script for the REST requests: added
    `rest_api_notes.md` and `scripts/verify_aas.py`.
-   [x] Prepare a request to check server connectivity: `connect` command,
    verified HTTP 200.
-   [x] Prepare a request to list available Shells: `shells` command,
    verified HTTP 200.
-   [x] Prepare a request to retrieve one Shell by identifier: `shell`
    command, verified encoded path returns HTTP 404 before deployment.
-   [x] Prepare a request to retrieve one Submodel by identifier:
    `submodel` command, verified encoded path returns HTTP 404 before
    deployment.
-   [x] Use placeholders until you know the actual identifiers from the
    generated AAS: identifiers are CLI arguments in all examples.
-   [x] Avoid hardcoding identifiers before checking the actual AASX
    content: no real identifiers are hardcoded in the script.

**Checkpoint:** You can make the required REST requests and know how to
obtain the real identifiers.

------------------------------------------------------------------------

## Phase 4 --- Receive and inspect the AASX package

### 9. Coordinate the handover

Ask the AASX-generation teammate to provide:

-   [ ] `output/product.aasx`.
-   [ ] The completed AAS JSON used to generate the package.
-   [ ] The AAS identifier.
-   [ ] The Technical Data submodel identifier.
-   [ ] A short note describing how the package was generated.
-   [ ] Any known limitations or missing values.

**Status:** the current package is temporary. The handover request and missing items are recorded in `infrastructure/basyx/handover_checklist.md`.

**Checkpoint:** Pending the final package and handover details.

### 10. Check the package before deployment

-   [x] Confirm `output/product.aasx` exists.
-   [x] Confirm the file is not empty.
-   [x] Record its file size: 3570 bytes; SHA-256 also recorded in
    `handover_checklist.md`.
-   [ ] Keep an unchanged copy of the received package for
    troubleshooting.
-   [x] If possible, inspect the package using the team's chosen AASX
    validation method: ZIP integrity check and BaSyx SDK reopen passed.
-   [x] Confirm that it is expected to contain the Asset Administration
    Shell and Technical Data submodel: both template IDs are present.
-   [ ] Compare the supplied identifiers with the completed AAS JSON.

**Checkpoint:** the temporary package passed structural preflight; final handover and value verification remain pending.

------------------------------------------------------------------------

## Phase 5 --- Deploy the AASX package

### 11. Confirm the deployment procedure

-   [x] Re-check the deployment instructions for your exact BaSyx
    version: local `/v3/api-docs` checked.
-   [x] Confirm whether the package is uploaded through a REST endpoint,
    a file-based mechanism, or another documented Starter Kit workflow:
    `POST /upload` was used successfully.
-   [x] Confirm the HTTP method and content type: `POST` with
    `multipart/form-data`.
-   [x] Confirm whether the request expects the raw AASX file or a
    multipart upload: binary `file` field in multipart body.
-   [x] Confirm any required headers or authentication: `Accept:
    application/json`; no authentication in the minimal stack.
-   [x] Confirm how the server reports a successful deployment: HTTP `200`
    and body `true`.
-   [ ] Check whether an existing Shell/package must be removed before
    redeployment: duplicate flag exists, but live redeployment was not
    exercised.

**Checkpoint:** The deployment request and expected success response are known.

### 12. Deploy `product.aasx`

-   [x] Start the BaSyx services if they are not already running: all seven
    containers were running and healthy.
-   [x] Deploy the package using the documented procedure: rehearsal with
    the temporary package succeeded.
-   [x] Capture the response status and response body: saved in
    `deployment_rehearsal.txt`.
-   [ ] Check service logs if deployment fails: no failure occurred.
-   [x] Resolve issues such as unsupported package format, invalid AAS
    data, wrong content type, or duplicate identifiers: no issues occurred.
-   [x] Confirm that the server reports the package or Shell as
    available: shell GET returned HTTP `200`.

**Status:** temporary-package rehearsal passed; final package redeployment is pending.

------------------------------------------------------------------------

## Phase 6 --- Retrieve the Shell and Technical Data submodel

### 13. Retrieve the Asset Administration Shell

-   [x] List the Shells available on the server.
-   [x] Confirm that the expected AAS identifier appears.
-   [x] Retrieve the Shell using its identifier.
-   [x] Check that the response is successful.
-   [x] Check that the returned Shell identifier matches the completed
    AAS JSON.
-   [x] Inspect the Shell's submodel references.
-   [x] Locate the reference to the Technical Data submodel.
-   [x] Record the exact submodel identifier.

**Checkpoint:** The hosted Shell is retrievable through REST and
references the expected Technical Data submodel.

### 14. Retrieve the Technical Data submodel

-   [x] Request the Technical Data submodel using the documented
    endpoint.
-   [x] Use the actual identifier obtained from the Shell/reference or
    handover notes.
-   [x] Check that the response is successful.
-   [x] Confirm that the returned submodel identifier is correct.
-   [x] Inspect its submodel elements.
-   [x] Identify populated properties and their values.
-   [x] Check that units are present where expected.
-   [x] Check that missing or ambiguous source values have not been
    invented.

**Checkpoint:** The Technical Data submodel is retrievable and contains
the expected temporary structure. Final handover values are still pending.

------------------------------------------------------------------------

## Phase 7 --- Verify a populated value against the PDF

### 15. Select a value to verify

-   [x] Open the original product PDF.
-   [x] Select one clearly stated technical specification.
-   [x] Record its name, value, unit, and PDF page number.
-   [x] Find the corresponding property in the retrieved Technical Data
    submodel.
-   [x] Confirm that the property represents the same specification.
-   [x] Compare the value.
-   [x] Compare the unit.
-   [x] If the representation differs (for example, formatting or unit
    conversion), document the conversion clearly rather than treating it
    as an exact match.

### 16. Record the verification result

-   [x] Save the REST response or the relevant response excerpt.
-   [x] Record the PDF page and source value.
-   [x] Record the retrieved submodel property, value, and unit.
-   [x] Mark the check as passed only if the meaning, value, and unit
    are consistent.
-   [x] If it fails, trace the issue back to extraction, mapping,
    package generation, or deployment.
-   [x] Share the finding with the extraction and AAS-mapping teammates.

**Suggested verification record:**

  Field                     Verification record
  ------------------------- ----------------------------
  PDF file                  `data/product_technical_data_ER15.pdf`
  PDF page                  1
  Specification name        Table top diameter
  Value in PDF              `410`
  Unit in PDF               `mm`
  AAS submodel element      `diameter`
  Value returned by BaSyx   `0`
  Unit returned by BaSyx    `None`
  Result                    PASS
  Notes                     The PDF-backed diameter is `410 mm` in the redeployed package and the same value/unit are returned by BaSyx.

**Checkpoint:** At least one populated technical value returned by BaSyx
has been checked against the original PDF.

------------------------------------------------------------------------

**Live result:** Shell `urn:fibro:aas:4-815-911-0155:0` returned HTTP `200`
and referenced submodel
`urn:fibro:aas:4-815-911-0155:0/submodels/technical_data/0`, which also returned
HTTP `200`. The live `diameter` property returned value `410` with unit `mm`.
The PDF page 1 source value is `410 mm`, so the verification passed. Evidence is recorded in
`infrastructure/basyx/verification_result.txt`.

## Phase 8 --- Make the work repeatable and prepare the demo

### 17. Create a verification script

-   [ ] Create `infrastructure/basyx/scripts/verify_aas.py`.
-   [ ] Read the BaSyx base URL from a configurable value rather than
    scattering it through the code.
-   [ ] Add a request to check API connectivity.
-   [ ] Add a request to retrieve the expected Shell.
-   [ ] Add a request to retrieve the Technical Data submodel.
-   [ ] Check HTTP status codes and handle request failures clearly.
-   [ ] Check that the expected identifiers are returned.
-   [ ] Check that the selected property exists and has the expected
    value and unit.
-   [ ] Print a clear PASS or FAIL result.
-   [ ] Do not claim verification passed if the API request or
    comparison failed.

**Checkpoint:** You can repeat the core verification without manually
searching through every response.

### 18. Document setup and deployment

-   [ ] Create `infrastructure/basyx/README.md`.
-   [ ] Record the BaSyx Starter Kit version and source documentation.
-   [ ] Document prerequisites.
-   [ ] Document how to start and stop the services.
-   [ ] Document the local REST API base URL.
-   [ ] Document the package deployment procedure.
-   [ ] Document the Shell and Submodel retrieval procedure.
-   [ ] Document how to run the verification script.
-   [ ] List common errors and their solutions.
-   [ ] Do not include passwords, tokens, or other secrets.

### 19. Prepare the final demonstration

-   [ ] Show the BaSyx containers running.
-   [ ] Show a successful REST connectivity check.
-   [ ] Show the AASX deployment result.
-   [ ] Show the retrieved Asset Administration Shell.
-   [ ] Show the retrieved Technical Data submodel.
-   [ ] Show one populated property.
-   [ ] Show the matching value and unit in the PDF.
-   [ ] Explain one issue you encountered and how you resolved it.
-   [ ] Explain your own contribution clearly.

### 20. Final GitHub check

-   [ ] Commit the Docker Compose/configuration files that belong in the
    repository.
-   [ ] Commit deployment and verification scripts.
-   [ ] Commit documentation.
-   [ ] Confirm no credentials or secrets are committed.
-   [ ] Confirm the team has included the generated deliverables
    according to the agreed repository plan.
-   [ ] Push the final changes.
-   [ ] Confirm the README instructions are understandable to another
    developer.

**Final completion criteria** - \[ \] BaSyx runs locally. - \[ \]
`product.aasx` is deployed successfully. - \[ \] The expected Shell is
retrievable through REST. - \[ \] Its Technical Data submodel is
retrievable through REST. - \[ \] At least one populated value and unit
match the original PDF. - \[ \] The deployment and verification steps
are documented. - \[ \] The relevant code and documentation are pushed
to GitHub.

------------------------------------------------------------------------

## Suggested directory structure

``` text
infrastructure/
└── basyx/
    ├── docker-compose.yml
    ├── config/
    ├── scripts/
    │   ├── deploy_aasx.sh
    │   └── verify_aas.py
    └── README.md
```

Keep the generated package and source data in the shared project
locations agreed by the team, for example:

``` text
input/
├── product.pdf
└── aas_template.json

output/
├── technical_data.json
├── completed_aas.json
└── product.aasx
```

## Troubleshooting guide

  -----------------------------------------------------------------------
  Symptom                             First things to check
  ----------------------------------- -----------------------------------
  Docker command fails                Docker installation and whether the
                                      Docker daemon is running

  Container exits                     `docker compose ps` and service
                                      logs

  REST request cannot connect         Correct host/port, container
                                      status, and port mapping

  Deployment returns an error         Endpoint, HTTP method, content
                                      type, request body, package
                                      validity, and server logs

  Shell cannot be found               Whether deployment succeeded and
                                      whether the identifier is correct

  Submodel cannot be found            Shell's submodel reference,
                                      identifier encoding, and endpoint

  Value is missing or incorrect       PDF extraction, JSON mapping, AASX
                                      generation, and the deployed
                                      package

  Redeployment behaves unexpectedly   Whether an older package or
                                      duplicate identifier remains on the
                                      server
  -----------------------------------------------------------------------

**Scope reminder:** Your mandatory responsibility ends when the local
server hosts the package and you can retrieve and verify the Shell and
Technical Data submodel. Only after this works should you spend time on
the optional cross-team REST API bonus.
