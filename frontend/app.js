const API_BASE = "http://localhost:8000";

async function analyzeCode() {
  const code = document.getElementById("code-input").value.trim();
  const language = document.getElementById("language-select").value;

  if (!code) {
    alert("Please paste some code first.");
    return;
  }

  // UI: enter loading state
  setLoading(true);
  clearResults();

  try {
    const response = await fetch(`${API_BASE}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code, language }),
    });

    if (!response.ok) {
      const err = await response.json();
      throw new Error(err.detail || "Server error");
    }

    const data = await response.json();
    renderResults(data);

  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(false);
  }
}

function renderResults(data) {
  // Agent log
  const logPanel = document.getElementById("log-panel");
  const logContainer = document.getElementById("agent-log");
  logPanel.classList.remove("hidden");
  logContainer.innerHTML = "";

  data.agent_log.forEach((entry, i) => {
    const div = document.createElement("div");
    div.className = `log-entry ${i === data.agent_log.length - 1 ? "active" : ""}`;
    div.textContent = entry;
    logContainer.appendChild(div);
  });

  // Results panel
  const resultsPanel = document.getElementById("results-panel");
  resultsPanel.classList.remove("hidden");

  // Bugs
  const bugsList = document.getElementById("bugs-list");
  bugsList.innerHTML = "";

  if (!data.bugs || data.bugs.length === 0) {
    bugsList.innerHTML = `<div class="no-bugs">✅ No bugs found! Code looks clean.</div>`;
  } else {
    data.bugs.forEach(bug => {
      const card = document.createElement("div");
      const severity = (bug.severity || "high").toLowerCase();
      card.className = `bug-card ${severity}`;
      card.innerHTML = `
        <div class="bug-header">
          <span class="bug-type">${escapeHtml(bug.type || "Unknown")}</span>
          <span class="bug-line">${bug.line ? `Line ${bug.line}` : "Unknown line"}</span>
        </div>
        <div class="bug-desc">${escapeHtml(bug.description || "")}</div>
      `;
      bugsList.appendChild(card);
    });
  }

  // Explanation
  document.getElementById("explanation").textContent = data.explanation || "";

  // Fixed code
  document.getElementById("fixed-code").textContent = data.fixed_code || "";
}

function copyFixed() {
  const text = document.getElementById("fixed-code").textContent;
  navigator.clipboard.writeText(text).then(() => {
    const btn = document.querySelector(".copy-btn");
    btn.textContent = "Copied!";
    setTimeout(() => btn.textContent = "Copy", 2000);
  });
}

function setLoading(isLoading) {
  const btn = document.getElementById("analyze-btn");
  const btnText = document.getElementById("btn-text");
  const spinner = document.getElementById("btn-spinner");

  btn.disabled = isLoading;
  btnText.textContent = isLoading ? "Analyzing..." : "🔍 Analyze & Debug";
  spinner.classList.toggle("hidden", !isLoading);
}

function clearResults() {
  document.getElementById("log-panel").classList.add("hidden");
  document.getElementById("results-panel").classList.add("hidden");
  document.getElementById("agent-log").innerHTML = "";
  document.getElementById("bugs-list").innerHTML = "";
  document.getElementById("explanation").textContent = "";
  document.getElementById("fixed-code").textContent = "";
}

function showError(message) {
  const logPanel = document.getElementById("log-panel");
  logPanel.classList.remove("hidden");
  document.getElementById("agent-log").innerHTML =
    `<div class="log-entry active">❌ Error: ${escapeHtml(message)}</div>`;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.appendChild(document.createTextNode(str));
  return div.innerHTML;
}

// Allow Ctrl+Enter to submit
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "Enter") analyzeCode();
});