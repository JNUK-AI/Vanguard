// REQ-VG-034-01 through REQ-VG-034-04. No ambient script capabilities.
import * as rules from './rules.mjs';

export async function createScene(graph, bytes) {
  if (graph.version !== 1) throw new Error('Unsupported diagram version');
  const {instance} = await WebAssembly.instantiate(bytes);
  const api = instance.exports;
  const nodes = new Map();
  const unresolved = new Set(graph.unresolved);
  for (const node of graph.nodes) {
    const index = nodes.size + 1;
    if (nodes.has(node.id) || !api.addNode(index, 1)) throw new Error('Invalid identifier or diagram capacity exceeded');
    nodes.set(node.id, {...node, index, incident: [], outgoing: []});
  }
  for (const edge of graph.edges) {
    const a = nodes.get(edge.source), b = nodes.get(edge.target);
    if (!a) unresolved.add(edge.source);
    if (!b) unresolved.add(edge.target);
    a?.incident.push(edge);
    if (a !== b) b?.incident.push(edge);
    if (!a || !b) continue;
    if (api.addLink(a.index, b.index)) throw new Error('Diagram edge capacity exceeded');
    a.outgoing.push(b.id);
  }
  api.arrange();
  const ids = [...nodes.keys()];
  function search(text) {
    const q = text.trim().toLowerCase();
    const matches = ids.filter(id => id.toLowerCase().includes(q) || nodes.get(id).name?.toLowerCase().includes(q));
    if (nodes.has(text)) return [text, ...matches.filter(id => id !== text)];
    return matches;
  }
  function focus(id) {
    const index = nodes.get(id)?.index;
    if (!index) return false;
    return rules.select({select: n => !!api.change(1,n,1)}, index) &&
      rules.highlight({highlight: n => !!api.change(4,n,4)}, index);
  }
  function impact(id) {
    const root = nodes.get(id);
    const direct = new Set(root.outgoing);
    const seen = new Set([id, ...direct]);
    const queue = [...direct];
    for (let i=0; i<queue.length; i++) {
      for (const next of nodes.get(queue[i]).outgoing) {
        if (!seen.has(next)) { seen.add(next); queue.push(next); }
      }
    }
    return queue.filter(next => !direct.has(next));
  }
  const links = id => nodes.get(id)?.incident ?? [];
  const enable = visible => rules.filter({filter: bits => !!api.change(2,bits,2)}, visible ? 7 : 0);
  return {api, ids, nodes, search, focus, links, impact, enable, unresolved: [...unresolved]};
}
