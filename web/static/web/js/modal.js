document.addEventListener("click", (event) => {
  const trigger = event.target.closest("[data-photo-preview='1']");
  if (!trigger) return;

  const getValue = (name) => trigger.dataset[name] || "";
  document.getElementById("modalImage").src = getValue("imageUrl");
  document.getElementById("modalImage").alt = getValue("fileName");
  document.getElementById("modalFileName").textContent = getValue("fileName");
  document.getElementById("modalRelativePath").textContent = getValue("relativePath");
  document.getElementById("modalStatus").textContent = getValue("status") || "-";
  document.getElementById("modalFileSize").textContent = window.smartAlbum.formatFileSize(getValue("fileSize"));
  document.getElementById("modalDimensions").textContent = `${getValue("width")} × ${getValue("height")}`;
  document.getElementById("modalMtime").textContent = window.smartAlbum.formatTimestamp(getValue("mtime"));
  document.getElementById("modalSha256").textContent = getValue("sha256") || "-";
  document.getElementById("modalSummary").textContent = getValue("summary") || "暂无摘要";
  document.getElementById("modalDescription").textContent = getValue("description") || "暂无描述";
  document.getElementById("modalOcrText").textContent = getValue("ocrText") || "未检测到可见文字";
});
