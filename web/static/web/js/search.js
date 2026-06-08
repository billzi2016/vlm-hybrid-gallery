document.addEventListener("DOMContentLoaded", () => {
  const searchForm = document.getElementById("searchForm");
  const searchResults = document.getElementById("searchResults");
  const searchModeBadge = document.getElementById("searchModeBadge");
  const searchStatusText = document.getElementById("searchStatusText");

  const formatQueryMode = (queryMode) => {
    if (queryMode === "ocr") return "文字检索";
    if (queryMode === "photo") return "图片语义搜索";
    return "智能搜索";
  };

  if (!searchForm || !searchResults) return;

  searchForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const queryInput = document.getElementById("searchQuery");
    const query = queryInput.value.trim();
    if (!query) return;

    searchStatusText.textContent = "搜索中...";
    searchModeBadge.textContent = "正在分析";
    searchResults.innerHTML = "";

    try {
      const response = await fetch("/api/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });
      const payload = await response.json();
      searchModeBadge.textContent = formatQueryMode(payload.query_mode);

      const rows = payload.results || [];
      if (!rows.length) {
        searchResults.innerHTML = '<div class="col-12"><div class="empty-panel">没有找到明确匹配结果。</div></div>';
        searchStatusText.textContent = "搜索完成，没有找到足够高置信度的结果。";
        return;
      }

      searchResults.innerHTML = rows.map((item) => {
        const extra = item.ocr_text
          ? `<div class="ocr-snippet mt-2">${window.smartAlbum.escapeHtml(item.ocr_text)}</div>`
          : "";
        return window.smartAlbum.renderPhotoCard(item, extra);
      }).join("");
      searchStatusText.textContent = `搜索完成，共返回 ${rows.length} 张图片。`;
    } catch (error) {
      searchModeBadge.textContent = "搜索失败";
      searchStatusText.textContent = `搜索失败：${error}`;
      searchResults.innerHTML = '<div class="col-12"><div class="empty-panel">搜索失败，请稍后再试。</div></div>';
    }
  });
});
