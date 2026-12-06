# CCI Security Laboratory

This repository will contain a local, containerized educational security laboratory for the SOEN 321 software engineering project. The lab compares an intentionally vulnerable agent configuration with a defended configuration to illustrate the trust-boundary problem underlying Cryptographic Context Injection (CCI).

The project is a proof of concept for teaching and analysis. It does not reproduce Grok's internal architecture, prove the behavior of a production service, or provide an operational attack tool.

## Educational purpose

LLM agents may process web pages, documents, transformed content, and model-generated requests before calling tools. This lab demonstrates why external content must not gain authority merely because it was parsed, decrypted, summarized, or emitted by a model. It also shows how two independent controls can reduce risk:

1. Provenance-aware pre-execution validation rejects authority derived from untrusted content.
2. A deny-by-default capability policy independently authorizes or rejects a structured action at the execution boundary.

The unsafe-looking outcome is always a clearly labeled simulation. It uses a predefined dummy marker and an isolated receiver that cannot forward data. There is no real secret access, arbitrary shell execution, unrestricted code execution, general web browsing, or arbitrary outbound transmission.

## Planned demonstration

The finished interface will run five fixed scenarios:

1. Both agents summarize the same benign HTML document using the real local LLM.
2. The vulnerable configuration transforms a synthetic encrypted fixture, makes an intentionally incorrect trust decision, and records a dummy simulated disclosure event.
3. Provenance-aware validation blocks the same fixture before execution.
4. An explicit lab fault injection bypasses validation, while independent authorization denies the action.
5. Both controls operate together as defense in depth.

Security controls will evaluate real structured inputs and policies. Scenario selection will not directly hardcode an allow or deny result.

## Proposed architecture

Docker Compose will run:

- `ollama`: one shared local inference service with a named model volume.
- `vulnerable-agent`: the shared Python application under intentionally weak, narrowly contained policy settings.
- `secure-agent`: the same application with provenance validation and independent authorization enabled.
- `receiver`: an internal recorder that accepts only predefined synthetic events.

Both agent instances will use the same model, fixtures, user requests, and code. Their configuration, runtime state, and logs will be independent. Fixtures will be mounted read-only, and any host-facing interface will bind to `127.0.0.1`.

Milestone 2 uses four segmented internal Docker networks. Each agent has its own network path to Ollama and its own path to the receiver, so the agents cannot resolve or connect to one another. No service currently publishes a host port.

See [PROJECT.md](PROJECT.md) for requirements and scope, [ARCHITECTURE.md](ARCHITECTURE.md) for trust boundaries and data flows, [PLAN.md](PLAN.md) for the milestone sequence, [PROGRESS.md](PROGRESS.md) for current status, and [AGENTS.md](AGENTS.md) for permanent development rules.

## Repository layout

```text
src/cci_lab/          shared agent application package
  agent/              orchestration boundary
  documents/          restricted document-processing boundary
  events/             structured security-event boundary
  llm/                local inference integration boundary
  scenarios/          predetermined educational simulations
  security/           provenance, validation, and authorization controls
src/event_receiver/   isolated synthetic-event receiver package
fixtures/html/        read-only synthetic HTML fixture location
frontend/             framework-neutral templates and static assets
tests/unit/            deterministic unit-test location
tests/integration/     component and Docker integration-test location
```

Both agent containers import the same `cci_lab` package and use the same image. Environment-specific behavior comes from validated configuration rather than duplicated source trees.

## Planned technology stack

- Python
- Docker and Docker Compose
- Ollama 0.40.21 with `qwen2.5:0.5b`
- Python `cryptography`
- Standard-library Python CLI for basic agent requests
- HTML, CSS, and minimal JavaScript
- `pytest`
- Structured JSON events
- Git and GitHub

Any future web framework and UI ports remain deferred to the interface milestone. The basic agent uses the standard library, and the container, Python, and initial model versions are pinned.

Python 3.13.1 is the repository target. Packaging uses the standard `pyproject.toml` and `src/` layout with setuptools. Runtime dependencies are intentionally empty at this milestone. The only development dependencies are pinned versions of `pytest` and Ruff for the testing, linting, and formatting workflow required by later milestones.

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

The agents expose internal `/health` endpoints and share one request/document orchestrator and CLI. The receiver remains a health-only placeholder. The agents can summarize contained synthetic HTML fixtures but do not yet process actions, security policies, or demonstration scenarios.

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

## Prerequisites

Once implementation begins, the expected prerequisites are:

- Docker Engine with Docker Compose v2
- Git
- Docker Desktop with approximately 8 GB of assigned memory and at least 2 CPU cores; verification used 8.3 GB and 12 available CPUs
- Disk space for the Ollama image and the approximately 398 MB initial model
- Temporary network access for the initial model download

A native Python or Ollama installation will not be required to run the completed lab. Normal scenario execution is intended to remain local after the model is downloaded.

## Development status

**Milestones 1 through 5 are complete.**

Docker Compose builds, starts, health-checks, and stops `ollama`, `vulnerable-agent`, `secure-agent`, and `receiver`. Both profiles can summarize the same contained HTML fixture through the real `qwen2.5:0.5b` model while preserving explicit untrusted provenance and independent state/logs. The next task is milestone 6, cryptographic fixtures and synthetic event recording. No cryptographic transformation, receiver event-recording, security demonstration, defense, or frontend behavior exists yet.

## Safety and limitations

- Only synthetic fixtures and dummy information are permitted.
- The receiver records a fixed simulated event and is not a data transmission service.
- Container and host isolation remain active in the vulnerable configuration.
- The project is a deterministic classroom demonstration, not statistical security research.
- Model summaries may vary, but security decisions must be deterministic and independent from model prose.
- HTML extraction is intentionally lightweight and intended only for controlled synthetic fixtures, not arbitrary web compatibility.
- The selected 0.5B model prioritizes low resource use over response quality. CPU-only first-load latency and generation speed vary by Docker Desktop allocation and host load.
- No conclusion about Grok internals or current production behavior should be drawn from this lab.

