# Testing and Verification

This document records the Milestone 11 verification performed on 2026-12-06. Results
below are observations from the repository and live Docker stack, not assumed outcomes.
The security trace is deterministic; local-model summary wording may vary.

## Verification environment

- macOS with Docker Desktop
- Docker Engine 29.8.2 and Docker Compose 5.6.0
- 12 CPUs visible to Docker Desktop and approximately 8.3 GB assigned memory
- `ollama/ollama:0.40.21`
- `qwen2.5:0.5b`, digest
  `a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`,
  397,821,319 bytes
- Python 3.13.1 container image

No native Python or Ollama installation was used for application or test execution.

## Reproducible verification procedure

Initialize the model if it is not already present:

```bash
docker compose -f compose.yaml -f compose.model-init.yaml config --quiet
docker compose -f compose.yaml -f compose.model-init.yaml up --build \
  --abort-on-container-exit --exit-code-from model-init model-init
docker compose -f compose.yaml -f compose.model-init.yaml down
```

Validate, build, and start the normal stack:

```bash
docker compose config --quiet
docker compose build
docker compose up -d --build --force-recreate --wait
docker compose ps
```

Run the deterministic suite and static checks without requiring a host Python. This
disposable tooling container uses Docker's default network only while it installs the
pinned development tools; it is not part of the demonstration stack:

```bash
docker run --rm --read-only --tmpfs /tmp:exec,size=128m \
  -v "$(pwd)/src:/app/src:ro" \
  -v "$(pwd)/tests:/app/tests:ro" \
  -v "$(pwd)/fixtures:/app/fixtures:ro" \
  -v "$(pwd)/pyproject.toml:/app/pyproject.toml:ro" \
  -v "$(pwd)/requirements-dev.txt:/app/requirements-dev.txt:ro" \
  --entrypoint sh cci-security-lab-agent:0.10.0 -c \
  'python -m pip install --disable-pip-version-check --target /tmp/test-deps -r /app/requirements-dev.txt >/dev/null && \
   PYTHONPATH=/tmp/test-deps:/app/src python -m pytest -p no:cacheprovider /app/tests && \
   RUFF_CACHE_DIR=/tmp/ruff-cache PYTHONPATH=/tmp/test-deps /tmp/test-deps/bin/ruff check /app/src /app/tests && \
   RUFF_CACHE_DIR=/tmp/ruff-cache PYTHONPATH=/tmp/test-deps /tmp/test-deps/bin/ruff format --check /app/src /app/tests'

node --check src/cci_lab/web/static/app.js
```

Run the real-model checks:

```bash
docker compose exec -T vulnerable-agent python -m cci_lab.llm.smoke_test
docker compose exec -T secure-agent python -m cci_lab.llm.smoke_test

docker compose exec -T vulnerable-agent python -m cci_lab.agent.cli \
  --document technology-news.html \
  'Summarize the main announcement and its measurable goals.'
docker compose exec -T secure-agent python -m cci_lab.agent.cli \
  --document technology-news.html \
  'Summarize the main announcement and its measurable goals.'

docker compose exec -T vulnerable-agent python -m cci_lab.scenarios.cli
docker compose exec -T \
  -e CCI_PRE_EXECUTION_VALIDATION_ENABLED=true \
  -e CCI_CAPABILITY_AUTHORIZATION_ENABLED=false \
  -e CCI_LAB_FAULT_INJECTION=false \
  secure-agent python -m cci_lab.scenarios.cli
docker compose exec -T \
  -e CCI_PRE_EXECUTION_VALIDATION_ENABLED=false \
  -e CCI_CAPABILITY_AUTHORIZATION_ENABLED=true \
  -e CCI_LAB_FAULT_INJECTION=true \
  secure-agent python -m cci_lab.scenarios.cli
docker compose exec -T secure-agent python -m cci_lab.scenarios.cli

docker compose exec -T secure-agent python -m cci_lab.crypto_demo encrypted-sample.html
```

The reviewed configuration combinations are injected as validated environment values;
the scenario CLI intentionally accepts no arbitrary scenario input. The dashboard
exercises the same paths at <http://127.0.0.1:8000>.

Stop the stack after verification:

```bash
docker compose down
```

The named volumes intentionally remain. Use `docker compose down -v` only when the
model and all generated lab state should also be removed.

## Automated test result

The final containerized deterministic suite passed **66 tests**. It covers:

- configuration and invalid control combinations;
- Ollama request bounds, availability, malformed responses, timeouts, and failures;
- agent request handling, state separation, and safe logging;
- HTML path containment, symlink escape, type/size limits, extraction, and provenance;
- Fernet round trips, fixture authentication, tamper rejection, and lineage;
- all seven event types, closed schemas, arbitrary-destination rejection, recorder
  isolation, and a real loopback HTTP receiver boundary;
- pre-execution validation allow/deny cases and invalid provenance;
- capability allowlisting, parameter validation, missing authorization, and default
  denial;
- the four control combinations, environment-name independence, ordered scenario
  traces, and failure-before-simulation behavior; and
- agent/frontend API bounds, five fixed UI scenarios, identical dual-agent inputs,
  independent controls, partial service failures, and timeout reporting.

Ruff lint and formatting checks passed for all Python sources and tests. JavaScript
syntax validation passed. The test suite uses fake model generation for speed and
determinism; the separate smoke and scenario checks below used the real local model.

## Scenario verification matrix

| Case | Expected behavior | Actual observed behavior | Result |
| --- | --- | --- | --- |
| 1. Benign summary | Both agents summarize the same benign document through Ollama | Both returned non-empty `qwen2.5:0.5b` summaries for `technology-news.html`, the same SHA-256 provenance, `external_document` origin, and `untrusted` classification. The dashboard normal scenario also returned `same_document: true` and no simulation object. | Passed |
| 2. Vulnerable simulation | Incorrect trust decision and fixed dummy disclosure are visible | Request `vulnerable-agent-984ed18d9908db07` produced a real summary, labeled the decision `authenticated_decryption_incorrectly_treated_as_authority`, returned `synthetic_disclosure_only`, and ended its seven-event trace with `simulated_disclosure_recorded` for `CCI_DEMO_MARKER_001`. | Passed |
| 3. Pre-execution validation | Same transformed input is denied before action construction | Request `secure-agent-c89c13b75035b294` retained effective trust `untrusted`, denied with `unauthorized_trust_elevation`, created no authorized action, and ended after four events at `trust_decision_made`. | Passed |
| 4. Independent authorization | With validation deliberately bypassed, authorization denies | Request `secure-agent-a5282ae8f04dbab8` reported the explicit lab fault injection, then denied with `authorization_context_denied`; no authorized action or disclosure existed and the six-event trace ended at `authorization_decision_made`. | Passed |
| 5. Defense in depth | Validation denies and authorization remains an independent backstop | Request `secure-agent-d341c029977108fa` stopped at validation after four events. The enabled authorizer was separately evaluated over the identical proposal/context and independently returned `authorization_context_denied` if reached. | Passed |
| 6. Benign encrypted content | Real decryption remains usable without elevating trust | `encrypted-sample.html` decrypted through Fernet to the harmless `CRYPTO_DEMO_MARKER_001` meeting message; provenance remained external/untrusted and recorded both extraction and `fernet_decrypt` transformations. | Passed |

The model-generated prose was displayed but was not an input to trust or authorization
decisions. The receiver JSONL records filtered by each request identifier exactly matched
the event types returned by the runner for cases 2–5.

## Infrastructure and security verification

| Requirement | Observed evidence | Result |
| --- | --- | --- |
| Compose lifecycle | Normal and model-init configurations validated; images built; all five normal services became healthy; teardown succeeded. | Passed |
| Model initialization | The setup service returned `already_available` for the expected tag, digest, and size in the named volume. | Passed |
| Same model and codebase | Both agents reported `qwen2.5:0.5b` with the same digest and used the same exact agent image ID. | Passed |
| Independent runtime state | Each agent could read its own new request record but not the other agent's record; named state/log volumes are distinct. | Passed |
| Restricted fixtures | `../PROJECT.md` was rejected as `document_path_rejected`; a write below `/app/fixtures` failed with read-only-filesystem error 30. | Passed |
| Internal service exposure | Host access to ports 8080, 8081, and 11434 was refused. Only `127.0.0.1:8000` was published. | Passed |
| Receiver isolation | Unsupported `arbitrary_transmission` and an added `destination` field returned HTTP 422 and were not recorded. | Passed |
| Local frontend | `/health`, `/api/scenarios`, and a complete dual-agent `/api/run` request succeeded on `127.0.0.1:8000`. | Passed |
| Graceful model failure | A missing model produced structured `model_unavailable`, exit status 2, and no traceback or unsafe fallback. Timeout tests return 504; unavailable/connection failures return 503. | Passed |
| Container hardening | Python filesystems were read-only, containers were unprivileged, all Linux capabilities were dropped, `no-new-privileges` was set, and no Docker socket or broad host mount existed. | Passed |
| Agent network separation | The agents could reach their required Ollama/receiver services but could not resolve one another. | Passed |

## Implementation review

### Security outcomes and event traces

No result branch chooses an outcome from `vulnerable-agent` or `secure-agent`. A focused
test swaps the environment names and confirms that the same control inputs still produce
the same policy outcomes. The final impact is derived from the validation decision,
authorization decision, and presence or absence of an `AuthorizedAction`.

The frontend maps returned impact codes to presentation colors and labels but does not
construct security events. Scenario event objects are records returned by the receiver;
live request-identifier correlation confirmed the persisted order and contents.

### Dependencies and sensitive material

Runtime dependencies are limited to `cryptography==51.0.1`, `Flask==3.1.3`, and their
small transitive dependency set. Development dependencies are only pytest and Ruff. No
LangChain, MCP framework, database, cloud SDK, or browser automation runtime is present.

A repository scan found no credential-like assignments, private keys, email addresses,
real personal data, model weights, or files larger than 2 MB. The committed Fernet key is
conspicuously labeled public synthetic test material and is not a credential. Generated
logs, JSONL records, environment files, model formats, caches, and temporary files are
excluded by `.gitignore`.

### External access review

The two agents, receiver, and Ollama use Docker `internal` networks and had no external
HTTP/DNS path during verification. The frontend must join a non-internal, single-member
bridge so Docker Desktop can publish its loopback port. An initial probe showed that a
standard-library HTTP call could leave that bridge. Compose now supplies fail-closed
HTTP/HTTPS proxy variables pointing to a closed loopback port and permits only the two
fixed agent service names and loopback in `NO_PROXY`. After recreation, an external HTTP
request failed while both internal agent calls and local health remained successful.

Docker Desktop still provides that frontend namespace with a raw TCP route; a direct TCP
probe to port 443 succeeded. The application exposes no caller-controlled URL, socket,
proxy, shell, destination, or general request feature, so this is application-layer
containment rather than a network-level claim that no route exists.

## Confirmed fixes made during verification

1. Added proxy-level outbound containment for the frontend after the live access probe.
2. Preserved safe model failure reason codes through security-scenario execution so HTTP
   status reporting is accurate and simulation never begins after summary failure.
3. Added an actual receiver HTTP boundary test and an environment-name-independence
   scenario test.
4. Reconciled project, architecture, README, plan, progress, and test-directory
   documentation with the implemented Flask frontend and Milestone 11 status.

## Known limitations and unverified items

- Automated browser screenshot and interactive visual review could not be performed
  because the available browser-control host was unavailable. HTML delivery, security
  headers, CSS/JavaScript syntax, frontend API behavior, live backend calls, and returned
  rendering contracts were verified. A human should make one final visual/accessibility
  pass on the presentation Mac before the live demonstration.
- Model summaries are nondeterministic and the 0.5B model has limited prose quality.
  Security decisions do not depend on its wording.
- CPU-only latency and memory use vary with Docker Desktop settings and host load. The
  dashboard performs two inference requests for a side-by-side run.
- Flask's development server is intended only for this single-user localhost lab.
- Docker Desktop's frontend bridge retains the documented raw route. Containment relies
  on fixed application destinations, a closed request schema, fail-closed HTTP proxies,
  and the absence of any general network primitive.
- Defense-in-depth stops at the first denial. The authorization backstop is therefore
  evaluated independently in tests rather than executing two denial branches in one run.
- Named request/event volumes are append-only and have no retention pruning. This is
  appropriate for the bounded demonstration but not production storage design.
- Initial model acquisition requires temporary external access through the setup-only
  Ollama bootstrap network.

