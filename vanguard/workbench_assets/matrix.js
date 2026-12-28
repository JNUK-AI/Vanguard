import { apiGet, clearChildren, el, getWorkbenchState, inspectRequirement, openInspector, showToast } from "/app.js";

export async function openSourceInspector(relPath, highlightLine = 0) {
  try {
    const data = await apiGet(`/api/source?path=${encodeURIComponent(relPath)}`);
    const container = el("div", { class: "source-stack" });
    const badge = el("span", { class: "badge badge-warn" }, "READ-ONLY SOURCE");
    container.appendChild(badge);
    container.appendChild(el("div", { class: "muted-label" }, `${data.file} (${data.line_count} lines, ${data.bindings.length} bindings)`));
    const viewer = el("div", { id: "source-viewer", class: "source-viewer" });
    const hitLines = new Set((data.bindings || []).map((b) => b.line));
    if (highlightLine > 0) hitLines.add(highlightLine);
    const lines = data.content.split("\n");
    for (let i = 0; i < lines.length; i += 1) {
      const ln = i + 1;
      const row = el("div", { class: hitLines.has(ln) ? "source-line source-line-hit" : "source-line" });
      row.appendChild(el("span", { class: "source-ln" }, String(ln)));
      row.appendChild(el("span", {}, lines[i]));
      viewer.appendChild(row);
    }
    container.append(viewer, el("pane-divider", {"aria-controls":"source-viewer",
      "aria-label":"Resize source height", "aria-orientation":"horizontal"}));
    openInspector(data.file, container);
  } catch (err) {
    showToast(`Source inspection failed: ${err.message}`);
  }
}

export function renderMatrix(snap, globalSearch = "") {
  const statusFilter = document.getElementById("matrix-status-filter").value;
  const subsysSelect = document.getElementById("matrix-subsys-filter");
  const currentSubsys = subsysSelect.value;
  const subsystems = [...new Set(snap.model.requirements.map((r) => r.subsystem).filter(Boolean))].sort();
  if (subsysSelect.options.length !== subsystems.length + 1) {
    clearChildren(subsysSelect);
    subsysSelect.appendChild(el("option", { value: "" }, "All Subsystems"));
    for (const s of subsystems) {
      subsysSelect.appendChild(el("option", { value: s }, s));
    }
    subsysSelect.value = currentSubsys;
  }

  const q = globalSearch.toLowerCase();
  const rows = snap.model.requirements.filter((r) => {
    if (statusFilter && r.status !== statusFilter) return false;
    if (currentSubsys && r.subsystem !== currentSubsys) return false;
    if (!q) return true;
    return r.id.toLowerCase().includes(q) || r.name.toLowerCase().includes(q) || (r.doc_text || "").toLowerCase().includes(q);
  });

  document.getElementById("matrix-count").textContent = `${rows.length} requirements`;
  const tbody = document.getElementById("matrix-tbody");
  clearChildren(tbody);
  for (const r of rows) {
    const tr = el("tr");
    const idTd = el("td");
    const idBtn = el("button", { type: "button", class: "btn btn-sm" }, r.id);
    idBtn.addEventListener("click", () => inspectRequirement(r));
    idTd.appendChild(idBtn);
    tr.appendChild(idTd);
    tr.appendChild(el("td", {}, r.parent_id || "-"));
    tr.appendChild(el("td", {}, r.doc_text || ""));
    const stTd = el("td");
    stTd.appendChild(el("span", { class: `badge badge-${r.status}` }, r.status));
    tr.appendChild(stTd);

    const g = snap.granularity[r.id];
    const gTd = el("td");
    gTd.appendChild(el("span", { class: `badge ${g && g.ok ? "badge-ok" : "badge-err"}` }, g ? `${g.word_count}w` : "-"));
    tr.appendChild(gTd);

    const compTd = el("td");
    const binds = snap.traceability.by_requirement[r.id] || [];
    if (binds.length) {
      const uniqueFiles = [...new Set(binds.map((b) => b.file))];
      for (const file of uniqueFiles.slice(0, 3)) {
        const chip = el("button", { type: "button", class: "btn btn-sm" }, file);
        chip.addEventListener("click", () => openSourceInspector(file, binds.find((b) => b.file === file)?.line || 1));
        compTd.appendChild(chip);
      }
    } else {
      compTd.textContent = r.component || "-";
    }
    tr.appendChild(compTd);
    tbody.appendChild(tr);
  }

  const gaps = document.getElementById("trace-gaps");
  clearChildren(gaps);
  const t = snap.traceability;
  for (const rel of t.orphan_files) {
    const item = el("div", { class: "diag-item diag-warning" });
    item.appendChild(el("span", {}, `Orphan file: ${rel}`));
    const btn = el("button", { type: "button", class: "btn btn-sm" }, "Inspect");
    btn.addEventListener("click", () => openSourceInspector(rel, 1));
    item.appendChild(btn);
    gaps.appendChild(item);
  }
  for (const d of t.dangling_citations) {
    gaps.appendChild(el("div", { class: "diag-item diag-error" }, `Dangling ${d.requirement_id}: ${d.file}:${d.line} (${d.symbol})`));
  }
  for (const tcb of t.tcb_files) {
    const item = el("div", { class: "diag-item" });
    item.appendChild(el("span", {}, `TCB: ${tcb}`));
    item.appendChild(el("span", { class: "badge badge-warn" }, "TCB"));
    gaps.appendChild(item);
  }
  if (!gaps.firstChild) {
    gaps.appendChild(el("div", { class: "diag-item" }, "Zero orphan files or dangling citations."));
  }
}

export function initMatrixView() {
  document.getElementById("matrix-status-filter").addEventListener("change", () => {
    const st = getWorkbenchState();
    if (st.snapshot) renderMatrix(st.snapshot, st.search);
  });
  document.getElementById("matrix-subsys-filter").addEventListener("change", () => {
    const st = getWorkbenchState();
    if (st.snapshot) renderMatrix(st.snapshot, st.search);
  });
}
