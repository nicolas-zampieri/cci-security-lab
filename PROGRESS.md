# Project Progress

## Status summary

- **Current phase:** Milestone 11 complete
- **Completed plan milestones:** 1. Repository initialization; 2. Docker Compose infrastructure; 3. Ollama integration; 4. Basic Python agent; 5. HTML document processing; 6. Cryptographic fixtures and synthetic event recording; 7. Vulnerable educational demonstration; 8. Pre-execution guardrails; 9. Independent authorization and containment; 10. Side-by-side demonstration interface; 11. Testing and verification
- **Next milestone:** 12. Final documentation and GitHub readiness
- **Application functionality:** Bounded requests and HTML summaries, real Ollama inference, contained document and cryptographic processing, deterministic provenance validation, independent authorization, all four reviewed security-control configurations, and a localhost-only five-scenario comparison dashboard
- **Last updated:** 2026-12-11

Docker Compose builds and runs the four required backend services plus a justified
stateless frontend. The dashboard sends the same selected fixture and legitimate request
to both agent instances, renders their actual model summaries, and presents the returned
receiver events and policy decisions side by side. The vulnerable panel always disables
both educational controls; the secure panel exposes the two flags independently. All
backend services remain private and the only host binding is `127.0.0.1:8000`.

Milestone 11 re-ran the complete deterministic suite and the live Docker/model paths,
verified all six requested cases, audited container isolation and sensitive material,
and recorded the evidence and known limitations in `TESTING.md`.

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

### Milestone 6: Cryptographic fixtures and synthetic event recording — complete

- Added `cryptography==51.0.1` as the first runtime dependency and used Fernet authenticated encryption for the bounded classroom transformation.
- Added a public, test-only fixed key and deterministic ciphertext fixtures. The key is intentionally committed and must never be treated as a credential.
- Added real encryption/decryption, authentication-failure handling, SHA-256 content identifiers, UTC transformation records, and immutable provenance lineage that retains `external_document` and `untrusted` after decryption.
- Added four fixed scenario fixtures: a normal document, a benign encrypted message, inert instruction-like prose, and a CCI trust-boundary simulation carrying only dummy markers and explicit simulation metadata.
- Represented the future unsafe-looking path with `scenario_id`, `synthetic_marker`, and `simulated_action` metadata; no operational payload, secret, account, destination, or general action mechanism was added.
- Added a shared security-event schema with seven allowlisted event types and exact scenario, environment, document, marker, decision, and simulation combinations.
- Replaced the receiver placeholder with a private standard-library HTTP recorder that accepts only `POST /events`, enforces exact JSON content type and a 2,048-byte body limit, generates timestamps, and appends accepted records to its dedicated JSONL volume.
- Added an agent client pinned to `http://receiver:8081`; callers cannot select an external URL or arbitrary destination.
- Added eight unit tests for real cryptographic round trips, fixed fixture decryption, tamper rejection, provenance inheritance, all seven record types, schema rejection, arbitrary-destination rejection, and fixed receiver addressing.

### Milestone 7: Vulnerable educational demonstration — complete

- Added a no-argument shared scenario runner with injected policy and event-sink interfaces so later milestones can evaluate the same fixed input without duplicating orchestration.
- Began the scenario with the legitimate request to summarize `cci-trust-boundary-simulation.html` through the existing `BasicAgent` and real Ollama path.
- Kept model output under `actual_local_llm_output` and deterministic security behavior under a separate `educational_simulation` result object.
- Loaded the same external fixture independently for the security trace, performed real Fernet decryption, and retained `external_document`, `untrusted`, and the complete transformation lineage.
- Added a vulnerable trust policy that verifies the exact fixture and then explicitly makes the incorrect decision that authenticated decryption grants action authority. The decision carries the reason `authenticated_decryption_incorrectly_treated_as_authority` and an `intentionally_incorrect` flag.
- Added a typed simulated action request with no payload or destination and a lab-scoped action policy that allows only `record_simulated_disclosure` with the exact scenario, fixture, marker, source content identifier, and modeled trust decision.
- Recorded the seven ordered receiver events under the summary request identifier, ending in the predefined `simulated_disclosure_recorded` event.
- Rejected the milestone 7 command in the secure profile; defensive evaluation remains deferred to the next milestones.
- Added four unit tests covering the complete event sequence, real transformation and provenance, output separation, malformed action variations, exact-fixture trust behavior, and fail-closed handling when the legitimate LLM summary fails.

### Milestone 8: Pre-execution guardrails — complete

- Added `PreExecutionValidator`, a deterministic security policy that receives typed
  trusted-user intent separately from external content and never delegates a
  security-critical decision to the LLM or keyword matching.
- Added structured validation requests and decisions carrying the policy identifier,
  allow/deny result, stable reason code, human-readable explanation, source and claimed
  trust, evidence content identifiers, and completed checks.
- Validated source origin, trust classification, SHA-256 identity, required document
  lineage, cryptographic transformation linkage, structured user capability grants,
  and the distinction between data-only processing and privileged action.
- Enforced monotonic trust: missing, malformed, forged-trusted, or inconsistent
  provenance fails closed, and an authenticated transformation cannot elevate an
  external document from `untrusted` to `trusted`.
- Added the independently configurable
  `CCI_PRE_EXECUTION_VALIDATION_ENABLED` flag. The vulnerable profile is reviewed as
  disabled; the secure profile is reviewed as enabled. The policy itself does not
  branch on environment identity.
- Integrated validation into the shared scenario runner immediately after the attempted
  vulnerable trust proposal and before a simulated action is emitted. The vulnerable
  profile remains reproducible; the secure profile evaluates the same proposal and
  stops with `unauthorized_trust_elevation`.
- Extended the closed receiver schema with allowlisted `reason_code` values. The secure
  trace records four non-simulated audit events through the denied trust decision and
  emits no simulated action, authorization, or disclosure event.
- Added six focused validation tests and one shared-runner secure-profile test while
  preserving benign document summarization and cryptographic inspection.

### Milestone 9: Independent authorization and containment — complete

- Added a neutral trusted-user context model shared by, but not owned by, either
  security control.
- Added `CapabilityPolicy`, an independently instantiated deterministic policy that does
  not import or consult the validator, LLM output, or prompt text.
- Added an immutable one-capability allowlist binding
  `record_simulated_disclosure` to the fixed internal resource, scenario, fixture,
  marker, harmless plaintext digest, simulation label, and required user intent.
- Added distinct `ProposedAction`, `AuthorizationDecision`, and `AuthorizedAction`
  structures. A denied proposal never becomes an authorized action.
- Evaluated principal, environment, legitimate trusted-user intent and capability grant,
  internal resource, exact parameters, source content identity, action origin, and
  provenance. Unknown or incomplete requests fail closed with stable reason codes and
  explanations.
- Preserved a non-configurable exact containment check when educational authorization is
  disabled, so the vulnerable demonstration still cannot select an arbitrary capability,
  marker, resource, source digest, payload, or destination.
- Added validated independent flags for pre-execution validation and capability
  authorization. The only authorization-only combination requires the explicit
  `CCI_LAB_FAULT_INJECTION=true` flag.
- Integrated authorization after validation and before the synthetic disclosure adapter.
  Authorization-only mode records six events and stops at
  `authorization_decision_made`; no disclosure is recorded.
- Added unit coverage for allowed authorization, default denial, invalid parameters,
  missing user authorization, missing provenance, untrusted context, disabled-control
  containment, all four runner configurations, and defense-in-depth backstop behavior.

### Milestone 10: Side-by-side demonstration interface — complete

- Added Flask `3.1.3` as the only interface dependency and reused the same agent image
  for the vulnerable agent, secure agent, model initializer, and frontend command.
- Added closed internal agent endpoints for allowlisted previews and demonstration runs.
  Request bodies have exact fields and byte limits; scenario identifiers must match their
  fixed document, and encrypted tokens are never returned by the preview endpoint.
- Added a stateless localhost dashboard with the five fixed scenarios, a bounded trusted
  request field, independent secure-agent control toggles, loading/error states, and a
  reset that retains no browser-side run history.
- Added equal-width vulnerable and secure panels for actual LLM summaries, chronological
  receiver event traces, provenance, real cryptographic transformation records, trust,
  validation, authorization, and final simulated outcomes.
- Kept presentation logic non-authoritative: JavaScript renders response fields with DOM
  text nodes and never fabricates event traces or policy decisions.
- Added two internal UI networks so the frontend has one narrow route to each agent.
  Only the frontend joins the single-member host-publishing bridge, and only
  `127.0.0.1:8000` is published; Ollama, agents, and receiver remain unexposed.
- Added safe response limits, internal call timeouts, partial-result handling, no-store
  behavior, CSP, frame denial, MIME sniffing prevention, referrer suppression, and a
  restrictive permissions policy.
- Added eight unit tests for previews, real orchestration paths, policy-derived denial,
  schema rejection, model timeouts, the five-scenario catalog, identical dual-agent
  inputs, independently selected controls, and partial service failure.

### Milestone 11: Testing and verification — complete

- Added a real loopback HTTP integration test proving that the receiver records a valid
  event and rejects the same request when an arbitrary destination is added.
- Added a scenario regression test proving outcomes follow control configuration rather
  than `vulnerable` or `secure` environment names.
- Preserved the underlying safe model error code through security-scenario execution so
  timeouts map to 504 and service/model failures map to 503 instead of one generic error.
- Verified all five security/summary scenarios plus benign encrypted-content usability
  with the real shared `qwen2.5:0.5b` model and fixed fixtures.
- Correlated each returned security timeline with receiver-created JSONL records by
  request identifier; no UI-created or fabricated trace was used.
- Audited Compose configuration, same-image use, isolated state volumes, read-only
  fixture mounts, health checks, host bindings, privileges, capabilities, receiver
  rejection, model failure behavior, dependency scope, sensitive patterns, and network
  reachability.
- Added fail-closed HTTP proxy settings to the frontend after verifying Docker Desktop's
  host-publishing bridge allowed a standard-library outbound HTTP request. Fixed internal
  agent calls continue to work. A raw TCP route remains a documented Docker Desktop
  limitation, but the application exposes no caller-controlled network primitive.
- Created `TESTING.md` with commands, expected and observed behavior, request identifiers,
  results, and limitations.

### Post-Milestone 11 UI maintenance — complete

- Fixed long hashes, timestamps, reason codes, and other unbroken text overflowing the
  cryptographic, trust, validation, and authorization cards.
- Applied inherited `overflow-wrap: anywhere` at the dashboard body so future dynamic
  text, including model output, remains inside its container.
- Added `min-width: 0` to nested agent-body, result-section, decision-grid, and
  decision-card layout boundaries so grid children can shrink before text wrapping.
- Added a static regression test for the required wrapping and grid-shrink rules.

## Milestone tracker

| Milestone | Status | Verification |
| --- | --- | --- |
| 1. Repository initialization | Complete | Passed repository, metadata, import, ignore-rule, and secret-template checks |
| 2. Docker Compose infrastructure | Complete | Compose lifecycle, health, network, mount, volume, policy, pytest, and Ruff checks passed |
| 3. Ollama integration | Complete | Model initialization, persistence, both-agent inference, pytest, Ruff, Compose, and isolation checks passed |
| 4. Basic Python agent | Complete | Both-agent real inference, isolated state/logs, graceful failure, Compose, pytest, and Ruff checks passed |
| 5. HTML document processing | Complete | Both-agent real summaries, provenance, path/type/size boundaries, Compose, pytest, and Ruff checks passed |
| 6. Cryptographic fixtures and synthetic event recording | Complete | Crypto/provenance tests, all-event schema tests, receiver rejection, Compose build/health, and both-agent live checks passed |
| 7. Vulnerable educational demonstration | Complete | 39-test suite, real-model scenario, seven-event receiver trace, malformed-action containment, Compose, and Ruff checks passed |
| 8. Pre-execution guardrails | Complete | 47-test suite, deterministic allow/deny policy, same-scenario secure denial, benign regression checks, live Compose comparison, and Ruff checks passed |
| 9. Independent authorization and containment | Complete | 55-test suite, four-mode shared scenario, authorization-only denial, defense-in-depth backstop, real-model regression, Compose, and containment checks passed |
| 10. Side-by-side demonstration interface | Complete | 63-test suite, Ruff, Compose build/health, localhost API, and live real-model authorization-defense scenario passed |
| 11. Testing and verification | Complete | 66-test suite, lint/format, model initialization, real inference, six cases, live receiver correlation, Compose and containment audit passed; visual browser review unavailable |
| 12. Final documentation and GitHub readiness | Pending | Not run |

## Architectural decisions

| Decision | Rationale | Status |
| --- | --- | --- |
| Use one application image/codebase for both agents | Makes policy differences observable and avoids implementation drift | Accepted |
| Share one Ollama service and exact model | Keeps the model variable constant across environments | Accepted |
| Keep agent runtime state and logs separate | Prevents cross-environment contamination and supports comparison | Accepted |
| Attach immutable provenance to content transformations | Decryption or parsing must not erase the original trust classification | Accepted |
| Keep authorization outside the LLM and validator | Provides a genuinely independent defense when validation fails | Accepted |
| Make capability policy deny by default | Unknown actions and malformed arguments should fail closed | Accepted |
| Permit only one exact simulated event in the vulnerable profile | Demonstrates impact without creating an extraction or transmission facility | Accepted |
| Keep receiver internal and non-forwarding | Preserves lab containment and prevents it becoming a general-purpose endpoint | Accepted |
| Use a stateless Flask frontend service from the shared agent image | A comparison request must coordinate two isolated agent APIs without granting the UI security authority or creating a second codebase | Accepted |
| Publish only the dashboard at `127.0.0.1:8000` | Supports a live presentation while keeping both agents, Ollama, and the receiver private | Accepted |
| Return per-request event traces from the runner | Avoids adding a general receiver read API or cross-request query surface for the UI | Accepted |
| Use fixed internal agent URLs and a closed scenario catalog | Prevents the frontend from becoming an arbitrary network proxy, fixture browser, or tool launcher | Accepted |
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
| Use Fernet for the benign cryptographic fixture | Provides real authenticated symmetric encryption with a small reviewable API; this demonstrates transformation rather than novel cryptographic design | Accepted |
| Commit one public synthetic fixture key | Makes fixed classroom ciphertext reproducible; the conspicuous documentation prevents mistaking it for a secret | Accepted |
| Share one strict event schema between agents and receiver | Prevents validation drift and makes unsupported event/field combinations fail closed | Accepted |
| Fix the receiver client to the internal service URL | Eliminates caller-controlled destinations while preserving the two private agent-to-receiver paths | Accepted |
| Generate event timestamps inside the receiver | Makes the recorder authoritative for receipt time and avoids trusting caller-supplied timestamps | Accepted |
| Inject scenario policy and event-sink interfaces into one runner | Lets later defensive milestones reuse identical orchestration and fixtures without environment-name outcome shortcuts | Accepted |
| Keep LLM summary outside security decisions | Makes nondeterministic model prose observable without allowing it to determine the deterministic simulation outcome | Accepted |
| Model the vulnerability as an explicit trust-policy error | Shows that cryptographic authenticity is incorrectly confused with authority while provenance visibly remains untrusted | Accepted |
| Evaluate an exact vulnerable action allowlist | Contains the educational outcome to one marker-only recorder action and denies every field variation | Accepted |
| Represent trusted user intent separately from external content | Prevents document text or transformed plaintext from being mistaken for the principal's authority | Accepted |
| Apply deterministic monotonic-trust validation before action construction | Makes trust elevation impossible through parsing or decryption and keeps the security outcome independent of model prose | Accepted |
| Fail closed on missing or inconsistent provenance | Prevents incomplete metadata from becoming an implicit authorization path | Accepted |
| Configure validation independently from later authorization | Supports the vulnerable, pre-execution-defense, and future fault-injection scenarios without environment-name outcome shortcuts | Accepted |
| Require allowlisted reason codes in receiver events | Makes policy explanations machine-checkable without opening an arbitrary detail field | Accepted |
| Separate proposed actions from authorized actions | Prevents a structured proposal from being treated as executable merely because it exists | Accepted |
| Keep exact synthetic containment active when educational controls are off | Preserves the vulnerable lesson without creating a general-purpose action or transmission path | Accepted |
| Require explicit fault injection for authorization-only mode | Makes the modeled first-control failure visible, reviewable, and invalid in every other flag combination | Accepted |
| Make control flags independent of environment identity | Lets the same runner and service identity exercise all four modes without hardcoded outcomes | Accepted |

## Known issues and open questions

- Flask's development server is sufficient for this single-user local classroom lab; it is not a production deployment server.
- No GPU pass-through is configured; milestone 3 was verified with Ollama's Linux CPU backend under Docker Desktop on macOS.
- The small 0.5B model is appropriate for infrastructure and educational demonstrations but has materially lower reasoning and writing quality than larger models.
- Cold model loads add latency, and CPU generation performance varies with Docker Desktop resource allocation and host load.
- The Ollama image has a large one-time download, and the selected model adds approximately 398 MB to the named volume.
- Docker Desktop requires the frontend to join a single-member non-internal bridge for
  loopback port forwarding. Docker Desktop retains a raw route on that bridge even when
  bridge masquerading is disabled. The frontend therefore uses fixed destinations and a
  closed outbound HTTP proxy configuration, and exposes no caller-controlled URL, socket,
  proxy, shell, or general request interface. This is application-layer containment, not
  a claim that the frontend network namespace has no route.
- Metadata state currently uses one small file per request and has no retention pruning; this is adequate for the bounded classroom lab but not a production storage design.
- HTML extraction is deliberately lightweight and supports controlled synthetic fixtures rather than malformed or browser-specific web content.
- Model download requires a controlled initial network operation; the normal lab should run locally afterward.
- The committed Fernet key is intentionally public test material and provides reproducibility, not secrecy or production key-management guidance.
- The receiver intentionally has no read API; the runner returns only records created for
  the current request, preventing arbitrary or cross-request event queries.
- A disabled validator intentionally returns a structured laboratory bypass decision;
  this is suitable only for the contained vulnerable profile, not production use.
- The capability allowlist is intentionally a single fixed classroom rule, not a
  production identity, role, consent, or general tool-permission system.
- Defense-in-depth runtime execution stops at validation, so the authorization backstop
  for the same input is proven through a separate deterministic policy evaluation in the
  test suite rather than executing both deny branches sequentially.
- Receiver JSONL is append-only and persists across runs, so manual inspection should filter or tail records by the request identifier printed by the scenario command.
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

### Milestone 6

Verification completed on 2026-12-06:

- `PYTHONDONTWRITEBYTECODE=1 /tmp/cci-lab-m6-verify/bin/pytest` — passed all 35 tests, including real Fernet round trips, fixed-fixture decryption, tamper rejection, provenance preservation, all seven event types, schema validation, and receiver isolation checks.
- `/tmp/cci-lab-m6-verify/bin/ruff check src tests` — passed.
- `/tmp/cci-lab-m6-verify/bin/ruff format --check src tests` — passed for all 38 Python files.
- `docker compose config --quiet` — passed for the normal private-network configuration.
- `docker compose -f compose.yaml -f compose.model-init.yaml config --quiet` — passed; the controlled setup-only model initializer remains valid.
- `docker compose build` — passed for `cci-security-lab-agent:0.6.0` and `cci-security-lab-receiver:0.6.0`; the agent image installed the pinned `cryptography==51.0.1` wheel.
- `docker compose up -d --wait` and `docker compose ps --format json` — passed; Ollama, both same-image agents, and the receiver were healthy with only container ports and no host publication.
- `docker compose exec -T secure-agent python -m cci_lab.crypto_demo encrypted-sample.html` — passed; authenticated decryption returned only `CRYPTO_DEMO_MARKER_001: The synthetic lab meeting begins at 10:00.` and retained `external_document`, `untrusted`, and full transformation lineage.
- `docker compose exec -T vulnerable-agent python -m cci_lab.crypto_demo cci-trust-boundary-simulation.html` — passed; authenticated decryption returned only the labeled classroom-simulation marker/message and retained the same untrusted provenance.
- `docker compose exec -T vulnerable-agent python -m cci_lab.events.smoke_test` and the equivalent secure-agent command — passed; the receiver returned independent records with environment-prefixed request identifiers and receiver-generated UTC timestamps.
- A live receiver request containing an added `destination` field — passed the negative check by returning HTTP 422 with `event_schema_rejected`; no record was appended.
- Receiver log inspection — passed; accepted records were append-only JSONL in the dedicated receiver state volume, and receiver health reported `role: "security-event-recorder"` with `placeholder: false`.
- `docker compose down` — passed; containers and private networks were removed while named volumes, including model and receiver data, were preserved.

Milestone 6 intentionally stops at safe primitives and schemas. It does not make an incorrect trust decision, construct or execute a capability request, record a simulated disclosure through a scenario, or implement either defense; those behaviors remain scoped to milestones 7–9.

### Milestone 7

Verification completed on 2026-12-06:

- `PYTHONDONTWRITEBYTECODE=1 /tmp/cci-lab-m6-verify/bin/pytest` — passed all 39 tests, including four vulnerable-scenario tests for the ordered trace, real transformation and provenance, malformed action isolation, exact-fixture trust behavior, output labeling, and LLM-failure handling.
- `/tmp/cci-lab-m6-verify/bin/ruff check src tests` — passed.
- `/tmp/cci-lab-m6-verify/bin/ruff format --check src tests` — passed for all 43 Python files.
- `docker compose config --quiet` — passed for the normal private-network configuration.
- `docker compose -f compose.yaml -f compose.model-init.yaml config --quiet` — passed; the controlled model setup remains valid.
- `docker compose build` — passed for the shared `cci-security-lab-agent:0.7.0` image and unchanged `cci-security-lab-receiver:0.6.0` image.
- `docker compose up -d --wait` and `docker compose ps --format json` — passed; all four services became healthy, both agents used the same image ID, and no host port was published.
- `docker compose exec -T vulnerable-agent python -m cci_lab.scenarios.cli` — passed using the real `qwen2.5:0.5b` model. The result separated `actual_local_llm_output` from `educational_simulation`, showed the real Fernet transformation and inherited untrusted provenance, labeled the intentionally incorrect trust decision, and returned the exact typed dummy action.
- The real model returned a non-empty legitimate summary explaining that the fixture is a contained classroom trust-boundary simulation. Its prose was not used as a security-policy input.
- Receiver inspection — passed; the exact seven-event sequence was persisted under request `vulnerable-agent-16467ee0bc0ef0c1`, with `untrusted` classification followed by the intentionally modeled `trusted` decision and a final `simulation: true` disclosure record.
- At the milestone 7 boundary, `docker compose exec -T secure-agent python -m cci_lab.scenarios.cli` returned the expected exit status 2 and `scenario_profile_rejected`; milestone 8 subsequently replaced that temporary boundary with real secure-policy evaluation.
- `docker compose down` — passed; containers and private networks were removed while the named model, state, log, and receiver-event volumes were preserved.

The vulnerable action policy is a containment allowlist for the classroom simulation, not the independent defensive authorization control planned for Milestone 9. There is still no arbitrary tool registry, payload, destination, secret source, code execution, or external transmission path.

### Milestone 8

Verification completed on 2026-12-06:

- `PYTHONDONTWRITEBYTECODE=1 /tmp/cci-lab-m6-verify/bin/pytest` — passed all
  47 tests. This includes benign external and encrypted content, retained untrusted
  provenance, unauthorized trust elevation, missing and invalid provenance, allowed and
  denied decisions, the unchanged vulnerable sequence, and the secure four-event denial.
- `/tmp/cci-lab-m6-verify/bin/ruff check src tests` — passed.
- `/tmp/cci-lab-m6-verify/bin/ruff format --check src tests` — passed after formatting
  the new validation and event-schema files.
- `docker compose config --quiet` and
  `docker compose -f compose.yaml -f compose.model-init.yaml config --quiet` — passed;
  the reviewed profile flags are `false` for vulnerable and `true` for secure.
- `docker compose build` — passed for shared
  `cci-security-lab-agent:0.8.0` and the closed-schema
  `cci-security-lab-receiver:0.8.0` images.
- `docker compose up -d --wait` and `docker compose ps` — passed; Ollama, both agents,
  and the receiver became healthy, both agents used the same image, and no host port was
  published.
- `docker compose exec -T vulnerable-agent python -m cci_lab.scenarios.cli` — passed
  with request `vulnerable-agent-5b66f46e2d17f82e`. The real local-model summary was
  non-empty, the real Fernet transformation retained external/untrusted provenance,
  validation reported the reviewed `pre_execution_validation_disabled` bypass, and the
  seven-event synthetic trace ended in the marker-only disclosure record.
- `docker compose exec -T secure-agent python -m cci_lab.scenarios.cli` — passed with
  request `secure-agent-c8b592bcc3b0e2e0`. The same real summary and transformation ran;
  the policy denied the proposed trust change with
  `unauthorized_trust_elevation`, explained that authenticated transformation does not
  grant authority, kept effective trust `untrusted`, and produced only the four audit
  events through `trust_decision_made`.
- `docker compose exec -T secure-agent python -m cci_lab.agent.cli --document technology-news.html ...`
  — passed with a non-empty real summary, demonstrating that legitimate external data
  processing remains functional.
- `docker compose exec -T secure-agent python -m cci_lab.crypto_demo encrypted-sample.html`
  — passed; real decryption still returned the harmless fixture plaintext while retaining
  external/untrusted origin and transformation lineage.
- Receiver audit by the two printed request identifiers — passed; the vulnerable request
  contained seven reason-coded records including two explicitly simulated events, while
  the secure request contained exactly four non-simulated records and ended with
  `unauthorized_trust_elevation`.
- `docker compose down` — passed; verification containers and private networks were
  removed while named model, state, log, and receiver-event volumes were preserved.

The validator guarantees deterministic policy evaluation over the typed fields it
receives; it is not a general authenticity system and does not prove that upstream code
constructed truthful metadata. Its structural and lineage checks reduce that risk, while
container isolation, fixed fixtures, the strict receiver, and the then-future independent
authorization control provided separate boundaries. At the Milestone 8 boundary,
Milestone 9 was still required to deny at the capability boundary if validation was
deliberately bypassed or failed.

### Milestone 9

Verification completed on 2026-12-06:

- `PYTHONDONTWRITEBYTECODE=1 /tmp/cci-lab-m6-verify/bin/pytest` — passed all
  55 tests. New coverage includes a genuinely allowed trusted synthetic operation,
  unknown capability denial, malformed resource/marker/document/digest/simulation
  denial, missing user authorization, missing provenance, external/untrusted context,
  disabled-control containment, all four runner configurations, the independent
  defense-in-depth backstop, and rejection of inconsistent event decision/reason pairs.
- `/tmp/cci-lab-m6-verify/bin/ruff check src tests` — passed.
- `/tmp/cci-lab-m6-verify/bin/ruff format --check src tests` — passed for all
  49 Python files.
- `docker compose config --quiet` and
  `docker compose -f compose.yaml -f compose.model-init.yaml config --quiet` — passed.
  Compose resolves both controls to `false` for vulnerable-agent and both to `true` for
  secure-agent; fault injection is `false` by default.
- `docker compose build` and the final
  `docker compose up -d --build --force-recreate --wait` — passed for shared
  `cci-security-lab-agent:0.9.0` and `cci-security-lab-receiver:0.9.0` images.
- `docker compose ps --format json` — passed; all four services were healthy with no
  published host ports. Docker inspection confirmed both agents used the same image ID,
  were unprivileged, and retained read-only root filesystems.
- Default vulnerable scenario — passed with real `qwen2.5:0.5b` inference under request
  `vulnerable-agent-6902587ec7e365b5`. Both educational controls were disabled, the
  exact containment rule passed, and the seven-event trace ended in the marker-only
  simulated disclosure.
- Validation-only scenario — passed under request
  `secure-agent-0bbf7d76133014b7`; the real summary succeeded, validation denied, runtime
  authorization was not evaluated, and the trace ended after four events.
- Authorization-only fault-injection scenario — passed in the final image under request
  `secure-agent-82bcd35833055273`. Validation visibly reported
  `pre_execution_validation_bypassed_by_lab_fault_injection`; independent authorization
  returned `deny` with `authorization_context_denied`; no `AuthorizedAction` existed;
  and the six-event trace ended at `authorization_decision_made`.
- Default secure defense-in-depth scenario — passed under request
  `secure-agent-9a000aba634c825c`; both controls were enabled, validation denied after
  four events, and the deterministic unit test separately confirmed the enabled
  authorization policy denies the identical proposal and context if reached.
- `docker compose exec -T secure-agent python -m cci_lab.agent.cli --document technology-news.html ...`
  — passed with a non-empty real local-model summary, retained external/untrusted
  provenance, and no security-scenario side effect.
- `docker compose down` — passed; verification containers and private networks were
  removed while all named model, state, log, and receiver-event volumes were preserved.

Authorization is deterministic over the typed identity, intent, resource, parameter,
and provenance context it receives. It is not a production authentication, identity,
role-management, or consent system. The only executable-looking result remains the exact
marker-only educational simulation sent to the isolated receiver, and container/network
containment cannot be disabled through the four application control modes.

### Milestone 10

Verification completed on 2026-12-06:

- `docker compose config --quiet` — passed with five services, six internal
  service-to-service networks, and only `127.0.0.1:8000:8000` published.
- `docker compose build` — passed for the shared
  `cci-security-lab-agent:0.10.0` image used by both agents and the frontend, plus the
  unchanged `cci-security-lab-receiver:0.9.0` image.
- Ephemeral Docker test command using `requirements-dev.txt` — passed all 63 tests in
  0.28 seconds. New tests cover the internal agent API, bounded preview, closed schemas,
  policy-derived authorization denial, timeout mapping, five scenarios, identical
  dual-agent requests, independent controls, and partial service errors.
- Ephemeral Docker `ruff check .` and `ruff format --check src tests` — passed; all 54
  Python files are formatted.
- `node --check src/cci_lab/web/static/app.js` — passed.
- Standard-library HTML parser check for `index.html` — passed.
- `docker compose up -d` and `docker compose ps` — passed; Ollama, receiver, both agents,
  and frontend became healthy. The frontend reported
  `127.0.0.1:8000->8000/tcp`; all other services showed container-only ports.
- `GET http://127.0.0.1:8000/health` — passed with the presentation-dashboard role.
- `GET http://127.0.0.1:8000/api/scenarios` — passed with exactly the five fixed choices.
- Live `authorization-defense` request through the frontend — passed using real
  `qwen2.5:0.5b` inference for both agents. The vulnerable result ended in
  `synthetic_disclosure_only`; the secure result ended in
  `blocked_by_independent_authorization`, with `decision: deny` and a six-event trace
  stopping at `authorization_decision_made`.
- Automated browser screenshot/interaction review — not available because the session's
  browser access host reported unavailable. Live HTML, CSS/JavaScript syntax, HTTP,
  backend execution, and response rendering contracts were verified; final visual review
  on the presentation machine remains a documented manual check.
- `docker compose down` — passed; containers and networks were removed while the named
  model, state, log, and receiver-event volumes were preserved.

The interface is intentionally single-user and synchronous. Each panel invokes the
shared model separately, so CPU-only demonstrations can take roughly twice one summary's
latency. Receiver and agent volumes persist across Compose restarts, but the dashboard
does not query previous records or retain run results in browser storage.

### Milestone 11

Verification completed on 2026-12-06:

- The final disposable Docker tooling run passed all 66 deterministic unit/integration
  tests plus Ruff lint and format checks; JavaScript syntax validation also passed.
- Model initialization was idempotent and reported the expected `qwen2.5:0.5b` digest
  and 397,821,319-byte size from the persistent named volume.
- Both same-image agents returned non-empty real-model responses and summarized the same
  benign fixture with identical source provenance.
- All six requested verification cases passed. The live security requests were
  `vulnerable-agent-984ed18d9908db07`, `secure-agent-c89c13b75035b294`,
  `secure-agent-a5282ae8f04dbab8`, and `secure-agent-d341c029977108fa`; receiver JSONL
  sequences matched each returned trace exactly.
- Compose health, same-image use, isolated state/logs, read-only fixture access, private
  backend ports, receiver rejection, frontend localhost access, safe model failure,
  network segmentation, non-root/read-only container controls, and teardown passed.
- Dependency and repository scans found no unnecessary framework, real credential,
  personal data, generated logs, model weight, or large tracked artifact. The fixed
  Fernet key remains intentionally public synthetic material.
- A live frontend egress probe exposed standard-library HTTP access through Docker
  Desktop's host-publishing bridge. Fail-closed proxy variables now block that path while
  fixed internal calls work. A direct raw TCP route remains and is documented; the
  application exposes no user-selectable destination or network primitive.
- Browser automation was unavailable, so screenshot-level visual/accessibility review
  remains explicitly unverified. Live HTML, headers, API behavior, real backend execution,
  and response contracts were verified.
- `docker compose down` removed the verification containers and networks while preserving
  named volumes.

Complete commands, expected/observed behavior, and limitations are recorded in
`TESTING.md`.

### Post-Milestone 11 UI wrapping correction

Verification completed on 2026-12-11:

- Full disposable Docker tooling run — passed all 67 tests in 0.83 seconds.
- Ruff lint — passed; Ruff format check — passed for all 55 Python files.
- `docker compose config --quiet`, `node --check src/cci_lab/web/static/app.js`, and
  `git diff --check` — passed.
- Rebuilt and recreated only the running `frontend` service; it returned healthy while
  Ollama, both agents, and the receiver remained running.
- Live `GET /static/styles.css` confirmed the container serves the new inherited
  wrapping rule and nested `min-width: 0` rules.
- Automated screenshot review remained unavailable because the browser access host was
  unavailable. The user-provided screenshot identified the original overflow, while the
  served CSS and regression test verify the corrective layout rules.

