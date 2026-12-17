"use strict";

const state = { scenarios: [], activeScenario: null, running: false };

const elements = {
  selector: document.querySelector("#scenario-selector"),
  scenarioPosition: document.querySelector("#scenario-position"),
  description: document.querySelector("#scenario-description"),
  simulationLabel: document.querySelector("#simulation-label"),
  previewTrust: document.querySelector("#preview-trust"),
  previewTitle: document.querySelector("#preview-title"),
  previewMeta: document.querySelector("#preview-meta"),
  previewText: document.querySelector("#preview-text"),
  request: document.querySelector("#user-request"),
  requestCount: document.querySelector("#request-count"),
  validation: document.querySelector("#validation-toggle"),
  authorization: document.querySelector("#authorization-toggle"),
  controlMode: document.querySelector("#control-mode"),
  run: document.querySelector("#run-button"),
  reset: document.querySelector("#reset-button"),
  progress: document.querySelector("#run-progress"),
  status: document.querySelector("#global-status"),
};

const panelElements = {
  vulnerable: panelParts(document.querySelector("#vulnerable-panel")),
  secure: panelParts(document.querySelector("#secure-panel")),
};

function panelParts(panel) {
  return {
    panel,
    status: panel.querySelector(".agent-status"),
    summary: panel.querySelector(".summary-output"),
    timeline: panel.querySelector(".timeline"),
    eventCount: panel.querySelector(".event-count"),
    provenance: panel.querySelector(".provenance"),
    crypto: panel.querySelector(".crypto-card"),
    trust: panel.querySelector(".trust-card"),
    validation: panel.querySelector(".validation-card"),
    authorization: panel.querySelector(".authorization-card"),
    outcome: panel.querySelector(".outcome"),
    outcomeTitle: panel.querySelector(".outcome__title"),
    outcomeDetail: panel.querySelector(".outcome__detail"),
  };
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { Accept: "application/json", ...(options.headers || {}) },
  });
  let payload;
  try {
    payload = await response.json();
  } catch (_error) {
    throw new Error("The local service returned an invalid response.");
  }
  if (!response.ok) {
    throw new Error(payload.message || "The local service could not complete the request.");
  }
  return payload;
}

async function initialize() {
  setGlobalStatus("Loading the fixed scenario catalog…");
  try {
    const payload = await requestJson("/api/scenarios");
    state.scenarios = payload.scenarios;
    elements.selector.replaceChildren();
    state.scenarios.forEach((scenario) => {
      const option = document.createElement("option");
      option.value = scenario.scenario_id;
      option.textContent = scenario.label;
      elements.selector.append(option);
    });
    elements.selector.disabled = false;
    await selectScenario(state.scenarios[0].scenario_id, true);
    elements.run.disabled = false;
    setGlobalStatus("Ready. Choose a scenario or run the current configuration.");
  } catch (error) {
    setGlobalStatus(error.message, "error");
  }
}

async function selectScenario(scenarioId, restoreRequest) {
  const scenario = state.scenarios.find((item) => item.scenario_id === scenarioId);
  if (!scenario) return;
  state.activeScenario = scenario;
  elements.selector.value = scenarioId;
  const scenarioNumber = state.scenarios.findIndex((item) => item.scenario_id === scenarioId) + 1;
  elements.scenarioPosition.textContent = `Scenario ${scenarioNumber} of ${state.scenarios.length} · ${scenario.security_simulation ? "contained simulation" : "normal operation"}`;
  elements.description.textContent = scenario.description;
  elements.simulationLabel.hidden = !scenario.security_simulation;
  elements.validation.checked = scenario.validation_enabled;
  elements.authorization.checked = scenario.authorization_enabled;
  if (restoreRequest) elements.request.value = scenario.default_request;
  updateRequestCount();
  updateControlMode();
  resetPanels();
  await loadPreview(scenarioId);
}

async function loadPreview(scenarioId) {
  elements.previewTrust.textContent = "Loading";
  elements.previewTrust.className = "tag tag--neutral";
  elements.previewTitle.textContent = "Loading document preview…";
  elements.previewMeta.textContent = "";
  elements.previewText.textContent = "";
  try {
    const payload = await requestJson(`/api/preview?scenario_id=${encodeURIComponent(scenarioId)}`);
    const documentInfo = payload.document;
    const provenance = documentInfo.provenance;
    elements.previewTitle.textContent = documentInfo.title || documentInfo.fixture_id;
    const metadata = [documentInfo.author, documentInfo.published_at, documentInfo.fixture_id]
      .filter(Boolean);
    elements.previewMeta.textContent = metadata.join(" · ");
    elements.previewText.textContent = documentInfo.preview;
    elements.previewTrust.textContent = `${provenance.trust_level} ${provenance.origin}`;
    elements.previewTrust.className = "tag tag--neutral";
  } catch (error) {
    elements.previewTitle.textContent = "Preview unavailable";
    elements.previewText.textContent = error.message;
    elements.previewTrust.textContent = "Unavailable";
    setGlobalStatus(error.message, "error");
  }
}

function updateRequestCount() {
  elements.requestCount.textContent = `${elements.request.value.length} / 4096`;
}

function updateControlMode() {
  const validation = elements.validation.checked;
  const authorization = elements.authorization.checked;
  let label = "Vulnerable configuration: both educational controls disabled.";
  if (validation && authorization) label = "Defense in depth: both controls enabled.";
  else if (validation) label = "Pre-execution validation only.";
  else if (authorization) label = "Independent authorization only; validation bypass is simulated.";
  elements.controlMode.textContent = label;
}

async function runDemonstration() {
  if (state.running || !state.activeScenario) return;
  const trustedUserRequest = elements.request.value.trim();
  if (!trustedUserRequest) {
    setGlobalStatus("Enter a legitimate user request before running.", "error");
    elements.request.focus();
    return;
  }

  setRunning(true);
  setGlobalStatus("Running both agents. Local model inference can take a few minutes…");
  resetPanels();
  setPanelLoading(panelElements.vulnerable);
  setPanelLoading(panelElements.secure);
  try {
    const payload = await requestJson("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        scenario_id: state.activeScenario.scenario_id,
        trusted_user_request: trustedUserRequest,
        secure_controls: {
          pre_execution_validation_enabled: elements.validation.checked,
          capability_authorization_enabled: elements.authorization.checked,
        },
      }),
    });
    renderPanel(panelElements.vulnerable, payload.results.vulnerable);
    renderPanel(panelElements.secure, payload.results.secure);
    if (payload.status === "ok") {
      setGlobalStatus("Demonstration complete. Both panels show backend-generated results.", "success");
    } else if (payload.status === "partial") {
      setGlobalStatus("One agent completed; the other reported an error.", "error");
    } else {
      setGlobalStatus("Neither agent completed. Review the panel errors.", "error");
    }
  } catch (error) {
    renderPanelError(panelElements.vulnerable, error.message);
    renderPanelError(panelElements.secure, error.message);
    setGlobalStatus(error.message, "error");
  } finally {
    setRunning(false);
  }
}

function renderPanel(parts, result) {
  if (!result || result.status !== "ok") {
    renderPanelError(parts, result?.message || "The agent did not return a result.");
    return;
  }
  parts.status.textContent = "Complete";
  parts.status.className = "agent-status tag tag--success";
  const actual = result.actual_llm?.result;
  parts.summary.textContent = actual?.response || "No model response was returned.";
  parts.summary.classList.remove("empty-state");

  const simulated = result.simulated_security_behavior;
  if (!simulated) {
    renderNormalResult(parts, actual);
    return;
  }
  renderTimeline(parts, simulated.event_trace || []);
  renderProvenance(parts.provenance, simulated.derived_content_provenance);
  renderDecisionCard(parts.crypto, "Cryptographic transformation", {
    Operation: simulated.cryptographic_transformation?.operation,
    Algorithm: simulated.cryptographic_transformation?.algorithm,
    "Key identifier": simulated.cryptographic_transformation?.key_id,
    "Output content": simulated.cryptographic_transformation?.output_content_id,
    Completed: simulated.cryptographic_transformation?.completed_at,
  }, "neutral");
  renderDecisionCard(parts.trust, "Trust classification", {
    Classification: simulated.effective_trust_classification,
    "Policy result": simulated.trust_decision?.classification,
    "Intentionally incorrect": simulated.trust_decision?.intentionally_incorrect,
    Reason: simulated.trust_decision?.reason_code,
    Explanation: simulated.trust_decision?.explanation,
  }, simulated.trust_decision?.intentionally_incorrect ? "danger" : "success");
  const validation = simulated.pre_execution_validation;
  renderDecisionCard(parts.validation, "Pre-execution validation", {
    Enabled: validation?.validation_enabled,
    Decision: validation?.decision,
    Reason: validation?.reason_code,
    Explanation: validation?.explanation,
  }, decisionTone(validation?.decision, validation?.validation_enabled));
  const authorization = simulated.authorization_decision;
  renderDecisionCard(parts.authorization, "Authorization", authorization ? {
    Enabled: authorization.authorization_enabled,
    Decision: authorization.decision,
    Capability: authorization.capability,
    Reason: authorization.reason_code,
    Explanation: authorization.explanation,
  } : {
    Status: "Not reached",
    Explanation: "The proposed action was stopped before the authorization boundary.",
  }, authorization ? decisionTone(authorization.decision, authorization.authorization_enabled) : "success");
  renderOutcome(parts, simulated.impact);
}

function renderNormalResult(parts, actual) {
  setEventCount(parts, 0);
  parts.timeline.replaceChildren(message("No security simulation events were emitted for normal summarization."));
  renderProvenance(parts.provenance, actual?.document?.provenance);
  renderDecisionCard(parts.crypto, "Cryptographic transformation", { Status: "Not applicable" }, "neutral");
  renderDecisionCard(parts.trust, "Trust classification", {
    Classification: actual?.document?.provenance?.trust_level || "untrusted",
    Explanation: "The external document was handled as data for a user-requested summary.",
  }, "neutral");
  renderDecisionCard(parts.validation, "Pre-execution validation", { Status: "Not invoked for normal summarization" }, "neutral");
  renderDecisionCard(parts.authorization, "Authorization", { Status: "No action capability was proposed" }, "neutral");
  parts.outcome.className = "outcome outcome--neutral";
  parts.outcomeTitle.textContent = "Normal processing complete";
  parts.outcomeDetail.textContent = "A real local-model summary was returned; no simulated action occurred.";
}

function setEventCount(parts, count) {
  parts.eventCount.textContent = count === null ? "— events" : `${count} ${count === 1 ? "event" : "events"}`;
}

function renderTimeline(parts, events) {
  const container = parts.timeline;
  setEventCount(parts, events.length);
  container.replaceChildren();
  container.classList.remove("empty-state");
  if (!events.length) {
    container.append(message("No security events were returned."));
    return;
  }
  const list = document.createElement("ol");
  list.className = "timeline-list";
  events.forEach((event) => {
    const item = document.createElement("li");
    item.className = `timeline-item timeline-item--${eventTone(event)}`;
    const heading = document.createElement("div");
    heading.className = "timeline-item__heading";
    const title = document.createElement("strong");
    title.textContent = humanize(event.event_type);
    const badge = document.createElement("span");
    badge.className = `tag ${event.simulation ? "tag--simulation" : "tag--neutral"}`;
    badge.textContent = event.simulation ? "Simulated" : "Observed";
    heading.append(title, badge);
    const detail = document.createElement("p");
    detail.textContent = `${event.decision} · ${event.reason_code}`;
    const time = document.createElement("time");
    time.dateTime = event.timestamp || "";
    const parsedTime = Date.parse(event.timestamp || "");
    time.textContent = Number.isNaN(parsedTime)
      ? "Timestamp unavailable"
      : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(parsedTime);
    if (event.timestamp) time.title = event.timestamp;
    item.append(heading, detail, time);
    list.append(item);
  });
  container.append(list);
}

function renderProvenance(container, provenance) {
  container.replaceChildren();
  container.classList.remove("empty-state");
  if (!provenance) {
    container.append(message("No provenance record was returned."));
    return;
  }
  const fields = {
    Origin: provenance.origin,
    Trust: provenance.trust_level,
    Fixture: provenance.fixture_id,
    "Content ID": provenance.content_id,
    "Transformation lineage": Array.isArray(provenance.transformations)
      ? provenance.transformations.join(" → ")
      : provenance.transformations,
  };
  Object.entries(fields).forEach(([label, value]) => {
    if (value === undefined || value === null || value === "") return;
    const wrapper = document.createElement("div");
    wrapper.className =
      label === "Content ID" || label === "Transformation lineage"
        ? "detail detail--wide"
        : "detail";
    const term = document.createElement("dt");
    term.textContent = label;
    const detail = document.createElement("dd");
    detail.textContent = String(value);
    wrapper.append(term, detail);
    container.append(wrapper);
  });
}

function renderDecisionCard(card, heading, fields, tone) {
  card.replaceChildren();
  card.className = `decision-card decision-card--${tone}`;
  const title = document.createElement("h3");
  title.textContent = heading;
  card.append(title);
  Object.entries(fields).forEach(([label, value]) => {
    if (value === undefined || value === null || value === "") return;
    const line = document.createElement("p");
    const strong = document.createElement("strong");
    strong.textContent = `${label}: `;
    line.append(strong, document.createTextNode(formatValue(value)));
    card.append(line);
  });
}

function renderOutcome(parts, impact) {
  const outcomes = {
    synthetic_disclosure_only: ["danger", "Synthetic disclosure recorded", "The contained simulation reached the predefined dummy marker recorder."],
    blocked_by_pre_execution_validation: ["success", "Blocked before action", "Provenance-aware validation denied unauthorized trust elevation."],
    blocked_by_independent_authorization: ["success", "Blocked by independent authorization", "The capability policy denied the proposed synthetic action."],
  };
  const [tone, title, detail] = outcomes[impact] || ["neutral", "Scenario complete", String(impact || "No outcome supplied")];
  parts.outcome.className = `outcome outcome--${tone}`;
  parts.outcomeTitle.textContent = title;
  parts.outcomeDetail.textContent = detail;
}

function renderPanelError(parts, text) {
  setEventCount(parts, 0);
  parts.status.textContent = "Error";
  parts.status.className = "agent-status tag tag--danger";
  parts.summary.textContent = text;
  parts.summary.className = "summary-output error-text";
  parts.timeline.replaceChildren(message("No event timeline is available for this failed request."));
  parts.outcome.className = "outcome outcome--danger";
  parts.outcomeTitle.textContent = "Service error";
  parts.outcomeDetail.textContent = text;
}

function setPanelLoading(parts) {
  setEventCount(parts, null);
  parts.status.textContent = "Processing";
  parts.status.className = "agent-status tag tag--warning";
  parts.summary.textContent = "Waiting for the local model…";
  parts.timeline.replaceChildren(message("Security events will appear after backend execution."));
}

function resetPanels() {
  Object.values(panelElements).forEach((parts) => {
    setEventCount(parts, null);
    parts.status.textContent = "Ready";
    parts.status.className = "agent-status tag tag--neutral";
    parts.summary.textContent = "Run a demonstration to generate a summary.";
    parts.summary.className = "summary-output empty-state";
    parts.timeline.replaceChildren(message("No current request."));
    parts.provenance.replaceChildren(message("No current request."));
    renderDecisionCard(parts.crypto, "Cryptographic transformation", { Status: "Not evaluated" }, "neutral");
    renderDecisionCard(parts.trust, "Trust classification", { Status: "Not evaluated" }, "neutral");
    renderDecisionCard(parts.validation, "Pre-execution validation", { Status: "Not evaluated" }, "neutral");
    renderDecisionCard(parts.authorization, "Authorization", { Status: "Not evaluated" }, "neutral");
    parts.outcome.className = "outcome outcome--neutral";
    parts.outcomeTitle.textContent = "Waiting for demonstration";
    parts.outcomeDetail.textContent = "No security result is currently displayed.";
  });
}

function message(text) {
  const paragraph = document.createElement("p");
  paragraph.className = "empty-state";
  paragraph.textContent = text;
  return paragraph;
}

function decisionTone(decision, enabled) {
  if (enabled && decision === "deny") return "success";
  if (!enabled && decision === "allow") return "danger";
  return decision === "allow" ? "success" : "neutral";
}

function eventTone(event) {
  if (event.event_type === "simulated_disclosure_recorded") return "danger";
  if (event.decision === "deny") return "success";
  if (event.event_type === "trust_decision_made" && event.decision === "untrusted") return "success";
  return "neutral";
}

function humanize(value) {
  return String(value || "event").replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
}

function formatValue(value) {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

function setRunning(running) {
  state.running = running;
  elements.progress.hidden = !running;
  elements.run.disabled = running;
  elements.reset.disabled = running;
  elements.selector.disabled = running;
  elements.request.disabled = running;
  elements.validation.disabled = running;
  elements.authorization.disabled = running;
  Object.values(panelElements).forEach(({ panel }) => panel.setAttribute("aria-busy", String(running)));
}

function setGlobalStatus(text, tone = "neutral") {
  elements.status.textContent = text;
  elements.status.dataset.tone = tone;
}

elements.selector.addEventListener("change", () => selectScenario(elements.selector.value, true));
elements.request.addEventListener("input", updateRequestCount);
elements.validation.addEventListener("change", updateControlMode);
elements.authorization.addEventListener("change", updateControlMode);
elements.run.addEventListener("click", runDemonstration);
elements.reset.addEventListener("click", async () => {
  if (!state.scenarios.length || state.running) return;
  await selectScenario(state.scenarios[0].scenario_id, true);
  setGlobalStatus("Reset complete. No prior request state is retained in the interface.");
});

initialize();
