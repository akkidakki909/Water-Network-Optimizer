/**
 * HydroGrid SCADA Control Console // Web Client Architecture
 * 
 * Manages:
 * 1. City Switcher Tabs (Pune Hydraulic Network vs. Mumbai BMC ML Forecast)
 * 2. Pune Network Optimization:
 *    - Node coordinate computation by layer
 *    - Dynamic SVG schematic rendering with color-coded utilization & hover tooltips
 *    - Pipe-click auto-population into Burst Simulator
 *    - Subprocess-backed solvers (Dinic, Edmonds-Karp, SPFA, Dijkstra)
 *    - Side-by-side Dual-Solver Comparison modal
 *    - Pipe burst simulator & live rerouting
 *    - Live conduit telemetry table with text filter
 * 3. Mumbai BMC Census ML Forecast:
 *    - Weather & holiday scenario simulation via trained GradientBoosting model
 *    - Aggregate ML city totals (in ML and Litres)
 *    - Horizontal CSS Bar Chart proportional distribution
 *    - Sortable 24-Ward Census Demand Table
 *    - Collapsible Model Accuracy Benchmark Table
 */

// Backend location. Works when the page is served by Flask (same origin) AND when
// index.html is opened from disk / Live Server (then we talk to Flask on :5000, CORS is enabled).
const API_BASE = (location.protocol.startsWith('http') && location.port === '5000') ? '' : 'http://127.0.0.1:5000';

// Parse a fetch Response as JSON, turning HTML error pages into readable messages.
async function readJson(res) {
  const text = await res.text();
  try { return JSON.parse(text); }
  catch (e) { return { error: `Server returned HTTP ${res.status} with a non-JSON body. Check the terminal running server/app.py.` }; }
}

// Real backend health (replaces the old hard-coded READY / LOADED chips).
async function checkBackend() {
  const chips = document.querySelectorAll('.status-chip');
  const setChip = (i, ok, text) => {
    if (!chips[i]) return;
    chips[i].lastChild.textContent = ' ' + text;
    chips[i].classList.toggle('chip-bad', !ok);
  };
  let banner = document.getElementById('backend-banner');
  try {
    const res = await fetch(API_BASE + '/api/health');
    const h = await res.json();
    setChip(0, h.cpp_ok, h.cpp_ok ? 'C++ SOLVER: READY' : 'C++ SOLVER: ERROR');
    setChip(1, h.ml_ok, h.ml_ok ? 'ML ENGINE: LOADED' : 'ML ENGINE: ERROR');
    const problems = [];
    if (!h.cpp_ok) problems.push('C++ solver: ' + h.cpp_error);
    if (!h.ml_ok) problems.push('ML model: ' + h.ml_error);
    if (problems.length) showBackendBanner(problems.join('  |  '));
    else if (banner) banner.remove();
    return true;
  } catch (err) {
    setChip(0, false, 'C++ SOLVER: OFFLINE');
    setChip(1, false, 'ML ENGINE: OFFLINE');
    showBackendBanner('Cannot reach the backend at ' + (API_BASE || location.origin) +
      '. Start it with:  python server/app.py   then open http://127.0.0.1:5000');
    return false;
  }
}

function showBackendBanner(msg) {
  let b = document.getElementById('backend-banner');
  if (!b) {
    b = document.createElement('div');
    b.id = 'backend-banner';
    b.className = 'alert-banner';
    b.style.cssText = 'margin:0;border-radius:0;display:block;text-align:center;';
    const main = document.querySelector('main.dashboard-body');
    document.body.insertBefore(b, main);
  }
  b.textContent = '⚠ ' + msg;
}

// Global State
let nodeMap = {};
let nodePos = {};
let currentPipes = [];
let mumbaiPredictions = [];
let sortDemandDesc = true;

// DOM Helper functions
function el(tag, attrs, text) {
  const n = document.createElement(tag);
  if (attrs) {
    Object.keys(attrs).forEach(k => {
      if (k === 'class') n.className = attrs[k];
      else n.setAttribute(k, attrs[k]);
    });
  }
  if (text !== undefined && text !== null) n.textContent = text;
  return n;
}

function svgEl(tag, attrs, text) {
  const n = document.createElementNS('http://www.w3.org/2000/svg', tag);
  if (attrs) {
    Object.keys(attrs).forEach(k => n.setAttribute(k, attrs[k]));
  }
  if (text !== undefined && text !== null) n.textContent = text;
  return n;
}

function nodeLabel(id) {
  return nodeMap[id] ? `${id} (${nodeMap[id].name})` : String(id);
}

function formatNum(num, decimals = 1) {
  if (num === undefined || num === null) return '0';
  return Number(num).toLocaleString(undefined, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  });
}

// ============================================================================
// 1. TOP CITY SWITCHER TABS
// ============================================================================
function initTabs() {
  const tabs = document.querySelectorAll('.tab-btn');
  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      const targetId = tab.getAttribute('data-tab');
      tabs.forEach(t => {
        t.classList.remove('active');
        t.setAttribute('aria-selected', 'false');
      });
      document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));

      tab.classList.add('active');
      tab.setAttribute('aria-selected', 'true');
      const targetPane = document.getElementById(targetId);
      if (targetPane) targetPane.classList.add('active');

      // If switching to Mumbai and not yet predicted, trigger initial forecast
      if (targetId === 'tab-mumbai' && mumbaiPredictions.length === 0) {
        runMumbaiPredict();
      }
    });
  });
}

// ============================================================================
// 2. PUNE NETWORK TOPOLOGY & COORDINATE COMPUTATION
// ============================================================================
function computePositions(nodes) {
  const layers = {};
  nodes.forEach(n => {
    if (!layers[n.layer]) layers[n.layer] = [];
    layers[n.layer].push(n);
  });

  // Layer horizontal positions across a 960px canvas
  const xs = { 0: 100, 1: 340, 2: 600, 3: 840 };
  const h = 550;

  Object.keys(layers).forEach(l => {
    const arr = layers[l];
    const step = h / (arr.length + 1);
    arr.forEach((n, idx) => {
      nodeMap[n.id] = n;
      nodePos[n.id] = {
        x: xs[n.layer] || 100,
        y: Math.round((idx + 1) * step)
      };
    });
  });
}

// ============================================================================
// 3. INTERACTIVE SVG SCHEMATIC RENDERER
// ============================================================================
function getUtilizationColor(util, flow, cap) {
  if (cap === 0 || flow === 0) return '#475569'; // Zero flow
  if (util >= 100.0) return '#ef4444'; // Crimson (Bottleneck)
  if (util >= 75.0)  return '#f59e0b'; // Amber (High Load)
  return '#10b981';                   // Emerald (Nominal)
}

function getNodeTheme(type) {
  switch (type) {
    case 'source':
      return { fill: '#0369a1', stroke: '#38bdf8', glow: 'rgba(56, 189, 248, 0.4)' };
    case 'ward':
      return { fill: '#065f46', stroke: '#34d399', glow: 'rgba(52, 211, 153, 0.4)' };
    default: // junction, WTP, reservoir
      return { fill: '#312e81', stroke: '#818cf8', glow: 'rgba(129, 140, 248, 0.3)' };
  }
}

function drawNetwork(pipes) {
  currentPipes = pipes || [];
  const svg = document.getElementById('network-svg');
  if (!svg) return;
  svg.innerHTML = '';

  const tooltip = document.getElementById('graph-tooltip');

  // Defs & Markers
  const defs = svgEl('defs');

  // Standard marker
  const markerDef = (id, color) => {
    const m = svgEl('marker', {
      id: id, viewBox: '0 0 10 10', refX: '22', refY: '5',
      markerWidth: '6', markerHeight: '6', orient: 'auto-start-reverse'
    });
    m.appendChild(svgEl('path', { d: 'M 0 1.5 L 9 5 L 0 8.5 z', fill: color }));
    return m;
  };

  defs.appendChild(markerDef('arr-emerald', '#10b981'));
  defs.appendChild(markerDef('arr-amber', '#f59e0b'));
  defs.appendChild(markerDef('arr-crimson', '#ef4444'));
  defs.appendChild(markerDef('arr-slate', '#64748b'));
  svg.appendChild(defs);

  // 1. Draw Pipes (Edges)
  (pipes || []).forEach(p => {
    const a = nodePos[p.from];
    const b = nodePos[p.to];
    if (!a || !b) return;

    const util = p.utilization_pct !== undefined
      ? p.utilization_pct
      : (p.cap > 0 ? (p.flow / p.cap) * 100 : 0);

    const isBottleneck = p.cap > 0 && p.flow >= p.cap;
    const isZero = p.flow === 0;
    const strokeColor = getUtilizationColor(util, p.flow, p.cap);

    let markerId = 'arr-emerald';
    if (isZero) markerId = 'arr-slate';
    else if (isBottleneck) markerId = 'arr-crimson';
    else if (util >= 75) markerId = 'arr-amber';

    const strokeWidth = isBottleneck ? 3.5 : (p.flow > 0 ? 2.2 : 1.2);

    const gPipe = svgEl('g', { class: 'pipe-group' });

    const lineAttrs = {
      x1: a.x, y1: a.y, x2: b.x, y2: b.y,
      stroke: strokeColor,
      'stroke-width': strokeWidth,
      'marker-end': `url(#${markerId})`,
      class: 'pipe-line'
    };
    if (isZero) lineAttrs['stroke-dasharray'] = '5,4';

    const line = svgEl('line', lineAttrs);

    // Click pipe line to populate burst form!
    line.addEventListener('click', () => {
      populateBurstForm(p.from, p.to, p.cap);
    });

    // Tooltip interaction
    line.addEventListener('mousemove', (evt) => {
      if (!tooltip) return;
      const rect = svg.getBoundingClientRect();
      const clientX = evt.clientX - rect.left;
      const clientY = evt.clientY - rect.top;

      tooltip.style.left = (clientX + 14) + 'px';
      tooltip.style.top = (clientY - 20) + 'px';
      tooltip.style.display = 'block';
      tooltip.innerHTML = `
        <strong>CONDUIT ${p.from} → ${p.to}</strong><br>
        From: ${nodeLabel(p.from)}<br>
        To: ${nodeLabel(p.to)}<br>
        Flow: <strong>${p.flow} / ${p.cap} MLD</strong><br>
        Utilization: <strong>${util.toFixed(1)}%</strong> ${isBottleneck ? '<span style="color:#ef4444">⚠ SATURATED</span>' : ''}<br>
        Unit Cost: ${p.cost} | Total Energy: ${p.flow * p.cost}<br>
        <span style="color:#38bdf8;font-size:10px;">Click to load in burst simulator</span>
      `;
    });

    line.addEventListener('mouseleave', () => {
      if (tooltip) tooltip.style.display = 'none';
    });

    gPipe.appendChild(line);

    // Label at midpoint
    const mx = Math.round((a.x + b.x) / 2);
    const my = Math.round((a.y + b.y) / 2) - 5;
    const labelText = `${p.flow}/${p.cap}`;

    const txt = svgEl('text', {
      x: mx, y: my,
      fill: isBottleneck ? '#fca5a5' : '#cbd5e1',
      class: 'pipe-label'
    }, labelText);
    gPipe.appendChild(txt);

    svg.appendChild(gPipe);
  });

  // 2. Draw Nodes
  Object.keys(nodeMap).forEach(id => {
    const n = nodeMap[id];
    const pos = nodePos[id];
    if (!pos) return;

    const theme = getNodeTheme(n.type);
    const gNode = svgEl('g', { class: 'node-group' });

    // Outer glow / halo circle
    const halo = svgEl('circle', {
      cx: pos.x, cy: pos.y, r: 18,
      fill: theme.fill,
      stroke: theme.stroke,
      'stroke-width': '2',
      class: 'node-circle'
    });

    // Hover tooltip on node
    halo.addEventListener('mousemove', (evt) => {
      if (!tooltip) return;
      const rect = svg.getBoundingClientRect();
      tooltip.style.left = (evt.clientX - rect.left + 14) + 'px';
      tooltip.style.top = (evt.clientY - rect.top - 20) + 'px';
      tooltip.style.display = 'block';
      tooltip.innerHTML = `
        <strong>NODE #${n.id}: ${n.name}</strong><br>
        Type: <span style="color:${theme.stroke};text-transform:uppercase;">${n.type}</span><br>
        Layer: ${n.layer}
      `;
    });
    halo.addEventListener('mouseleave', () => {
      if (tooltip) tooltip.style.display = 'none';
    });

    gNode.appendChild(halo);

    // Node ID text
    gNode.appendChild(svgEl('text', {
      x: pos.x, y: pos.y + 4,
      class: 'node-text-id'
    }, String(n.id)));

    // Node Name text
    gNode.appendChild(svgEl('text', {
      x: pos.x, y: pos.y + 30,
      class: 'node-text-name'
    }, n.name));

    svg.appendChild(gNode);
  });
}

// Auto-fill burst form from canvas click or table action
function populateBurstForm(from, to, currentCap) {
  const fromInp = document.getElementById('burst-from');
  const toInp = document.getElementById('burst-to');
  const capInp = document.getElementById('burst-cap');
  if (fromInp) fromInp.value = from;
  if (toInp) toInp.value = to;
  if (capInp) capInp.value = 0; // default to rupture

  // Scroll to sidebar panel on mobile/small screens
  const burstBox = document.querySelector('.burst-panel');
  if (burstBox) {
    burstBox.style.outline = '2px solid var(--col-crimson)';
    setTimeout(() => { burstBox.style.outline = 'none'; }, 1000);
  }
}

// ============================================================================
// 4. EDGE TELEMETRY TABLE & SEARCH
// ============================================================================
function renderPipesTable(pipes) {
  const tbody = document.getElementById('pipes-tbody');
  if (!tbody) return;
  tbody.innerHTML = '';

  pipes.forEach(p => {
    const util = p.utilization_pct !== undefined
      ? p.utilization_pct
      : (p.cap > 0 ? (p.flow / p.cap) * 100 : 0);

    const isBottleneck = p.cap > 0 && p.flow >= p.cap;
    const isZero = p.flow === 0;

    let badgeClass = 'badge-nominal';
    let statusLabel = 'Nominal';
    if (isZero) {
      badgeClass = 'badge-zero';
      statusLabel = 'Inactive';
    } else if (isBottleneck) {
      badgeClass = 'badge-bottleneck';
      statusLabel = 'Bottleneck';
    } else if (util >= 75) {
      badgeClass = 'badge-high';
      statusLabel = 'High Load';
    }

    const tr = el('tr', isBottleneck ? { class: 'row-bottleneck' } : null);

    tr.appendChild(el('td', null, nodeLabel(p.from)));
    tr.appendChild(el('td', null, nodeLabel(p.to)));
    tr.appendChild(el('td', { class: 'num' }, String(p.flow)));
    tr.appendChild(el('td', { class: 'num' }, String(p.cap)));
    tr.appendChild(el('td', { class: 'num' }, String(p.cost)));
    tr.appendChild(el('td', { class: 'num' }, `${util.toFixed(1)}%`));
    
    // Status Badge
    const tdBadge = el('td');
    tdBadge.appendChild(el('span', { class: `badge ${badgeClass}` }, statusLabel));
    tr.appendChild(tdBadge);

    // Action button
    const tdAction = el('td', { class: 'center' });
    const btn = el('button', { class: 'action-inline-btn', type: 'button' }, 'Burst');
    btn.addEventListener('click', () => populateBurstForm(p.from, p.to, p.cap));
    tdAction.appendChild(btn);
    tr.appendChild(tdAction);

    tbody.appendChild(tr);
  });
}

function initPipeSearch() {
  const searchInput = document.getElementById('pipe-search');
  if (!searchInput) return;

  searchInput.addEventListener('input', () => {
    const q = searchInput.value.toLowerCase().trim();
    const rows = document.querySelectorAll('#pipes-tbody tr');
    rows.forEach(r => {
      const text = r.textContent.toLowerCase();
      r.style.display = text.includes(q) ? '' : 'none';
    });
  });
}

// ============================================================================
// 5. KPI UPDATE & BOTTLENECK ALERT BANNER
// ============================================================================
function updatePuneKPIs(data, algoName) {
  const kpiFlow = document.getElementById('kpi-flow');
  const kpiCost = document.getElementById('kpi-cost');
  const kpiBottlenecks = document.getElementById('kpi-bottlenecks');
  const kpiStatus = document.getElementById('kpi-status');
  const kpiStatusSub = document.getElementById('kpi-status-sub');

  if (kpiFlow) kpiFlow.textContent = data.flow !== undefined ? data.flow : '0';
  if (kpiCost) kpiCost.textContent = data.cost !== undefined ? data.cost.toLocaleString() : '0';

  const bnCount = (data.bottleneck_edges || []).length;
  if (kpiBottlenecks) kpiBottlenecks.textContent = bnCount;

  if (kpiStatus) {
    if (data.applied_bursts && data.applied_bursts.length > 0) {
      kpiStatus.textContent = 'BURST DEGRADED';
      kpiStatus.className = 'kpi-value alert-text';
    } else if (bnCount > 0) {
      kpiStatus.textContent = 'SATURATED';
      kpiStatus.className = 'kpi-value alert-text';
    } else {
      kpiStatus.textContent = 'OPTIMAL';
      kpiStatus.className = 'kpi-value state-text';
    }
  }

  if (kpiStatusSub && algoName) {
    kpiStatusSub.textContent = `Active Algorithm: ${algoName.toUpperCase()}`;
  }

  // Bottleneck banner
  const banner = document.getElementById('bottleneck-banner');
  if (banner) {
    if (data.applied_bursts && data.applied_bursts.length > 0) {
      const burstsDesc = data.applied_bursts.map(b => `${nodeLabel(b.from)} → ${nodeLabel(b.to)} (cap: ${b.original_cap} → ${b.new_cap})`).join('; ');
      banner.style.display = 'flex';
      banner.innerHTML = `<span>⚠ <strong>BURST SIMULATION ACTIVE:</strong> ${burstsDesc} | Network rerouted under degraded capacity.</span>`;
    } else if (bnCount > 0) {
      banner.style.display = 'flex';
      const edgesList = data.bottleneck_edges.map(b => `${nodeLabel(b.from)} → ${nodeLabel(b.to)} (${b.flow}/${b.cap} MLD)`).join(', ');
      banner.innerHTML = `<span>⚠ <strong>SATURATION WARNING:</strong> ${bnCount} bottleneck conduit(s) reached 100% capacity: ${edgesList}</span>`;
    } else {
      banner.style.display = 'none';
      banner.innerHTML = '';
    }
  }
}

// ============================================================================
// 6. BACKEND API CALLS (PUNE FLOW & BURST)
// ============================================================================
async function runFlow() {
  const algo = document.getElementById('algo-select').value;
  const kVal = document.getElementById('flow-cap-k').value.trim();
  const runBtn = document.getElementById('run-flow-btn');

  if (runBtn) runBtn.disabled = true;

  try {
    const payload = { algo };
    if (kVal !== '') payload.k = parseInt(kVal, 10);

    const res = await fetch(API_BASE + '/api/flow', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    const data = await readJson(res);
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

    updatePuneKPIs(data, algo);
    drawNetwork(data.pipes);
    renderPipesTable(data.pipes);

    // Hide comparison view if open
    const compBox = document.getElementById('compare-container');
    if (compBox) compBox.style.display = 'none';

  } catch (err) {
    alert(`Flow solver error: ${err.message}`);
  } finally {
    if (runBtn) runBtn.disabled = false;
  }
}

async function runBurst(e) {
  if (e) e.preventDefault();
  const fromNode = parseInt(document.getElementById('burst-from').value, 10);
  const toNode = parseInt(document.getElementById('burst-to').value, 10);
  const newCap = parseInt(document.getElementById('burst-cap').value, 10);
  const algo = document.getElementById('algo-select').value;
  const burstBtn = document.getElementById('burst-submit-btn');

  if (burstBtn) burstBtn.disabled = true;

  try {
    const res = await fetch(API_BASE + '/api/burst', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        algo,
        bursts: [{ from: fromNode, to: toNode, new_cap: newCap }]
      })
    });

    const data = await readJson(res);
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

    updatePuneKPIs(data, algo);
    drawNetwork(data.pipes);
    renderPipesTable(data.pipes);

  } catch (err) {
    alert(`Burst simulation error: ${err.message}`);
  } finally {
    if (burstBtn) burstBtn.disabled = false;
  }
}

async function compareFlows() {
  const compBox = document.getElementById('compare-container');
  const compGrid = document.getElementById('compare-split-grid');
  const compBtn = document.getElementById('compare-btn');

  if (compBtn) compBtn.disabled = true;

  try {
    const res = await fetch(API_BASE + '/api/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    });

    const data = await readJson(res);
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

    if (compBox && compGrid) {
      compGrid.innerHTML = '';

      const makeCol = (title, result, colBadge) => {
        const col = el('div', { class: 'compare-box' });
        const hdr = el('div', { class: 'compare-box-header' });
        hdr.appendChild(el('h4', null, title));
        hdr.appendChild(el('span', { class: `badge ${colBadge}` }, `Flow: ${result.flow} MLD | Cost: ${result.cost}`));
        col.appendChild(hdr);

        const tblWrap = el('div', { class: 'table-scroll' });
        const tbl = el('table', { class: 'scada-table' });
        const thead = el('thead');
        const hr = el('tr');
        ['Conduit', 'Flow', 'Cap', 'Cost', 'Util %'].forEach((h, i) => {
          hr.appendChild(el('th', i >= 1 ? { class: 'num' } : null, h));
        });
        thead.appendChild(hr);
        tbl.appendChild(thead);

        const tbody = el('tbody');
        (result.pipes || []).forEach(p => {
          const util = p.utilization_pct !== undefined ? p.utilization_pct : (p.cap > 0 ? (p.flow/p.cap)*100 : 0);
          const isSat = p.cap > 0 && p.flow >= p.cap;
          const tr = el('tr', isSat ? { class: 'row-bottleneck' } : null);
          tr.appendChild(el('td', null, `${p.from} → ${p.to}`));
          tr.appendChild(el('td', { class: 'num' }, String(p.flow)));
          tr.appendChild(el('td', { class: 'num' }, String(p.cap)));
          tr.appendChild(el('td', { class: 'num' }, String(p.cost)));
          tr.appendChild(el('td', { class: 'num' }, `${util.toFixed(1)}%`));
          tbody.appendChild(tr);
        });
        tbl.appendChild(tbody);
        tblWrap.appendChild(tbl);
        col.appendChild(tblWrap);
        return col;
      };

      compGrid.appendChild(makeCol('MAX-FLOW ROUTING (DINIC)', data.maxflow, 'badge-nominal'));
      compGrid.appendChild(makeCol('MIN-COST MAX-FLOW (DIJKSTRA)', data.mcmf, 'badge-high'));
      compBox.style.display = 'block';

      // Re-draw SVG with min-cost flows
      drawNetwork(data.mcmf.pipes);
      updatePuneKPIs(data.mcmf, 'Dijkstra MCMF');
    }

  } catch (err) {
    alert(`Comparison error: ${err.message}`);
  } finally {
    if (compBtn) compBtn.disabled = false;
  }
}

// ============================================================================
// 7. TAB 2: MUMBAI BMC CENSUS ML FORECAST
// ============================================================================
async function runMumbaiPredict(e) {
  if (e) e.preventDefault();
  const dateVal = document.getElementById('mumbai-date').value;
  const tempVal = parseFloat(document.getElementById('mumbai-temp').value);
  const rainVal = parseFloat(document.getElementById('mumbai-rain').value);
  const isHoliday = document.getElementById('mumbai-holiday').checked ? 1 : 0;
  const submitBtn = document.getElementById('mumbai-submit-btn');

  if (submitBtn) submitBtn.disabled = true;

  try {
    const res = await fetch(API_BASE + '/api/ml/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        date: dateVal,
        temp: tempVal,
        rainfall: rainVal,
        is_holiday: isHoliday
      })
    });

    const data = await readJson(res);
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

    mumbaiPredictions = data.predictions || [];

    // Render KPIs
    const totalMl = (data.ml_city_total_litres / 1e6);
    document.getElementById('mumbai-total-ml').textContent = formatNum(totalMl, 2);
    document.getElementById('mumbai-total-litres').textContent = Math.round(data.ml_city_total_litres).toLocaleString();

    // Identify Peak Ward
    let peakWard = { ward: '—', demand_litres: 0 };
    mumbaiPredictions.forEach(w => {
      if (w.demand_litres > peakWard.demand_litres) peakWard = w;
    });
    document.getElementById('mumbai-peak-ward').textContent = `Ward ${peakWard.ward}`;
    document.getElementById('mumbai-peak-val').textContent = `${(peakWard.demand_litres / 1e6).toFixed(2)} ML`;

    renderMumbaiVisualizations();

  } catch (err) {
    alert(`Mumbai forecast error: ${err.message}`);
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
}

function renderMumbaiVisualizations() {
  if (!mumbaiPredictions || mumbaiPredictions.length === 0) return;

  // Sorting
  const sorted = [...mumbaiPredictions];
  if (sortDemandDesc) {
    sorted.sort((a, b) => b.demand_litres - a.demand_litres);
  } else {
    sorted.sort((a, b) => a.ward.localeCompare(b.ward));
  }

  // 1. Horizontal CSS Bar Chart
  const barsWrap = document.getElementById('mumbai-bars-wrap');
  if (barsWrap) {
    barsWrap.innerHTML = '';
    const maxVal = Math.max(...sorted.map(w => w.demand_litres)) || 1;

    sorted.forEach(w => {
      const mlVal = (w.demand_litres / 1e6);
      const pct = Math.min(100, (w.demand_litres / maxVal) * 100);

      const row = el('div', { class: 'chart-bar-row' });
      row.appendChild(el('span', { class: 'bar-ward-label' }, `Ward ${w.ward}`));

      const track = el('div', { class: 'bar-track' });
      const fill = el('div', { class: 'bar-fill' });
      fill.style.width = `${pct.toFixed(1)}%`;
      track.appendChild(fill);
      row.appendChild(track);

      row.appendChild(el('span', { class: 'bar-val-label' }, `${mlVal.toFixed(1)} ML`));
      barsWrap.appendChild(row);
    });
  }

  // 2. Data Table
  const tbody = document.getElementById('mumbai-tbody');
  if (tbody) {
    tbody.innerHTML = '';
    sorted.forEach(w => {
      const mlVal = (w.demand_litres / 1e6).toFixed(2);
      const lpcd = w.population > 0 ? (w.demand_litres / w.population).toFixed(1) : '—';

      const tr = el('tr');
      tr.appendChild(el('td', null, `Ward ${w.ward}`));
      tr.appendChild(el('td', { class: 'num' }, w.population.toLocaleString()));
      tr.appendChild(el('td', { class: 'num' }, `${mlVal} ML`));
      tr.appendChild(el('td', { class: 'num' }, Math.round(w.demand_litres).toLocaleString()));
      tr.appendChild(el('td', { class: 'num' }, `${lpcd} lpcd`));
      tbody.appendChild(tr);
    });
  }
}

function initSortToggle() {
  const btn = document.getElementById('sort-demand-btn');
  if (!btn) return;
  btn.addEventListener('click', () => {
    sortDemandDesc = !sortDemandDesc;
    btn.textContent = sortDemandDesc ? '⇅ Sorted by Demand (High to Low)' : '⇅ Sorted by Ward Name (A-Z)';
    renderMumbaiVisualizations();
  });
}

// ============================================================================
// 8. COLLAPSIBLE ML BENCHMARK EVALUATION
// ============================================================================
function initCollapsibleMetrics() {
  const toggle = document.getElementById('model-metrics-toggle');
  const card = document.querySelector('.model-metrics-card');
  const content = document.getElementById('model-metrics-content');

  if (toggle && content && card) {
    toggle.addEventListener('click', () => {
      const isOpen = content.style.display !== 'none';
      content.style.display = isOpen ? 'none' : 'block';
      if (isOpen) card.classList.remove('open');
      else card.classList.add('open');
    });
  }
}

async function loadMlResults() {
  const tbody = document.getElementById('ml-metrics-tbody');
  if (!tbody) return;

  try {
    const res = await fetch(API_BASE + '/api/ml/results');
    const rows = await res.json();
    if (!res.ok || !Array.isArray(rows)) return;

    let bestIdx = 0;
    rows.forEach((r, idx) => {
      if (Number(r.RMSE) < Number(rows[bestIdx].RMSE)) bestIdx = idx;
    });

    tbody.innerHTML = '';
    rows.forEach((r, idx) => {
      const isBest = idx === bestIdx;
      const tr = el('tr', isBest ? { class: 'row-best-model' } : null);

      tr.appendChild(el('td', null, r.Model));
      tr.appendChild(el('td', { class: 'num' }, formatNum(r.MAE, 2)));
      tr.appendChild(el('td', { class: 'num' }, formatNum(r.RMSE, 2)));
      tr.appendChild(el('td', { class: 'num' }, Number(r.R2).toFixed(4)));

      const tdStatus = el('td');
      if (isBest) {
        tdStatus.appendChild(el('span', { class: 'badge badge-nominal' }, '★ Champion Model (Lowest RMSE)'));
      } else {
        tdStatus.appendChild(el('span', { class: 'badge badge-zero' }, 'Baseline'));
      }
      tr.appendChild(tdStatus);
      tbody.appendChild(tr);
    });

  } catch (err) {
    console.error('Failed to load ML benchmark table', err);
  }
}

// ============================================================================
// 9. SYSTEM INITIALIZATION
// ============================================================================
async function init() {
  initTabs();
  initPipeSearch();
  initSortToggle();
  initCollapsibleMetrics();

  // Wire buttons & forms
  const runBtn = document.getElementById('run-flow-btn');
  if (runBtn) runBtn.addEventListener('click', runFlow);

  const compBtn = document.getElementById('compare-btn');
  if (compBtn) compBtn.addEventListener('click', compareFlows);

  const closeCompBtn = document.getElementById('close-compare-btn');
  if (closeCompBtn) closeCompBtn.addEventListener('click', () => {
    const compBox = document.getElementById('compare-container');
    if (compBox) compBox.style.display = 'none';
  });

  const burstForm = document.getElementById('burst-form');
  if (burstForm) burstForm.addEventListener('submit', runBurst);

  const burstResetBtn = document.getElementById('burst-reset-btn');
  if (burstResetBtn) burstResetBtn.addEventListener('click', () => {
    runFlow();
  });

  const mumbaiForm = document.getElementById('mumbai-predict-form');
  if (mumbaiForm) mumbaiForm.addEventListener('submit', runMumbaiPredict);

  // Fetch Pune network node positions
  try {
    const nodesRes = await fetch(API_BASE + '/api/nodes');
    const nodesData = await readJson(nodesRes);
    computePositions(nodesData.nodes || []);
  } catch (err) {
    console.error('Failed to fetch node topology', err);
  }

  // Make ML plot images work even when the page is not served by Flask
  document.querySelectorAll('img[src^="/ml/"], a[href^="/ml/"]').forEach(n => {
    const attr = n.tagName === 'IMG' ? 'src' : 'href';
    n.setAttribute(attr, API_BASE + n.getAttribute(attr));
  });

  // Initial runs (only if the backend is reachable; otherwise the banner explains why)
  if (!(await checkBackend())) return;
  await runFlow();
  await loadMlResults();
}

// Bootstrap
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
