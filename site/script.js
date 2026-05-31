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
const buttons = [...document.querySelectorAll(".scenario-button")];

function statusPill(value) {
  const label = value ? "OK" : "FAIL";
  const className = value ? "ok" : "fail";
  return `<span class="status ${className}">${label}</span>`;
}

function renderScenario(key) {
  const scenario = scenarios[key];
  title.textContent = scenario.title;
  copy.textContent = scenario.copy;

  thread.innerHTML = scenario.thread
    .map(([label, ok, detail]) => {
      const className = ok ? "ok" : "fail";
      return `
        <div class="thread-node ${className}">
          <strong>${label}</strong>
          <span>${detail}</span>
        </div>
      `;
    })
    .join("");

  tbody.innerHTML = scenario.rows
    .map(([sample, cell, handoff, lims, bio, landedAs]) => {
      return `
        <tr>
          <td><strong>${sample}</strong></td>
          <td>${statusPill(cell)}</td>
          <td>${statusPill(handoff)}</td>
          <td>${statusPill(lims)}</td>
          <td>${statusPill(bio)}</td>
          <td>${landedAs}</td>
        </tr>
      `;
    })
    .join("");

  buttons.forEach((button) => {
    const isActive = button.dataset.scenario === key;
    button.classList.toggle("is-active", isActive);
    button.setAttribute("aria-pressed", String(isActive));
  });
}

buttons.forEach((button) => {
  button.addEventListener("click", () => renderScenario(button.dataset.scenario));
});

renderScenario("silent_drop");
