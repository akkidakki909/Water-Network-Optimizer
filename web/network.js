let nodes = [], pipes = [], base = null, res = null, timer = null;
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const nm = id => (nodes.find(n => n.id === id) || {name: '?'}).name;
const say = t => { $('msg').textContent = t || ''; };

async function load() {
  const d = await (await fetch('/api/network/default')).json();
  base = JSON.stringify(d); apply(d);
}
function apply(d) {
  nodes = d.nodes.map(n => ({...n})); pipes = d.pipes.map(p => ({...p}));
  $('note').textContent = d.note || ''; build(); solve();
}
function solve() { clearTimeout(timer); timer = setTimeout(run, 200); }
async function run() {
  const k = $('k').value;
  try {
    const r = await fetch('/api/solve', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({nodes: nodes.map(n => ({id: n.id, type: n.type, amount: n.amount})), pipes, k: k === '' ? null : +k})});
    const j = await r.json();
    if (!r.ok) { say(j.error || 'Solver error'); return; }
    res = j; say(''); show();
  } catch (e) { say('Server not reachable: ' + e.message); }
}

function build() {
  const opts = nodes.map(n => `<option value="${n.id}">${esc(n.name)}</option>`).join('');
  $('pf').innerHTML = opts; $('pt').innerHTML = opts;
  const amt = n => `<input type="number" min="0" value="${n.amount}" data-n="${n.id}">`;
  $('wt').innerHTML = '<tr><th>Ward</th><th>Demand</th><th>Delivered</th><th>Met</th><th></th></tr>' +
    nodes.filter(n => n.type === 'ward').map(n => `<tr><td>${esc(n.name)}</td><td>${amt(n)}</td><td id="dl${n.id}">-</td><td><div class="meter"><i id="mt${n.id}"></i></div></td><td><button data-dn="${n.id}">x</button></td></tr>`).join('');
  $('nt2').innerHTML = '<tr><th>Node</th><th>Type</th><th>Supply</th><th></th></tr>' +
    nodes.filter(n => n.type !== 'ward').map(n => `<tr><td>${esc(n.name)}</td><td>${n.type}</td><td>${n.type === 'source' ? amt(n) : '-'}</td><td><button data-dn="${n.id}">x</button></td></tr>`).join('');
  $('pt2').innerHTML = '<tr><th>From</th><th>To</th><th>Cap</th><th>Cost</th><th>Flow</th><th></th></tr>' +
    pipes.map((p, i) => `<tr><td>${esc(nm(p.from))}</td><td>${esc(nm(p.to))}</td><td><input type="number" min="0" value="${p.cap}" data-pc="${i}"></td><td><input type="number" min="0" value="${p.cost}" data-pw="${i}"></td><td id="pf${i}">-</td><td><button data-dp="${i}">x</button></td></tr>`).join('');
  drawSvg();
}

function show() {
  const v = res[$('view').value], dem = nodes.filter(n => n.type === 'ward');
  const tot = dem.reduce((a, n) => a + n.amount, 0), got = dem.reduce((a, n) => a + (v.node_demands[n.id] || 0), 0);
  $('t-max').textContent = res.maxflow.flow; $('t-min').textContent = res.mcmf.flow;
  $('t-cmax').textContent = res.maxflow.cost; $('t-cmin').textContent = res.mcmf.cost;
  $('t-dem').textContent = tot; $('t-short').textContent = tot - got;
  dem.forEach(n => {
    const g = v.node_demands[n.id] || 0, f = n.amount ? g / n.amount : 1;
    $('dl' + n.id).textContent = g;
    const m = $('mt' + n.id); m.style.width = Math.min(100, f * 100) + '%';
    m.style.background = f >= 0.999 ? 'var(--col-emerald)' : f > 0.7 ? 'var(--col-amber)' : 'var(--col-crimson)';
  });
  v.pipes.forEach((p, i) => { const c = $('pf' + i); if (c) c.textContent = p.flow; });
  drawSvg();
}

function drawSvg() {
  const W = 1000, layers = [0, 1, 2, 3], by = {}, pos = {};
  layers.forEach(l => by[l] = nodes.filter(n => n.layer === l));
  const H = Math.max(520, Math.max(...layers.map(l => by[l].length)) * 30 + 40);
  layers.forEach(l => by[l].forEach((n, i) => pos[n.id] = [90 + l * 270, (i + 1) * H / (by[l].length + 1)]));
  const v = res ? res[$('view').value] : null;
  let s = `<svg id="svg" viewBox="0 0 ${W} ${H}" width="100%" style="min-width:760px">`;
  pipes.forEach((p, i) => {
    const a = pos[p.from], b = pos[p.to]; if (!a || !b) return;
    const f = v && v.pipes[i] ? v.pipes[i].flow : 0, u = p.cap ? f / p.cap : 0;
    const col = f === 0 ? '#374151' : u >= 0.999 ? '#ef4444' : u > 0.7 ? '#f59e0b' : '#10b981';
    s += `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${col}" stroke-width="${1 + Math.min(5, f / 150)}" opacity="0.85"><title>${esc(nm(p.from))} to ${esc(nm(p.to))}: ${f}/${p.cap}</title></line>`;
  });
  nodes.forEach(n => {
    const [x, y] = pos[n.id], c = n.type === 'source' ? '#38bdf8' : n.type === 'ward' ? '#10b981' : '#6366f1';
    const left = n.layer === 3;
    s += `<circle cx="${x}" cy="${y}" r="7" fill="${c}"/><text x="${left ? x + 12 : x - 12}" y="${y + 4}" text-anchor="${left ? 'start' : 'end'}" font-size="11" fill="#9ca3af">${esc(n.name)}</text>`;
  });
  $('svg').outerHTML = s + '</svg>';
}

document.addEventListener('input', e => {
  const t = e.target;
  if (t.dataset.n) nodes.find(n => n.id === +t.dataset.n).amount = Math.max(0, +t.value || 0);
  else if (t.dataset.pc) pipes[+t.dataset.pc].cap = Math.max(0, +t.value || 0);
  else if (t.dataset.pw) pipes[+t.dataset.pw].cost = Math.max(0, +t.value || 0);
  else return;
  solve();
});
document.addEventListener('click', e => {
  const t = e.target;
  if (t.dataset.dn) { const id = +t.dataset.dn; nodes = nodes.filter(n => n.id !== id); pipes = pipes.filter(p => p.from !== id && p.to !== id); build(); solve(); }
  if (t.dataset.dp) { pipes.splice(+t.dataset.dp, 1); build(); solve(); }
});
$('addn').onclick = () => {
  const name = $('nn').value.trim(), type = $('nt').value;
  if (!name) { say('Give the node a name.'); return; }
  nodes.push({id: Math.max(0, ...nodes.map(n => n.id)) + 1, name, type, layer: type === 'source' ? 0 : type === 'ward' ? 3 : 2, amount: +$('na').value || 0});
  $('nn').value = ''; $('na').value = ''; say('Node added. Now add a pipe to connect it.'); build(); solve();
};
$('addp').onclick = () => {
  const f = +$('pf').value, t = +$('pt').value;
  if (f === t) { say('Pick two different nodes.'); return; }
  pipes.push({from: f, to: t, cap: +$('pc').value || 0, cost: +$('pw').value || 0});
  $('pc').value = ''; $('pw').value = ''; say(''); build(); solve();
};
$('view').onchange = show; $('k').oninput = solve;
$('reset').onclick = () => apply(JSON.parse(base));
$('ml').onclick = async () => {
  if (!$('d').value) { say('Pick a date first.'); return; }
  try {
    const r = await fetch('/api/ml/predict', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({date: $('d').value, temp: +$('tp').value, rainfall: +$('rn').value, is_holiday: $('hol').checked ? 1 : 0})});
    const j = await r.json();
    if (!r.ok) { say(j.error || 'ML error'); return; }
    let n = 0;
    j.predictions.forEach(p => { const w = nodes.find(x => x.type === 'ward' && x.name === p.ward); if (w) { w.amount = Math.round(p.demand_litres / 1e6); n++; } });
    say('Loaded ML forecast into ' + n + ' wards.'); build(); solve();
  } catch (e) { say('ML request failed: ' + e.message); }
};
$('d').value = new Date().toISOString().slice(0, 10);
load();
