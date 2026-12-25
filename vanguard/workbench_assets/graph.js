import { el, getWorkbenchState, inspectRequirement, openInspector, showToast } from "/app.js";
import { openSourceInspector } from "/matrix.js";

const SVG_NS = "http://www.w3.org/2000/svg";
let currentMode = "architecture";
let filterText = "";
let viewBox = { x: 0, y: 0, w: 1100, h: 600 };

function svgEl(tag, attrs = {}) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    node.setAttribute(k, String(v));
  }
  return node;
}

function layoutKey(project) {
  return `vanguard.workbench.layout.${project}.${currentMode}`;
}

function loadPositions(project) {
  try {
    return JSON.parse(localStorage.getItem(layoutKey(project)) || "{}");
  } catch {
    return {};
  }
}

function savePositions(project, positions) {
  try {
    localStorage.setItem(layoutKey(project), JSON.stringify(positions));
  } catch {
    // Ignore storage quota failures.
  }
}

function buildGraphData(snap) {
  const nodes = [];
  const edges = [];
  const model = snap.model;
  if (currentMode === "architecture") {
    for (const n of model.nodes) {
      if (["part_def", "port_def", "action_def"].includes(n.kind)) {
        nodes.push({ id: n.name, label: n.name, sub: n.kind, col: n.kind === "port_def" ? 0 : 1, data: n });
      }
    }
    const ids = new Set(nodes.map((n) => n.id));
    for (const e of model.edges) {
      if (ids.has(e.source) && ids.has(e.target)) edges.push({ from: e.source, to: e.target });
    }
  } else if (currentMode === "dag") {
    const mods = Object.keys(model.dag || {});
    for (const mod of mods) {
      nodes.push({ id: mod, label: mod, sub: "module", col: (model.dag[mod] || []).length === 0 ? 0 : 1, data: { name: mod, deps: model.dag[mod] } });
      for (const dep of model.dag[mod] || []) edges.push({ from: mod, to: dep });
    }
  } else if (currentMode === "requirements") {
    for (const r of model.requirements) {
      nodes.push({ id: r.id, label: r.id, sub: r.status, col: r.parent_id ? 1 : 0, data: r });
      if (r.parent_id) edges.push({ from: r.parent_id, to: r.id });
    }
  } else {
    const seenFiles = new Set();
    for (const r of model.requirements.slice(0, 60)) {
      nodes.push({ id: r.id, label: r.id, sub: r.status, col: 0, data: r });
      if (r.verification_name) {
        const vid = `V:${r.verification_name}`;
        nodes.push({ id: vid, label: r.verification_name, sub: "verify", col: 1, data: r });
        edges.push({ from: r.id, to: vid });
        for (const b of snap.traceability.by_requirement[r.id] || []) {
          const fid = `F:${b.file}`;
          if (!seenFiles.has(fid)) {
            seenFiles.add(fid);
            nodes.push({ id: fid, label: b.file, sub: "RO source", col: 2, data: { file: b.file, line: b.line } });
          }
          edges.push({ from: vid, to: fid });
        }
      }
    }
  }
  const q = filterText.toLowerCase();
  const kept = nodes.filter((n) => !q || n.label.toLowerCase().includes(q) || n.sub.toLowerCase().includes(q));
  const keptIds = new Set(kept.map((n) => n.id));
  return { nodes: kept, edges: edges.filter((e) => keptIds.has(e.from) && keptIds.has(e.to)) };
}

function computePositions(nodes, saved) {
  const cols = {};
  const pos = {};
  for (const n of nodes) {
    const c = n.col || 0;
    const row = cols[c] || 0;
    cols[c] = row + 1;
    pos[n.id] = saved[n.id] || { x: 40 + c * 290, y: 30 + row * 68 };
  }
  return pos;
}

function openNodeDetails(node) {
  if (currentMode === "requirements" || (currentMode === "traceability" && !node.id.startsWith("F:"))) {
    inspectRequirement(node.data);
    return;
  }
  if (node.id.startsWith("F:")) {
    openSourceInspector(node.data.file, node.data.line || 1);
    return;
  }
  const box = el("div", { class: "list-stack" });
  box.appendChild(el("div", {}, `${node.label} (${node.sub})`));
  if (node.data.deps) box.appendChild(el("div", {}, `Deps: ${node.data.deps.join(", ") || "(none)"}`));
  if (node.data.doc) box.appendChild(el("p", {}, node.data.doc));
  openInspector(node.label, box);
}

function updateViewBox(svg) {
  svg.setAttribute("viewBox", `${viewBox.x} ${viewBox.y} ${viewBox.w} ${viewBox.h}`);
}

export function renderGraph(snap, globalSearch = "") {
  const svg = document.getElementById("graph-svg");
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  const oldFilter = filterText;
  if (globalSearch && !filterText) filterText = globalSearch;
  const { nodes, edges } = buildGraphData(snap);
  filterText = oldFilter;
  const saved = loadPositions(snap.project);
  const pos = computePositions(nodes, saved);
  const edgeLayer = svgEl("g");
  const nodeLayer = svgEl("g");
  const edgeRefs = [];

  for (const e of edges) {
    const p1 = pos[e.from];
    const p2 = pos[e.to];
    if (!p1 || !p2) continue;
    const line = svgEl("path", {
      class: "graph-edge",
      d: `M ${p1.x + 190} ${p1.y + 22} L ${p2.x} ${p2.y + 22}`,
    });
    edgeLayer.appendChild(line);
    edgeRefs.push({ line, from: e.from, to: e.to });
  }

  for (const n of nodes) {
    const p = pos[n.id];
    const g = svgEl("g", { class: "graph-node", tabindex: "0", role: "button", "aria-label": `${n.label} ${n.sub}`, transform: `translate(${p.x}, ${p.y})` });
    g.appendChild(svgEl("rect", { width: 190, height: 44 }));
    const t1 = svgEl("text", { x: 10, y: 18 });
    t1.textContent = n.label.slice(0, 26);
    const t2 = svgEl("text", { x: 10, y: 34 });
    t2.textContent = n.sub.slice(0, 26);
    g.appendChild(t1);
    g.appendChild(t2);
    g.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        openNodeDetails(n);
      }
    });
    let dragging = null;
    g.addEventListener("mousedown", (ev) => {
      ev.stopPropagation();
      dragging = { startX: ev.clientX, startY: ev.clientY, origX: p.x, origY: p.y, moved: false };
    });
    window.addEventListener("mousemove", (ev) => {
      if (!dragging) return;
      const dx = ev.clientX - dragging.startX;
      const dy = ev.clientY - dragging.startY;
      if (Math.abs(dx) + Math.abs(dy) > 3) dragging.moved = true;
      p.x = Math.round(dragging.origX + dx);
      p.y = Math.round(dragging.origY + dy);
      g.setAttribute("transform", `translate(${p.x}, ${p.y})`);
      for (const ref of edgeRefs) {
        if (ref.from === n.id || ref.to === n.id) {
          const a = pos[ref.from];
          const b = pos[ref.to];
          ref.line.setAttribute("d", `M ${a.x + 190} ${a.y + 22} L ${b.x} ${b.y + 22}`);
        }
      }
    });
    window.addEventListener("mouseup", () => {
      if (!dragging) return;
      const moved = dragging.moved;
      dragging = null;
      if (moved) {
        saved[n.id] = { x: p.x, y: p.y };
        savePositions(snap.project, saved);
      } else {
        openNodeDetails(n);
      }
    });
    nodeLayer.appendChild(g);
  }
  svg.appendChild(edgeLayer);
  svg.appendChild(nodeLayer);
  updateViewBox(svg);
}

function exportGraphSvg() {
  const svg = document.getElementById("graph-svg");
  const serialiser = new XMLSerializer();
  const blob = new Blob([serialiser.serializeToString(svg)], { type: "image/svg+xml;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `vanguard-${currentMode}.svg`;
  link.click();
  URL.revokeObjectURL(link.href);
  showToast(`Exported ${currentMode} diagram as SVG.`);
}

export function initGraphView() {
  for (const btn of document.querySelectorAll("[data-graph-mode]")) {
    btn.addEventListener("click", () => {
      currentMode = btn.dataset.graphMode;
      for (const other of document.querySelectorAll("[data-graph-mode]")) {
        other.classList.toggle("active", other === btn);
      }
      const st = getWorkbenchState();
      if (st.snapshot) renderGraph(st.snapshot, st.search);
    });
  }
  document.getElementById("graph-filter").addEventListener("input", (ev) => {
    filterText = ev.target.value.trim();
    const st = getWorkbenchState();
    if (st.snapshot) renderGraph(st.snapshot, st.search);
  });
  document.getElementById("btn-zoom-in").addEventListener("click", () => {
    viewBox.w = Math.round(viewBox.w * 0.85);
    viewBox.h = Math.round(viewBox.h * 0.85);
    updateViewBox(document.getElementById("graph-svg"));
  });
  document.getElementById("btn-zoom-out").addEventListener("click", () => {
    viewBox.w = Math.round(viewBox.w * 1.18);
    viewBox.h = Math.round(viewBox.h * 1.18);
    updateViewBox(document.getElementById("graph-svg"));
  });
  document.getElementById("btn-fit-graph").addEventListener("click", () => {
    viewBox = { x: 0, y: 0, w: 1100, h: 600 };
    updateViewBox(document.getElementById("graph-svg"));
  });
  document.getElementById("btn-reset-layout").addEventListener("click", () => {
    const st = getWorkbenchState();
    if (!st.snapshot) return;
    try { localStorage.removeItem(layoutKey(st.snapshot.project)); } catch { /* ignore */ }
    renderGraph(st.snapshot, st.search);
  });
  document.getElementById("btn-export-svg").addEventListener("click", exportGraphSvg);

  const stage = document.getElementById("graph-stage");
  let pan = null;
  stage.addEventListener("mousedown", (ev) => {
    pan = { x: ev.clientX, y: ev.clientY, vx: viewBox.x, vy: viewBox.y };
  });
  window.addEventListener("mousemove", (ev) => {
    if (!pan) return;
    viewBox.x = pan.vx - (ev.clientX - pan.x);
    viewBox.y = pan.vy - (ev.clientY - pan.y);
    updateViewBox(document.getElementById("graph-svg"));
  });
  window.addEventListener("mouseup", () => { pan = null; });
}
