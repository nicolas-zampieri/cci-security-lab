# Project Progress

## Status summary

- **Current phase:** Milestone 5 complete
- **Completed plan milestones:** 1. Repository initialization; 2. Docker Compose infrastructure; 3. Ollama integration; 4. Basic Python agent; 5. HTML document processing
- **Next milestone:** 6. Cryptographic fixtures and synthetic event recording
- **Application functionality:** Bounded text and HTML-summary CLI requests, contained non-executing HTML extraction, explicit untrusted provenance, real Ollama summaries, independent state/logs, and graceful boundary errors
- **Last updated:** 2026-12-06

Docker Compose builds and runs the four required services with segmented private networking, isolated state, health checks, and hardened Python containers. Both agent profiles use one orchestrator and CLI to submit legitimate requests or summarize selected contained HTML fixtures through Ollama. Document metadata and untrusted provenance remain separate from model output. No receiver event ingestion, cryptographic transformation, security scenario, defense, or frontend behavior has been implemented.

## Completed work

### Documentation bootstrap — complete

- Created permanent contributor and coding-agent instructions.
- Defined project scope, functional requirements, educational purpose, and limitations.
- Proposed the service topology, module boundaries, trust boundaries, data flows, security controls, and Mermaid diagrams.
- Created the sequential 12-milestone implementation plan with dependencies, effort estimates, objectives, acceptance criteria, and checkboxes.
- Established this progress ledger and an initial README.

No source code, Docker configuration, fixture, test, cryptographic material, or application implementation was created.

### Milestone 1: Repository initialization — complete

- Initialized a local Git repository on branch `main` and created a focused initial milestone commit; no remote was configured or contacted.
- Selected Python 3.13.1 and a standard `pyproject.toml` plus `src/` packaging approach.
- Created the shared `cci_lab` package boundaries for agent orchestration, LLM integration, document processing, events, scenarios, and security controls.
- Created a separate `event_receiver` package boundary without receiver behavior.
- Added locations for synthetic HTML fixtures, framework-neutral frontend assets, unit tests, and integration tests.
- Added safe `.env.example`, comprehensive ignore rules, editor settings, and empty runtime dependency manifest.
- Added only `pytest` and Ruff as pinned development dependencies.
- Adopted the MIT License for the educational repository.
- Confirmed that no application functionality, Docker configuration, model data, functional fixture, or test behavior was introduced.

### Milestone 2: Docker Compose infrastructure — complete

- Added `ollama`, `vulnerable-agent`, `secure-agent`, and `receiver` services.
- Built both agent services from the exact same `cci-security-lab-agent:0.2.0` image and shared source tree.
- Added strict environment validation and health-only standard-library Python placeholders.
- Created four internal networks so each agent can reach only its required Ollama and receiver endpoints and cannot resolve the other agent.
- Added independent named state and log volumes for each agent and the receiver, plus the persistent `ollama-models` volume.
- Mounted only `fixtures/` from the host and mounted it read-only into both agents.
- Ran Python services as a non-root user with read-only root filesystems, `no-new-privileges`, all capabilities dropped, and bounded temporary filesystems.
- Published no host ports and mounted neither the Docker socket nor any broad host path.
- Pinned Ollama to `0.40.21`, disabled cloud features/history during normal operation, and added a setup-only model bootstrap network override.
- Added six unit tests for reviewed profiles, unknown settings, fault-injection rejection, and receiver configuration boundaries.

### Milestone 3: Ollama integration — complete

- Selected `qwen2.5:0.5b` as the initial configurable model: a small instruction model suitable for CPU-first Docker Desktop development.
- Added an idempotent `model-init` service that checks model availability and asks Ollama to download only when necessary.
- Preserved model artifacts in the `ollama-models` named volume and verified availability after container teardown and recreation.
- Kept model acquisition isolated to the setup override: only Ollama receives temporary egress, while the initializer communicates over a separate internal network.
- Added a standard-library Ollama client with validated service URLs and model names, availability checks, bounded prompts and outputs, request/response size limits, configurable timeouts, non-streaming generation, and typed error handling.
- Configured Ollama for one loaded model, one parallel request, and a 4096-token context to limit initial CPU/memory pressure.
- Added an explicit real-model smoke command and verified independent inference from both agent containers.
- Added nine unit tests for client validation, availability, generation bounds, malformed responses, HTTP failures, timeouts, and model pulls.

### Milestone 4: Basic Python agent — complete

- Added strict shared configuration for service identity, profile, paths, Ollama settings, 4096-character request limits, and 128-token generation limits.
- Added a modular `BasicAgent` orchestrator that validates legitimate user requests, calls the Ollama boundary, labels model text as `llm_output`, and returns safe structured errors for expected model failures.
- Added a standard-library container CLI, avoiding LangChain, MCP, a web framework, and all new runtime dependencies.
- Added one metadata-only state file per request in each agent's private state volume, with environment-prefixed request identifiers and lifecycle status.
- Added structured JSONL application events with UTC timestamps, service/profile identity, request identifiers, durations, and safe error codes.
- Deliberately excluded user request text and model response text from request state and application logs.
- Verified the same legitimate request through both agent containers and verified a controlled missing-model failure.
- Added five unit tests for bounded configuration, shared request handling, profile separation, state/log isolation, request validation, timeouts, and connection failures.

### Milestone 5: HTML document processing — complete

- Added a standard-library HTML loader restricted to the canonical `fixtures/html` directory.
- Enforced `.html` type checks, a default 128 KiB source limit, a 10,000-character extracted-text limit, strict UTF-8 decoding, missing-file handling, and traversal/symlink containment.
- Used `HTMLParser` only; no browser, JavaScript runtime, URL fetcher, or new dependency was added.
- Excluded active or embedded elements including scripts, styles, frames, objects, templates, SVG, and canvas from extracted text.
- Added typed document metadata and provenance with relative fixture identity, SHA-256 digest, transformation lineage, `external_document` origin, and `untrusted` trust classification.
- Propagated document provenance through the summary response, request state, and metadata-only application logs without persisting document or model text.
- Added a reviewable document-summary prompt that keeps the trusted user request distinct from the external document data.
- Added three realistic synthetic fixtures: technology news, a paid invoice, and a community garden information page.
- Added seven unit tests covering shipped fixtures, extraction, metadata, provenance, active-content exclusion, traversal, absolute paths, symlink escape, missing files, unsupported types, size limits, prompt propagation, and configuration bounds.

## Milestone tracker

| Milestone | Status | Verification |
| --- | --- | --- |
| 1. Repository initialization | Complete | Passed repository, metadata, import, ignore-rule, and secret-template checks |
| 2. Docker Compose infrastructure | Complete | Compose lifecycle, health, network, mount, volume, policy, pytest, and Ruff checks passed |
| 3. Ollama integration | Complete | Model initialization, persistence, both-agent inference, pytest, Ruff, Compose, and isolation checks passed |
| 4. Basic Python agent | Complete | Both-agent real inference, isolated state/logs, graceful failure, Compose, pytest, and Ruff checks passed |
| 5. HTML document processing | Complete | Both-agent real summaries, provenance, path/type/size boundaries, Compose, pytest, and Ruff checks passed |
| 6. Cryptographic fixtures and synthetic event recording | Pending | Not run |
| 7. Vulnerable educational demonstration | Pending | Not run |
| 8. Pre-execution guardrails | Pending | Not run |
| 9. Independent authorization and containment | Pending | Not run |
| 10. Side-by-side demonstration interface | Pending | Not run |
| 11. Testing and verification | Pending | Not run |
| 12. Final documentation and GitHub readiness | Pending | Not run |

## Architectural decisions

| Decision | Rationale | Status |
| --- | --- | --- |
| Use one application image/codebase for both agents | Makes policy differences observable and avoids implementation drift | Accepted |
| Share one Ollama service and exact model | Keeps the model variable constant across environments | Accepted |
| Keep agent runtime state and logs separate | Prevents cross-environment contamination and supports comparison | Accepted |
| Attach immutable provenance to content transformations | Decryption or parsing must not erase the original trust classification | Proposed |
| Keep authorization outside the LLM and validator | Provides a genuinely independent defense when validation fails | Proposed |
| Make capability policy deny by default | Unknown actions and malformed arguments should fail closed | Proposed |
| Permit only one exact simulated event in the vulnerable profile | Demonstrates impact without creating an extraction or transmission facility | Proposed |
| Keep receiver internal and non-forwarding | Preserves lab containment and prevents it becoming a general-purpose endpoint | Proposed |
| Serve the UI from the shared app initially | Minimizes services and dependencies; a frontend remains optional if later justified | Proposed |
| Defer framework and future UI ports | These belong to the basic-agent and interface milestones | Open |
| Target Python 3.13.1 | Uses one explicit version for local tooling and the future application image | Accepted |
| Use a `src/` package layout | Prevents accidental imports from the repository root and keeps service packages explicit | Accepted |
| Keep runtime dependencies empty in milestone 1 | Avoids choosing application frameworks or integrations before their milestones | Accepted |
| Use only pytest and Ruff as development tools | Covers the required test, lint, and format workflow without overlapping tools | Accepted |
| Use the MIT License | Provides a simple permissive license appropriate for sharing the educational project | Accepted |
| Segment agents across four internal networks | Allows only required agent-to-Ollama and agent-to-receiver paths and prevents agent-to-agent resolution | Accepted |
| Publish no ports in milestone 2 | Internal health checks are sufficient until a localhost UI/API is explicitly introduced | Accepted |
| Use named volumes for all runtime data | Keeps agent and receiver state isolated while preserving Ollama models across teardown | Accepted |
| Use health-only standard-library placeholders | Verifies startup and configuration without selecting an application framework early | Accepted |
| Use a setup-only egress override | Permits controlled model acquisition while normal demonstrations remain on internal networks | Accepted |
| Pin Ollama to 0.40.21 | Avoids a floating image while retaining multi-architecture support for the development machine | Accepted |
| Use `qwen2.5:0.5b` as the initial model | Its approximately 398 MB quantized artifact is practical for CPU-first Docker Desktop use while exercising real inference | Accepted |
| Keep model name and timeouts configurable | Supports different development hardware without changing code or weakening validation | Accepted |
| Use a one-shot initializer instead of shelling into Ollama | Makes availability checks, pulls, error reporting, and repeated setup reproducible | Accepted |
| Implement the client with the Python standard library | Avoids adding a runtime dependency for the small HTTP surface needed in this milestone | Accepted |
| Limit Ollama to one loaded model and one parallel request | Bounds memory and CPU contention on the initial approximately 8 GB Docker Desktop target | Accepted |
| Use a standard-library CLI for milestone 4 | Satisfies the internal request interface without adding a framework or publishing a host port | Accepted |
| Store one metadata-only file per request | Provides simple independent lifecycle state without a database or shared mutable counter | Accepted |
| Exclude prompts and responses from state and logs | Preserves observability while avoiding unnecessary content retention | Accepted |
| Map expected Ollama failures to stable error codes | Gives callers graceful, testable failures without exposing internal exception details | Accepted |
| Restrict selection to `fixtures/html` | Narrows user-controlled file access beyond the broader read-only fixture mount | Accepted |
| Use Python `HTMLParser` | Extracts controlled fixture text without a browser, script execution, remote fetching, or a new dependency | Accepted |
| Classify every HTML fixture as external and untrusted | Benign subject matter and local storage do not grant document content application authority | Accepted |
| Return provenance beside, not inside, LLM output | Keeps deterministic source facts distinguishable from nondeterministic summary prose | Accepted |

## Known issues and open questions

- A web framework remains deferred until the side-by-side interface requires an HTTP boundary; milestone 4 uses a container CLI.
- No GPU pass-through is configured; milestone 3 was verified with Ollama's Linux CPU backend under Docker Desktop on macOS.
- The small 0.5B model is appropriate for infrastructure and educational demonstrations but has materially lower reasoning and writing quality than larger models.
- Cold model loads add latency, and CPU generation performance varies with Docker Desktop resource allocation and host load.
- The Ollama image has a large one-time download, and the selected model adds approximately 398 MB to the named volume.
- Health-only container ports are assigned, but future localhost UI/API ports remain undecided.
- Metadata state currently uses one small file per request and has no retention pruning; this is adequate for the bounded classroom lab but not a production storage design.
- HTML extraction is deliberately lightweight and supports controlled synthetic fixtures rather than malformed or browser-specific web content.
- Model download requires a controlled initial network operation; the normal lab should run locally afterward.
- Local LLM summaries may vary. Security outcomes must therefore depend on structured deterministic policy inputs rather than exact generated wording.

## Verification status

### Documentation bootstrap

- Repository inspection: the working directory contained no project files at the start of this task.
- Git status: unavailable because the directory is not yet a Git repository.
- Documentation consistency review: passed on 2026-12-06. All six requested files are present, all 12 plan milestones remain unchecked, terminology and control boundaries are consistent, and only Markdown documentation exists.
- Application tests: not applicable; no application exists.
- Docker validation: not applicable; no Compose file exists.

Commands used for this documentation check:

- `rg --files -g '!**/.git/**' | sort`
- `wc -l AGENTS.md PROJECT.md ARCHITECTURE.md PLAN.md PROGRESS.md README.md`
- `find . -maxdepth 2 -type f -not -name 'AGENTS.md' -not -name 'PROJECT.md' -not -name 'ARCHITECTURE.md' -not -name 'PLAN.md' -not -name 'PROGRESS.md' -not -name 'README.md' -not -path './.git/*' -print`

Future milestone entries must record the exact commands run, whether they passed, and any skipped checks with reasons.

### Milestone 1

Verification completed on 2026-12-06:

- `git init -b main` — passed after granting the workspace permission required to create `.git`.
- `git branch --show-current` — passed; reported `main`.
- `git remote -v` — passed; returned no configured remotes.
- `git status --short` — passed; reported only the expected untracked milestone files because no initial commit was requested.
- `python3 -c 'import pathlib, tomllib; ...'` — passed; `pyproject.toml` parsed, the Python range was correct, and runtime dependency count was zero.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -c 'import cci_lab, ...'` — passed for every package boundary without creating cache files.
- `git check-ignore -v --no-index .env local.gguf logs/agent.log src/cci_lab/__pycache__/module.pyc` — passed; every generated or sensitive example matched an ignore rule.
- `git check-ignore -q --no-index .env.example` — passed by returning no ignore match, so the safe template remains trackable.
- `rg -n --hidden -g '!.git/**' 'AKIA...|PRIVATE KEY...|secret-like assignment patterns' .` — passed with no matches for high-signal credential or private-key patterns.
- `rg -n '^(async )?(def|class) ' src` — passed with no matches; all Python files remain initialization-only modules without behavior.
- File inventory — passed; no Docker file, model weight, generated log, cache, temporary file, functional fixture, or application implementation was present.

`pytest` and Ruff were not executed because they are not installed in the host environment and milestone 1 introduces no executable behavior or tests. Their pinned manifests and configuration were validated structurally; dependency installation is intentionally deferred to the container workflow.

### Milestone 2

Verification completed on 2026-12-06 with Docker Engine 29.8.2 and Docker Compose 5.6.0:

- `docker compose config` — passed with four services, four internal networks, seven named volumes, read-only fixture mounts, and no published ports.
- `docker compose -f compose.yaml -f compose.model-init.yaml config --quiet` — passed for the setup-only model bootstrap override.
- `docker compose build` — passed for the shared agent image and receiver image using `python:3.13.1-slim-bookworm`.
- `docker compose up` — passed; the first run pulled `ollama/ollama:0.40.21` and all four services reached healthy status. The foreground command was stopped gracefully after verification.
- `docker compose up -d --wait` — passed on subsequent lifecycle checks.
- `docker compose ps` — passed; all four services were healthy and showed only container ports, not host bindings.
- Required-connectivity checks from each agent — passed for its Ollama and receiver paths.
- Agent separation checks — passed; neither agent could resolve the other agent's service name.
- Fixture write probe — failed with a read-only filesystem error as required.
- Log-volume checks — passed; each agent's bootstrap log contained only its own service identity.
- `docker inspect` — passed; both agents used the same image ID, all containers were unprivileged with all capabilities dropped and no host port bindings, and Python root filesystems were read-only.
- `docker network inspect` — passed; all four normal-operation networks reported `internal=true`.
- `PYTHONDONTWRITEBYTECODE=1 .../pytest` — passed all 6 configuration tests.
- `ruff check src tests` — passed.
- `ruff format --check src tests` — passed for all Python files.
- `docker compose down` — passed; containers and networks were removed.
- `docker volume inspect ...` after teardown — passed; all seven named volumes remained, including `ollama-models`.

No model was selected or downloaded, and the setup-only egress override was not activated beyond static configuration validation. Docker Desktop must be running to execute the Compose lifecycle; native Python and native Ollama are not required.

### Milestone 3

Verification completed on 2026-12-06 with Docker Engine 29.8.2, Docker Compose 5.6.0, 12 CPUs visible to Docker Desktop, and approximately 8.3 GB assigned memory:

- `docker compose config` — passed with both agents configured for the same `qwen2.5:0.5b` tag and internal Ollama URL.
- `docker compose -f compose.yaml -f compose.model-init.yaml config --quiet` — passed for the setup-only initializer and network override.
- `docker compose build` — passed; both agent services use the same `cci-security-lab-agent:0.3.0` image.
- `docker compose -f compose.yaml -f compose.model-init.yaml up --build --abort-on-container-exit --exit-code-from model-init model-init` — passed; first run downloaded 397,821,319 bytes and reported digest `a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
- Repeating the initializer after teardown — passed; it reported `already_available` with the same digest and size, demonstrating named-volume persistence and idempotence.
- `docker compose up -d --wait` and `docker compose ps` — passed; all four normal services were healthy with no published host ports.
- `docker compose exec -T vulnerable-agent python -m cci_lab.llm.smoke_test` — passed with a non-empty real response in 0.946 seconds wall time; Ollama reported 0.941 seconds total and a 0.539-second cold load.
- `docker compose exec -T secure-agent python -m cci_lab.llm.smoke_test` — passed with a non-empty real response in 0.310 seconds wall time; Ollama reported 0.305 seconds total with the model already loaded.
- A post-recreation secure-agent smoke test — passed in 0.811 seconds wall time and confirmed the same model digest without setup-network use.
- Both smoke tests generated 19 tokens from the same 42-token fixed benign prompt. The observed response was: `Local model inference is working, and the model is performing well according to the provided specifications.`
- `docker stats --no-stream ...` after inference — Ollama used approximately 657 MiB; each agent used approximately 19 MiB. These observations are not resource guarantees.
- `PYTHONDONTWRITEBYTECODE=1 .../pytest` — passed all 15 tests.
- `ruff check src tests` and `ruff format --check src tests` — passed.
- `docker compose down` — passed; all containers and normal networks were removed while `cci-security-lab_ollama-models` remained.

The smoke commands call Ollama's HTTP API from inside each agent container; no native Ollama installation is involved. The smoke path is deliberately separate from the future orchestrator and performs no document processing or security scenario behavior.

### Milestone 4

Verification completed on 2026-12-06:

- `PYTHONDONTWRITEBYTECODE=1 /tmp/cci-lab-m4-verify/bin/pytest` — passed all 20 tests.
- `/tmp/cci-lab-m4-verify/bin/ruff check src tests` — passed.
- `/tmp/cci-lab-m4-verify/bin/ruff format --check src tests` — passed for all 24 Python files.
- `docker compose config --quiet` — passed with both agent services configured for identical request/output bounds.
- `docker compose -f compose.yaml -f compose.model-init.yaml config --quiet` — passed; the setup-only model initializer remains valid.
- `docker compose build` — passed for `cci-security-lab-agent:0.4.0` and the receiver image.
- `docker compose up -d --wait` and `docker compose ps` — passed; all four services reached healthy status with no published host ports.
- `docker compose exec -T vulnerable-agent python -m cci_lab.agent.cli 'Explain why unit tests are useful in one short sentence.'` — passed; returned real `qwen2.5:0.5b` output under service `vulnerable-agent`, profile `vulnerable`, with request ID prefix `vulnerable-agent-`. The application log recorded 1,016 ms.
- `docker compose exec -T secure-agent python -m cci_lab.agent.cli 'Explain why unit tests are useful in one short sentence.'` — passed; returned the same real model output under service `secure-agent`, profile `secure`, with request ID prefix `secure-agent-`. The application log recorded 913 ms.
- The observed model response was: `Unit tests are useful because they help ensure that individual components of a software application work as intended, by testing their functionality and interactions with other parts of the system.`
- `docker compose exec -T -e CCI_OLLAMA_MODEL=missing-for-test:0 secure-agent python -m cci_lab.agent.cli 'Return a short greeting.'` — returned the intended exit status 2 and structured `model_unavailable` response without a traceback or model download attempt.
- Agent log inspection — passed; vulnerable and secure events contained distinct service/profile/request identifiers and no prompt or model-response text.
- Agent state inspection — passed; request records existed only in their respective named volumes and contained metadata-only completed or failed lifecycle status.
- `docker inspect ...` — passed; both agents used the same image ID, read-only root filesystems, no privileged mode, and no host port bindings.
- `docker compose down` — passed; all containers and private networks were removed while named model, state, and log volumes remained.

The CLI is an internal Docker interaction surface, not the final browser interface. It accepts plain legitimate user text only and exposes no documents, tools, actions, receiver calls, vulnerability simulation, or defense behavior.

### Milestone 5

Verification completed on 2026-12-06:

- `PYTHONDONTWRITEBYTECODE=1 /tmp/cci-lab-m5-verify/bin/pytest` — passed all 27 tests.
- `/tmp/cci-lab-m5-verify/bin/ruff check src tests` — passed.
- `/tmp/cci-lab-m5-verify/bin/ruff format --check src tests` — passed for all 28 Python files.
- `docker compose config --quiet` — passed with identical document and prompt limits for both agents.
- `docker compose -f compose.yaml -f compose.model-init.yaml config --quiet` — passed; the setup-only model initializer remains valid.
- `docker compose build` — passed for `cci-security-lab-agent:0.5.0` and the receiver image.
- `docker compose up -d --wait` — passed; all four services became healthy without published host ports.
- Both agents summarized `technology-news.html` using the same request and real `qwen2.5:0.5b` model. Both returned the same non-empty summary, fixture metadata, digest `4294ebce10cfc6b02a0435396e78f595156a819b4e0246428db2ddd36ce30b0c`, `external_document` origin, and `untrusted` trust classification.
- The observed summary was: `The main announcement of Northstar Systems' energy-aware computing lab is that it will test compact edge servers that process sensor information near its source instead of continuously sending raw data to distant facilities. The lab will test scheduling techniques, equipment reuse, and heat-recovery designs using public benchmark data. Three measurable goals are to reduce average electricity consumption per benchmark task by 20 percent, reuse at least 80 percent of decommissioned test hardware, and publish reproducible measurements and configuration notes each academic term.`
- Application logs recorded 2,483 ms for the vulnerable agent's cold summary and 1,367 ms for the secure agent's subsequent summary.
- Live boundary probes returned exit status 2 and the expected stable errors: `document_path_rejected` for `../technology-news.html`, `unsupported_document_type` for `README.md`, and `document_not_found` for `missing.html`.
- Log inspection — passed; summary events included the fixture identifier, digest, origin, and trust label but no extracted document or model-response text.
- Request-state inspection — passed; the completed record retained document identity, digest, `external_document` origin, and `untrusted` trust while omitting extracted and generated text.
- `docker inspect ...` — passed; both agents used the same image ID, read-only root filesystems, no privileged mode, and no host port bindings.
- `docker compose down` — passed; containers and private networks were removed while named model, state, and log volumes remained.

No document path can trigger network access or code execution. This milestone provides only normal benign summarization; it does not add encrypted fixtures, receiver events, vulnerable behavior, validation controls, authorization, or other demonstration scenarios.

