import { initGraphView, renderGraph } from "/graph.js";
import { initMatrixView, openSourceInspector, renderMatrix } from "/matrix.js";
import { initEditorView, openEditorForFile, openEditorForRequirement, renderEditor } from "/editor.js";

const POLL_MS = 4000;
const state = {
  snapshot: null,
  activeView: "overview",
  search: "",
  dirtyDraft: false,
  revision: "",
  readOnly: false,
};

function getToken() {
  const meta = document.querySelector('meta[name="vanguard-token"]');
  return meta ? meta.getAttribute("content") || "" : "";
}

export function clearChildren(node) {
  while (node.firstChild) {
    node.removeChild(node.firstChild);
  }
}

export function el(tag, attrs = {}, text = "") {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "hidden") node.hidden = Boolean(v);
    else node.setAttribute(k, String(v));
  }
  if (text !== "") node.textContent = text;
  return node;
}

export function showToast(message) {
  const toast = document.getElementById("status-toast");
  toast.textContent = message;
  toast.hidden = false;
  window.clearTimeout(showToast._timer);
  showToast._timer = window.setTimeout(() => { toast.hidden = true; }, 3500);
}

export async function apiGet(path) {
  const resp = await fetch(path, { headers: { Accept: "application/json" } });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
  return data;
}

export async function apiPost(path, payload) {
  const resp = await fetch(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Vanguard-Token": getToken(),
    },
    body: JSON.stringify(payload),
  });
  const data = await resp.json();
  return { ok: resp.ok, status: resp.status, data };
}

export function getWorkbenchState() {
  return state;
}

export function setDirtyDraft(isDirty) {
  state.dirtyDraft = Boolean(isDirty);
}

export function openInspector(title, contentNode) {
  const drawer = document.getElementById("inspector-drawer");
  document.getElementById("inspector-title").textContent = title;
  const body = document.getElementById("inspector-body");
  clearChildren(body);
  body.appendChild(contentNode);
  drawer.hidden = false;
}

export function closeInspector() {
  document.getElementById("inspector-drawer").hidden = true;
}

export function switchView(viewName) {
  state.activeView = viewName;
  for (const tab of document.querySelectorAll(".tab")) {
    const active = tab.dataset.view === viewName;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
  }
  for (const sec of document.querySelectorAll(".view")) {
    const active = sec.id === `view-${viewName}`;
    sec.classList.toggle("active", active);
    sec.hidden = !active;
  }
  renderActiveView();
}

function updateChrome(snap) {
  state.readOnly = Boolean(snap.read_only);
  state.revision = snap.revision || "";
  document.getElementById("project-meta").textContent =
    `${snap.project} | rev ${state.revision.slice(0, 10)} | ${snap.elapsed_ms} ms`;
  document.getElementById("readonly-banner").hidden = !state.readOnly;
  const undoBtn = document.getElementById("btn-undo");
  const redoBtn = document.getElementById("btn-redo");
  undoBtn.textContent = `Undo (${snap.undo_depth || 0})`;
  redoBtn.textContent = `Redo (${snap.redo_depth || 0})`;
  undoBtn.disabled = state.readOnly || !(snap.undo_depth > 0);
  redoBtn.disabled = state.readOnly || !(snap.redo_depth > 0);
}

function renderOverview(snap) {
  const s = snap.summary;
  const kpiGrid = document.getElementById("kpi-grid");
  clearChildren(kpiGrid);
  const cards = [
    ["SysML Files", s.sysml_files],
    ["Requirements", s.requirements_total],
    ["Parents / Leaves", `${s.parents} / ${s.leaves}`],
    ["Source Bindings", s.source_bindings],
    ["Orphan Files", s.orphan_files],
    ["Dangling IDs", s.dangling_citations],
    ["TCB Files", s.tcb_files],
    ["Granularity Pass", `${s.granularity_pass} / ${s.requirements_total}`],
  ];
  for (const [label, value] of cards) {
    const card = el("div", { class: "kpi-card" });
    card.appendChild(el("div", { class: "kpi-label" }, label));
    card.appendChild(el("div", { class: "kpi-value" }, String(value)));
    kpiGrid.appendChild(card);
  }

  const bars = document.getElementById("status-bars");
  clearChildren(bars);
  const total = Math.max(1, s.requirements_total);
  for (const [st, count] of Object.entries(s.status_counts || {})) {
    const row = el("div", { class: "status-bar-row" });
    row.appendChild(el("span", {}, st));
    const track = el("div", { class: "status-track" });
    const fill = el("div", { class: "status-fill" });
    fill.style.width = `${Math.round((count / total) * 100)}%`;
    track.appendChild(fill);
    row.appendChild(track);
    row.appendChild(el("span", {}, String(count)));
    bars.appendChild(row);
  }

  const cat = document.getElementById("file-catalogue");
  clearChildren(cat);
  for (const f of snap.model.files) {
    const row = el("div", { class: "list-item" });
    row.appendChild(el("span", {}, `${f.file} (${f.node_count} nodes)`));
    const openBtn = el("button", { type: "button", class: "btn btn-sm" }, "Edit");
    openBtn.addEventListener("click", () => {
      switchView("editor");
      openEditorForFile(f.file);
    });
    row.appendChild(openBtn);
    cat.appendChild(row);
  }

  const diags = document.getElementById("overview-diagnostics");
  clearChildren(diags);
  if (!snap.diagnostics.length) {
    diags.appendChild(el("div", { class: "diag-item" }, "Zero diagnostics reported."));
  } else {
    for (const d of snap.diagnostics.slice(0, 80)) {
      const cls = d.severity === "error" ? "diag-item diag-error" : "diag-item diag-warning";
      const item = el("div", { class: cls });
      item.appendChild(el("span", {}, `[${d.category}] ${d.file ? `${d.file}:${d.line} ` : ""}${d.message}`));
      diags.appendChild(item);
    }
  }
}

export function renderActiveView() {
  if (!state.snapshot) return;
  if (state.activeView === "overview") renderOverview(state.snapshot);
  if (state.activeView === "graph") renderGraph(state.snapshot, state.search);
  if (state.activeView === "matrix") renderMatrix(state.snapshot, state.search);
  if (state.activeView === "editor") renderEditor(state.snapshot);
}

export async function refreshSnapshot(force = false) {
  const path = force ? "/api/snapshot?refresh=1" : "/api/snapshot";
  const snap = await apiGet(path);
  state.snapshot = snap;
  state.dirtyDraft = false;
  document.getElementById("revision-banner").hidden = true;
  updateChrome(snap);
  renderActiveView();
}

async function pollRevision() {
  try {
    const rev = await apiGet("/api/revision");
    document.getElementById("btn-undo").textContent = `Undo (${rev.undo_depth || 0})`;
    document.getElementById("btn-redo").textContent = `Redo (${rev.redo_depth || 0})`;
    if (state.revision && rev.revision !== state.revision) {
      document.getElementById("revision-banner").hidden = false;
      if (!state.dirtyDraft) showToast("External workspace update detected.");
    }
  } catch {
    // Keep current UI state while offline or restarting.
  }
}

async function handleUndoRedo(direction) {
  const res = await apiPost(`/api/${direction}`, {});
  if (!res.ok) {
    showToast(res.data.error || `Cannot ${direction}`);
    return;
  }
  showToast(`${direction === "undo" ? "Undid" : "Redid"} transaction.`);
  await refreshSnapshot(true);
}

function toggleTheme() {
  const root = document.documentElement;
  const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
  root.setAttribute("data-theme", next);
  document.getElementById("btn-theme").textContent = next === "light" ? "Dark Theme" : "Light Theme";
  try { localStorage.setItem("vanguard.workbench.theme", next); } catch { /* ignore */ }
}

function handleKeyboardShortcuts(ev) {
  if (ev.key === "Escape") {
    closeInspector();
    return;
  }
  if (ev.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
    ev.preventDefault();
    document.getElementById("global-search").focus();
    return;
  }
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "s") {
    ev.preventDefault();
    switchView("editor");
    document.getElementById("btn-preview-edit").click();
    return;
  }
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z" && !["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName)) {
    ev.preventDefault();
    handleUndoRedo("undo");
  }
}

export function inspectRequirement(req) {
  const box = el("div", { class: "list-stack" });
  box.appendChild(el("div", {}, `${req.id} — ${req.name}`));
  box.appendChild(el("span", { class: `badge badge-${req.status}` }, req.status));
  box.appendChild(el("p", {}, req.doc_text || "(No doc text)"));
  box.appendChild(el("div", { class: "muted-label" }, `File: ${req.file}:${req.span?.start_line || 0}`));
  if (req.component) {
    box.appendChild(el("div", { class: "muted-label" }, `Component: ${req.component}`));
  }
  const editBtn = el("button", { type: "button", class: "btn btn-sm btn-primary" }, "Edit Requirement");
  editBtn.disabled = state.readOnly;
  editBtn.addEventListener("click", () => {
    switchView("editor");
    openEditorForRequirement(req);
  });
  box.appendChild(editBtn);
  const bindings = state.snapshot?.traceability?.by_requirement?.[req.id] || [];
  if (bindings.length) {
    box.appendChild(el("h3", { class: "field-label" }, "Read-Only Source @satisfies"));
    for (const b of bindings) {
      const btn = el("button", { type: "button", class: "btn btn-sm" }, `${b.file}:${b.line} (${b.symbol})`);
      btn.addEventListener("click", () => openSourceInspector(b.file, b.line));
      box.appendChild(btn);
    }
  }
  openInspector(req.id, box);
}

async function bootstrap() {
  try {
    const savedTheme = localStorage.getItem("vanguard.workbench.theme");
    if (savedTheme === "light" || savedTheme === "dark") {
      document.documentElement.setAttribute("data-theme", savedTheme);
      document.getElementById("btn-theme").textContent = savedTheme === "light" ? "Dark Theme" : "Light Theme";
    }
  } catch { /* ignore */ }

  for (const tab of document.querySelectorAll(".tab")) {
    tab.addEventListener("click", () => switchView(tab.dataset.view));
  }
  document.getElementById("global-search").addEventListener("input", (ev) => {
    state.search = ev.target.value.trim().toLowerCase();
    renderActiveView();
  });
  document.getElementById("btn-theme").addEventListener("click", toggleTheme);
  document.getElementById("btn-refresh").addEventListener("click", () => refreshSnapshot(true));
  document.getElementById("btn-reload-external").addEventListener("click", () => refreshSnapshot(true));
  document.getElementById("btn-undo").addEventListener("click", () => handleUndoRedo("undo"));
  document.getElementById("btn-redo").addEventListener("click", () => handleUndoRedo("redo"));
  document.getElementById("btn-close-inspector").addEventListener("click", closeInspector);
  document.getElementById("export-select").addEventListener("change", (ev) => {
    const fmt = ev.target.value;
    if (fmt) window.location.href = `/api/export?format=${encodeURIComponent(fmt)}`;
    ev.target.value = "";
  });
  document.addEventListener("keydown", handleKeyboardShortcuts);

  initGraphView();
  initMatrixView();
  initEditorView();
  await refreshSnapshot(false);
  window.setInterval(pollRevision, POLL_MS);
}

bootstrap().catch((err) => showToast(`Failed to load workbench: ${err.message}`));

// REQ-VG-034-05. Keep preferences in this browser, including in read-only mode.
class PaneDivider extends HTMLElement {
  connectedCallback() {
    const id = this.getAttribute("aria-controls");
    const pane = document.getElementById(id);
    const vertical = this.getAttribute("aria-orientation") === "vertical";
    const reverse = id === "inspector-drawer";
    const axis = vertical ? "width" : "height";
    const coordinate = vertical ? "clientX" : "clientY";
    const direction = reverse ? -1 : 1;
    const size = () => Math.round(pane.getBoundingClientRect()[axis]);
    const key = "vanguard.workbench.pane." + id;
    const min = vertical ? (reverse ? 280 : 140) : 160;
    const maximum = () => {
      if (!vertical) return Math.max(min, Math.round(innerHeight * 0.9));
      const available = pane.parentElement.clientWidth;
      return Math.max(min, reverse ? available - 500 : Math.floor(available * 0.6));
    };
    let preference;
    try { preference = Number(localStorage.getItem(key)); } catch { /* Storage is optional. */ }
    const clamp = n => Math.max(min, Math.min(maximum(), Math.round(n)));
    const apply = () => {
      if (pane.hidden || !pane.parentElement.clientWidth) return;
      pane.style[axis] = preference > 0 && this.offsetWidth ? clamp(preference) + "px" : "";
      this.setAttribute("aria-valuemin", min);
      this.setAttribute("aria-valuemax", maximum());
      this.setAttribute("aria-valuenow", size());
      this.setAttribute("aria-valuetext", size() + " pixels");
    };
    const save = () => {
      try {
        if (preference) localStorage.setItem(key, String(preference));
        else localStorage.removeItem(key);
      } catch { /* Retain the session layout when storage is disabled. */ }
    };
    this.tabIndex = 0;
    this.setAttribute("role", "separator");
    this.title = this.getAttribute("aria-label") + " · Drag or use arrow keys · Double-click or press Enter to reset";
    this.ondblclick = () => { preference = 0; apply(); save(); };
    this.onkeydown = event => {
      const arrows = vertical ? ["ArrowLeft", "ArrowRight"] : ["ArrowUp", "ArrowDown"];
      if (event.key === "Enter") this.ondblclick();
      else if (arrows.includes(event.key)) {
        const step = (event.shiftKey ? 50 : 10) * direction;
        preference = clamp(size() + (event.key === arrows[0] ? -step : step));
        apply();
        save();
      } else return;
      event.preventDefault();
    };
    this.onpointerdown = event => {
      if (!event.isPrimary || event.button !== 0) return;
      this.setPointerCapture(event.pointerId);
      const start = event[coordinate], initial = size();
      this.onpointermove = move => {
        if (move.pointerId !== event.pointerId) return;
        preference = clamp(initial + direction * (move[coordinate] - start));
        apply();
      };
      this.onlostpointercapture = () => { this.onpointermove = null; save(); };
    };
    this.observer = new ResizeObserver(apply);
    this.observer.observe(pane.parentElement);
    this.observer.observe(this);
    window.addEventListener("resize", this.resizePane = apply);
    apply();
  }

  disconnectedCallback() {
    this.observer.disconnect();
    window.removeEventListener("resize", this.resizePane);
  }
}
customElements.define("pane-divider", PaneDivider);
