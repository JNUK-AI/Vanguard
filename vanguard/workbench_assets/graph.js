import { createScene } from "./explorer.mjs";
import { apiGet, el, getWorkbenchState, inspectRequirement, openInspector, showToast } from "/app.js";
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
    for (const r of model.requirements) {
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
  const exploring = ["explorer", "projects"].includes(currentMode);
  const panel = document.getElementById("explorer");
  panel.hidden = !exploring;
  for (const selector of ["#graph-stage", "#view-graph .hint", "#btn-export-svg", "#btn-reset-layout"]) {
    document.querySelector(selector).hidden = exploring;
  }
  if (exploring) { openExplorer(panel, snap, filterText || globalSearch); return; }
  explorerRequest++;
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
      if (currentMode !== btn.dataset.graphMode) {
        filterText = "";
        document.getElementById("graph-filter").value = "";
      }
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
    if (["explorer", "projects"].includes(currentMode)) return explorer?.zoom(1);
    viewBox.w = Math.round(viewBox.w * 0.85);
    viewBox.h = Math.round(viewBox.h * 0.85);
    updateViewBox(document.getElementById("graph-svg"));
  });
  document.getElementById("btn-zoom-out").addEventListener("click", () => {
    if (["explorer", "projects"].includes(currentMode)) return explorer?.zoom(-1);
    viewBox.w = Math.round(viewBox.w * 1.18);
    viewBox.h = Math.round(viewBox.h * 1.18);
    updateViewBox(document.getElementById("graph-svg"));
  });
  document.getElementById("btn-fit-graph").addEventListener("click", () => {
    if (["explorer", "projects"].includes(currentMode)) return explorer?.reset();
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

// REQ-VG-034-01 to REQ-VG-034-04. Keep search independent of the visible neighbourhood.
let explorer;
let explorerRequest = 0;
async function openExplorer(panel, snap, query) {
  const request = ++explorerRequest;
  try {
    const projects = currentMode === "projects";
    const key = projects ? "projects" : "workspace:"+snap.revision;
    if (explorer?.key !== key || !panel.querySelector("canvas")) {
      panel.textContent = "Loading the workspace graph…";
      const [graph, response] = await Promise.all([
        projects ? fetch("/projects.json").then(r => r.json()) : apiGet("/api/explorer"), fetch("/scene.wasm")
      ]);
      if (!response.ok) throw new Error("Orion module unavailable");
      const scene = await createScene(graph, await response.arrayBuffer());
      if (request !== explorerRequest) return;
      explorer?.dispose();
      explorer = mountExplorer(panel, scene, graph.revision, key);
    }
    explorer.search(query);
  } catch (error) {
    if (request === explorerRequest) panel.textContent = error.message;
  }
}

function command(text, action, title = text) {
  const button = el("button", {type:"button", class:"btn btn-sm", title}, text);
  button.addEventListener("click", action);
  return button;
}

function mountExplorer(panel, scene, revision, key) {
  const {api,nodes,ids} = scene;
  let selected = ids[0], query = "", group = "All", prior = [];
  const roles = new Map();
  for (const node of nodes.values()) {
    roles.set(node.id, key === "projects" ?
      ({project:"Projects",relationship:"Relationships",check:"Checks"})[node.kind] :
      node.kind === "requirement" ? "Requirements" :
      node.incident.some(e => e.kind === "component") ? "Components" : "Evidence");
  }
  const list = el("div",{class:"explorer-list"});
  const detail = el("div",{class:"explorer-detail"});
  const bar = el("div",{class:"explorer-bar"});
  const canvas = el("canvas",{"aria-label":"Declared neighbours. Drag to pan or use the link list.",tabindex:0});
  const viewport = el("div",{class:"explorer-map"});
  const matches = el("span",{"aria-live":"polite"});
  const sidebar = el("div",{class:"explorer-side"});
  const panes = el("div",{class:"explorer-panes"});
  const back = command("← Back", () => {
    const old = prior.pop();
    if (old) focus(old.id,old.camera);
  });
  const groups = key === "projects" ? ["Projects","Relationships","Checks"] : ["Components","Requirements","Evidence"];
  for (const name of ["All",...groups]) {
    const button = command(name, () => { group = name; search(query); });
    button.dataset.category = name;
    bar.append(button);
  }
  bar.append(matches,back);
  sidebar.append(list);
  viewport.append(canvas);
  sidebar.id = "explorer-side";
  panes.id = "explorer-panes";
  panes.append(sidebar,el("pane-divider", {"aria-controls":sidebar.id,
    "aria-label":"Resize result list width","aria-orientation":"vertical"}),viewport);
  panel.replaceChildren(bar,panes,el("pane-divider", {"aria-controls":panes.id,
    "aria-label":"Resize explorer height","aria-orientation":"horizontal"}),detail);
  const context = canvas.getContext("2d");
  const camera = () => [0,1,2].map(axis => api.coordinate(0,axis));
  function move(x,y,z) {
    api.positionCamera(Math.round(x),Math.round(y),Math.max(1,Math.min(16,z)));
    draw();
  }
  function reset() { move(0,0,1); }
  function zoom(delta,x=canvas.clientWidth/2,y=canvas.clientHeight/2) {
    const [left,top,z] = camera();
    const next = Math.max(1,Math.min(16,z+delta));
    move(x-(x-left)*next/z,y-(y-top)*next/z,next);
  }
  function draw() {
    const width=canvas.clientWidth, height=canvas.clientHeight;
    if (!width || !height || !selected) return;
    const ratio=window.devicePixelRatio || 1;
    canvas.width=Math.round(width*ratio);
    canvas.height=Math.round(height*ratio);
    context.scale(ratio,ratio);
    api.resize(width,height);
    const accent = "#62d6bf";
    const other = "#89baff";
    const cx = Math.round(width/2-100), cy = Math.round(height/2-27);
    const links = scene.links(selected);
    const left = [...new Set(links.filter(e=>e.target===selected).map(e=>e.source))];
    const right = [...new Set(links.filter(e=>e.source===selected).map(e=>e.target))];
    const spacing=Math.max(222,Math.round(width/3));
    const cards=[];
    function queue(id,x,y) {
      const node=nodes.get(id);
      if (!node || !api.paint(node.index,x,y)) return;
      const [a,b,c,d]=[0,1,2,3].map(api.bound);
      cards.push({id,a,b,w:c-a,h:d-b});
    }
    for(const [column,sign] of [[left,-1],[right,1]]) {
      column.forEach((id,i) => queue(id,cx+sign*spacing,cy+Math.round((i-(column.length-1)/2)*72)));
    }
    queue(selected,cx,cy);
    const centre=cards.find(c=>c.id===selected);
    if (centre) for (const card of cards) {
      if(card===centre) continue;
      const from=card.a<centre.a ? card:centre;
      const to=from===card ? centre:card;
      context.beginPath();
      context.moveTo(from.a+from.w,from.b+from.h/2);
      const mid=(from.a+from.w+to.a)/2;
      context.bezierCurveTo(mid,from.b+from.h/2,mid,to.b+to.h/2,to.a,to.b+to.h/2);
      context.strokeStyle="#537296"; context.stroke();
    }
    for (const {id,a,b,w,h} of cards) {
      const chosen=id===selected, scale=w/200;
      context.fillStyle=chosen?"#123b3c":"#192d44";
      context.strokeStyle=chosen?accent:"#395577";
      context.beginPath(); context.roundRect(a+.5,b+.5,w-1,h-1,8); context.fill();context.stroke();
      context.fillStyle=chosen?accent:other;
      context.font="600 "+10*scale+"px system-ui";
      context.fillText(roles.get(id).toUpperCase(),a+12*scale,b+19*scale);
      context.font=13*scale+"px monospace";
      context.fillStyle="#e6eff9";
      const label=id.split("/").at(-1);
      context.fillText(label.length>22?label.slice(0,21)+"…":label,a+12*scale,b+39*scale,w-24*scale);
    }
  }
  function focus(id, restored) {
    if (!scene.focus(id)) return;
    if (!restored && selected && selected!==id) prior.push({id:selected,camera:camera()});
    selected=id;
    back.disabled=!prior.length;
    const node=nodes.get(id);
    const head=el("div",{class:"explorer-bar"});
    head.append(el("strong",{},id));
    if(node.path) head.append(command("Open source",()=>openSourceInspector(node.path,node.line||1),node.path));
    detail.replaceChildren(head);
    if(node.description) detail.append(el("p",{},node.description));
    detail.append(el("p",{class:"muted-label"},"Snapshot "+revision+(node.path?" · "+node.path:" · archived project map")+(node.line?" · line "+node.line:"")));
    const links=scene.links(id);
    detail.append(el("strong",{},"Declared links · "+links.length));
    for (const edge of links) {
      const incoming=edge.target===id;
      const target=incoming?edge.source:edge.target;
      const label=(incoming?"← ":"→ ")+edge.kind+" · "+target;
      const row=el("div",{class:"explorer-link"});
      if(nodes.has(target)) row.append(command(label,()=>focus(target)));
      else row.append(el("span",{},label+" · unresolved"));
      if(edge.evidence) {
        const status=edge.evidence==="missing"?"Unconfirmed":edge.evidence;
        row.append(el("span",{class:"badge"},status+(edge.result_revision?" · "+edge.result_revision:"")));
      }
      detail.append(row);
    }
    const inferred=scene.impact(id);
    if(inferred.length) {
      const section=el("details");
      section.append(el("summary",{},"Inferred downstream impact · "+inferred.length));
      for(const target of inferred) section.append(command(target,()=>focus(target)));
      detail.append(section);
    }
    if(restored) move(...restored); else reset();
  }
  function search(text) {
    query=text;
    const found=scene.search(text).filter(id=>group==="All" || roles.get(id)===group);
    for(const button of bar.querySelectorAll("[data-category]"))
      button.setAttribute("aria-pressed",String(button.dataset.category===group));
    matches.textContent=found.length+" matches"+(scene.unresolved.length?" · "+scene.unresolved.length+" unresolved":"");
    list.replaceChildren();
    for(const id of found) list.append(command(id.split("/").at(-1),()=>focus(id),id));
    scene.enable(found.length>0);
    if(found.length && (!found.includes(selected) || found[0]===text.trim() || !detail.querySelector("strong"))) focus(found[0]);
    else if (!found.length) detail.textContent="No matching identifiers. Change the search or view.";
    draw();
  }
  let drag;
  canvas.onpointerdown=e=>{
    canvas.setPointerCapture(e.pointerId);
    drag=[e.clientX,e.clientY,...camera()];
  };
  canvas.onpointermove=e=>{
    if(drag) move(drag[2]+e.clientX-drag[0],drag[3]+e.clientY-drag[1],drag[4]);
  };
  canvas.onpointerup=e=>{
    if(drag && Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<4) {
      const hit=api.hit(Math.floor(e.offsetX),Math.floor(e.offsetY));
      if(hit) focus(ids[hit-1]);
    }
    drag=null;
  };
  canvas.onpointercancel=()=>{drag=null;};
  canvas.onwheel=e=>{e.preventDefault();zoom(e.deltaY<0?1:-1,e.offsetX,e.offsetY);};
  canvas.onkeydown=e=>{
    const offset={ArrowLeft:[36,0],ArrowRight:[-36,0],ArrowUp:[0,36],ArrowDown:[0,-36]}[e.key];
    if(offset){e.preventDefault();const [x,y,z]=camera();move(x+offset[0],y+offset[1],z);}
  };
  const observer=new ResizeObserver(draw);
  observer.observe(viewport);
  return {key,revision,search,zoom,reset,dispose:()=>observer.disconnect()};
}
