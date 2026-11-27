const $ = (id) => document.getElementById(id);
const state = {
  user: null,
  items: [],
  filtered: [],
  cursor: 0,
  pendingDelete: null,
};

function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.classList.remove("hidden");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add("hidden"), 2200);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.error || res.statusText);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

function formatDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function visible() {
  const q = $("search").value.trim().toLowerCase();
  const topic = $("topic").value;
  const author = $("author").value;
  const status = $("status").value;
  const sort = $("sort").value;
  let rows = state.items.slice();
  if (topic) rows = rows.filter((i) => i.topic === topic);
  if (author) rows = rows.filter((i) => i.author_username === author);
  if (status === "read") rows = rows.filter((i) => i.read);
  if (status === "unread") rows = rows.filter((i) => !i.read);
  if (q) {
    rows = rows.filter((i) => {
      const blob = [i.text, i.note, i.author_username, i.author_name, i.id, i.topic]
        .join(" ")
        .toLowerCase();
      return blob.includes(q);
    });
  }
  rows.sort((a, b) => {
    if (sort === "likes") return (b.likes || 0) - (a.likes || 0);
    const ta = Date.parse(a.created_at || "") || 0;
    const tb = Date.parse(b.created_at || "") || 0;
    return sort === "old" ? ta - tb : tb - ta;
  });
  return rows;
}

function fillSelect(el, values, current) {
  const keep = el.querySelector("option").cloneNode(true);
  el.innerHTML = "";
  el.appendChild(keep);
  for (const value of values) {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = value;
    if (value === current) opt.selected = true;
    el.appendChild(opt);
  }
}

function renderFilters() {
  const topics = [...new Set(state.items.map((i) => i.topic).filter(Boolean))].sort();
  const authors = [...new Set(state.items.map((i) => i.author_username).filter(Boolean))].sort(
    (a, b) => a.localeCompare(b)
  );
  fillSelect($("topic"), topics, $("topic").value);
  fillSelect($("author"), authors.map(String), $("author").value);
}

function render() {
  state.filtered = visible();
  if (state.cursor >= state.filtered.length) state.cursor = Math.max(0, state.filtered.length - 1);
  const unread = state.items.filter((i) => !i.read).length;
  $("counts").textContent = state.items.length
    ? `${state.filtered.length} shown · ${state.items.length} total · ${unread} unread`
    : "No bookmarks on this account.";
  const list = $("list");
  list.innerHTML = "";
  state.filtered.forEach((item, index) => {
    const card = document.createElement("article");
    card.className = "card" + (item.read ? " read" : "") + (index === state.cursor ? " active" : "");
    card.dataset.id = item.id;
    card.tabIndex = -1;
    const handle = item.author_username ? "@" + item.author_username : "unknown";
    const preview = (item.note || item.text || "(no text)").slice(0, 420);
    card.innerHTML = `
      <div class="meta">
        <span class="topic">${escapeHtml(item.topic || "Other")}</span>
        <span>${escapeHtml(handle)}</span>
        <span>${escapeHtml(formatDate(item.created_at))}</span>
        <span>${item.likes || 0} likes</span>
        ${item.read ? "<span>read</span>" : ""}
        ${item.has_media ? "<span>media</span>" : ""}
      </div>
      <p class="text">${escapeHtml(preview)}</p>
      <div class="actions">
        <button type="button" data-act="open">Open</button>
        <button type="button" data-act="read">${item.read ? "Mark unread" : "Mark read"}</button>
        <button type="button" class="danger" data-act="remove">Remove</button>
      </div>`;
    card.addEventListener("click", (ev) => {
      const btn = ev.target.closest("button");
      state.cursor = index;
      if (btn) {
        const act = btn.dataset.act;
        if (act === "open") openItem(item);
        if (act === "read") toggleRead(item);
        if (act === "remove") removeItem(item, true);
      }
      render();
    });
    list.appendChild(card);
  });
  const active = list.querySelector(".card.active");
  if (active) active.scrollIntoView({ block: "nearest" });
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function currentItem() {
  return state.filtered[state.cursor] || null;
}

function openItem(item) {
  if (!item) return;
  window.open(item.url, "_blank", "noopener,noreferrer");
}

async function persistRead() {
  const ids = state.items.filter((i) => i.read).map((i) => i.id);
  await api("/api/read-state", { method: "POST", body: JSON.stringify({ read_ids: ids }) });
}

async function toggleRead(item) {
  if (!item) return;
  item.read = !item.read;
  state.pendingDelete = null;
  try {
    await persistRead();
  } catch (err) {
    item.read = !item.read;
    toast("Could not save read state");
    return;
  }
  render();
}

async function removeItem(item, fromClick) {
  if (!item) return;
  if (state.pendingDelete !== item.id) {
    state.pendingDelete = item.id;
    toast("Press x again (or Remove) to delete this bookmark on X");
    return;
  }
  state.pendingDelete = null;
  try {
    await api("/api/bookmarks/" + encodeURIComponent(item.id) + "/delete", { method: "POST" });
  } catch (err) {
    toast("Could not remove bookmark");
    return;
  }
  state.items = state.items.filter((i) => i.id !== item.id);
  toast("Removed " + item.id);
  render();
}

async function loadBookmarks(refresh) {
  const data = await api("/api/bookmarks" + (refresh ? "?refresh=1" : ""));
  state.items = data.bookmarks || [];
  renderFilters();
  render();
}

async function boot() {
  const session = await api("/api/session");
  if (!session.signed_in) {
    $("signin").classList.remove("hidden");
    $("app").classList.add("hidden");
    $("session").textContent = "Not signed in.";
    $("top-actions").innerHTML = "";
    return;
  }
  state.user = session.user;
  $("signin").classList.add("hidden");
  $("app").classList.remove("hidden");
  $("session").textContent = "Signed in as @" + (session.user.username || session.user.id);
  $("top-actions").innerHTML = '<a class="button" href="/logout" style="background:transparent;color:inherit">Sign out</a>';
  await loadBookmarks(false);
}

["search", "topic", "author", "status", "sort"].forEach((id) => {
  $(id)?.addEventListener("input", () => {
    state.cursor = 0;
    render();
  });
  $(id)?.addEventListener("change", () => {
    state.cursor = 0;
    render();
  });
});

$("refresh")?.addEventListener("click", async () => {
  try {
    await loadBookmarks(true);
    toast("Refreshed");
  } catch (err) {
    toast("Refresh failed");
  }
});

document.addEventListener("keydown", (ev) => {
  const tag = (ev.target && ev.target.tagName) || "";
  const typing = tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA";
  if (ev.key === "/" && !typing) {
    ev.preventDefault();
    $("search").focus();
    return;
  }
  if (typing) {
    if (ev.key === "Escape") ev.target.blur();
    return;
  }
  const item = currentItem();
  if (ev.key === "j" || ev.key === "ArrowDown") {
    ev.preventDefault();
    state.cursor = Math.min(state.cursor + 1, Math.max(0, state.filtered.length - 1));
    state.pendingDelete = null;
    render();
  } else if (ev.key === "k" || ev.key === "ArrowUp") {
    ev.preventDefault();
    state.cursor = Math.max(state.cursor - 1, 0);
    state.pendingDelete = null;
    render();
  } else if (ev.key === "o" || ev.key === "Enter") {
    ev.preventDefault();
    openItem(item);
  } else if (ev.key === "r") {
    ev.preventDefault();
    toggleRead(item);
  } else if (ev.key === "x" || ev.key === "d") {
    ev.preventDefault();
    removeItem(item, false);
  } else if (ev.key === "Escape") {
    state.pendingDelete = null;
  }
});

boot().catch((err) => {
  $("session").textContent = "Could not reach the local app.";
  toast(String(err.message || err));
});
