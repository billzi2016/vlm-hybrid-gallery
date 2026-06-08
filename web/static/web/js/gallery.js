window.smartAlbum = window.smartAlbum || {};

window.smartAlbum.escapeHtml = function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
};

window.smartAlbum.formatFileSize = function formatFileSize(bytes) {
  const size = Number(bytes || 0);
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
};

window.smartAlbum.formatTimestamp = function formatTimestamp(timestamp) {
  if (!timestamp) return "-";
  const date = new Date(Number(timestamp) * 1000);
  return date.toLocaleString();
};

window.smartAlbum.renderPhotoCard = function renderPhotoCard(item, extraHtml = "") {
  const ocrChip = item.ocr_text ? '<div class="ocr-chip">OCR</div>' : "";
  const scoreBadge = item.final_score !== undefined
    ? `<span class="badge text-bg-dark">score ${Number(item.final_score).toFixed(4)}</span>`
    : `<span class="badge text-bg-light">${window.smartAlbum.escapeHtml(item.status || "")}</span>`;

  return `
    <div class="col-12 col-md-6 col-xl-4">
      <article
        class="photo-card h-100"
        data-photo-preview="1"
        data-image-url="${window.smartAlbum.escapeHtml(item.image_url)}"
        data-file-name="${window.smartAlbum.escapeHtml(item.file_name)}"
        data-relative-path="${window.smartAlbum.escapeHtml(item.relative_path)}"
        data-file-size="${window.smartAlbum.escapeHtml(item.file_size)}"
        data-width="${window.smartAlbum.escapeHtml(item.width)}"
        data-height="${window.smartAlbum.escapeHtml(item.height)}"
        data-mtime="${window.smartAlbum.escapeHtml(item.mtime)}"
        data-sha256="${window.smartAlbum.escapeHtml(item.sha256)}"
        data-summary="${window.smartAlbum.escapeHtml(item.summary || "")}"
        data-description="${window.smartAlbum.escapeHtml(item.description || "")}"
        data-ocr-text="${window.smartAlbum.escapeHtml(item.ocr_text || "")}"
        data-status="${window.smartAlbum.escapeHtml(item.status || "")}"
        data-bs-toggle="modal"
        data-bs-target="#photoPreviewModal"
      >
        <div class="photo-frame">
          <img src="${window.smartAlbum.escapeHtml(item.image_url)}" alt="${window.smartAlbum.escapeHtml(item.file_name)}" loading="lazy">
        </div>
        <div class="photo-card-body">
          <div class="d-flex justify-content-between align-items-start gap-3 mb-2">
            <h3 class="photo-card-title">${window.smartAlbum.escapeHtml(item.file_name)}</h3>
            ${scoreBadge}
          </div>
          <p class="photo-card-summary">${window.smartAlbum.escapeHtml(item.summary || "暂无摘要")}</p>
          ${extraHtml}
          ${ocrChip}
        </div>
      </article>
    </div>
  `;
};
