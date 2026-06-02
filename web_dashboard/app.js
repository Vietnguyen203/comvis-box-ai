const statusBadge = document.querySelector("#statusBadge");
const pipelineState = document.querySelector("#pipelineState");
const statusMessage = document.querySelector("#statusMessage");
const historyBody = document.querySelector("#historyBody");

const statusClassMap = {
  OK: "status-ok",
  FAIL: "status-fail",
  UNKNOWN: "status-unknown",
  OBJECT_TOO_SMALL: "status-unknown",
  WAITING: "status-waiting",
  INSPECTING: "status-inspecting",
  RUNNING: "status-inspecting",
  STOPPED: "status-stopped",
  ERROR: "status-error",
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new Error(`${path} failed with ${response.status}`);
  }
  return response.json();
}

function setStatus(status) {
  statusBadge.className = `status ${statusClassMap[status] || "status-stopped"}`;
  statusBadge.textContent = status || "STOPPED";
}

async function refreshStatus() {
  const data = await api("/api/status");
  setStatus(data.status);
  pipelineState.textContent = data.pipeline_state || "-";
  statusMessage.textContent = data.message || "";
}

async function refreshMetrics() {
  const data = await api("/api/metrics");
  document.querySelector("#totalMetric").textContent = data.total;
  document.querySelector("#okMetric").textContent = data.ok_count;
  document.querySelector("#failMetric").textContent = data.fail_count;
  document.querySelector("#passRateMetric").textContent = `${data.pass_rate.toFixed(2)}%`;
  document.querySelector("#fpsMetric").textContent = data.fps.toFixed(1);
  document.querySelector("#latencyMetric").textContent = `${data.avg_latency_ms.toFixed(2)} ms`;
  document.querySelector("#defectDist").textContent =
    `Crushed ${data.crushed_count ?? 0} · Torn ${data.torn_count ?? 0} · Dirty ${data.dirty_count ?? 0}`;
}

async function refreshHistory() {
  const rows = await api("/api/history?limit=20");
  if (!rows.length) {
    historyBody.innerHTML = `<tr><td colspan="6" class="empty">No records yet.</td></tr>`;
    return;
  }

  historyBody.innerHTML = rows
    .reverse()
    .map((row) => {
      const resultClass = row.result === "OK" ? "result-ok" : "result-fail";
      const defectText = row.defect_type || "None";
      let defectStyle = "";
      if (defectText === "Crushed") {
        defectStyle = "color: var(--orange); font-weight: bold;";
      } else if (defectText === "Torn") {
        defectStyle = "color: var(--red); font-weight: bold;";
      } else if (defectText === "Dirty") {
        defectStyle = "color: #fd8a07; font-weight: bold;";
      } else {
        defectStyle = "color: var(--muted);";
      }
      return `
        <tr>
          <td>${row.timestamp}</td>
          <td>${row.product_id}</td>
          <td><span class="${resultClass}">${row.result}</span></td>
          <td><span style="${defectStyle}">${defectText}</span></td>
          <td>${(Number(row.confidence) * 100).toFixed(2)}%</td>
          <td>${row.image_path || "-"}</td>
        </tr>
      `;
    })
    .join("");
}

async function refreshAll() {
  try {
    await Promise.all([refreshStatus(), refreshMetrics(), refreshHistory()]);
  } catch (error) {
    setStatus("ERROR");
    statusMessage.textContent = error.message;
  }
}

async function postCommand(path) {
  try {
    const result = await api(path, { method: "POST" });
    statusMessage.textContent = result.path ? `${result.message}: ${result.path}` : result.message;
    await refreshAll();
  } catch (error) {
    setStatus("ERROR");
    statusMessage.textContent = error.message;
  }
}

document.querySelector("#startBtn").addEventListener("click", () => postCommand("/api/start"));
document.querySelector("#stopBtn").addEventListener("click", () => postCommand("/api/stop"));
document.querySelector("#resetBtn").addEventListener("click", () => postCommand("/api/reset"));
document.querySelector("#exportBtn").addEventListener("click", () => postCommand("/api/export"));

refreshAll();
setInterval(refreshAll, 2000);
