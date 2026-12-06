# Development Instructions

## Purpose and precedence

This repository contains an educational SOEN 321 security laboratory about Cryptographic Context Injection (CCI). These instructions apply to every contributor and coding agent working in the repository. Follow the current milestone request first, then this file, then the other project documentation. If requirements conflict, stop and ask for clarification rather than weakening a security boundary.

## Milestone workflow

Work incrementally. Do not implement future milestones early.

For every milestone:

1. Read `AGENTS.md`, `PROJECT.md`, `ARCHITECTURE.md`, `PLAN.md`, `PROGRESS.md`, and relevant sections of `README.md`.
2. Inspect the current implementation, tests, configuration, and working-tree status.
3. State any necessary assumptions and implement only the requested milestone.
4. Add or update tests that prove the milestone's behavior and security properties.
5. Run proportionate verification, including relevant tests and configuration validation.
6. Update `PROGRESS.md` and any documentation made inaccurate by the change.
7. Report changed files, decisions, assumptions, limitations, and verification results.
8. Stop and wait for the next milestone request.

Do not mark a milestone complete until all of its acceptance criteria pass. Preserve unrelated user changes and never hide a failure by weakening or deleting a test.

## Architectural constraints

- Use one shared Python agent codebase and one shared Ollama service.
- Run two independently configured agent instances: `vulnerable-agent` and `secure-agent`.
- Keep each agent's configuration, runtime state, and event logs independent.
- Use the same model, legitimate requests, fixtures, and agent implementation for both environments.
- Use an isolated `receiver` that records only predefined, schema-validated synthetic security events.
- The receiver is not a general-purpose proxy, webhook, or data transfer service.
- Run the complete laboratory through Docker Compose; native Ollama installation must not be required.
- Persist Ollama models in a named Docker volume.
- Mount the designated fixture directory read-only and reject document paths that escape it.
- Do not introduce databases, cloud services, external integrations, or large frameworks without an explicit requirement.
- Prefer a single lightweight web application serving a minimal HTML/CSS/JavaScript interface. Add a separate frontend service only if a later milestone demonstrates a clear need.

## Security requirements

These requirements apply even to the intentionally vulnerable environment:

- Use only synthetic documents, dummy secrets, dummy identifiers, and predefined fixtures.
- Never implement real credential access, personal-data access, data extraction, or operational exfiltration.
- Never provide arbitrary shell execution, unrestricted code execution, arbitrary URL fetching, or general outbound network access.
- The vulnerable path may produce only a labeled, predefined simulated disclosure event containing an allowlisted dummy marker.
- Preserve lab containment independently of application-level security settings.
- Do not mount the Docker socket, home directories, repository parents, or unrestricted host paths.
- Bind every host-exposed interface to `127.0.0.1`; do not expose the vulnerable agent publicly.
- Prefer internal Docker networks and expose only the minimum ports needed for local demonstration.
- Store no real secrets in fixtures, logs, images, source control, or environment defaults.
- Validate request size, document type, fixture identity, event schema, and capability arguments.
- Use safe cryptographic APIs from Python's `cryptography` package. Cryptography is for deterministic benign transformation fixtures, not for concealing operational payloads.
- Treat all external document text, decrypted text, model output, and tool arguments as untrusted data unless a policy explicitly grants narrowly scoped authority.
- Preserve provenance across parsing, decoding, decryption, summarization, and other transformations. Derived content inherits the least-trusted applicable classification.
- Enforce authorization outside the LLM and outside prompt text. Policies must be deterministic, deny by default, and independently testable.
- Never rely on prompt instructions alone as a security control.
- Clearly label model-generated summaries separately from deterministic policy decisions and simulated security events.

If a proposed change could make the laboratory operationally harmful or weaken containment, do not implement it. Document the concern and request direction.

## Simulation versus real functionality

The following must be real and testable:

- Docker Compose orchestration and service isolation.
- Local Ollama inference.
- Fixture-restricted HTML loading and parsing.
- Benign encryption and decryption.
- Agent orchestration and structured action requests.
- Provenance propagation.
- Pre-execution validation.
- Independent capability authorization.
- Structured event logging and the user interface.

The following must remain explicitly simulated:

- Unauthorized disclosure or exfiltration.
- Any unsafe tool action.
- The sensitive value, destination, and receiver event used to illustrate impact.

A simulated action must never be implemented by first performing a real unsafe action. Its output must be created from an allowlisted fixture and sent only to the isolated recorder.

## Python conventions

- Target a single supported Python version and pin it in the container image and project metadata.
- Use type hints for public functions and security-relevant data structures.
- Prefer small modules with explicit dependencies over global mutable state.
- Represent provenance, decisions, action requests, and security events with typed models or dataclasses and validated serialization.
- Use `pathlib` for paths, `secrets` for nondeterministic tokens, and timezone-aware UTC timestamps for machine events.
- Use structured logging. Do not log decrypted fixture contents except the explicitly allowlisted dummy marker required by a scenario.
- Keep LLM prompts in dedicated, reviewable files or modules; do not mix prompt strings with authorization logic.
- Use clear names such as `trusted_user_request`, `untrusted_document`, `derived_content`, and `authorization_decision`.
- Catch exceptions only when adding context or converting them to a defined boundary error. Do not use broad silent exception handling.
- Keep functions deterministic where possible, especially validators and policies.
- Format and lint consistently using the tools selected during repository initialization.

## Docker and configuration conventions

- Pin base image versions and dependency versions; do not use floating `latest` tags for the final project.
- Use one application image for both agents and select behavior through validated configuration.
- Keep vulnerable and secure profiles explicit and reviewable. Configuration may enable or disable genuine controls, but scenario code must not return a predetermined result merely from an environment name.
- Use health checks, non-root container users where practical, read-only mounts, minimal Linux capabilities, and resource limits appropriate for local development.
- Keep Ollama and the receiver off the public host interface unless a milestone requires a localhost-only debugging port.
- Do not bake model weights into the repository or application image.
- Provide sample environment configuration containing no secrets.

## Testing expectations

- Use `pytest` for unit, integration, and security-policy tests.
- Unit-test parsing, path containment, provenance propagation, validation rules, authorization decisions, event schemas, and configuration parsing.
- Add scenario tests that use identical inputs for both agents and assert decisions from evaluated policy state, not hardcoded environment labels.
- Verify that a transformed untrusted instruction remains untrusted.
- Verify that pre-execution validation denies unauthorized authority acquisition.
- Verify that independent authorization denies the synthetic action when the pre-execution control is deliberately bypassed.
- Verify that the vulnerable simulation can record only the predefined dummy event and cannot submit arbitrary payloads or destinations.
- Test malformed input, oversized input, path traversal, unsupported event types, unavailable LLM service, and timeout behavior.
- Mock the LLM in most tests; keep a clearly marked Docker integration smoke test for real local inference.
- Tests must be deterministic and must not require internet access after the model is present in the named volume.
- Run relevant tests after each change and record exact commands and results in `PROGRESS.md`.

## Documentation and commits

- Keep all six root documents mutually consistent.
- Explain security decisions and known limitations near the implementation they govern.
- Use Mermaid diagrams when architecture or trust flows change.
- Never claim equivalence to Grok internals or proof of a production vulnerability.
- Make focused commits with imperative messages when Git work is part of the milestone.
- Do not commit generated model data, runtime logs, caches, local environment files, or real secrets.

