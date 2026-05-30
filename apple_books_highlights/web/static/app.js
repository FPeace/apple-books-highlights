const state = {
  books: [],
  selectedAssetId: null,
  highlightQuery: "",
  bookQuery: "",
  highlights: [],
};

const $ = (id) => document.getElementById(id);

function showToast(message, isError = false) {
  const toast = $("toast");
  toast.textContent = message;
  toast.hidden = false;
  toast.classList.toggle("error", isError);
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => {
    toast.hidden = true;
  }, 3200);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const data = await response.json();
      detail = data.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }
  const type = response.headers.get("content-type") || "";
  if (type.includes("application/json")) {
    return response.json();
  }
  return response.text();
}

function renderStats(stats) {
  $("stat-books").textContent = stats.book_count;
  $("stat-highlights").textContent = stats.highlight_count;
}

function filteredBooks() {
  const q = state.bookQuery.trim().toLowerCase();
  if (!q) return state.books;
  return state.books.filter(
    (book) =>
      book.title.toLowerCase().includes(q) ||
      book.author.toLowerCase().includes(q)
  );
}

function renderBooks() {
  const list = $("book-list");
  const books = filteredBooks();

  const allItem = `
    <button class="book-item ${state.selectedAssetId === null ? "active" : ""}" data-asset-id="">
      <div class="book-item-title">全部书籍</div>
      <div class="book-item-meta">
        <span class="badge">${state.books.reduce((n, b) => n + b.highlight_count, 0)} 条高亮</span>
      </div>
    </button>
  `;

  const items = books
    .map(
      (book) => `
    <button class="book-item ${state.selectedAssetId === book.asset_id ? "active" : ""}" data-asset-id="${book.asset_id}">
      <div class="book-item-title">${escapeHtml(book.title)}</div>
      <div class="book-item-author">${escapeHtml(book.author)}</div>
      <div class="book-item-meta">
        <span class="badge">${book.highlight_count} 条</span>
      </div>
    </button>
  `
    )
    .join("");

  list.innerHTML = allItem + items;

  list.querySelectorAll(".book-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedAssetId = btn.dataset.assetId || null;
      renderBooks();
      loadHighlights();
    });
  });
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function formatHighlightText(item) {
  const parts = [item.quote];
  if (item.note) parts.push(`笔记：${item.note}`);
  return parts.join("\n\n");
}

function renderHighlights(items) {
  state.highlights = items;
  const container = $("highlights");
  const empty = $("empty-state");

  if (!items.length) {
    container.innerHTML = "";
    empty.hidden = false;
    return;
  }

  empty.hidden = true;
  container.innerHTML = items
    .map(
      (item, index) => `
    <article class="highlight-card">
      <div class="highlight-header">
        <span class="highlight-index">#${index + 1}</span>
        <div class="highlight-actions">
          <button class="btn btn-ghost" data-action="copy" data-uuid="${item.uuid}">复制</button>
        </div>
      </div>
      <blockquote class="highlight-quote">${escapeHtml(item.quote)}</blockquote>
      ${item.note ? `<div class="highlight-note">笔记：${escapeHtml(item.note)}</div>` : ""}
      <div class="highlight-meta">
        ${!state.selectedAssetId ? `<span class="highlight-book">${escapeHtml(item.book_title)}</span>` : ""}
        ${item.chapter ? `<span>${escapeHtml(item.chapter)}</span>` : ""}
        ${item.created_at ? `<span>${item.created_at}</span>` : ""}
      </div>
    </article>
  `
    )
    .join("");

  container.querySelectorAll("[data-action='copy']").forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = items.find((h) => h.uuid === btn.dataset.uuid);
      if (!item) return;
      navigator.clipboard
        .writeText(formatHighlightText(item))
        .then(() => showToast("已复制到剪贴板"));
    });
  });
}

function updatePanelTitle(items) {
  if (state.selectedAssetId) {
    const book = state.books.find((b) => b.asset_id === state.selectedAssetId);
    $("panel-title").textContent = book ? book.title : "高亮";
    $("panel-meta").textContent = book
      ? `${book.author} · ${items.length} 条高亮`
      : "";
  } else {
    $("panel-title").textContent = "全部高亮";
    $("panel-meta").textContent = `共 ${items.length} 条`;
  }
}

async function loadHighlights() {
  const params = new URLSearchParams();
  if (state.selectedAssetId) params.set("asset_id", state.selectedAssetId);
  if (state.highlightQuery) params.set("q", state.highlightQuery);

  const items = await api(`/api/highlights?${params}`);
  updatePanelTitle(items);
  renderHighlights(items);
}

async function refreshAll() {
  const [stats, books] = await Promise.all([api("/api/stats"), api("/api/books")]);
  state.books = books;
  renderStats(stats);
  renderBooks();
  await loadHighlights();
}

async function exportMarkdown() {
  const params = state.selectedAssetId ? `?asset_id=${state.selectedAssetId}` : "";
  const content = await api(`/api/export${params}`);
  const book = state.books.find((b) => b.asset_id === state.selectedAssetId);
  const filename = book ? `${book.title.replace(/\//g, "-")}.md` : "全部高亮.md";

  const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
  showToast(`已导出 ${filename}`);
}

function copyAllHighlights() {
  const items = state.highlights;
  if (!items.length) {
    showToast("没有可复制的高亮");
    return;
  }

  const book = state.books.find((b) => b.asset_id === state.selectedAssetId);
  const header = book
    ? `${book.title}\n${book.author}\n\n`
    : "";

  const body = items
    .map((item, index) => {
      const lines = [`${index + 1}. ${item.quote}`];
      if (item.note) lines.push(`   笔记：${item.note}`);
      return lines.join("\n");
    })
    .join("\n\n");

  navigator.clipboard.writeText(header + body).then(() => {
    showToast(`已复制 ${items.length} 条高亮`);
  });
}

function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

$("book-search").addEventListener(
  "input",
  debounce((e) => {
    state.bookQuery = e.target.value;
    renderBooks();
  }, 200)
);

$("highlight-search").addEventListener(
  "input",
  debounce((e) => {
    state.highlightQuery = e.target.value;
    loadHighlights();
  }, 250)
);

$("btn-refresh").addEventListener("click", () => refreshAll().then(() => showToast("已刷新")));
$("btn-export").addEventListener("click", () => exportMarkdown().catch((e) => showToast(e.message, true)));
$("btn-copy-all").addEventListener("click", () => copyAllHighlights());

refreshAll().catch((err) => showToast(`加载失败：${err.message}`, true));
