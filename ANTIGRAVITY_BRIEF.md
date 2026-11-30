# Brief for the AI coding assistant

Read this whole file, then do the tasks in order. After each task, run the code, fix errors, and report what you ran and what the output was. If something fails and you cannot fix it, stop and say so. Do not invent data or results.

## Project

Water Resource Distribution Network Optimizer, a DSA course project. Two independent parts that are NOT connected to each other:

1. `cpp/`: C++17 flow engine. Dinic's, Edmonds-Karp, min-cost max-flow with SPFA, min-cost max-flow with Bellman-Ford potentials + Dijkstra, super-source/super-sink for multiple sources and sinks.
2. `ml/`: Python scripts that forecast daily ward-level water demand.

## State of the repo (what has been checked)

- The C++ code compiles and all three tests in `cpp/tests/` pass (Dinic equals Edmonds-Karp; SPFA equals Dijkstra on flow and cost; the flow-limit K check passes).
- `cpp/data/pune_network.txt` is an example network (3 dams, 3 treatment plants, 4 reservoirs, 10 wards, units MLD). All algorithms agree on it: max flow 310 of a total demand of 320, min cost 1914. `cpp/data/pune_nodes.json` has the node names, types and layers.
- `ml/gen_data.py` and `ml/train.py` were run on generated data and work. `ml/build_real_dataset.py` was tested only on mock input. Its two downloads (OpenCity census, Open-Meteo weather) have NOT been tested.

## Rules

- Do not change the algorithm files in `cpp/` unless you find a real bug. If you change them, rerun the tests.
- Student-style code: short variable names, few comments, no docstring blocks, no extra abstraction, no features that were not asked for.
- UI style: plain and boring. White background, black text, system font, 1px gray borders, default-looking buttons. No gradients, shadows, rounded cards, purple or blue accents, emojis or icons. If a task says to use one muted accent colour, use exactly one.
- Never present simulated data as real. Ward demand is simulated. Say so wherever it is shown.
- Do not modify files under `docs/`.

## Task 1: verify the C++ part

From `cpp/`, build the app and the test runner (commands are in the root README). Run the tests, then run `data/pune_network.txt` with `maxflow`, `mcmf --algo spfa` and `mcmf --algo dijkstra`. Confirm the three flow values match and the two cost values match. Report the numbers.

## Task 2: build the dataset and train the models

From `ml/`:

1. `pip install -r requirements.txt`.
2. Run `python build_real_dataset.py`. It downloads real Pune ward populations (OpenCity, Census 2011) and real daily weather (Open-Meteo), then builds `data.csv` with simulated demand. If the census download fails or the population column is not detected, open data.opencity.in, find "Pune - Ward-wise Census Data 2011", download the CSV, save it as `ml/data_real/ward_census.csv`, and rerun with `--pop-col "<column name>"`. If the weather download fails, find another free daily weather source for Pune for 2023 to 2025 and save `ml/data_real/weather.csv` with columns `date,temp,rainfall`. If the real data cannot be obtained, run `python gen_data.py` instead and say so.
3. Check `data.csv` has columns `date, ward, population, temp, rainfall, is_weekend, is_holiday, month, demand_litres`, 10 wards and about 1095 days per ward.
4. Run `python train.py`. Keep the date-based 80/20 split and the three-model comparison. Print the metrics table and list the generated files.
5. Write `ml/DATA_NOTE.md`: which parts are real (ward populations, weather) and which are simulated (demand), with source URLs and access dates.

## Task 3: simple web app with two independent sections

Add new files only (`server/`, `web/`, and `cpp/cli_json.cpp`). Do not connect the two sections to each other.

**C++ bridge.** Add `cpp/cli_json.cpp`, built as a separate executable from the existing sources (not `main.cpp`). It reads a network file path, an algorithm name (`dinic`, `ek`, `spfa`, `dijkstra`) and an optional `--k`, and prints JSON to stdout: `{"flow":..,"cost":..,"pipes":[{"from":..,"to":..,"cap":..,"flow":..,"cost":..}]}`. Do not use structured bindings (use `.first` and `.second`).

**Flask server** (`server/app.py`, with `requirements.txt`):
- `POST /api/flow` with `{algo, k}` runs the C++ bridge on `cpp/data/pune_network.txt` and returns the JSON. `POST /api/compare` runs max flow and min-cost on the same network and returns both. Builds the executable on startup if missing.
- `GET /api/ml/results` returns `ml/results.csv` as JSON.
- `POST /api/ml/predict` with `{date, temp, rainfall, is_holiday}` loads `ml/best_model.joblib` and `ml/feature_columns.json` and returns predicted demand in litres for each ward. Build the feature row exactly as `ml/train.py` does (read it and match the columns; one-hot ward with drop_first; derive `is_weekend` and `month` from the date; take populations from `ml/data.csv`).
- Serve the frontend from the same app, and serve the PNGs from `ml/` at `/ml/<file>`.

**Frontend** (`web/index.html`, `style.css`, `script.js`, plain JS, no libraries), one page with a short note at the top: "Data is semi-synthetic. The flow engine and the ML model run independently."
- Section "Flow Engine": draw the network as an SVG using `cpp/data/pune_nodes.json` (layers give the left-to-right position; circles for nodes, lines for pipes with capacity and cost labels). Dropdown for algorithm, a Run button and a Compare button. Show max flow, total cost, and a per-pipe table (flow, capacity, utilisation %). Draw saturated pipes thicker. Compare shows max-flow routing and min-cost routing side by side with the cost of each.
- Section "ML Model": metrics table from `/api/ml/results` with the best model marked; the three PNGs in a grid with a one-line caption each; a forecast form (date, temperature, rainfall, holiday) with a Predict button and a table of predicted demand per ward, shown in ML (megalitres) with 2 decimals.

Test every endpoint, load the page, and fix errors.

## Task 4 (optional, only if everything above works): burst reroute

Add a "fail" option to the CLI and the web page: choose a pipe, set its capacity to 0, re-run, and show before/after delivered flow, unmet demand per ward, extra cost, and which pipes' flows changed. Add a ranking of the 10 most critical pipes (run the failure for every pipe, sort by unmet demand). Tests: failing a pipe never increases delivered flow; failing an unused pipe changes nothing. Note in the UI that the model ignores pressure and hydraulics.

## Done means

- Tests pass, the Pune network runs with all four algorithms, `data.csv` and `results.csv` exist, the three PNGs exist, the web page loads, every button works, and `ml/DATA_NOTE.md` exists.
- Report any step that was skipped or failed.
