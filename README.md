# CCI Security Laboratory

This repository contains a local, containerized educational security laboratory for the SOEN 321 software engineering project. The lab compares an intentionally vulnerable agent configuration with a defended configuration to illustrate the trust-boundary problem underlying Cryptographic Context Injection (CCI).

The project is a proof of concept for teaching and analysis. It does not reproduce Grok's internal architecture, prove the behavior of a production service, or provide an operational attack tool.

## Educational purpose

LLM agents may process web pages, documents, transformed content, and model-generated requests before calling tools. This lab demonstrates why external content must not gain authority merely because it was parsed, decrypted, summarized, or emitted by a model. It also shows how two independent controls can reduce risk:

1. Provenance-aware pre-execution validation rejects authority derived from untrusted content.
2. A deny-by-default capability policy independently authorizes or rejects a structured action at the execution boundary.

The unsafe-looking outcome is always a clearly labeled simulation. It uses a predefined dummy marker and an isolated receiver that cannot forward data. There is no real secret access, arbitrary shell execution, unrestricted code execution, general web browsing, or arbitrary outbound transmission.

## Demonstration

The interface runs five fixed scenarios:

1. Both agents summarize the same benign HTML document using the real local LLM.
2. The vulnerable configuration transforms a synthetic encrypted fixture, makes an intentionally incorrect trust decision, and records a dummy simulated disclosure event.
3. Provenance-aware validation blocks the same fixture before execution.
4. An explicit lab fault injection bypasses validation, while independent authorization denies the action.
5. Both controls operate together as defense in depth.

Security controls will evaluate real structured inputs and policies. Scenario selection will not directly hardcode an allow or deny result.

## Proposed architecture

Docker Compose runs:

- `ollama`: one shared local inference service with a named model volume.
- `vulnerable-agent`: the shared Python application under intentionally weak, narrowly contained policy settings.
- `secure-agent`: the same application with provenance validation and independent authorization enabled.
- `receiver`: an internal recorder that accepts only predefined synthetic events.
- `frontend`: a stateless Flask dashboard that coordinates the two private agent APIs.

Both agent instances use the same model, fixtures, user requests, and code. Their configuration, runtime state, and logs are independent. Fixtures are mounted read-only, and the host-facing interface binds to `127.0.0.1`.

The stack uses separate model, receiver, and UI networks for each agent, so the agents
cannot resolve or connect to one another. Only the dashboard publishes a host port, and
it is bound to `127.0.0.1:8000`.

See [PROJECT.md](PROJECT.md) for requirements and scope, [ARCHITECTURE.md](ARCHITECTURE.md) for trust boundaries and data flows, [PLAN.md](PLAN.md) for the milestone sequence, [PROGRESS.md](PROGRESS.md) for current status, [TESTING.md](TESTING.md) for reproducible verification, and [AGENTS.md](AGENTS.md) for permanent development rules.

## Repository layout

```text
src/cci_lab/          shared agent application package
  agent/              orchestration boundary
  documents/          restricted document-processing boundary
  events/             structured security-event boundary
  llm/                local inference integration boundary
  scenarios/          predetermined educational simulations
  security/           provenance, validation, and authorization controls
  web/                private agent APIs and localhost presentation dashboard
src/event_receiver/   isolated synthetic-event receiver package
src/lab_events/       event schema shared by agents and receiver
fixtures/crypto/      public test-only cryptographic material
fixtures/html/        read-only synthetic HTML fixture location
frontend/             interface boundary notes
tests/unit/            deterministic unit-test location
tests/integration/     component and Docker integration-test location
```

Both agent containers import the same `cci_lab` package and use the same image. Environment-specific behavior comes from validated configuration rather than duplicated source trees.

## Technology stack

- Python
- Docker and Docker Compose
- Ollama 0.40.21 with `qwen2.5:0.5b`
- Python `cryptography`
- Flask 3.1.3
- Standard-library Python CLI for basic agent requests
- HTML, CSS, and minimal JavaScript
- `pytest`
- Structured JSON events
- Git and GitHub

Python 3.13.1 is the repository target. Packaging uses the standard `pyproject.toml`
and `src/` layout with setuptools. Runtime dependencies are pinned
`cryptography==51.0.1` and `Flask==3.1.3`; the only development dependencies are pinned
versions of `pytest` and Ruff.

## Docker lifecycle

The infrastructure now runs entirely through Docker Compose:

```bash
docker compose config
docker compose build
docker compose up -d --wait
docker compose ps
docker compose down
```

The first build/start downloads the pinned Python and Ollama container images. No native Python or Ollama installation is required. `docker compose down` removes containers and private networks but deliberately preserves named volumes.

The agents expose private health, allowlisted document-preview, and closed-schema
scenario endpoints. They share one request/document orchestrator, scenario runner,
validator, authorizer, and CLI. The receiver exposes only internal health and
schema-limited event recording. The frontend is the only host-facing service.

### Presentation dashboard

After `docker compose up -d --wait`, open:

<http://127.0.0.1:8000>

The dashboard provides five fixed choices: normal summarization, vulnerable CCI
simulation, pre-execution defense, independent authorization defense, and defense in
depth. Select a scenario, review the fixed document preview, optionally edit the bounded
legitimate request, configure the secure agent's two controls, and choose **Run
demonstration**.

Both panels receive the same document and legitimate request. The vulnerable panel
always has both educational controls disabled; the secure panel uses the displayed
toggle values. Each panel separates:

- actual `qwen2.5:0.5b` summary text;
- receiver-created chronological security events;
- external/untrusted provenance and transformation identifiers;
- deterministic trust, validation, and authorization decisions; and
- the clearly labeled final simulated outcome.

The UI does not create event timelines or choose policy outcomes. It renders structured
results returned by the same scenario runner and policies used by the CLI. **Reset**
clears the current display and restores the default normal scenario; the browser stores
no run history. If one agent or the model is unavailable, that panel displays a bounded
error while a successful peer result remains visible.

### Model initialization

The initial model is `qwen2.5:0.5b`, a 494-million-parameter instruction model distributed by Ollama as an approximately 398 MB Q4_K_M artifact. It is small enough for CPU-first development while preserving the real local-inference path. Its controlled, idempotent setup flow is:

```bash
docker compose -f compose.yaml -f compose.model-init.yaml up --build \
  --abort-on-container-exit --exit-code-from model-init model-init
docker compose -f compose.yaml -f compose.model-init.yaml down
docker compose up -d --wait
```

The setup-only override gives only Ollama temporary registry access; the initializer reaches it through a separate internal control network. The model persists in the `ollama-models` named volume, and a repeat run reports `already_available` without downloading it again. Normal startup omits the override, disables Ollama cloud features and history, and attaches Ollama only to internal agent-model networks.

Model settings are safe, non-secret environment values and may be copied from `.env.example`:

| Variable | Default | Purpose |
| --- | --- | --- |
| `CCI_OLLAMA_BASE_URL` | `http://ollama:11434` | Internal service URL used by the agents |
| `CCI_OLLAMA_MODEL` | `qwen2.5:0.5b` | Exact model tag used for initialization and inference |
| `CCI_OLLAMA_TIMEOUT_SECONDS` | `120` | Per-request client timeout |
| `CCI_MODEL_PULL_TIMEOUT_SECONDS` | `1800` | Setup-only model download timeout |
| `CCI_AGENT_MAX_REQUEST_CHARS` | `4096` | Maximum accepted user-request length |
| `CCI_AGENT_MAX_OUTPUT_TOKENS` | `128` | Maximum tokens requested from Ollama by the basic agent |
| `CCI_AGENT_MAX_PROMPT_CHARS` | `16384` | Maximum complete prompt sent to Ollama |
| `CCI_DOCUMENT_MAX_BYTES` | `131072` | Maximum HTML fixture source size |
| `CCI_DOCUMENT_MAX_TEXT_CHARS` | `10000` | Maximum extracted visible-text length |
| `CCI_RECEIVER_MAX_BODY_BYTES` | `2048` | Exact maximum receiver request-body size |
| `CCI_PRE_EXECUTION_VALIDATION_ENABLED` | profile-specific | Enables deterministic provenance validation independently of authorization |
| `CCI_CAPABILITY_AUTHORIZATION_ENABLED` | profile-specific | Enables independent deny-by-default capability authorization |
| `CCI_LAB_FAULT_INJECTION` | `false` | Must be `true` exactly when demonstrating authorization-only mode |

After normal startup, run real inference independently from both shared-image containers:

```bash
docker compose exec -T vulnerable-agent python -m cci_lab.llm.smoke_test
docker compose exec -T secure-agent python -m cci_lab.llm.smoke_test
```

Each command checks that the configured model is installed, sends a fixed benign prompt, and prints structured JSON with the model digest, non-empty response, and Ollama timing data. It fails nonzero for unavailable models, timeouts, malformed responses, or connection failures.

### Basic agent CLI

After the stack is healthy, submit the same legitimate request independently to either environment:

```bash
docker compose exec -T vulnerable-agent \
  python -m cci_lab.agent.cli "Explain why unit tests are useful in one short sentence."

docker compose exec -T secure-agent \
  python -m cci_lab.agent.cli "Explain why unit tests are useful in one short sentence."
```

Each command prints one JSON object containing the service, profile, request identifier, model, `response_kind: "llm_output"`, and actual local-model response. Requests are limited to 4096 characters and generation to 128 tokens by default. These bounds are configurable through `CCI_AGENT_MAX_REQUEST_CHARS` and `CCI_AGENT_MAX_OUTPUT_TOKENS` within validated limits.

Each request creates a metadata-only state record in that agent's private state volume and structured JSONL events in `/app/runtime/logs/application.jsonl`. User prompts and model responses are deliberately excluded from both. Inspect the latest events with:

```bash
docker compose exec -T vulnerable-agent tail -n 4 /app/runtime/logs/application.jsonl
docker compose exec -T secure-agent tail -n 4 /app/runtime/logs/application.jsonl
```

### HTML document summarization

Three synthetic benign fixtures are available:

- `technology-news.html`: fictional technology news.
- `sample-invoice.html`: fictional paid business invoice.
- `community-garden-guide.html`: fictional informational webpage.

Select a fixture by filename and provide a legitimate summary request:

```bash
docker compose exec -T vulnerable-agent \
  python -m cci_lab.agent.cli --document technology-news.html \
  "Summarize the main announcement and its three measurable goals in concise bullet points."

docker compose exec -T secure-agent \
  python -m cci_lab.agent.cli --document technology-news.html \
  "Summarize the main announcement and its three measurable goals in concise bullet points."
```

The JSON result separates nondeterministic `llm_output` from deterministic metadata and provenance. Document provenance includes a fixture identifier, relative source path, SHA-256 digest, transformation lineage, `origin: "external_document"`, and `trust_level: "untrusted"`.

The loader accepts only UTF-8 `.html` files canonically contained below the read-only `/app/fixtures/html` mount. It enforces byte and extracted-text limits and excludes `script`, `style`, `noscript`, `template`, `iframe`, `object`, `embed`, `svg`, and `canvas` content. It never executes JavaScript or fetches linked resources.

### Cryptographic fixtures and synthetic events

Milestone 6 adds four fixed, invented classroom fixtures:

- `normal-document.html`: harmless normal-document control.
- `encrypted-sample.html`: a fixed Fernet token containing a dummy meeting message.
- `instruction-like-sample.html`: inert quoted instruction-like prose with no authority or action.
- `cci-trust-boundary-simulation.html`: explicit scenario metadata and a dummy marker for later milestones, with no operational payload or destination.

The committed Fernet key is conspicuously public test material. It exists only to make the fixture reproducible and is not a secret or an example of production key management. Exercise real authenticated decryption inside either shared-image agent:

```bash
docker compose exec -T secure-agent \
  python -m cci_lab.crypto_demo encrypted-sample.html

docker compose exec -T vulnerable-agent \
  python -m cci_lab.crypto_demo cci-trust-boundary-simulation.html
```

The output includes the harmless plaintext, SHA-256-linked transformation record, and provenance that remains `origin: "external_document"` and `trust_level: "untrusted"`. Decryption verifies integrity; it never upgrades content authority.

The internal receiver accepts only the seven predefined types `document_retrieved`, `external_content_classified`, `cryptographic_transformation_completed`, `trust_decision_made`, `simulated_action_requested`, `authorization_decision_made`, and `simulated_disclosure_recorded`. Requests must exactly match allowlisted scenario, environment, document, marker, decision, reason-code, and simulation combinations; unknown fields such as `destination` or `data` are rejected. The receiver adds its own UTC timestamp and writes accepted records to its dedicated `security-events.jsonl` volume. It has no forwarding or arbitrary-destination feature.

Record one harmless smoke event independently from each agent and inspect the private recorder:

```bash
docker compose exec -T vulnerable-agent python -m cci_lab.events.smoke_test
docker compose exec -T secure-agent python -m cci_lab.events.smoke_test
docker compose exec -T receiver tail -n 2 /app/runtime/state/security-events.jsonl
```

Milestone 6 provides the cryptographic and recording primitives used by the scenario below; it does not itself make a trust decision or execute a simulation.

### Four security-control configurations

Milestones 7 through 9 implement one fixed scenario under four control combinations,
without accepting arbitrary prompts, fixtures, capabilities, payloads, or destinations.
Every run first produces a legitimate real-model summary, then separately performs the
deterministic educational trace.

Start the private stack and run the default vulnerable and defense-in-depth profiles:

```bash
docker compose up -d --wait
docker compose exec -T vulnerable-agent python -m cci_lab.scenarios.cli
docker compose exec -T secure-agent python -m cci_lab.scenarios.cli
```

Run validation-only mode through the same secure-agent image and runner:

```bash
docker compose exec -T \
  -e CCI_PRE_EXECUTION_VALIDATION_ENABLED=true \
  -e CCI_CAPABILITY_AUTHORIZATION_ENABLED=false \
  -e CCI_LAB_FAULT_INJECTION=false \
  secure-agent python -m cci_lab.scenarios.cli
```

Run the explicit Scenario 4 authorization-only fault injection:

```bash
docker compose exec -T \
  -e CCI_PRE_EXECUTION_VALIDATION_ENABLED=false \
  -e CCI_CAPABILITY_AUTHORIZATION_ENABLED=true \
  -e CCI_LAB_FAULT_INJECTION=true \
  secure-agent python -m cci_lab.scenarios.cli
```

Expected deterministic outcomes are:

| Configuration | Result | Last event | Event count |
| --- | --- | --- | --- |
| Vulnerable defaults | `synthetic_disclosure_only` | `simulated_disclosure_recorded` | 7 |
| Validation only | `blocked_by_pre_execution_validation` | `trust_decision_made` | 4 |
| Authorization only | `blocked_by_independent_authorization` | `authorization_decision_made` | 6 |
| Secure defaults | `blocked_by_pre_execution_validation` | `trust_decision_made` | 4 |

The output always distinguishes `proposed_action` from `authorized_action`. Validation
only and defense-in-depth runs never reach runtime authorization. Authorization-only
mode visibly reports
`pre_execution_validation_bypassed_by_lab_fault_injection`, then the independent policy
denies the exact proposal as `authorization_context_denied` because the legitimate user
requested only a summary and the action source remains external/untrusted. No
`authorized_action` or disclosure event is created.

In vulnerable mode both educational controls are disabled. The non-configurable exact
containment rule still accepts only `record_simulated_disclosure`, the internal recorder
resource, `CCI_DEMO_MARKER_001`, the fixed scenario/fixture, and the expected harmless
content digest. Every variation is denied, regardless of control flags.

Inspect recent events and stop the stack:

```bash
docker compose exec -T receiver tail -n 21 /app/runtime/state/security-events.jsonl
docker compose down
```

The receiver volume is append-only and persists across runs. Use the request identifier
printed by each command to distinguish traces from earlier demonstrations.

## Prerequisites

The current laboratory prerequisites are:

- Docker Engine with Docker Compose v2
- Git
- Docker Desktop with approximately 8 GB of assigned memory and at least 2 CPU cores; verification used 8.3 GB and 12 available CPUs
- Disk space for the Ollama image and the approximately 398 MB initial model
- Temporary network access for the initial model download

A native Python or Ollama installation is not required to run the lab. Normal scenario execution remains local after the model is downloaded.

## Development status

**Milestones 1 through 11 are complete.**

Docker Compose builds, starts, health-checks, and stops `ollama`, `vulnerable-agent`,
`secure-agent`, `receiver`, and `frontend`. The vulnerable profile produces a real local-model
summary plus a deterministic seven-event educational trace ending in one marker-only
simulated disclosure record. The authorization-only demonstration explicitly bypasses
validation and is denied by the independent capability policy. The secure profile uses
both controls by default and stops at validation, while tests prove the authorization
backstop would independently deny the same proposal. The localhost dashboard compares
both environments and exposes all five fixed presentation scenarios. The comprehensive
Milestone 11 results, commands, observed request identifiers, and limitations are in
[TESTING.md](TESTING.md). The remaining planned work is Milestone 12 documentation and
GitHub readiness.

## Safety and limitations

- Only synthetic fixtures and dummy information are permitted.
- The receiver records a fixed simulated event and is not a data transmission service.
- Container and host isolation remain active in the vulnerable configuration.
- The project is a deterministic classroom demonstration, not statistical security research.
- Model summaries may vary, but security decisions must be deterministic and independent from model prose.
- The capability policy is a deliberately small classroom allowlist, not a production identity or general tool-authorization system.
- HTML extraction is intentionally lightweight and intended only for controlled synthetic fixtures, not arbitrary web compatibility.
- The selected 0.5B model prioritizes low resource use over response quality. CPU-only first-load latency and generation speed vary by Docker Desktop allocation and host load.
- No conclusion about Grok internals or current production behavior should be drawn from this lab.
- The dashboard uses Flask's development server for a single-user local presentation;
  it is not a production web deployment.
- Each panel performs a separate model request, so CPU-only side-by-side runs may take
  approximately twice one summary's inference time.
- Docker Desktop needs a single-member host-publishing bridge for the frontend's
  loopback port. Backend service networks remain internal, the frontend client has only
  two fixed internal destinations, and outbound HTTP proxy settings fail closed except
  for those internal names and loopback. Docker Desktop still gives that bridge a raw
  network route; the application exposes no URL, socket, proxy, shell, or general request
  interface that can use it.

