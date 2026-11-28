const $ = (id) => document.getElementById(id);
const state = { staples: [], saved: [], wider: null, view: "all", category: "All" };

const api = async (path, opts) => {
  const res = await fetch(path, opts);
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.statusText);
  return res.json();
};

const isSaved = (id) => state.saved.some((s) => s.id === id);

async function save(item) {
  state.saved = state.saved.filter((s) => s.id !== item.id).concat(
    await api("/api/saved", { method: "POST", body: JSON.stringify(item) })
  );
  render();
}

async function unsave(id) {
  await api("/api/saved/" + encodeURIComponent(id), { method: "DELETE" });
  state.saved = state.saved.filter((s) => s.id !== id);
  render();
}

function loadPhoto(item, box) {
  const show = (url) => {
    box.innerHTML = "";
    if (url) {
      const img = new Image();
      img.alt = item.sv;
      img.loading = "lazy";
      img.src = url;
      img.onerror = () => { box.innerHTML = '<span class="none">No photo</span>'; };
      box.append(img);
    } else {
      box.innerHTML = '<span class="none">No photo found</span>';
    }
  };
  if (item.image) return show(item.image);
  box.innerHTML = '<span class="none">Loading…</span>';
  api("/api/photo?q=" + encodeURIComponent(item.query || item.sv) + "&brand=" + encodeURIComponent(item.brand || ""))
    .then((r) => {
      item.image = r.url;
      show(r.url);
      if (r.url && !r.exact && item.brand) {
        const tag = document.createElement("span");
        tag.className = "tag";
        tag.textContent = "Example photo, not " + item.brand;
        box.append(tag);
      }
    })
    .catch(() => show(null));
}

function card(item) {
  const el = document.createElement("article");
  el.className = "card";
  const photo = document.createElement("div");
  photo.className = "photo";
  const body = document.createElement("div");
  body.className = "body";
  const h = document.createElement("h3");
  h.textContent = item.sv;
  body.append(h);
  if (item.en) { const p = document.createElement("div"); p.className = "en"; p.textContent = item.en; body.append(p); }
  if (item.brand) { const p = document.createElement("div"); p.className = "brand"; p.textContent = item.brand; body.append(p); }
  if (item.why) { const p = document.createElement("p"); p.className = "why"; p.textContent = item.why; p.onclick = () => p.classList.toggle("open"); body.append(p); }
  const btn = document.createElement("button");
  const refresh = () => { btn.className = isSaved(item.id) ? "on" : ""; btn.textContent = isSaved(item.id) ? "Saved ✓" : "Save"; };
  refresh();
  btn.onclick = () => (isSaved(item.id) ? unsave(item.id) : save(item)).then(refresh);
  body.append(btn);
  el.append(photo, body);
  loadPhoto(item, photo);
  return el;
}

function render() {
  $("saved-count").textContent = state.saved.length;
  $("tab-all").setAttribute("aria-pressed", state.view === "all");
  $("tab-saved").setAttribute("aria-pressed", state.view === "saved");

  const q = $("q").value.trim().toLowerCase();
  let items;
  if (state.view === "saved") items = state.saved;
  else if (state.wider) items = state.wider;
  else items = state.staples.filter((s) =>
    (state.category === "All" || s.category === state.category) &&
    (!q || [s.sv, s.en, s.brand, s.category, s.why].join(" ").toLowerCase().includes(q)));

  const cats = ["All", ...new Set(state.staples.map((s) => s.category))];
  $("chips").hidden = state.view === "saved" || !!state.wider;
  $("chips").innerHTML = "";
  for (const c of cats) {
    const b = document.createElement("button");
    b.textContent = c;
    b.setAttribute("aria-pressed", c === state.category);
    b.onclick = () => { state.category = c; render(); };
    $("chips").append(b);
  }

  const w = $("wider");
  w.replaceChildren();
  if (state.view === "all" && state.wider) {
    w.append(`Results from Open Food Facts `);
    const b = document.createElement("button");
    b.textContent = "Back to staples";
    b.onclick = () => { state.wider = null; render(); };
    w.append(b);
  } else if (state.view === "all" && q) {
    const b = document.createElement("button");
    b.className = "primary";
    b.textContent = `Search all products for “${$("q").value.trim()}”`;
    b.onclick = () => $("search-form").requestSubmit();
    w.append(b);
  }
  w.hidden = !w.childNodes.length;

  const status = $("status");
  status.hidden = items.length > 0;
  status.textContent = state.view === "saved" ? "Nothing saved yet. Tap Save on any item." : "No matching staples.";
  $("grid").replaceChildren(...items.map(card));
}

$("tab-all").onclick = () => { state.view = "all"; render(); scrollTo(0, 0); };
$("tab-saved").onclick = () => { state.view = "saved"; render(); scrollTo(0, 0); };
$("q").oninput = () => { state.wider = null; render(); };

$("search-form").onsubmit = async (e) => {
  e.preventDefault();
  const q = $("q").value.trim();
  if (!q) { state.wider = null; return render(); }
  state.view = "all";
  const status = $("status");
  status.hidden = false;
  status.textContent = "Searching…";
  $("grid").replaceChildren();
  try {
    const rows = await api("/api/search?q=" + encodeURIComponent(q));
    state.wider = rows.filter((r) => r.name).map((r) => ({
      id: "off-" + r.code,
      sv: r.name,
      en: r.quantity,
      brand: r.brand,
      image: r.image,
      why: "Found in Open Food Facts for Sweden. It's a real product, but not a curated staple.",
      category: "Found",
    }));
    render();
  } catch (err) {
    status.textContent = "Search failed: " + err.message;
  }
};

(async () => {
  [state.staples, state.saved] = await Promise.all([api("/api/staples"), api("/api/saved")]);
  render();
})();
