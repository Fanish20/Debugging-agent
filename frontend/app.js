const WS_URL  = "ws://localhost:8000/ws/analyze";

// Progress increments per agent completion (out of 100)
const AGENT_PROGRESS = { planner: 20, analyzer: 50, fixer: 75, verifier: 100 };
let activeSocket = null;

// ─────────────────────────────────────────────────────────────
// Entry point
// ─────────────────────────────────────────────────────────────

function startAnalysis() {
  const code = document.getElementById("code-input").value.trim();
  const language = document.getElementById("language-select").value;

  if (!code) { alert("Paste some code first."); return; }

  if (activeSocket) { activeSocket.close(); }

  resetUI();
  setLoading(true);
  setStatus("running", "Analyzing...");
  document.getElementById("pipeline-panel").classList.remove("hidden");

  const ws = new WebSocket(WS_URL);
  activeSocket = ws;

  ws.onopen = () => {
    ws.send(JSON.stringify({ code, language }));
  };

  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    handleMessage(msg);
  };

  ws.onerror = () => {
    setStatus("error", "Connection error");
    setLoading(false);
    appendError("Could not connect to backend. Is the server running?");
  };

  ws.onclose = () => {
    activeSocket = null;
    setLoading(false);
  };
}

// ─────────────────────────────────────────────────────────────
// Message router
// ─────────────────────────────────────────────────────────────

function handleMessage(msg) {
  switch (msg.type) {

    case "agent_start":
      activateStep(msg.agent, msg.label);
      break;

    case "token":
      appendToken(msg.agent, msg.token);
      break;

    case "log":
      appendLog(msg.agent, msg.content);
      break;

    case "agent_done":
      completeStep(msg.agent, msg.summary);
      advanceProgress(msg.agent);
      break;

    case "result":
      renderResults(msg);
      break;

    case "error":
      setStatus("error", "Error");
      appendError(msg.message);
      setLoading(false);
      break;

    case "done":
      setStatus("done", "Done");
      setLoading(false);
      break;
  }
}

// ─────────────────────────────────────────────────────────────
// Agent step UI helpers
// ─────────────────────────────────────────────────────────────

function activateStep(agent, label) {
  const step = document.getElementById(`step-${agent}`);
  if (!step) return;

  // Deactivate any currently active step
  document.querySelectorAll(".agent-step.active").forEach(s => {
    s.classList.remove("active");
  });

  step.classList.add("active");

  // Update label if retry
  if (label && label !== step.querySelector(".step-name").textContent) {
    step.querySelector(".step-name").textContent = label;
  }

  // Show streaming body
  const body = step.querySelector(".step-body");
  body.classList.remove("hidden");

  const stream = document.getElementById(`stream-${agent}`);
  stream.classList.add("streaming");
  stream.textContent = "";

  step.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function appendToken(agent, token) {
  const stream = document.getElementById(`stream-${agent}`);
  if (!stream) return;
  stream.textContent += token;
  // Auto-scroll to bottom
  stream.scrollTop = stream.scrollHeight;
}

function appendLog(agent, content) {
  const stream = document.getElementById(`stream-${agent}`);
  if (!stream) return;
  const line = document.createElement("div");
  line.className = "log-line";
  line.textContent = content;
  stream.appendChild(line);
}

function completeStep(agent, summary) {
  const step = document.getElementById(`step-${agent}`);
  if (!step) return;

  step.classList.remove("active");
  step.classList.add("done");

  const stream = document.getElementById(`stream-${agent}`);
  if (stream) stream.classList.remove("streaming");

  const badge = step.querySelector(".step-badge");
  if (badge && summary) {
    badge.textContent = summary;
    badge.classList.remove("hidden");
    if (summary.toLowerCase().includes("retry")) {
      badge.classList.add("retry-badge");
    }
  }
}

function advanceProgress(agent) {
  const pct = AGENT_PROGRESS[agent] || 0;
  document.getElementById("progress-bar").style.width = pct + "%";
}

// ─────────────────────────────────────────────────────────────
// Results rendering
// ─────────────────────────────────────────────────────────────

function renderResults(data) {
  const panel = document.getElementById("results-panel");
  panel.classList.remove("hidden");

  // Bugs
  const bugsList = document.getElementById("bugs-list");
  bugsList.innerHTML = "";

  if (!data.bugs || data.bugs.length === 0) {
    bugsList.innerHTML = `<div class="no-bugs">✅ No bugs found! Code looks clean.</div>`;
  } else {
    data.bugs.forEach(bug => {
      const severity = (bug.severity || "high").toLowerCase();
      const card = document.createElement("div");
      card.className = `bug-card ${severity}`;
      card.innerHTML = `
        <div class="bug-header">
          <span class="bug-type">${escapeHtml(bug.type || "Unknown")}</span>
          <span class="bug-line">${bug.line ? "Line " + bug.line : "Unknown line"}</span>
        </div>
        <div class="bug-desc">${escapeHtml(bug.description || "")}</div>
      `;
      bugsList.appendChild(card);
    });
  }

  document.getElementById("explanation").textContent = data.explanation || "";
  document.getElementById("fixed-code").textContent   = data.fixed_code  || "";

  panel.scrollIntoView({ behavior: "smooth", block: "start" });
}

function appendError(message) {
  const panel = document.getElementById("pipeline-panel");
  panel.classList.remove("hidden");
  const steps = document.getElementById("agent-steps");
  const div = document.createElement("div");
  div.style.cssText = "color:#f87171;font-size:0.85rem;padding:10px 14px;background:#1a0f0f;border-radius:8px;margin-top:8px";
  div.textContent = "❌ " + message;
  steps.appendChild(div);
}

// ─────────────────────────────────────────────────────────────
// UI state helpers
// ─────────────────────────────────────────────────────────────

function setLoading(on) {
  const btn     = document.getElementById("analyze-btn");
  const btnText = document.getElementById("btn-text");
  const spinner = document.getElementById("btn-spinner");

  btn.disabled = on;
  btnText.textContent = on ? "Analyzing..." : "🔍 Analyze & Debug";
  spinner.classList.toggle("hidden", !on);
}

function setStatus(state, label) {
  const badge = document.getElementById("status-badge");
  badge.textContent = label;
  badge.className = `badge ${state}`;
}

function resetUI() {
  // Reset pipeline
  document.querySelectorAll(".agent-step").forEach(step => {
    step.classList.remove("active", "done", "error");
    const body  = step.querySelector(".step-body");
    const badge = step.querySelector(".step-badge");
    const name  = step.querySelector(".step-name");
    const agent = step.dataset.agent;
    body.classList.add("hidden");
    badge.classList.add("hidden");
    badge.classList.remove("retry-badge");
    badge.textContent = "";
    // Reset name in case of retry label
    const names = { planner:"Planner", analyzer:"Analyzer", fixer:"Fixer", verifier:"Verifier" };
    if (names[agent]) name.textContent = names[agent];
    const stream = document.getElementById(`stream-${agent}`);
    if (stream) { stream.textContent = ""; stream.classList.remove("streaming"); }
  });

  document.getElementById("progress-bar").style.width = "0%";
  document.getElementById("results-panel").classList.add("hidden");
  document.getElementById("bugs-list").innerHTML = "";
  document.getElementById("explanation").textContent = "";
  document.getElementById("fixed-code").textContent = "";
}

function copyFixed() {
  const text = document.getElementById("fixed-code").textContent;
  navigator.clipboard.writeText(text).then(() => {
    const btn = document.querySelector(".copy-btn");
    btn.textContent = "Copied!";
    setTimeout(() => btn.textContent = "Copy", 2000);
  });
}

function escapeHtml(str) {
  const d = document.createElement("div");
  d.appendChild(document.createTextNode(str));
  return d.innerHTML;
}

// Ctrl+Enter shortcut
document.addEventListener("keydown", e => {
  if (e.ctrlKey && e.key === "Enter") startAnalysis();
});