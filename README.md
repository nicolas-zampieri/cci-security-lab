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

The two future agent containers will import the same `cci_lab` package. Environment-specific behavior will come from validated configuration rather than duplicated source trees.

## Planned technology stack

- Python
- Docker and Docker Compose
- Ollama with a lightweight Llama or Qwen model
- Python `cryptography`
- Flask or FastAPI
- HTML, CSS, and minimal JavaScript
- `pytest`
- Structured JSON events
- Git and GitHub

Exact versions, framework, model, and ports will be selected and pinned in their corresponding milestones rather than guessed during documentation setup.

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

At this milestone, the agents and receiver expose only internal `/health` placeholders. They do not process prompts, documents, actions, or events.

### Future model initialization

Milestone 3 will select the lightweight model. Its controlled setup flow will be:

```bash
docker compose -f compose.yaml -f compose.model-init.yaml up -d ollama
docker compose -f compose.yaml -f compose.model-init.yaml exec ollama ollama pull MODEL_NAME
docker compose -f compose.yaml -f compose.model-init.yaml down
docker compose up -d --wait
```

The setup-only override temporarily grants Ollama registry access. The model persists in the `ollama-models` named volume. Normal startup omits the override, disables Ollama cloud features and history, and attaches Ollama only to internal agent-model networks.

## Prerequisites

Once implementation begins, the expected prerequisites are:

- Docker Engine with Docker Compose v2
- Git
- Enough disk, memory, and CPU capacity for the selected lightweight Ollama model
- Temporary network access for the initial model download

A native Python or Ollama installation will not be required to run the completed lab. Normal scenario execution is intended to remain local after the model is downloaded.

## Development status

**Milestones 1 and 2 are complete. Only health-only infrastructure placeholders exist.**

Docker Compose can build, start, health-check, and stop `ollama`, `vulnerable-agent`, `secure-agent`, and `receiver`. The next task is milestone 3, Ollama integration. No model has been selected or downloaded, and no prompt, document, policy, event-recording, simulation, or frontend behavior exists yet.

## Safety and limitations

- Only synthetic fixtures and dummy information are permitted.
- The receiver records a fixed simulated event and is not a data transmission service.
- Container and host isolation remain active in the vulnerable configuration.
- The project is a deterministic classroom demonstration, not statistical security research.
- Model summaries may vary, but security decisions must be deterministic and independent from model prose.
- No conclusion about Grok internals or current production behavior should be drawn from this lab.

