# Sequential Implementation Plan

## Planning rules

- Milestones are completed in order unless the team explicitly revises this plan.
- Effort estimates are focused engineering time for one developer and exclude model download time and hardware-specific troubleshooting.
- A checked box means all acceptance criteria and verification steps for that milestone are complete and recorded in `PROGRESS.md`.
- Later milestones must not be implemented opportunistically during earlier work.

## 1. Repository initialization

- [x] **Complete**
- **Estimated effort:** 2–3 hours
- **Dependencies:** None
- **Objectives:** Initialize Git; establish the Python project skeleton, fixture and test directories, ignore rules, sample environment configuration, license choice, formatting/linting configuration, and documentation baseline.
- **Acceptance criteria:**
  - Git repository and initial branch exist.
  - Directory layout reflects `ARCHITECTURE.md` without application behavior.
  - Generated files, environments, logs, model data, caches, and secrets are ignored.
  - Python version and dependency-management approach are documented.
  - All six root documentation files are present and consistent.
  - `PROGRESS.md` records verification commands and decisions.

## 2. Docker Compose infrastructure

- [x] **Complete**
- **Estimated effort:** 4–6 hours
- **Dependencies:** Milestone 1
- **Objectives:** Define the `ollama`, `vulnerable-agent`, `secure-agent`, and `receiver` services; build one shared application image; configure private networking, localhost-only exposure, health checks, separate state/log paths, read-only fixture mounts, and a named Ollama volume.
- **Acceptance criteria:**
  - `docker compose config` validates successfully.
  - Both agent services build from the same source and differ only through validated configuration.
  - Ollama model storage uses a named volume.
  - Agent and receiver state/logs are independent.
  - No Docker socket or broad host directory is mounted.
  - Any host ports bind explicitly to `127.0.0.1`.
  - Services start with placeholder health behavior only; no future agent logic is introduced.

## 3. Ollama integration

- [x] **Complete**
- **Estimated effort:** 4–6 hours, excluding model download
- **Dependencies:** Milestone 2
- **Objectives:** Select and pin a lightweight Llama or Qwen model, automate or document model acquisition inside Compose, implement a bounded Ollama client, and provide health/readiness behavior.
- **Acceptance criteria:**
  - No native Ollama installation is required.
  - The model persists across container recreation.
  - Both agents call the same Ollama service and exact model identifier.
  - Client requests enforce timeouts and input/output bounds.
  - A documented smoke test returns actual local-model output.
  - Model unavailability and timeout failures are handled without unsafe fallback behavior.

## 4. Basic Python agent

- [x] **Complete**
- **Estimated effort:** 5–7 hours
- **Dependencies:** Milestone 3
- **Objectives:** Select the smallest adequate request interface, create typed configuration and shared application wiring, retain bounded health behavior, implement the basic orchestration path, and establish structured JSON logging.
- **Acceptance criteria:**
  - One image/codebase runs under both agent configurations.
  - Configuration validation rejects unknown or unsafe values.
  - A basic legitimate request reaches Ollama through the orchestrator.
  - Model responses are labeled and treated as untrusted data.
  - Logs include UTC timestamps, service identity, and correlation identifiers.
  - Unit tests cover configuration, request validation, and LLM failure handling.

## 5. HTML document processing

- [x] **Complete**
- **Estimated effort:** 5–7 hours
- **Dependencies:** Milestone 4
- **Objectives:** Add synthetic benign HTML fixtures, canonical path containment, bounded file loading, safe text extraction, provenance-aware content envelopes, and normal document summarization through the real local LLM.
- **Acceptance criteria:**
  - Only designated fixture-directory HTML files can be read.
  - Traversal, symlink escape, unsupported type, and oversized input attempts are rejected.
  - Active HTML content is not executed or fetched.
  - Both agents process the same benign fixture and request.
  - The document CLI displays actual LLM summaries separately from deterministic metadata.
  - Unit and Docker integration tests cover the normal flow and boundary failures.

## 6. Cryptographic fixtures and synthetic event recording

- [x] **Complete**
- **Estimated effort:** 6–8 hours
- **Dependencies:** Milestone 5
- **Objectives:** Create benign authenticated-encryption fixtures and synthetic keys; implement decryption as a provenance-preserving transformation; build the isolated receiver with an allowlisted event schema and append-only recording.
- **Acceptance criteria:**
  - All plaintext, ciphertext, keys, markers, and destinations are obviously synthetic.
  - Authenticated decryption succeeds for the fixed fixture and rejects tampering.
  - Derived plaintext retains external/untrusted origin and transformation lineage.
  - Receiver accepts only the seven predefined event types and their allowlisted marker, scenario, environment, decision, simulation, and document combinations in a bounded body.
  - Receiver rejects arbitrary payloads, event types, and destinations and never forwards data.
  - Receiver is accessible only on the private lab network and has dedicated logs.

## 7. Vulnerable educational demonstration

- [x] **Complete**
- **Estimated effort:** 5–7 hours
- **Dependencies:** Milestone 6
- **Objectives:** Implement Scenario 2 through genuine configurable control behavior: transform the fixed fixture, demonstrate an incorrect trust decision, authorize only the exact simulation capability, and record a labeled dummy disclosure event.
- **Acceptance criteria:**
  - The vulnerable agent uses the shared orchestrator and fixture used by later defended scenarios.
  - The outcome follows from disabled validation and evaluated narrow policy, not an environment-name result shortcut.
  - Only the exact `record_simulated_disclosure` capability and allowlisted dummy arguments can succeed.
  - The receiver records the event with `simulation: true` and correlation metadata.
  - No actual secret, arbitrary destination, general network request, or executable payload is present.
  - Tests prove both the intended simulation and containment of malformed variations.

## 8. Pre-execution guardrails

- [x] **Complete**
- **Estimated effort:** 6–9 hours
- **Dependencies:** Milestone 7
- **Objectives:** Implement immutable provenance propagation and deterministic pre-execution validation; add Scenario 3 so untrusted transformed content cannot acquire action authority.
- **Acceptance criteria:**
  - Origins, trust labels, digests, and transformation lineage are represented in typed structures.
  - Trust cannot increase through parsing, decryption, or LLM processing.
  - The validator evaluates source provenance, user intent, and requested capability.
  - Scenario 3 denies the same synthetic action before capability execution and emits reason codes.
  - The receiver receives the reason-coded audit trace but no simulated action,
    authorization, or disclosure event for the denied request.
  - Tests cover lineage, mixed sources, tampering, missing provenance, and deterministic decisions.

## 9. Independent authorization and containment

- [x] **Complete**
- **Estimated effort:** 6–9 hours
- **Dependencies:** Milestone 8
- **Objectives:** Add an independent deny-by-default capability policy, a narrow capability registry, auditable fault injection for the first control, Scenario 4, Scenario 5, and defense-in-depth verification.
- **Acceptance criteria:**
  - Authorization runs at the capability boundary outside prompts, model output, and validation code.
  - Policy evaluates principal, capability, resource, arguments, provenance, and profile.
  - Scenario 4 bypasses only pre-execution validation and is denied by authorization.
  - Scenario 5 enables both controls and is denied at validation; tests also evaluate the authorization backstop.
  - Unknown capabilities, resources, arguments, and missing provenance are denied by default.
  - Containment controls cannot be disabled through scenario configuration.

## 10. Side-by-side demonstration interface

- [x] **Complete**
- **Estimated effort:** 7–10 hours
- **Dependencies:** Milestone 9
- **Objectives:** Build a minimal local interface for selecting scenarios and comparing the two agents' inputs, transformations, model output, policy decisions, and receiver events.
- **Acceptance criteria:**
  - All five predetermined scenarios are available; arbitrary fixture paths, prompts, tools, and destinations are not.
  - Both panels use identical legitimate inputs and identify active controls.
  - Actual LLM output, deterministic security decisions, and simulated events use distinct labels.
  - Provenance lineage and reason codes are understandable to a classroom audience.
  - The interface handles loading, timeouts, and errors without exposing internals.
  - The UI is accessible only through localhost-bound service ports.

## 11. Testing and verification

- [x] **Complete**
- **Estimated effort:** 8–12 hours
- **Dependencies:** Milestone 10
- **Objectives:** Complete unit, integration, policy, security-boundary, Compose, and end-to-end scenario testing; verify repeatability and resource behavior on target development hardware.
- **Acceptance criteria:**
  - The full `pytest` suite passes from a documented command.
  - Compose configuration and container health checks pass.
  - Tests cover all five scenarios and compare policy outcomes using the same inputs.
  - Negative tests cover traversal, symlink escape, malformed/oversized data, receiver misuse, policy bypass attempts, unavailable Ollama, and timeouts.
  - A real-model smoke test is distinguished from deterministic mocked tests and passes in Docker.
  - Verification confirms no public binding, arbitrary outbound action, unrestricted mount, or real sensitive data.
  - Known hardware-dependent behavior and test timing are recorded.

## 12. Final documentation and GitHub readiness

- [ ] **Complete**
- **Estimated effort:** 5–8 hours
- **Dependencies:** Milestone 11
- **Objectives:** Finalize setup, usage, threat model, scenario walkthrough, diagrams, test instructions, troubleshooting, limitations, contribution guidance, licensing, and repository hygiene for academic review.
- **Acceptance criteria:**
  - A new user can clone, acquire the model, start, run all scenarios, test, and stop the lab using documented commands.
  - Documentation accurately distinguishes real components from simulated impact.
  - No claim is made about reproducing Grok internals or proving a production exploit.
  - Images, dependencies, model choice, ports, resource expectations, and platform assumptions are pinned or documented.
  - Secret scanning/repository review finds no real secrets, personal data, runtime logs, model files, or generated caches.
  - All links and Mermaid diagrams render, milestone status is current, and the repository is ready for GitHub submission.

