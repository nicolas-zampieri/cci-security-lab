# Frontend Boundary

Milestone 10 keeps the interface implementation inside the shared Python package:

- `src/cci_lab/web/frontend.py` serves the localhost dashboard and coordinates the two
  fixed internal agent APIs.
- `src/cci_lab/web/agent_api.py` exposes bounded document-preview and scenario endpoints
  from both agent instances.
- `src/cci_lab/web/templates/index.html` contains the accessible dashboard structure.
- `src/cci_lab/web/static/` contains the dependency-free CSS and JavaScript renderer.

The separate `frontend` Compose service is justified because one browser request must
compare two isolated agents. It uses the same agent image and codebase with a different
command, stores no state, and has no security-policy authority. The interface exposes
only the five predefined scenarios and does not accept arbitrary fixture paths, tools,
payloads, destinations, or backend URLs.

