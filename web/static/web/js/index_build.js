function updateHealthBadge(payload) {
  const badge = document.getElementById("ollamaHealthBadge");
  if (!badge) return;
  badge.textContent = payload.status || "unknown";
  badge.className = "badge";
  if (payload.status === "healthy") {
    badge.classList.add("text-bg-success");
    return;
  }
  if (payload.status === "unhealthy") {
    badge.classList.add("text-bg-danger");
    return;
  }
  badge.classList.add("text-bg-secondary");
}

function parseStepMessage(message) {
  const text = String(message || "等待开始").trim();
  const tokens = text.split(/\s+/).filter(Boolean);
  const pairs = tokens
    .map((token) => {
      const match = token.match(/^([a-zA-Z_]+)=(.+)$/);
      if (!match) return null;
      return { key: match[1], value: match[2] };
    })
    .filter(Boolean);

  return {
    text,
    pairs,
    isStructured: Boolean(pairs.length) && pairs.length === tokens.length,
  };
}

function renderStepMessage(message) {
  const parsed = parseStepMessage(message);
  if (!parsed.isStructured) {
    return `<span class="step-message-text">${window.smartAlbum.escapeHtml(parsed.text)}</span>`;
  }

  return parsed.pairs.map(({ key, value }) => `
    <span class="step-message-pill">
      <span class="step-message-pill-key">${window.smartAlbum.escapeHtml(key)}</span>
      <span class="step-message-pill-value">${window.smartAlbum.escapeHtml(value)}</span>
    </span>
  `).join("");
}

function updateStep(step) {
  const bar = document.getElementById(`step-${step.key}-bar`);
  const status = document.getElementById(`step-${step.key}-status`);
  const count = document.getElementById(`step-${step.key}-count`);
  const eta = document.getElementById(`step-${step.key}-eta`);
  const message = document.getElementById(`step-${step.key}-message`);
  if (!bar || !status || !count || !eta || !message) return;

  const progress = Number(step.progress || 0);
  bar.style.width = `${progress}%`;
  bar.textContent = `${progress}%`;
  status.textContent = step.status || "pending";
  status.className = "step-status-pill";
  count.textContent = `${step.current || 0} / ${step.total || 0}`;
  eta.textContent = `ETA ${step.eta_text || "--:--"}`;
  message.innerHTML = renderStepMessage(step.message);
}

async function pollTask(taskId) {
  const panel = document.getElementById("buildProgressPanel");
  const status = document.getElementById("buildTaskStatus");
  const message = document.getElementById("buildTaskMessage");
  if (!panel || !status || !message) return;

  panel.classList.remove("d-none");

  const loop = async () => {
    const response = await fetch(`/api/index/tasks/${taskId}`);
    const payload = await response.json();
    status.textContent = payload.status || "unknown";
    message.textContent = payload.message || "";
    (payload.steps || []).forEach(updateStep);
    if (payload.status === "running" || payload.status === "pending") {
      window.setTimeout(loop, 1200);
    }
  };

  await loop();
}

document.addEventListener("DOMContentLoaded", () => {
  const buildButton = document.getElementById("buildIndexButton");

  fetch("/api/ollama/health")
    .then((response) => response.json())
    .then(updateHealthBadge)
    .catch(() => updateHealthBadge({ status: "unhealthy" }));

  if (!buildButton) return;

  buildButton.addEventListener("click", async () => {
    buildButton.disabled = true;
    try {
      const response = await fetch("/api/index/build", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ force: false }),
      });
      const payload = await response.json();
      await pollTask(payload.task_id);
    } catch (error) {
      const message = document.getElementById("buildTaskMessage");
      const panel = document.getElementById("buildProgressPanel");
      if (panel) panel.classList.remove("d-none");
      if (message) message.textContent = `构建任务启动失败：${error}`;
    } finally {
      buildButton.disabled = false;
    }
  });
});
