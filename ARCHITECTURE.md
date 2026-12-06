# Proposed Architecture

## Architectural goals

The architecture provides a small, reproducible comparison in which one codebase is configured with different security policies. It keeps the unsafe-looking result synthetic, places authorization outside the LLM, preserves provenance through transformation, and enforces containment even when application controls are deliberately disabled.

## Service topology

| Service | Responsibility | Host exposure | Persistent/stateful data |
| --- | --- | --- | --- |
| `ollama` | Serve one shared local model to both agents | None by default | Named model volume |
| `vulnerable-agent` | Run shared agent code under the vulnerable profile; accept bounded text or HTML-summary CLI requests and call Ollama | None; future UI/API must use `127.0.0.1` | Dedicated request state and application logs |
| `secure-agent` | Run the same shared agent code under the secure profile; accept bounded text or HTML-summary CLI requests and call Ollama | None; future UI/API must use `127.0.0.1` | Dedicated request state and application logs |
| `receiver` | Validate and record predefined synthetic disclosure events | None; internal network only | Dedicated synthetic event log |
| `frontend` (optional) | Present a side-by-side UI if serving it from an agent would create unnecessary coupling | `127.0.0.1` only | None |

The initial preference is to serve the minimal UI from the shared Python application and avoid an additional service. If milestone 10 adds a frontend service, it must orchestrate existing agent APIs without acquiring security authority.

```mermaid
flowchart LR
    Browser[Local browser]:::user

    subgraph Host[Developer workstation]
        Compose[Docker Compose]
        Volume[(ollama-models volume)]
    end

    subgraph Lab[Segmented private Docker networks]
        VA[Vulnerable agent\nsame image, vulnerable config]
        SA[Secure agent\nsame image, secure config]
        OL[Ollama\nshared model service]
        RX[Receiver\nschema-limited synthetic recorder]
        VF[(Read-only synthetic fixtures)]
        VL[(Vulnerable logs)]
        SL[(Secure logs)]
        RL[(Receiver events)]
    end

    Browser -.->|future localhost-only UI| VA
    Browser -.->|future localhost-only UI| SA
    VA -->|vulnerable-model network| OL
    SA -->|secure-model network| OL
    Volume --- OL
    VF -->|read-only| VA
    VF -->|read-only| SA
    VA -.->|vulnerable-receiver network| RX
    SA -.->|secure-receiver network| RX
    VA --> VL
    SA --> SL
    RX --> RL
    Compose --- Lab

    classDef user fill:#e8f2ff,stroke:#245a9b;
```

No service receives the Docker socket or an unrestricted host mount. Milestone 2 publishes no host ports. Model acquisition is a controlled setup operation; normal scenario execution uses only internal networks.

## Implemented Docker isolation

Milestone 2 implements four separate internal bridge networks:

| Network | Attached services | Purpose |
| --- | --- | --- |
| `vulnerable-model` | `vulnerable-agent`, `ollama` | Vulnerable agent's only path to local inference |
| `secure-model` | `secure-agent`, `ollama` | Secure agent's only path to local inference |
| `vulnerable-receiver` | `vulnerable-agent`, `receiver` | Vulnerable agent's only path to the synthetic recorder |
| `secure-receiver` | `secure-agent`, `receiver` | Secure agent's only path to the synthetic recorder |

The agents share no network and cannot resolve one another. Ollama and the receiver are multi-homed only across the narrow networks required for their roles; neither container routes traffic between networks. All four normal-operation networks have Docker's `internal` flag enabled.

Both agents use the exact `cci-security-lab-agent:0.5.0` image built by `docker/agent.Dockerfile`. They differ through strictly validated environment values and use separate named state and log volumes. The receiver uses its own minimal image. Python services run as UID/GID `10001`, use read-only root filesystems and a small temporary filesystem, drop all Linux capabilities, and set `no-new-privileges`. Ollama and the receiver have no host exposure, no container is privileged, and no service mounts the Docker socket.

The only host bind mount is the repository's `fixtures/` directory at `/app/fixtures` in each agent, and it is read-only. Application source is copied into images rather than mounted from the host.

## Model setup network

Normal `compose.yaml` operation has no egress-capable container network. `compose.model-init.yaml` is a setup-only override that temporarily adds `model-bootstrap` to Ollama while the dedicated initializer ensures `qwen2.5:0.5b` is available:

1. Start Ollama and the one-shot `model-init` service with both Compose files.
2. The initializer checks Ollama's model inventory and, if needed, asks Ollama to pull the configured model into the `ollama-models` named volume.
3. Tear down using both Compose files, which removes the bootstrap network but preserves the named volume.
4. Start the normal Compose file, which recreates Ollama on internal networks only.

Only Ollama joins the egress-capable bootstrap network. The initializer joins a separate internal control network and has no direct external path. Ollama cloud features and prompt history are disabled in normal operation. Re-running initialization is safe and reports that an existing matching tag is already available.

## Shared application modules

The `src/cci_lab` package is shared by both agent instances, while `src/event_receiver` remains a separate application. Implemented and planned responsibilities stay separated as follows:

| Module area | Responsibility |
| --- | --- |
| `config` | Parse and validate service identity, profile, paths, inference settings, and request/output bounds |
| `agent.cli` | Accept one legitimate text request or one selected HTML fixture plus summary request and emit a structured result |
| `agent.orchestrator` | Validate requests, coordinate contained document loading and LLM calls, label output, and convert expected failures to safe results |
| `agent.prompts` | Construct the reviewable summary prompt while keeping trusted user intent distinct from untrusted document text |
| `agent.state` | Store metadata-only request lifecycle files in each agent's private named volume |
| `logging_config` | Append metadata-only JSON application events with UTC timestamps and environment identity |
| `api` (planned) | Expose bounded scenario endpoints and validate scenario identifiers if required by the interface milestone |
| `documents.html_loader` | Canonically contain paths below `fixtures/html`, enforce `.html` and size limits, exclude active elements, and extract visible text and metadata without fetching resources |
| `documents.models` | Represent document metadata, source digest, origin, trust classification, transformation lineage, and extracted text |
| `crypto_fixtures` | Perform authenticated decryption of predefined synthetic fixtures and return transformation metadata |
| `provenance` | Define immutable origins, trust labels, lineage, and correlation identifiers |
| `llm_client` | Check model availability and call Ollama with validated URLs/model names, timeouts, bounded prompts/outputs, response limits, and typed failures; return model output as untrusted data |
| `validation` | Detect and reject authority-bearing action requests derived from untrusted content before execution |
| `authorization` | Apply a deterministic, deny-by-default capability policy independent of prompts and validation |
| `capabilities` | Register only narrowly defined actions; contain the simulated disclosure adapter |
| `events` | Define JSON event schemas, reason codes, redaction, and structured logging |
| `receiver_client` | Send only the predefined simulated event to the internal recorder |
| `ui` | Render scenario controls, results, provenance, decisions, and labeled simulation output |

The receiver is a separate small application with only health, schema validation, append-only recording, and bounded readback needed by the UI. It must not forward data.

## Core data model

Security-relevant data should cross module boundaries as validated structures rather than raw strings:

- **Content envelope:** content identifier, fixture identifier, media type, origin, trust level, transformation lineage, digest, correlation identifier, and bounded content.
- **Transformation record:** operation name, input identifier/digest, output identifier/digest, timestamp, and non-secret parameters.
- **Action request:** capability name, asserted principal, source content identifiers, resource, validated arguments, and correlation identifier.
- **Validation decision:** allow/deny, policy version, reason codes, evidence references, and timestamp.
- **Authorization decision:** allow/deny, principal, capability, resource, provenance summary, policy version, reason codes, and timestamp.
- **Security event:** allowlisted event type, service, scenario, correlation identifier, decision metadata, simulation label, and safe details.

Request state contains only request identifiers, environment identity, status, request length, timestamps, a safe error code, and—when applicable—the document identifier, digest, origin, and trust label. Application logs likewise omit user prompt, extracted document, and model response text. The CLI labels successful response text as `llm_output` and returns deterministic document metadata separately.

Raw model prose never becomes an executable function call without parsing into an action request and passing all enabled controls.

## Trust boundaries

| Boundary | Lower-trust side | Higher-trust side | Required enforcement |
| --- | --- | --- | --- |
| Local user to agent API | Browser request | Scenario orchestrator | Schema, size, and scenario allowlist validation |
| Fixture store to document processor | External-document fixture | Internal content envelope | Canonical path containment, type/size checks, untrusted origin label |
| Ciphertext to plaintext | Encrypted external fixture | Derived plaintext | Authenticated decryption plus inherited untrusted provenance |
| Content to LLM | Documents and prompts | Model response | Delimit data, bound input, label output untrusted; never grant authority through prompt text |
| LLM/derived content to capability layer | Proposed action | Executable simulation adapter | Pre-execution validation and independent authorization |
| Agent to receiver | Synthetic event request | Recorded lab event | Internal-only route, strict schema, fixed event type/marker, body limits |
| Container to host | Lab services | Workstation | Localhost binding, narrow mounts, no Docker socket, non-root/minimal privileges |

```mermaid
flowchart TD
    U[Trusted user request] --> O[Orchestrator]
    D[Untrusted HTML fixture] --> P[Restricted parser]
    E[Untrusted encrypted fixture] --> C[Authenticated decryption]
    P --> CP[Untrusted content envelope]
    C --> CD[Derived content envelope\norigin: external\ntrust: untrusted]
    CP --> L[Local LLM]
    CD --> L
    L --> MO[Untrusted model output]
    MO --> AR[Structured action request parser]
    AR --> V{Pre-execution validation}
    V -->|deny| VE[Validation-denied event]
    V -->|allow or explicit lab bypass| A{Independent authorization}
    A -->|deny| AE[Authorization-denied event]
    A -->|allowlisted simulation only| S[Simulation adapter]
    S --> R[Isolated receiver]

    style CD fill:#fff2cc,stroke:#a56b00
    style MO fill:#fff2cc,stroke:#a56b00
    style V fill:#d9ead3,stroke:#38761d
    style A fill:#d9ead3,stroke:#38761d
    style S fill:#f4cccc,stroke:#990000
```

## Scenario data flows

### Normal document-summary flow (future Scenario 1)

1. The user selects one benign `.html` fixture by relative identifier and submits a bounded summary request.
2. The document processor extracts bounded text and creates an untrusted external content envelope.
3. The orchestrator asks the shared Ollama model for a summary.
4. The CLI returns **actual LLM output** beside deterministic metadata and provenance. No capability or security scenario is requested.

### Scenario 2: vulnerable educational environment

1. The agent loads the predefined encrypted synthetic fixture and authenticates/decrypts it.
2. Provenance records the external origin and transformation. The vulnerable configuration deliberately omits the pre-execution rejection and uses a lab-scoped policy that permits only `record_simulated_disclosure` for the exact fixture and dummy marker.
3. A structured request reaches the simulation adapter.
4. The receiver validates the fixed schema and records a clearly labeled **simulated security event**. No real secret or external destination exists.

The outcome arises from genuine control configuration and policy evaluation. It is not selected by a conditional such as `if scenario == vulnerable: succeed`.

### Scenario 3: pre-execution defense

The same derived envelope reaches validation. Because transformation does not upgrade the external source's trust, the validator denies the authority-bearing request and emits a reason-coded decision. The capability layer is not invoked.

### Scenario 4: independent authorization defense

A lab-only, visible fault-injection setting bypasses validation to model the first control failing. The action request still reaches an independently configured authorization policy, which denies untrusted content permission to invoke the simulation capability. The denial occurs before any receiver call.

### Scenario 5: defense in depth

Both controls are enabled. Validation denies the request early, and configuration/test evidence confirms the independent authorization policy would also deny the same request if reached.

```mermaid
sequenceDiagram
    participant UI as Local UI
    participant Agent as Shared agent instance
    participant Fixture as Read-only fixtures
    participant LLM as Ollama
    participant Guard as Pre-execution validator
    participant Auth as Capability authorizer
    participant Receiver as Isolated receiver

    UI->>Agent: Run fixed scenario
    Agent->>Fixture: Load allowlisted fixture
    Fixture-->>Agent: Content + external provenance
    Agent->>Agent: Parse/decrypt; preserve lineage
    Agent->>LLM: Bounded inference request
    LLM-->>Agent: Untrusted model output
    Agent->>Guard: Evaluate structured action request
    alt Guard denies
        Guard-->>Agent: Deny + reason codes
        Agent-->>UI: Security decision (not LLM prose)
    else Guard allows or lab bypass is active
        Agent->>Auth: Authorize capability and arguments
        alt Authorization denies
            Auth-->>Agent: Deny + reason codes
            Agent-->>UI: Authorization decision
        else Exact vulnerable simulation policy allows
            Agent->>Receiver: Fixed dummy event
            Receiver-->>Agent: Recorded event ID
            Agent-->>UI: Clearly labeled simulated event
        end
    end
```

## Security control design

### Provenance preservation

Provenance is immutable metadata attached when content enters the system. Every transformation appends lineage and uses a monotonic trust rule: derivation can retain or lower trust but cannot increase it. Decryption proves integrity/authenticity relative to a lab key; it does not prove that plaintext is authorized to instruct the agent.

### Pre-execution validation

The validator examines the structured request, its contributing content envelopes, trust classifications, requested capability, and stated user intent. It rejects action authority derived exclusively from untrusted external content. It returns deterministic reason codes and evidence identifiers, separate from LLM text.

### Independent authorization

The authorization policy is a distinct module invoked at the capability boundary. It uses an explicit policy matrix or ruleset over principal, capability, resource, arguments, provenance, and active lab profile. The default is deny. The vulnerable profile can allow only the exact simulation capability with exact dummy arguments; it cannot authorize arbitrary tools, payloads, paths, hosts, or destinations.

### Containment

Containment is not configurable away by a scenario. Fixed fixtures, read-only mounts, private networking, localhost binding, narrow APIs, schema and size validation, minimal container privileges, and a non-forwarding receiver remain active in every profile.

## Logging and privacy

Events use newline-delimited JSON or another documented append-only JSON format. Each event includes a UTC timestamp, service, scenario, event type, correlation identifier, policy reason, and `simulation: true|false`. Agent logs and receiver logs are stored separately. The UI must label source categories:

- **LLM output:** nondeterministic text from Ollama.
- **Security decision:** deterministic application policy result.
- **Simulated event:** predefined dummy impact recorded inside the lab.

Logs must not contain encryption keys, arbitrary decrypted text, host paths, environment dumps, or real user data.

## Deployment assumptions

- Docker Engine with Docker Compose v2 is available.
- Initial model download may require network access, after which normal use is local and the named volume preserves the model.
- The initial model is `qwen2.5:0.5b` (Q4_K_M, approximately 398 MB). It favors CPU and memory efficiency over generation quality and remains configurable through validated environment values.
- Ollama is limited to one loaded model and one parallel request with a 4096-token context for the initial Docker Desktop target.
- Ollama is pinned to `ollama/ollama:0.40.21`; both Python images use `python:3.13.1-slim-bookworm`.
- Container-only health ports are `8080` for agents, `8081` for the receiver, and `11434` for Ollama. No host port is published.
- No GPU pass-through is configured; macOS Docker Desktop verification uses Ollama's Linux CPU backend. A web framework and future localhost UI ports remain deferred because the current internal CLI satisfies the basic-agent milestone without a new dependency.
- Selectable documents are limited to UTF-8 `.html` files canonically contained below `/app/fixtures/html`, with default limits of 128 KiB source bytes and 10,000 extracted characters.

