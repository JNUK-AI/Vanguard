const find = selector => document.querySelector(selector);
const pause = () => new Promise(resolve => setTimeout(resolve,60));
async function waitFor(test, stage) {
  for(let i=0; i<300; i++) {
    if(test()) return;
    await pause();
  }
  throw new Error(stage+" "+find("#explorer").textContent.slice(0,100)+" "+find("#status-toast").textContent);
}
// WS-07. Budget 16.7 ms per 100 selection pairs and 32 KiB of generated rules.
async function measureRules() {
  const rules = await import('/rules.mjs');
  const bytes = await (await fetch('/rules.mjs')).arrayBuffer();
  const {instance} = await WebAssembly.instantiate(await (await fetch('/scene.wasm')).arrayBuffer());
  const api = instance.exports;
  for(let i=1; i<=100; ++i) if(!api.addNode(i,7)) throw Error("baseline node");
  const results=[];
  for(let batch=0; batch<51; ++batch) {
    const start=performance.now();
    for(let i=1; i<=100; ++i) {
      if(!rules.select({select:n=>!!api.change(1,n,1)},i) ||
         !rules.highlight({highlight:n=>!!api.change(4,n,4)},i)) throw Error("baseline command");
    }
    if(batch) results.push(performance.now()-start);
  }
  results.sort((a,b)=>a-b);
  return JSON.stringify({bytes:bytes.byteLength,p95ms:results[47],maxms:results[49],browser:navigator.userAgent});
}

// REQ-VG-034-05. Measure actual layout with a source document open.
async function checkPanes() {
  for (const [id,axis,key] of [
    ["inspector-drawer","width","ArrowLeft"], ["explorer-side","width","ArrowRight"],
    ["explorer-panes","height","ArrowDown"], ["source-viewer","height","ArrowDown"]
  ]) {
    const pane=find("#"+id);
    const grip=find('[role="separator"][aria-controls="'+id+'"]');
    if(!grip || !grip.offsetWidth) throw Error("Missing divider "+id);
    const size=()=>Math.round(pane.getBoundingClientRect()[axis]);
    const before=size();
    grip.dispatchEvent(new KeyboardEvent("keydown",{key,bubbles:true}));
    if(size()<=before) throw Error("Cannot enlarge "+id+" "+before+" to "+size());
    grip.dispatchEvent(new MouseEvent("dblclick",{bubbles:true}));
    if(size()!==before) throw Error("Cannot reset "+id);
  }
  await pause();
}

async function run() {
  const ref = await (await fetch("/reference.json")).json();
  const leaf=ref.leaf.id;
  await waitFor(()=>find("#project-meta").textContent.toLowerCase().includes("centurion"),"snapshot");
  find("#tab-graph").click();
  find('[data-graph-mode="explorer"]').click();
  const input=find("#graph-filter");
  input.value=leaf;
  input.dispatchEvent(new Event("input"));
  const current=()=>find(".explorer-detail strong")?.textContent;
  await waitFor(()=>current()===leaf,"trace");
  const links=()=>Array.from(document.querySelectorAll(".explorer-link button"));
  const target=btn=>btn.textContent.split(" · ")[1];
  const follow=key=>links().find(btn=>target(btn)===key).click();
  const expected=[ref.parent.id,...Object.values(ref.bindings)].sort();
  const observed=links().map(target).sort();
  if(JSON.stringify(expected)!==JSON.stringify(observed)) throw Error("Unexpected neighbours "+observed);
  if(!find(".explorer-detail").textContent.includes("Unconfirmed")) throw Error("Missing evidence label");
  for(const key of [ref.bindings.component,ref.bindings.runtimeTest]){
    follow(key);
    find(".explorer-detail .explorer-bar button").click();
    await waitFor(()=>find("#inspector-title").textContent===key && find(".source-viewer"),key);
    await checkPanes();
    find("#btn-close-inspector").click();
    follow(leaf);
  }
  follow(ref.parent.id);
  if(current()!==ref.parent.id) throw Error("Parent");
  follow(leaf);
  const canvas=find(".explorer-map canvas");
  await pause();
  if(!canvas.width || !canvas.height) throw Error("Empty canvas");
  const center=canvas.getContext("2d").getImageData(canvas.width/2,canvas.height/2,1,1).data;
  if(!center[3]) throw Error("No focused card");
  find('[data-graph-mode="projects"]').click();
  await waitFor(()=>current()==="Vanguard","project map");
  follow("Vanguard verifies Warspite");
  const capture=await (await fetch("/projects.json")).json();
  const checks=capture.nodes.filter(n=>n.kind==="check");
  if(!checks.length) throw Error("No archived gate results");
  for(const check of checks) {
    if(!links().some(b=>target(b)===check.id)) throw Error("Missing check "+check.id);
  }
  follow(checks[0].id);
  const detail=find(".explorer-detail").textContent;
  if(!detail.includes(checks[0].description) || !detail.includes("source ") || !detail.includes("run "))
    throw Error("Incomplete check identity");
  follow("Vanguard verifies Warspite");
  follow("Warspite");
  follow("Warspite implements Vanguard");
  if(!find(".explorer-detail").textContent.includes("Gap")) throw Error("Absent evidence gap");
  find('[data-graph-mode="explorer"]').click();
  await waitFor(()=>current() && current()!=="Warspite implements Vanguard","return from projects");
  return "PASS "+checks.length+" checks "+ref.revision+" "+leaf+" "+observed.join(", ")+" "+await measureRules();
}
try {
  await fetch("/result?"+encodeURIComponent(await run()));
} catch(error) {
  await fetch("/result?"+encodeURIComponent(String(error)+" "+error.stack));
}
