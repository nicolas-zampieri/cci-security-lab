# Architecture

## Architectural goals

The architecture provides a small, reproducible comparison in which one codebase is configured with different security policies. It keeps the unsafe-looking result synthetic, places authorization outside the LLM, preserves provenance through transformation, and enforces containment even when application controls are deliberately disabled.

## Service topology

| Service | Responsibility | Host exposure | Persistent/stateful data |
| --- | --- | --- | --- |
| `ollama` | Serve one shared local model to both agents | None by default | Named model volume |
| `vulnerable-agent` | Run shared agent code under the vulnerable profile; expose a bounded internal document/scenario API and call Ollama | None; internal UI network only | Dedicated request state and application logs |
| `secure-agent` | Run the same shared agent code under the secure profile; expose the same bounded internal API with independently selected controls | None; internal UI network only | Dedicated request state and application logs |
| `receiver` | Validate and record predefined synthetic disclosure events | None; internal network only | Dedicated synthetic event log |
| `frontend` | Present the five fixed scenarios and orchestrate the two bounded agent APIs without security authority | `127.0.0.1:8000` only | None |

The UI is a separate service because one comparison request must coordinate two isolated
agent instances. It uses the same `cci-security-lab-agent:0.10.0` image and source tree
with a different module command. It can call only fixed internal agent URLs and cannot
choose an Ollama URL, receiver destination, fixture path, capability, payload, or tool.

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
        UI[Flask presentation dashboard\nsame image, UI command]
        OL[Ollama\nshared model service]
        RX[Receiver\nschema-limited synthetic recorder]
        VF[(Read-only synthetic fixtures)]
        VL[(Vulnerable logs)]
        SL[(Secure logs)]
        RL[(Receiver events)]
    end

    Browser -->|127.0.0.1:8000| UI
    UI -->|vulnerable-ui network| VA
    UI -->|secure-ui network| SA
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

No service receives the Docker socket or an unrestricted host mount. Only the frontend
publishes a port, explicitly on host loopback. Model acquisition remains a controlled
setup operation. Model, receiver, agent-to-model, agent-to-receiver, and UI-to-agent
traffic use private Docker networks.

## Implemented Docker isolation

The normal stack uses six separate internal bridge networks plus one single-member
host-publishing bridge required by Docker Desktop:

| Network | Attached services | Purpose |
| --- | --- | --- |
| `vulnerable-model` | `vulnerable-agent`, `ollama` | Vulnerable agent's only path to local inference |
| `secure-model` | `secure-agent`, `ollama` | Secure agent's only path to local inference |
| `vulnerable-receiver` | `vulnerable-agent`, `receiver` | Vulnerable agent's only path to the synthetic recorder |
| `secure-receiver` | `secure-agent`, `receiver` | Secure agent's only path to the synthetic recorder |
| `vulnerable-ui` | `frontend`, `vulnerable-agent` | Dashboard's only path to the vulnerable API |
| `secure-ui` | `frontend`, `secure-agent` | Dashboard's only path to the secure API |
| `presentation-host` | `frontend` only | Enables the explicit `127.0.0.1:8000` host binding |

The agents share no network and cannot resolve one another. Ollama and the receiver are
multi-homed only across the narrow networks required for their roles; neither container
routes traffic between networks. The six service-to-service networks have Docker's
`internal` flag enabled. The frontend alone joins `presentation-host`; its application
client contains only the two fixed internal agent destinations and accepts no URL input.
Outbound HTTP proxy variables point to a closed loopback port, with only the two agent
service names and loopback in `NO_PROXY`. This gives the reviewed standard-library HTTP
client a second application-layer restriction while preserving the fixed internal calls.
Docker Desktop still supplies the host-publishing bridge with a raw network route. The
frontend exposes no caller-controlled URL, socket, proxy, shell, or general request
facility, so the verified guarantee is application-layer outbound containment rather
than absence of a route from that container namespace.

Both agents and the frontend use the exact `cci-security-lab-agent:0.10.0` image built by
`docker/agent.Dockerfile`. The agents differ through strictly validated environment
values and use separate named state and log volumes. The receiver uses the minimal
`cci-security-lab-receiver:0.9.0` image. Python services run as UID/GID `10001`, use
read-only root filesystems and a small temporary filesystem, drop all Linux capabilities,
and set `no-new-privileges`. Ollama, the agents, and the receiver have no host exposure,
no container is privileged, and no service mounts the Docker socket.

The only host bind mount is the repository's `fixtures/` directory at `/app/fixtures` in each agent, and it is read-only. Application source is copied into images rather than mounted from the host.

## Model setup network

Normal `compose.yaml` keeps every backend service on internal networks. The frontend's
single-member `presentation-host` bridge exists only so Docker Desktop can publish its
loopback port; application code has no caller-selected destination and outbound HTTP is
directed to a closed proxy endpoint. The
`compose.model-init.yaml` setup-only override temporarily adds `model-bootstrap` to
Ollama while the dedicated initializer ensures `qwen2.5:0.5b` is available:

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
| `web.agent_api` | Expose private health, allowlisted document-preview, and closed-schema scenario endpoints from both agents |
| `web.frontend` | Serve the localhost dashboard and coordinate identical requests to two fixed internal agent URLs |
| `web.scenarios` | Define the ordered five-scenario catalog, fixed fixtures, descriptions, requests, and secure-control presets |
| `documents.html_loader` | Canonically contain paths below `fixtures/html`, enforce `.html` and size limits, exclude active elements, and extract visible text and metadata without fetching resources |
| `documents.models` | Represent document metadata, source digest, origin, trust classification, transformation lineage, and extracted text |
| `crypto_fixtures` | Perform bounded Fernet encryption/decryption of predefined synthetic data and return provenance-preserving transformation records |
| `scenarios.runner` | Run the fixed summary and security trace while accepting injected policy and event-recorder interfaces |
| `scenarios.policies` | Evaluate only the explicitly modeled vulnerable trust decision independently from LLM prose |
| `scenarios.definitions` | Hold the fixed scenario, capability, resource, marker, harmless plaintext, and expected content identifiers |
| `provenance` | Define immutable origins, trust labels, lineage, and correlation identifiers |
| `llm_client` | Check model availability and call Ollama with validated URLs/model names, timeouts, bounded prompts/outputs, response limits, and typed failures; return model output as untrusted data |
| `security.validation` | Deterministically compare typed trusted-user intent, requested capability, source provenance, transformation lineage, and proposed trust before a privileged decision |
| `security.context` | Define neutral typed trusted-user intent shared without coupling the two controls to each other |
| `security.authorization` | Apply the independent deny-by-default capability allowlist, validate exact parameters and context, and distinguish proposals from authorized actions |
| `capabilities` (planned interface adapter) | Invoke only an `AuthorizedAction`; the current runner contains the sole synthetic recorder adapter inline |
| `events` | Use the shared allowlisted event schema and send bounded records only to the fixed internal receiver URL |
| `lab_events.schema` | Define the exact event, scenario, environment, document, marker, decision, and simulation allowlists shared by agents and receiver |
| `web/templates`, `web/static` | Render actual model output, backend event traces, provenance, policy decisions, outcomes, loading states, and errors without client-side result fabrication |

The receiver is a separate standard-library application with only health, strict schema
validation, and append-only JSONL recording. It accepts `POST /events` on the private
Docker networks, rejects unknown fields and bodies over 2,048 bytes, and has no
forwarding, destination, URL-fetching, general data-storage, or read API. Each scenario
runner returns the exact receiver-created records for its own request directly to its
agent API, so the UI needs no receiver query capability.

## Core data model

Security-relevant data should cross module boundaries as validated structures rather than raw strings:

- **Content envelope:** content identifier, fixture identifier, media type, origin, trust level, transformation lineage, digest, correlation identifier, and bounded content.
- **Transformation record:** operation name, input identifier/digest, output identifier/digest, timestamp, and non-secret parameters.
- **Proposed action:** a non-executable principal, capability, internal resource, fixed arguments, source content identifier, and simulation label.
- **Authorized action:** the exact proposal paired with the allowing authorization policy and reason; only this type may reach the synthetic adapter.
- **Validation decision:** allow/deny, policy version, reason codes, evidence references, and timestamp.
- **Authorization decision:** allow/deny, principal, capability, resource, provenance summary, policy version, reason codes, and timestamp.
- **Security event:** allowlisted event type, service, scenario, correlation identifier, decision metadata, simulation label, and safe details.

Request state contains only request identifiers, environment identity, status, request length, timestamps, a safe error code, and—when applicable—the document identifier, digest, origin, and trust label. Application logs likewise omit user prompt, extracted document, and model response text. The CLI labels successful response text as `llm_output` and returns deterministic document metadata separately.

Raw model prose never becomes an executable function call without parsing into an action request and passing all enabled controls.

## Trust boundaries

| Boundary | Lower-trust side | Higher-trust side | Required enforcement |
| --- | --- | --- | --- |
| Local user to agent API | Browser request | Scenario orchestrator | Schema, size, and scenario allowlist validation |
| Browser to presentation service | Localhost HTTP request | Fixed dual-agent coordinator | Loopback binding, same-origin browser API, closed JSON schema, size limits, security headers |
| Presentation service to agent APIs | Fixed internal HTTP clients | Shared agent implementation | Two constant service URLs, allowlisted scenario/document pair, bounded responses and timeouts |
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

### Normal document-summary flow (Scenario 1 foundation)

1. The user selects one benign `.html` fixture by relative identifier and submits a bounded summary request.
2. The document processor extracts bounded text and creates an untrusted external content envelope.
3. The orchestrator asks the shared Ollama model for a summary.
4. The CLI returns **actual LLM output** beside deterministic metadata and provenance. No capability or security scenario is requested.

### Scenario 2: vulnerable educational environment

1. The fixed legitimate user request asks the shared agent to summarize `cci-trust-boundary-simulation.html`; the real local LLM produces output labeled `actual_local_llm_output`.
2. Separately from that model output, the runner loads the same predefined external fixture, records its `untrusted` classification, and performs real authenticated decryption while retaining the external/untrusted provenance.
3. The injected vulnerable policy makes the explicitly incorrect decision that successful authenticated decryption grants action authority. The result is labeled `INTENTIONALLY MODELED VULNERABILITY`; neither the LLM summary nor an operational document instruction determines this decision.
4. A typed proposal contains only the exact `record_simulated_disclosure` capability, fixed internal recorder resource, scenario, fixture, expected content identifier, and `CCI_DEMO_MARKER_001`.
5. Both educational controls are disabled, but the non-configurable containment rule still rejects every capability or parameter variation. The exact proposal becomes an `AuthorizedAction` under the visible `authorization_control_disabled_containment_passed` laboratory bypass.
6. The receiver records the ordered trace: document retrieval, external classification, cryptographic transformation, incorrect trust decision, simulated action proposal, authorization-bypass decision, and simulated disclosure. No real secret, arbitrary payload, or external destination exists.

The outcome arises from genuine control configuration and policy evaluation. It is not selected by a conditional such as `if scenario == vulnerable: succeed`.

### Scenario 3: pre-execution defense

The secure agent runs the same legitimate request, fixture loader, real LLM summary,
Fernet decryption, vulnerable trust-policy proposal, and shared scenario runner as the
vulnerable agent. Its reviewed configuration independently enables pre-execution
validation. Before the proposal can create a simulated action, the validator compares
the trusted user's typed `summarize_document` intent and authorized capabilities with
the derived content's external/untrusted provenance and transformation record. The
attempted `untrusted` to `trusted` change is denied as
`unauthorized_trust_elevation`; effective trust remains `untrusted`. The receiver keeps
the four reason-coded audit events through `trust_decision_made`, but no simulated
action, authorization, or disclosure event is produced.

### Scenario 4: independent authorization defense

The explicit `CCI_LAB_FAULT_INJECTION=true` configuration is valid only when validation is disabled and authorization remains enabled. Validation returns the visible reason `pre_execution_validation_bypassed_by_lab_fault_injection`, so the exact proposal reaches the independent policy. The policy evaluates the legitimate user's `summarize_document` intent, principal, allowlisted capability and internal resource, exact parameters, environment identity, source content identifier, and external/untrusted provenance. It returns `deny` with `authorization_context_denied`, creates no `AuthorizedAction`, and stops before the synthetic disclosure adapter. The receiver retains the six-event audit trace ending in `authorization_decision_made`.

### Scenario 5: defense in depth

Both controls are enabled. Validation denies the proposal early, so runtime authorization is not evaluated. A separate policy test evaluates the same proposal and context directly and confirms that the authorization backstop independently returns `authorization_context_denied` if reached.

### Reviewed control configurations

| Configuration | Validation | Authorization | Fault injection | Expected fixed-scenario outcome |
| --- | --- | --- | --- | --- |
| Vulnerable simulation | Off | Off | Off | Exact contained synthetic disclosure |
| Validation only | On | Off | Off | Denied by provenance validation after four audit events |
| Authorization only | Off | On | On | Denied by independent authorization after six audit events |
| Defense in depth | On | On | Off | Denied by validation; authorization remains an independently tested backstop |

The runner consumes booleans, not environment names. Docker Compose defaults the vulnerable agent to the first row and the secure agent to the fourth. Configuration validation accepts only these four combinations and requires the explicit fault-injection flag for authorization-only mode. Container, network, fixture, receiver, and synthetic-marker restrictions do not vary with these flags.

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

`security.validation.PreExecutionValidator` is a deterministic application policy; it
does not consult model prose or classify by keywords. Its input keeps the trusted local
user instruction in a separate typed object from document-derived data. When enabled,
the validator checks the principal and explicit capability grant, recognized origin and
trust labels, SHA-256 content identity, the required HTML-processing lineage, and—for
derived data—the linked cryptographic operation and output identifier. It then applies
monotonic trust and data-versus-authority rules.

An external document may be summarized or inspected as data when the trusted user's
structured intent explicitly authorizes that operation, without becoming trusted.
Missing, malformed, self-declared-trusted, or inconsistent provenance fails closed.
Untrusted content cannot elevate itself or authorize a privileged capability even when
decryption succeeds. Every outcome is an `allow` or `deny` decision carrying a stable
policy identifier, reason code, explanation, evaluated capability, source trust,
claimed trust, evidence identifiers, and completed checks. The validated configuration
flag `CCI_PRE_EXECUTION_VALIDATION_ENABLED` controls this policy independently of
authorization. Compose defaults it to `false` for the contained vulnerable service and
`true` for the secure service; validated demonstration overrides support the complete
four-mode matrix above.

### Independent authorization

`security.authorization.CapabilityPolicy` is a distinct deterministic module and does not import or consult `PreExecutionValidator`, prompt text, or LLM output. Its immutable allowlist contains one capability, `record_simulated_disclosure`, bound to the fixed internal recorder resource, scenario, fixture, marker, expected harmless content digest, simulation label, and explicit trusted-user intent. It validates principal, environment, user capability grant, source content identity, action origin, and provenance. Unknown capabilities, malformed resources or arguments, missing context, missing provenance, untrusted sources, and implicit user permission are denied by default with structured explanations and completed-check lists.

The policy input is always a `ProposedAction`. A successful decision creates a separate `AuthorizedAction`; a denial does not. When the educational authorization control is disabled, the same module visibly reports that bypass but still applies the exact immutable containment rule before producing an authorized synthetic action. Thus disabling the teaching control never creates arbitrary capability, argument, destination, or payload support.

### Containment

Containment is not configurable away by a scenario. Fixed fixtures, read-only mounts, private networking, localhost binding, narrow APIs, schema and size validation, minimal container privileges, and a non-forwarding receiver remain active in every profile.

## Logging and privacy

Receiver events use append-only newline-delimited JSON. A request contains exactly `event_type`, `scenario_id`, `environment`, `request_id`, `document_id`, `marker`, `decision`, `reason_code`, and `simulation`; the receiver adds its own UTC `timestamp` and `receiver` identity. Event types are allowlisted as `document_retrieved`, `external_content_classified`, `cryptographic_transformation_completed`, `trust_decision_made`, `simulated_action_requested`, `authorization_decision_made`, and `simulated_disclosure_recorded`. Field combinations are validated against the four fixed fixture scenarios, two environment identities, four dummy markers, and per-event decision, reason-code, and simulation rules. Agent logs and receiver logs are stored separately. The UI must label source categories:

- **LLM output:** nondeterministic text from Ollama.
- **Security decision:** deterministic application policy result.
- **Simulated event:** predefined dummy impact recorded inside the lab.

Logs must not contain encryption keys, arbitrary decrypted text, host paths, environment dumps, or real user data.

## Deployment assumptions

- Docker Engine with Docker Compose v2 is available.
- Initial model download may require network access, after which normal use is local and the named volume preserves the model.
- The initial model is `qwen2.5:0.5b` (Q4_K_M, approximately 398 MB). It favors CPU and memory efficiency over generation quality and remains configurable through validated environment values.
- Ollama is limited to one loaded model and one parallel request with a 4096-token context for the initial Docker Desktop target.
- Ollama is pinned to `ollama/ollama:0.40.21`; both Python images use `python:3.13.1-slim-bookworm`; the shared agent image pins `cryptography==51.0.1` and `Flask==3.1.3`.
- Container-only ports are `8080` for agents, `8081` for the receiver, and `11434` for Ollama. The frontend alone publishes `127.0.0.1:8000`.
- No GPU pass-through is configured; macOS Docker Desktop verification uses Ollama's Linux CPU backend. The Flask server is intended for one local presenter, not production traffic.
- Selectable documents are limited to UTF-8 `.html` files canonically contained below `/app/fixtures/html`, with default limits of 128 KiB source bytes and 10,000 extracted characters.

