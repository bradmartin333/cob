const $ = (id) => document.getElementById(id);
const api = async (path, opts) => {
  const res = await fetch(path, opts);
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.statusText);
  return res.json();
};
const send = (method, path, body) =>
  api(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
}
const pills = (tags) => el("div", { className: "pills" }, ...tags.map((t) => el("span", { className: "pill", textContent: t })));
const tagMatch = (state, item) => state.tag === "All" || item.tags.includes(state.tag);

function renderTagChips(state, items, onChange) {
  const tags = ["All", ...[...new Set(items.flatMap((i) => i.tags))].sort()];
  if (!tags.includes(state.tag)) state.tag = "All";
  $("chips").replaceChildren(...tags.map((t) => {
    const b = el("button", { textContent: t, onclick: () => { state.tag = t; onChange(); } });
    b.setAttribute("aria-pressed", t === state.tag);
    return b;
  }));
}

const state = { items: [], tag: "All" };

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // Fallback for plain http, where the clipboard API is unavailable.
    const t = el("textarea", { value: text });
    t.style.position = "fixed";
    t.style.opacity = "0";
    document.body.append(t);
    t.select();
    const ok = document.execCommand("copy");
    t.remove();
    if (!ok) throw new Error("copy failed");
  }
}

async function update(item, changes) {
  const saved = await send("PUT", "/api/snippets/" + item.id, changes);
  state.items = state.items.map((i) => (i.id === item.id ? saved : i));
  render();
}

async function remove(item) {
  if (!confirm("Delete “" + item.label + "”?")) return;
  await send("DELETE", "/api/snippets/" + item.id);
  state.items = state.items.filter((i) => i.id !== item.id);
  render();
}

function card(item) {
  const copy = el("button", { className: "primary", textContent: "Copy" });
  copy.onclick = async () => {
    try {
      await copyText(item.value);
      copy.textContent = "Copied ✓";
    } catch {
      copy.textContent = "Failed";
    }
    setTimeout(() => { copy.textContent = "Copy"; }, 1500);
  };
  const icon = (text, label, onclick) => el("button", { className: "icon" + (text === "★" ? " pinned" : ""), textContent: text, title: label, ariaLabel: label, onclick });
  return el("article", { className: "card snippet" },
    el("div", { className: "head" },
      el("h3", { textContent: item.label }),
      icon(item.pinned ? "★" : "☆", item.pinned ? "Unpin" : "Pin", () => update(item, { pinned: !item.pinned })),
      icon("✕", "Delete", () => remove(item))),
    el("div", { className: "snip", textContent: item.value }),
    el("div", { className: "foot" }, pills(item.tags), copy));
}

function render() {
  renderTagChips(state, state.items, render);
  const q = $("q").value.trim().toLowerCase();
  const items = state.items
    .filter((i) => tagMatch(state, i) && (!q || [i.label, i.value, ...i.tags].join(" ").toLowerCase().includes(q)))
    .sort((a, b) => b.pinned - a.pinned || a.label.localeCompare(b.label));
  // With no results, Add starts a new entry named after the search.
  $("add-btn").href = "/snippets/add/" + (q && !items.length ? "?label=" + encodeURIComponent($("q").value.trim()) : "");
  $("status").hidden = items.length > 0;
  $("status").textContent = state.items.length ? "No matches." : "Nothing yet.";
  $("grid").replaceChildren(...items.map(card));
}

$("q").oninput = render;

api("/api/snippets").then((items) => { state.items = items; render(); });
