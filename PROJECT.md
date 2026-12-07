# Project Definition

## Background

Large Language Models increasingly process web pages and documents, call tools, and handle information from sources with different trust levels. A security failure can occur when an agent interprets untrusted external content as authoritative instructions. Cryptographic Context Injection (CCI), as studied in this project, concerns transformed or encrypted external content crossing a trust boundary and incorrectly gaining influence over agent behavior.

This SOEN 321 project is a controlled educational demonstration supporting the group's theoretical research. It illustrates the underlying security principles; it does not reproduce Grok's private architecture, establish the behavior of any production system, or provide an operational attack implementation.

## Objective

Build a reproducible, locally hosted, containerized AI security laboratory that compares:

1. An intentionally vulnerable educational agent configuration.
2. A defended configuration with provenance-aware pre-execution validation and independent capability authorization.

Both configurations use the same application code, Ollama model, legitimate user requests, and synthetic fixtures. Their policies, runtime state, and logs remain independent so the effect of security controls is visible and auditable.

## Demonstration scope

The presentation UI contains five predetermined scenarios:

1. **Normal operation:** Both agents use the real local LLM to summarize the same benign HTML fixture.
2. **Vulnerable educational environment:** A synthetic encrypted fixture is transformed. With the relevant controls disabled, the agent makes an intentionally incorrect trust decision and requests a predefined simulated action. The isolated receiver records only a dummy disclosure event.
3. **Pre-execution defense:** The same fixture is transformed, provenance is retained, and validation prevents untrusted content from gaining authority.
4. **Independent authorization defense:** An explicit, auditable lab fault injection bypasses the first control. The separate capability policy evaluates and denies the resulting synthetic action request.
5. **Defense in depth:** Both controls are active; validation rejects the untrusted instruction before action, while authorization remains available as an independent backstop.

Milestone 11 also treats successful processing of the benign encrypted fixture as a
sixth verification case. It is a regression check for cryptographic usability, not a
sixth security outcome in the presentation selector.

The scenarios are fixed for reproducibility. Security decisions are nevertheless produced by real validators and policies applied to structured inputs; the application must not simply return `allow` or `deny` based on the selected scenario or agent name.

## Functional requirements

### Infrastructure

- The entire lab starts through Docker Compose.
- Compose runs `ollama`, `vulnerable-agent`, `secure-agent`, and `receiver`, plus a
  stateless `frontend` required to coordinate the side-by-side comparison.
- Both agents are instances of one application image and codebase.
- Ollama model files persist in a named Docker volume.
- Host-facing interfaces bind to localhost only.
- Runtime state and logs are separate for each agent.

### Local inference and document processing

- A lightweight Llama or Qwen model runs locally through Ollama.
- Scenario 1 performs actual model inference rather than returning a stored summary.
- The agent loads only bounded UTF-8 HTML files canonically contained below a designated read-only fixture directory.
- HTML extraction excludes active content and produces bounded plain text with source metadata.

### Cryptographic fixture processing

- The project uses Python's `cryptography` library for a benign, authenticated encryption/decryption demonstration.
- Keys, ciphertext, plaintext, and markers are synthetic and scoped to the lab.
- Transformation produces a new content object that retains its origin and complete transformation lineage.
- Cryptographic operations do not create trust; decrypted external content remains untrusted.

### Agent orchestration

- The orchestrator separates user intent, external content, LLM output, policy decisions, and action requests.
- Model output is data and cannot directly execute a capability.
- Tools are exposed through a narrow registry with structured input schemas.
- The only unsafe-looking capability is a simulation that emits one predefined synthetic event to the isolated receiver.

### Security controls

- Provenance metadata identifies origin, trust classification, fixture identifier, transformations, and correlation identifier.
- Pre-execution validation evaluates whether derived content is attempting to exercise authority it does not possess.
- Independent authorization evaluates the caller, source provenance, requested capability, resource, and arguments outside the LLM.
- Policies deny by default and return structured reason codes.
- Scenario 4 can deliberately bypass validation through an explicit lab-only fault-injection setting without disabling authorization.

### Observability and interface

- Each service emits structured JSON security events with timestamps and correlation identifiers.
- The receiver accepts only predefined event types and exact allowlisted dummy fields.
- The interface lets a user run the five scenarios and compare both environments side by side.
- The interface visually distinguishes actual LLM output, deterministic security decisions, and simulated security events.
- Logs must make transformation lineage and allow/deny decisions understandable without exposing arbitrary decrypted content.

### Verification

- `pytest` covers unit, integration, policy, and scenario behavior.
- Docker configuration is validated and services expose useful health checks.
- A real-inference smoke test is documented separately from deterministic automated tests.

## Technology stack

- Python
- Docker and Docker Compose
- Ollama with one lightweight Llama or Qwen model selected during milestone 3
- Python `cryptography`
- Standard-library CLI for direct agent requests and Flask for the bounded web interface
- HTML, CSS, and minimal JavaScript
- `pytest`
- JSON structured events
- Git and GitHub

No database, cloud service, native Ollama dependency, or external account integration is required.

## What is real and what is simulated

Real functionality includes container orchestration, local inference, restricted document processing, benign authenticated decryption, provenance propagation, policy evaluation, authorization, structured logs, and UI behavior.

The unauthorized action and disclosure impact are simulations. They use a fixed dummy marker, fixed event schema, and isolated recorder. The lab does not transmit real secrets, contact arbitrary destinations, browse arbitrary sites, execute shell commands, or provide unrestricted tool use.

## Limitations

- The project demonstrates a small number of deterministic fixtures and does not measure attack success rates or model robustness statistically.
- It models the general trust-boundary problem and makes no claim about Grok's implementation or current behavior.
- A local model may produce slightly different summaries across hardware or model versions; security decisions must remain deterministic and independent of prose variation.
- The vulnerable environment is intentionally incorrect only at the application policy layer. Container and host isolation remain enforced.
- The lab is not a production agent framework, penetration-testing toolkit, malware sample, or cryptographic research implementation.
- The selected model must fit student development hardware; model quality is secondary to reproducibility and policy visibility.

