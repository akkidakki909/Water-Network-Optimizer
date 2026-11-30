import json
import os
import shutil
import subprocess
import tempfile
import joblib
import pandas as pd
from flask import Flask, jsonify, request, send_file, send_from_directory

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CPP_DIR = os.path.join(ROOT, 'cpp')
ML_DIR = os.path.join(ROOT, 'ml')
WEB_DIR = os.path.join(ROOT, 'web')
NET_FILE = os.path.join(CPP_DIR, 'data', 'pune_network.txt')
NODES_FILE = os.path.join(CPP_DIR, 'data', 'pune_nodes.json')
BIN_NAME = 'cli_json.exe' if os.name == 'nt' else 'cli_json'
BIN_PATH = os.path.join(CPP_DIR, BIN_NAME)

SRCS = [
    'cli_json.cpp', 'graph.cpp', 'dinic.cpp', 'edmonds_karp.cpp',
    'mcmf_spfa.cpp', 'mcmf_dijkstra.cpp', 'multi.cpp', 'io.cpp'
]

# ---------------------------------------------------------------------------
# Pune network constants (from pune_nodes.json / pune_network.txt)
# ---------------------------------------------------------------------------
# Synthetic Pune ward populations used by gen_data.py (population × 135 lpcd).
# These are only used by /api/ml/predict-and-optimize to convert the
# CPHEEO-based Pune demand into per-node numbers for the flow comparison.
PUNE_WARD_NODE_IDS = {
    'Aundh': 11, 'Kothrud': 12, 'Shivajinagar': 13, 'Hadapsar': 14,
    'Bibwewadi': 15, 'Dhankawadi': 16, 'Warje': 17,
    'Kasba Peth': 18, 'Sinhagad Road': 19, 'Viman Nagar': 20,
}
PUNE_WARD_POPULATIONS = {
    'Aundh': 210000, 'Kothrud': 280000, 'Shivajinagar': 250000,
    'Hadapsar': 320000, 'Bibwewadi': 230000, 'Dhankawadi': 240000,
    'Warje': 190000, 'Kasba Peth': 170000, 'Sinhagad Road': 260000,
    'Viman Nagar': 220000,
}
PUNE_TOTAL_POP = sum(PUNE_WARD_POPULATIONS.values())


# ---------------------------------------------------------------------------
# C++ CLI helpers
# ---------------------------------------------------------------------------

def find_gxx():
    for p in [r'C:\msys64\mingw64\bin\g++.exe', r'C:\msys64\ucrt64\bin\g++.exe']:
        if os.path.exists(p):
            return p
    return shutil.which('g++') or 'g++'


def build_cli():
    """Compile cli_json if the binary is missing. Raises RuntimeError with stderr on failure."""
    if os.path.exists(BIN_PATH):
        return
    gxx = find_gxx()
    env = os.environ.copy()
    gxx_dir = os.path.dirname(gxx)
    if gxx_dir:
        env['PATH'] = gxx_dir + os.pathsep + env.get('PATH', '')
    cmd = [gxx, '-std=c++17', '-O2', '-o', BIN_NAME] + SRCS
    if os.name == 'nt':
        cmd.append('-static')
    result = subprocess.run(cmd, cwd=CPP_DIR, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f'C++ build failed (exit {result.returncode}):\n{result.stderr}')


def _cli_env():
    env = os.environ.copy()
    gxx_dir = os.path.dirname(find_gxx())
    if gxx_dir:
        env['PATH'] = gxx_dir + os.pathsep + env.get('PATH', '')
    return env


def run_cli(algo, k=None, net_file=None):
    """Run cli_json.exe and return the parsed JSON dict.
    Raises RuntimeError (with C++ stderr) on any failure."""
    build_cli()
    target = net_file if net_file else NET_FILE
    cmd = [BIN_PATH, target, algo]
    if k is not None and str(k).strip() != '':
        cmd += ['--k', str(int(k))]
    result = subprocess.run(cmd, cwd=CPP_DIR, env=_cli_env(),
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f'cli_json exited {result.returncode}: {result.stderr.strip()}')
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f'cli_json produced invalid JSON: {exc}\nOutput: {result.stdout[:500]}')


def _enrich_flow(data):
    """Augment a cli_json result with per-pipe utilization_pct,
    a bottleneck_edges list (flow == cap), and a node_demands dict."""
    pipes = data.get('pipes', [])
    bottlenecks = []
    node_in = {}

    for p in pipes:
        cap, flow = p['cap'], p['flow']
        p['utilization_pct'] = round(flow / cap * 100, 1) if cap > 0 else 0.0
        if cap > 0 and flow >= cap:
            bottlenecks.append({'from': p['from'], 'to': p['to'], 'cap': cap, 'flow': flow})
        node_in[p['to']] = node_in.get(p['to'], 0) + flow

    data['bottleneck_edges'] = bottlenecks
    data['node_demands'] = node_in
    return data


# ---------------------------------------------------------------------------
# ML helpers  (Mumbai BMC ward model — strictly scoped to Mumbai census data)
# ---------------------------------------------------------------------------

def _load_ml_model():
    feat_path = os.path.join(ML_DIR, 'feature_columns.json')
    model_path = os.path.join(ML_DIR, 'best_model.joblib')
    if not os.path.exists(feat_path) or not os.path.exists(model_path):
        raise FileNotFoundError(
            'best_model.joblib or feature_columns.json not found. '
            'Run  python ml/train.py  first.')
    with open(feat_path) as f:
        cols = json.load(f)
    try:
        return joblib.load(model_path), cols
    except Exception as exc:  # usually a scikit-learn version mismatch with the pickled model
        import sklearn
        raise RuntimeError(
            f'best_model.joblib could not be loaded with scikit-learn {sklearn.__version__} '
            f'({type(exc).__name__}: {exc}). Fix: pip install scikit-learn==1.8.0 '
            f'(the version it was trained with) or re-run  python ml/train.py') from exc


def _build_mumbai_inference_df(dt, temp, rain, is_hol, ml_wards, cols):
    """
    Build the feature DataFrame for all Mumbai BMC wards, exactly matching the
    column layout written by train.py (get_dummies with drop_first=True,
    reference category = ward 'A').

    Parameters
    ----------
    dt      : pandas Timestamp
    temp    : float  (°C)
    rain    : float  (mm)
    is_hol  : int    (0 or 1)
    ml_wards: DataFrame with columns ['ward', 'population'] — 24 Mumbai wards
    cols    : list[str] — feature column names from feature_columns.json

    Returns
    -------
    X : pd.DataFrame  shape (24, len(cols)), ready for model.predict()
    is_wknd : int
    month   : int
    """
    is_wknd = 1 if dt.dayofweek >= 5 else 0
    month = int(dt.month)
    rows = []
    for _, r in ml_wards.iterrows():
        w, pop = r['ward'], int(r['population'])
        row = {c: 0 for c in cols}
        row['population'] = pop
        row['temp'] = temp
        row['rainfall'] = rain
        row['is_weekend'] = is_wknd
        row['is_holiday'] = is_hol
        row['month'] = month
        wc = 'ward_' + w          # ward 'A' has no dummy col → all zeros → reference
        if wc in row:
            row[wc] = 1
        rows.append(row)
    return pd.DataFrame(rows, columns=cols), is_wknd, month


# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------

app = Flask(__name__)


@app.after_request
def add_cors(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    return response


@app.route('/', defaults={'fn': 'index.html'})
@app.route('/<path:fn>')
def web_files(fn):
    if fn.startswith('ml/'):
        return send_from_directory(ML_DIR, fn[3:])
    return send_from_directory(WEB_DIR, fn)


@app.route('/api/health')
def api_health():
    """Real status of the two engines, used by the status chips in the header."""
    out = {'cpp_ok': True, 'cpp_error': None, 'ml_ok': True, 'ml_error': None}
    try:
        build_cli()
    except Exception as e:
        out.update(cpp_ok=False, cpp_error=str(e)[:300])
    try:
        _load_ml_model()
    except Exception as e:
        out.update(ml_ok=False, ml_error=str(e)[:300])
    return jsonify(out)


@app.route('/api/nodes')
def api_nodes():
    """Return the Pune network node metadata (id, name, type, layer)."""
    return send_file(NODES_FILE, mimetype='application/json')


# ---------------------------------------------------------------------------
# Pune flow-engine endpoints
# ---------------------------------------------------------------------------

@app.route('/api/flow', methods=['POST', 'OPTIONS'])
def api_flow():
    """
    Run the C++ solver on the Pune network (pune_network.txt).

    Request body:
      { "algo": "dinic" | "ek" | "spfa" | "dijkstra", "k": <int|null> }

    Response: Pune node/edge result with flow, cost, pipes[],
              utilization_pct per pipe, bottleneck_edges, node_demands.
    """
    if request.method == 'OPTIONS':
        return '', 204
    body = request.get_json(silent=True) or {}
    algo = body.get('algo', 'dinic')
    k = body.get('k')
    if algo not in ('dinic', 'ek', 'spfa', 'dijkstra'):
        return jsonify({'error': 'Invalid algorithm. Use: dinic, ek, spfa, dijkstra'}), 400
    try:
        return jsonify(_enrich_flow(run_cli(algo, k)))
    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        return jsonify({'error': f'Unexpected error: {e}'}), 500


@app.route('/api/compare', methods=['POST', 'OPTIONS'])
def api_compare():
    """
    Run both Dinic (max-flow) and Dijkstra MCMF on the Pune network side-by-side.

    Request body: { "k": <int|null> }

    Response: { "maxflow": <dinic result>, "mcmf": <dijkstra result> }
    Both results include utilization_pct and bottleneck_edges.
    """
    if request.method == 'OPTIONS':
        return '', 204
    body = request.get_json(silent=True) or {}
    k = body.get('k')
    try:
        return jsonify({
            'maxflow': _enrich_flow(run_cli('dinic', k)),
            'mcmf':    _enrich_flow(run_cli('dijkstra', k)),
        })
    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        return jsonify({'error': f'Unexpected error: {e}'}), 500


@app.route('/api/burst', methods=['POST', 'OPTIONS'])
def api_burst():
    """
    Simulate a pipe burst / capacity drop on one or more Pune network edges.

    Request body:
      {
        "algo":   "dijkstra",                             // default "dijkstra"
        "k":      null,                                   // optional flow cap
        "bursts": [{"from": 7, "to": 9, "new_cap": 0}]  // 0 = full burst
      }

    Procedure:
      1. Read pune_network.txt.
      2. Patch capacities for each burst edge in-memory.
      3. Write a temp file, invoke cli_json, delete the temp file.
      4. Return the enriched Pune flow result + applied_bursts list.

    Response fields (Pune-scoped):
      flow, cost, pipes[], utilization_pct, bottleneck_edges,
      node_demands, applied_bursts, warning (if any edge not found).
    """
    if request.method == 'OPTIONS':
        return '', 204
    body = request.get_json(silent=True) or {}
    algo   = body.get('algo', 'dijkstra')
    k      = body.get('k')
    bursts = body.get('bursts', [])

    if algo not in ('dinic', 'ek', 'spfa', 'dijkstra'):
        return jsonify({'error': 'Invalid algorithm'}), 400
    if not isinstance(bursts, list) or len(bursts) == 0:
        return jsonify({'error': '"bursts" must be a non-empty list of '
                                  '{"from": int, "to": int, "new_cap": int}'}), 400

    burst_map = {}
    for b in bursts:
        try:
            u, v, nc = int(b['from']), int(b['to']), int(b['new_cap'])
            if nc < 0:
                return jsonify({'error': f'new_cap must be >= 0 (got {nc})'}), 400
            burst_map[(u, v)] = nc
        except (KeyError, TypeError, ValueError) as exc:
            return jsonify({'error': f'Invalid burst entry: {exc}'}), 400

    try:
        with open(NET_FILE) as f:
            lines = f.read().splitlines()

        # Network file layout:
        #   line 0        : "N M"
        #   line 1        : n_sources
        #   lines 2..     : n_sources × "node supply"
        #   next line     : n_sinks
        #   next n_sinks  : "node demand"
        #   remaining     : n_pipes × "u v cap cost"
        idx = 0
        _, n_pipes = map(int, lines[idx].split())
        idx += 1
        n_src = int(lines[idx]);  idx += 1 + n_src
        n_snk = int(lines[idx]);  idx += 1 + n_snk
        pipe_start = idx

        new_lines = lines[:pipe_start]
        applied_bursts = []
        for line in lines[pipe_start:pipe_start + n_pipes]:
            parts = line.split()
            u, v, cap, cost = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
            if (u, v) in burst_map:
                new_cap = burst_map[(u, v)]
                applied_bursts.append({'from': u, 'to': v,
                                        'original_cap': cap, 'new_cap': new_cap})
                cap = new_cap
            new_lines.append(f'{u} {v} {cap} {cost}')
        new_lines.extend(lines[pipe_start + n_pipes:])

        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt',
                                         delete=False, dir=CPP_DIR) as tf:
            tf.write('\n'.join(new_lines) + '\n')
            tmp_path = tf.name
        try:
            result = _enrich_flow(run_cli(algo, k, net_file=tmp_path))
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

        result['applied_bursts'] = applied_bursts
        unapplied = [{'from': u, 'to': v}
                     for (u, v) in burst_map
                     if not any(ab['from'] == u and ab['to'] == v
                                for ab in applied_bursts)]
        if unapplied:
            result['warning'] = (
                f'Burst edges not found in network (ignored): {unapplied}')
        return jsonify(result)

    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        return jsonify({'error': f'Unexpected error: {e}'}), 500


# ---------------------------------------------------------------------------
# Mumbai ML endpoints  (strictly Mumbai BMC census data)
# ---------------------------------------------------------------------------

@app.route('/api/ml/results')
def api_ml_results():
    """Return the model comparison table from results.csv (all three models)."""
    results_path = os.path.join(ML_DIR, 'results.csv')
    if not os.path.exists(results_path):
        return jsonify({'error': 'results.csv not found. Run  python ml/train.py  first.'}), 404
    return jsonify(pd.read_csv(results_path).to_dict(orient='records'))


@app.route('/api/ml/predict', methods=['POST', 'OPTIONS'])
def api_ml_predict():
    """
    Predict daily water demand for all 24 real Mumbai BMC wards directly from
    best_model.joblib, using the actual ward populations from ward_census.csv
    (aggregated to ward level, matching what train.py used via build_real_dataset.py).

    This endpoint is strictly Mumbai-scoped. It does NOT touch the Pune network.

    Request body:
      { "date": "2025-06-15", "temp": 32.0, "rainfall": 0.0, "is_holiday": 0 }

    Response:
      {
        "date":                 "2025-06-15",
        "is_weekend":           0 | 1,
        "month":                6,
        "ml_city_total_litres": <sum of all ward predictions in litres>,
        "city":                 "Mumbai (BMC)",
        "predictions": [
          {
            "ward":           "A",
            "population":     185014,
            "demand_litres":  <model output in litres>
          }, ...
        ]
      }
    """
    if request.method == 'OPTIONS':
        return '', 204
    body = request.get_json(silent=True) or {}
    date_str = body.get('date')
    if not date_str:
        return jsonify({'error': 'date is required'}), 400
    try:
        dt   = pd.to_datetime(date_str)
        temp = float(body.get('temp', 28.0))
        rain = float(body.get('rainfall', 0.0))
        is_hol = int(bool(body.get('is_holiday', 0)))
    except Exception as e:
        return jsonify({'error': str(e)}), 400

    try:
        model, cols = _load_ml_model()
    except (FileNotFoundError, RuntimeError) as e:
        return jsonify({'error': str(e)}), 503

    # Load the 24 Mumbai BMC ward populations from data.csv
    # (these are the same ward-level populations used during training).
    data_csv = os.path.join(ML_DIR, 'data.csv')
    if not os.path.exists(data_csv):
        return jsonify({'error': 'ml/data.csv not found. Run  python ml/gen_data.py  first.'}), 503
    df = pd.read_csv(data_csv)
    ml_wards = df[['ward', 'population']].drop_duplicates('ward').sort_values('ward').reset_index(drop=True)

    try:
        X, is_wknd, month = _build_mumbai_inference_df(dt, temp, rain, is_hol, ml_wards, cols)
        preds = model.predict(X)
    except Exception as e:
        return jsonify({'error': f'ML inference failed: {e}'}), 500

    ml_city_total = float(preds.sum())
    predictions = [
        {
            'ward':           row['ward'],
            'population':     int(row['population']),
            'demand_litres':  round(float(p), 2),
        }
        for (_, row), p in zip(ml_wards.iterrows(), preds)
    ]

    return jsonify({
        'date':                 dt.strftime('%Y-%m-%d'),
        'is_weekend':           is_wknd,
        'month':                month,
        'city':                 'Mumbai (BMC)',
        'ml_city_total_litres': round(ml_city_total, 2),
        'predictions':          predictions,
    })


# ---------------------------------------------------------------------------
# Combined endpoint — explicitly separated into two independent sections
# ---------------------------------------------------------------------------

@app.route('/api/ml/predict-and-optimize', methods=['POST', 'OPTIONS'])
def api_predict_and_optimize():
    """
    Returns two completely independent, clearly labelled sections:

      "mumbai_ml_forecast"       — ML output for the 24 real Mumbai BMC wards.
      "pune_network_optimization" — C++ flow solver output for the Pune network.

    There is NO cross-city demand mapping. The Pune network runs with its own
    built-in capacities and synthetic CPHEEO-based ward demands (population × 135 lpcd).
    The Mumbai forecast and Pune flow results are reported side-by-side for
    academic comparison only.

    Request body:
      {
        "date":       "2025-06-15",
        "temp":       32.0,       // used for Mumbai ML prediction
        "rainfall":   0.0,        // used for Mumbai ML prediction
        "is_holiday": 0,          // used for Mumbai ML prediction
        "algo":       "dijkstra", // Pune flow algorithm (default "dijkstra")
        "k":          null        // optional Pune flow cap
      }

    Response:
      {
        "date":    "2025-06-15",
        "is_weekend": 0,
        "month":   6,

        "mumbai_ml_forecast": {
          "city":                 "Mumbai (BMC)",
          "ml_city_total_litres": <float>,
          "predictions": [
            {"ward": "A", "population": 185014, "demand_litres": <float>}, ...
          ]
        },

        "pune_network_optimization": {
          "city":    "Pune (illustrative network)",
          "algo":    "dijkstra",
          "flow":    310,
          "cost":    1914,
          "pipes":   [...],                // with utilization_pct
          "bottleneck_edges": [...],
          "node_demands": {...},
          "ward_demand_lpcd": [           // synthetic Pune demand, 135 lpcd × population
            {"ward": "Aundh", "node_id": 11, "population": 210000,
             "demand_litres_lpcd": 28350000.0, "flow_received_net_units": <int>}
            , ...
          ]
        }
      }
    """
    if request.method == 'OPTIONS':
        return '', 204
    body = request.get_json(silent=True) or {}
    date_str = body.get('date')
    if not date_str:
        return jsonify({'error': 'date is required'}), 400
    algo = body.get('algo', 'dijkstra')
    k    = body.get('k')
    if algo not in ('dinic', 'ek', 'spfa', 'dijkstra'):
        return jsonify({'error': 'Invalid algorithm'}), 400
    try:
        dt     = pd.to_datetime(date_str)
        temp   = float(body.get('temp', 28.0))
        rain   = float(body.get('rainfall', 0.0))
        is_hol = int(bool(body.get('is_holiday', 0)))
    except Exception as e:
        return jsonify({'error': str(e)}), 400

    # ── Section 1: Mumbai BMC ML forecast ──────────────────────────────────
    try:
        model, cols = _load_ml_model()
    except (FileNotFoundError, RuntimeError) as e:
        return jsonify({'error': str(e)}), 503

    data_csv = os.path.join(ML_DIR, 'data.csv')
    if not os.path.exists(data_csv):
        return jsonify({'error': 'ml/data.csv not found. Run  python ml/gen_data.py  first.'}), 503
    df = pd.read_csv(data_csv)
    ml_wards = df[['ward', 'population']].drop_duplicates('ward').sort_values('ward').reset_index(drop=True)

    try:
        X, is_wknd, month = _build_mumbai_inference_df(dt, temp, rain, is_hol, ml_wards, cols)
        preds = model.predict(X)
    except Exception as e:
        return jsonify({'error': f'Mumbai ML inference failed: {e}'}), 500

    ml_city_total = float(preds.sum())
    mumbai_predictions = [
        {'ward': row['ward'], 'population': int(row['population']),
         'demand_litres': round(float(p), 2)}
        for (_, row), p in zip(ml_wards.iterrows(), preds)
    ]

    # ── Section 2: Pune network flow optimization ───────────────────────────
    try:
        flow_result = _enrich_flow(run_cli(algo, k))
    except RuntimeError as e:
        return jsonify({'error': f'Pune flow solver failed: {e}'}), 500
    except Exception as e:
        return jsonify({'error': f'Unexpected flow error: {e}'}), 500

    node_in = flow_result.get('node_demands', {})

    # Synthetic Pune ward demands — 135 lpcd × population (CPHEEO norm).
    # These are independent of the Mumbai ML predictions.
    pune_ward_demand = [
        {
            'ward':                   ward,
            'node_id':                PUNE_WARD_NODE_IDS[ward],
            'population':             pop,
            'demand_litres_lpcd':     round(pop * 135.0, 2),
            'flow_received_net_units': node_in.get(PUNE_WARD_NODE_IDS[ward], 0),
        }
        for ward, pop in PUNE_WARD_POPULATIONS.items()
    ]

    return jsonify({
        'date':       dt.strftime('%Y-%m-%d'),
        'is_weekend': is_wknd,
        'month':      month,

        'mumbai_ml_forecast': {
            'city':                 'Mumbai (BMC)',
            'ml_city_total_litres': round(ml_city_total, 2),
            'predictions':          mumbai_predictions,
        },

        'pune_network_optimization': {
            'city':              'Pune (illustrative network)',
            'algo':              algo,
            'flow':              flow_result['flow'],
            'cost':              flow_result['cost'],
            'pipes':             flow_result['pipes'],
            'bottleneck_edges':  flow_result['bottleneck_edges'],
            'node_demands':      flow_result['node_demands'],
            'ward_demand_lpcd':  pune_ward_demand,
            'note': (
                'demand_litres_lpcd uses the synthetic CPHEEO 135 lpcd norm '
                'and is independent of the Mumbai ML forecast. '
                'flow_received_net_units is in network MLD units.'
            ),
        },
    })


# ---------------------------------------------------------------------------
# Editable network (Mumbai): default network + live re-solve from JSON
# ---------------------------------------------------------------------------

@app.route('/api/network/default')
def api_network_default():
    return send_file(os.path.join(CPP_DIR, 'data', 'mumbai_network.json'), mimetype='application/json')


@app.route('/api/solve', methods=['POST', 'OPTIONS'])
def api_solve():
    """Body: {nodes:[{id,type,amount}], pipes:[{from,to,cap,cost}], k}. Returns max-flow (Dinic) and min-cost (Dijkstra) results."""
    if request.method == 'OPTIONS':
        return '', 204
    b = request.get_json(silent=True) or {}
    try:
        nodes, pipes, k = b['nodes'], b['pipes'], b.get('k')
        ids = {int(n['id']) for n in nodes}
        src = [(int(n['id']), int(n['amount'])) for n in nodes if n['type'] == 'source']
        snk = [(int(n['id']), int(n['amount'])) for n in nodes if n['type'] == 'ward']
        if not src or not snk or not pipes:
            return jsonify({'error': 'Need at least one source, one ward and one pipe.'}), 400
        if any(a < 0 for _, a in src + snk):
            return jsonify({'error': 'Supply and demand must be >= 0.'}), 400
        rows = []
        for p in pipes:
            u, v, c, w = int(p['from']), int(p['to']), int(p['cap']), int(p['cost'])
            if u not in ids or v not in ids or c < 0 or w < 0:
                return jsonify({'error': 'Invalid pipe %s -> %s.' % (u, v)}), 400
            rows.append('%d %d %d %d' % (u, v, c, w))
        lines = ['%d %d' % (max(ids), len(rows)), str(len(src))] + ['%d %d' % t for t in src] \
            + [str(len(snk))] + ['%d %d' % t for t in snk] + rows
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, dir=CPP_DIR) as tf:
            tf.write('\n'.join(lines) + '\n')
            tmp = tf.name
        try:
            out = {'maxflow': _enrich_flow(run_cli('dinic', k, net_file=tmp)),
                   'mcmf': _enrich_flow(run_cli('dijkstra', k, net_file=tmp))}
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return jsonify(out)
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({'error': 'Bad request: %s' % e}), 400
    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    build_cli()
    app.run(host='127.0.0.1', port=5000, debug=False)
