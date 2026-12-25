import { apiGet, apiPost, clearChildren, el, getWorkbenchState, refreshSnapshot, setDirtyDraft, showToast } from "/app.js";

let mode = "structured";
let selectedFile = "";
let expectedSha = "";
let lastValidation = null;

function setMode(nextMode) {
  mode = nextMode;
  document.getElementById("btn-mode-structured").classList.toggle("active", mode === "structured");
  document.getElementById("btn-mode-raw").classList.toggle("active", mode === "raw");
  document.getElementById("editor-structured-pane").hidden = mode !== "structured";
  document.getElementById("editor-raw-pane").hidden = mode !== "raw";
}

function makeField(labelText, id, value = "", isTextarea = false) {
  const wrap = el("div", { class: "form-row" });
  wrap.appendChild(el("label", { class: "field-label", for: id }, labelText));
  const input = isTextarea ? el("textarea", { id, rows: "3" }) : el("input", { id, type: "text" });
  input.value = value;
  input.addEventListener("input", () => setDirtyDraft(true));
  wrap.appendChild(input);
  return wrap;
}

function renderStructuredForm(snap) {
  const pane = document.getElementById("editor-structured-pane");
  clearChildren(pane);
  const opWrap = el("div", { class: "form-row" });
  opWrap.appendChild(el("label", { class: "field-label", for: "edit-op-select" }, "Operation"));
  const opSel = el("select", { id: "edit-op-select" });
  for (const [val, label] of [
    ["update_requirement", "Update Requirement"],
    ["create_requirement", "Create Requirement"],
    ["delete_requirement", "Delete Requirement"],
    ["create_part", "Create Architecture Part"],
    ["update_dag_deps", "Update Module DAG Edges"],
  ]) {
    opSel.appendChild(el("option", { value: val }, label));
  }
  opWrap.appendChild(opSel);
  pane.appendChild(opWrap);
  pane.appendChild(makeField("Requirement ID / Part Name / Module", "edit-id", ""));
  pane.appendChild(makeField("Element Name (for requirements)", "edit-name", ""));
  pane.appendChild(makeField("Parent Requirement Name", "edit-parent", ""));
  pane.appendChild(makeField("Doc Statement (single active shall sentence, <= 25 words)", "edit-doc", "", true));
  pane.appendChild(makeField("DAG Dependencies (comma-separated, for ModuleDagSpec)", "edit-deps", ""));
  const verifFile = snap.model.files.find((f) => f.file.includes("verification"))?.file || "";
  pane.appendChild(makeField("Coordinated Verification File (optional)", "edit-trace-file", verifFile));
}

function buildPayload() {
  if (mode === "raw") {
    return {
      operations: [{ op: "replace_raw", file: selectedFile, content: document.getElementById("raw-sysml-textarea").value }],
      expected_hashes: expectedSha ? { [selectedFile]: expectedSha } : {},
    };
  }
  const op = document.getElementById("edit-op-select").value;
  const id = document.getElementById("edit-id").value.trim();
  const name = document.getElementById("edit-name").value.trim();
  const parent = document.getElementById("edit-parent").value.trim();
  const doc = document.getElementById("edit-doc").value.trim();
  const deps = document.getElementById("edit-deps").value.split(",").map((d) => d.trim()).filter(Boolean);
  const traceFile = document.getElementById("edit-trace-file").value.trim();
  if (op === "update_dag_deps") {
    return { operations: [{ op, file: selectedFile, module: id, deps }] };
  }
  if (op === "create_part") {
    return { operations: [{ op, file: selectedFile, name: id, doc_text: doc }] };
  }
  const entry = { op, file: selectedFile, id, name: name || id, parent_name: parent, doc_text: doc };
  if (traceFile) entry.trace_file = traceFile;
  return { operations: [entry] };
}

function renderDiff(diffs) {
  const pre = document.getElementById("editor-diff-view");
  clearChildren(pre);
  const text = (diffs || []).filter((d) => d.changed).map((d) => d.diff).join("\n\n");
  if (!text) {
    pre.textContent = "No textual changes.";
    return;
  }
  for (const line of text.split("\n")) {
    const cls = line.startsWith("+") && !line.startsWith("+++") ? "diff-line-add" : line.startsWith("-") && !line.startsWith("---") ? "diff-line-del" : "";
    pre.appendChild(el("span", cls ? { class: cls } : {}, `${line}\n`));
  }
}

function renderValidation(val, impact) {
  lastValidation = val;
  const badges = document.getElementById("editor-gate-badges");
  clearChildren(badges);
  if (val) {
    for (const [gate, passed] of Object.entries(val.gates || {})) {
      badges.appendChild(el("span", { class: `badge ${passed ? "badge-ok" : "badge-err"}` }, `${gate}: ${passed ? "PASS" : "FAIL"}`));
    }
    badges.appendChild(el("span", { class: "badge badge-info" }, `${val.elapsed_ms} ms`));
  }
  const sum = document.getElementById("editor-impact-summary");
  clearChildren(sum);
  if (impact) {
    sum.appendChild(el("div", { class: "list-item" }, `Modified reqs: ${(impact.requirements_modified || []).join(", ") || "none"}`));
    sum.appendChild(el("div", { class: "list-item" }, `Affected source bindings: ${(impact.affected_source_bindings || []).length}`));
  }
  for (const err of (val && val.errors) || []) {
    sum.appendChild(el("div", { class: "diag-item diag-error" }, err));
  }
  document.getElementById("btn-save-draft").hidden = !val || val.ok || getWorkbenchState().readOnly;
}

async function loadRawFile(relPath) {
  selectedFile = relPath;
  const data = await apiGet(`/api/file?path=${encodeURIComponent(relPath)}`);
  expectedSha = data.sha256;
  document.getElementById("raw-sysml-textarea").value = data.content;
  document.getElementById("raw-sha-info").textContent = `SHA256: ${expectedSha.slice(0, 16)}...`;
}

async function runPreview() {
  try {
    const res = await apiPost("/api/preview", buildPayload());
    if (!res.ok) {
      showToast(res.data.error || "Preview failed");
      return;
    }
    renderDiff(res.data.diffs);
    renderValidation(res.data.validation, res.data.impact);
  } catch (err) {
    showToast(`Preview failed: ${err.message}`);
  }
}

async function submitSave(allowDraft) {
  if (allowDraft && !window.confirm("Save draft and bypass soft validation gates? Path containment and SHA256 checks still apply.")) {
    return;
  }
  const payload = { ...buildPayload(), allow_draft: allowDraft };
  const res = await apiPost("/api/save", payload);
  if (res.data.validation) renderValidation(res.data.validation, null);
  if (!res.ok) {
    showToast(res.status === 409 ? "SHA256 conflict: reload before saving." : (res.data.errors?.[0] || res.data.error || "Save blocked"));
    return;
  }
  showToast(`Saved ${res.data.written.join(", ")}.`);
  await refreshSnapshot(true);
  if (selectedFile) await loadRawFile(selectedFile);
}

export async function openEditorForFile(relPath) {
  document.getElementById("editor-file-select").value = relPath;
  await loadRawFile(relPath);
  setMode("raw");
}

export async function openEditorForRequirement(req) {
  document.getElementById("editor-file-select").value = req.file;
  await loadRawFile(req.file);
  setMode("structured");
  document.getElementById("edit-op-select").value = "update_requirement";
  document.getElementById("edit-id").value = req.id;
  document.getElementById("edit-name").value = req.name;
  document.getElementById("edit-parent").value = req.parent_id ? (getWorkbenchState().snapshot.model.requirements.find((r) => r.id === req.parent_id)?.name || "") : "";
  document.getElementById("edit-doc").value = req.doc_text || "";
}

export function renderEditor(snap) {
  const sel = document.getElementById("editor-file-select");
  if (!sel.options.length) {
    for (const f of snap.model.files) {
      sel.appendChild(el("option", { value: f.file }, f.file));
    }
    if (snap.model.files.length && !selectedFile) {
      selectedFile = snap.model.files[0].file;
      loadRawFile(selectedFile).catch(() => {});
    }
  }
  if (!document.getElementById("edit-op-select")) renderStructuredForm(snap);
  const ro = Boolean(snap.read_only);
  document.getElementById("btn-save-strict").disabled = ro;
  document.getElementById("btn-preview-edit").disabled = ro;
  if (ro) document.getElementById("btn-save-draft").hidden = true;
  if (lastValidation && !lastValidation.ok && !ro) document.getElementById("btn-save-draft").hidden = false;
}

export function initEditorView() {
  document.getElementById("btn-mode-structured").addEventListener("click", () => setMode("structured"));
  document.getElementById("btn-mode-raw").addEventListener("click", () => setMode("raw"));
  document.getElementById("editor-file-select").addEventListener("change", (ev) => {
    loadRawFile(ev.target.value).catch((err) => showToast(err.message));
  });
  document.getElementById("raw-sysml-textarea").addEventListener("input", () => setDirtyDraft(true));
  document.getElementById("btn-preview-edit").addEventListener("click", runPreview);
  document.getElementById("btn-save-strict").addEventListener("click", () => submitSave(false));
  document.getElementById("btn-save-draft").addEventListener("click", () => submitSave(true));
}
