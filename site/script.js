const scenarios = {
  silent_drop: {
    title: "Localized to hand-off",
    copy:
      "Sample S003 completed the cell run but never produced a matching LIMS hand-off event.",
    thread: [
      ["Cell", true, "Robot run completed"],
      ["Hand-off", false, "No transfer event"],
      ["LIMS", false, "No accepted record"],
      ["Bioinformatics", false, "Missing downstream input"],
    ],
    rows: [
      ["S001", true, true, true, true, "S001"],
      ["S002", true, true, true, true, "S002"],
      ["S003", true, false, false, false, "-"],
    ],
  },
  wrong_id: {
    title: "Sample identity broke at hand-off",
    copy:
      "Sample S002 ran successfully, but the hand-off landed under S020 before downstream analysis.",
    thread: [
      ["Cell", true, "Robot run completed"],
      ["Hand-off", false, "ID remapped"],
      ["LIMS", false, "Accepted wrong key"],
      ["Bioinformatics", false, "Orphaned input"],
    ],
    rows: [
      ["S001", true, true, true, true, "S001"],
      ["S002", true, true, false, false, "S020"],
      ["S003", true, true, true, true, "S003"],
    ],
  },
  lims_reject: {
    title: "Localized to LIMS",
    copy:
      "The robot and hand-off completed, but LIMS rejected the incoming record for S001.",
    thread: [
      ["Cell", true, "Robot run completed"],
      ["Hand-off", true, "Transfer event sent"],
      ["LIMS", false, "Record rejected"],
      ["Bioinformatics", false, "No valid input"],
    ],
    rows: [
      ["S001", true, true, false, false, "S001"],
      ["S002", true, true, true, true, "S002"],
      ["S003", true, true, true, true, "S003"],
    ],
  },
  clean: {
    title: "No break detected",
    copy:
      "Each sample kept the same identity from robot execution through downstream bioinformatics.",
    thread: [
      ["Cell", true, "Robot run completed"],
      ["Hand-off", true, "Transfer confirmed"],
      ["LIMS", true, "Record accepted"],
      ["Bioinformatics", true, "Input complete"],
    ],
    rows: [
      ["S001", true, true, true, true, "S001"],
      ["S002", true, true, true, true, "S002"],
      ["S003", true, true, true, true, "S003"],
    ],
  },
};

const title = document.querySelector("#finding-title");
const copy = document.querySelector("#finding-copy");
const thread = document.querySelector("#sample-thread");
const tbody = document.querySelector("#trace-body");
const demoStatus = document.querySelector("#demo-status");
const apiHealth = document.querySelector("#api-health");
const apiHealthCopy = document.querySelector("#api-health-copy");
const findingList = document.querySelector("#finding-list");
const artifactOutput = document.querySelector("#artifact-output");
const buttons = [...document.querySelectorAll(".scenario-button")];
const artifactTabs = [...document.querySelectorAll(".artifact-tab")];
const siteHeader = document.querySelector(".site-header");

let currentArtifacts = {
  protocol: "Run a live scenario to view generated protocol output.",
  report_markdown: "Run a live scenario to view generated report output.",
};
let activeArtifact = "protocol";

const liveTitles = {
  silent_drop: "Localized to hand-off",
  wrong_id: "Sample identity broke at hand-off",
  lims_reject: "Localized to LIMS",
  clean: "No break detected",
};

function statusPill(value) {
  const label = value ? "OK" : "FAIL";
  const className = value ? "ok" : "fail";
  const pill = document.createElement("span");
  pill.className = `status ${className}`;
  pill.textContent = label;
  return pill;
}

function setDemoStatus(message) {
  if (demoStatus) {
    demoStatus.textContent = message;
  }
}

function setApiHealth(state, message) {
  if (!apiHealth || !apiHealthCopy) {
    return;
  }

  apiHealth.dataset.state = state;
  apiHealthCopy.textContent = message;
}

async function checkApiHealth() {
  try {
    const response = await fetch("/api/health", { headers: { accept: "application/json" } });
    if (!response.ok) {
      throw new Error(`Health check returned ${response.status}`);
    }
    const health = await response.json();
    setApiHealth("live", `${health.service} ${health.version} responding`);
  } catch (_error) {
    setApiHealth("offline", "Offline fallback ready");
  }
}

function renderScenarioView(scenario) {
  title.textContent = scenario.title;
  copy.textContent = scenario.copy;

  const threadNodes = scenario.thread.map(([label, ok, detail]) => {
    const node = document.createElement("div");
    node.className = `thread-node ${ok ? "ok" : "fail"}`;

    const strong = document.createElement("strong");
    strong.textContent = label;
    const span = document.createElement("span");
    span.textContent = detail;

    node.append(strong, span);
    return node;
  });
  thread.replaceChildren(...threadNodes);

  const rows = scenario.rows.map(([sample, cell, handoff, lims, bio, landedAs]) => {
    const row = document.createElement("tr");
    const sampleCell = document.createElement("td");
    const sampleStrong = document.createElement("strong");
    sampleStrong.textContent = sample;
    sampleCell.append(sampleStrong);

    const cellStatus = document.createElement("td");
    cellStatus.append(statusPill(cell));
    const handoffStatus = document.createElement("td");
    handoffStatus.append(statusPill(handoff));
    const limsStatus = document.createElement("td");
    limsStatus.append(statusPill(lims));
    const bioStatus = document.createElement("td");
    bioStatus.append(statusPill(bio));
    const landedAsCell = document.createElement("td");
    landedAsCell.textContent = landedAs;

    row.append(sampleCell, cellStatus, handoffStatus, limsStatus, bioStatus, landedAsCell);
    return row;
  });
  tbody.replaceChildren(...rows);
  renderFindings(scenario.findings || []);
  currentArtifacts = {
    protocol: scenario.artifacts?.protocol || "No protocol artifact returned.",
    report_markdown: scenario.artifacts?.report_markdown || "No report artifact returned.",
  };
  renderArtifact(activeArtifact);
}

function updateActiveButton(key) {
  buttons.forEach((button) => {
    const isActive = button.dataset.scenario === key;
    button.classList.toggle("is-active", isActive);
    button.setAttribute("aria-pressed", String(isActive));
  });
}

function renderFindings(findings) {
  if (!findingList) {
    return;
  }

  const items = findings.length
    ? findings.map((finding) => {
        const item = document.createElement("li");
        const code = document.createElement("strong");
        code.textContent = finding.code || "FINDING";
        const message = document.createElement("span");
        message.textContent = finding.message || "Diagnostic finding returned by the API.";
        item.append(code, message);
        return item;
      })
    : [document.createElement("li")];

  if (!findings.length) {
    const code = document.createElement("strong");
    code.textContent = "NO_BREAK_DETECTED";
    const message = document.createElement("span");
    message.textContent = "The live run reconciled cleanly.";
    items[0].append(code, message);
  }

  findingList.replaceChildren(...items);
}

function renderArtifact(key) {
  activeArtifact = key;
  artifactTabs.forEach((tab) => {
    const isActive = tab.dataset.artifact === key;
    tab.classList.toggle("is-active", isActive);
    tab.setAttribute("aria-pressed", String(isActive));
  });

  if (artifactOutput) {
    artifactOutput.textContent = currentArtifacts[key] || "No artifact returned.";
  }
}

async function fetchLiveScenario(key) {
  const response = await fetch("/api/demo", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ scenario: key }),
  });

  if (!response.ok) {
    throw new Error(`Demo API returned ${response.status}`);
  }

  return response.json();
}

function buildThreadFromSamples(samples) {
  const allOk = (field) => samples.every((sample) => sample[field]);

  return [
    ["Cell", allOk("cell_ok"), allOk("cell_ok") ? "Robot runs completed" : "Robot run missing"],
    [
      "Hand-off",
      allOk("handoff_ok"),
      allOk("handoff_ok") ? "Transfer events confirmed" : "Transfer event missing or remapped",
    ],
    ["LIMS", allOk("lims_ok"), allOk("lims_ok") ? "Records accepted" : "Record missing or rejected"],
    [
      "Bioinformatics",
      allOk("bioinformatics_ok"),
      allOk("bioinformatics_ok") ? "Inputs complete" : "Downstream input missing",
    ],
  ];
}

function liveScenarioToViewModel(data) {
  return {
    title: liveTitles[data.scenario] || data.summary,
    copy: data.summary,
    thread: buildThreadFromSamples(data.samples),
    rows: data.samples.map((sample) => [
      sample.sample_id,
      sample.cell_ok,
      sample.handoff_ok,
      sample.lims_ok,
      sample.bioinformatics_ok,
      sample.landed_as || "-",
    ]),
    findings: data.findings || [],
    artifacts: data.artifacts || {},
  };
}

async function renderScenario(key) {
  setDemoStatus("Running live diagnostic...");
  try {
    const liveData = await fetchLiveScenario(key);
    renderScenarioView(liveScenarioToViewModel(liveData));
    setDemoStatus("Live diagnostic complete");
  } catch (_error) {
    renderScenarioView(scenarios[key]);
    setDemoStatus("Using offline demo data");
  }

  updateActiveButton(key);
}

buttons.forEach((button) => {
  button.addEventListener("click", () => renderScenario(button.dataset.scenario));
});

artifactTabs.forEach((button) => {
  button.addEventListener("click", () => renderArtifact(button.dataset.artifact));
});

function syncHeaderFrame() {
  if (siteHeader) {
    siteHeader.classList.toggle("is-scrolled", window.scrollY > 8);
  }
}

window.addEventListener("scroll", syncHeaderFrame, { passive: true });
syncHeaderFrame();

checkApiHealth();
renderScenario("silent_drop");
