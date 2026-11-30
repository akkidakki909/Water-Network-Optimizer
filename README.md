# Water Resource Distribution Network Optimizer

DSA course project. Models a city water network as a flow network and solves it two ways:

- **C++ flow engine (`cpp/`)**: Dinic's max flow, Edmonds-Karp (cross-check), min-cost max-flow with SPFA, and min-cost max-flow with Bellman-Ford potentials + Dijkstra. Multiple sources and sinks are handled with a super-source and super-sink.
- **Python ML (`ml/`)**: forecasts daily ward-level water demand (Linear Regression, Random Forest, Gradient Boosting). Runs separately from the C++ engine for now.

Read `ANTIGRAVITY_BRIEF.md` first if you are an AI coding assistant working on this repo.

## Folder layout

```
cpp/        C++17 flow engine, tests/, data/pune_network.txt (example network)
ml/         gen_data.py, build_real_dataset.py, train.py, requirements.txt
docs/       planning documents (ML options, IEEE paper plan, burst reroute, data sources)
```

## Run the C++ part

From inside `cpp/`:

```
g++ -std=c++17 -Wall -Wextra -o app main.cpp graph.cpp dinic.cpp edmonds_karp.cpp mcmf_spfa.cpp mcmf_dijkstra.cpp multi.cpp io.cpp
./app data/pune_network.txt maxflow
./app data/pune_network.txt mcmf --algo spfa
./app data/pune_network.txt mcmf --algo dijkstra --k 250
```

On Windows PowerShell use `.\app.exe` instead of `./app` and `-o app.exe`.

Tests (run from `cpp/`, paths are relative):

```
g++ -std=c++17 -Wall -Wextra -o test_runner tests/test_runner.cpp graph.cpp dinic.cpp edmonds_karp.cpp mcmf_spfa.cpp mcmf_dijkstra.cpp multi.cpp io.cpp
./test_runner
```

Input format: first line `N M`; then the number of sources, then one `node supply` line per source; then the number of sinks, then one `node demand` line per sink; then `M` lines `u v capacity cost`.

## Run the ML part

From inside `ml/`:

```
pip install -r requirements.txt
python build_real_dataset.py     # real ward populations + real weather, simulated demand
python train.py
```

If the downloads fail, use `python gen_data.py` instead of the first command. Both write `data.csv`, which `train.py` reads. Outputs: `results.csv`, `best_model.joblib`, `predicted_vs_actual.png`, `model_comparison.png`, `feature_importance.png`.

## Run the web dashboard

From the project root:

```
pip install -r server/requirements.txt
python server/app.py
```

Then open **http://127.0.0.1:5000**. The header chips show the real state of the C++ solver and the ML model; if the
backend is not running (or the model cannot load) a red banner explains why. Opening `web/index.html` directly or via
Live Server also works as long as `python server/app.py` is running.

## Data honesty

- Ward populations (Census 2011) and weather are real when `build_real_dataset.py` works.
- Ward demand is simulated from the CPHEEO norm of 135 litres per person per day plus weather and calendar effects. Nothing public gives real ward-level demand.
- The Pune network in `cpp/data/pune_network.txt` is illustrative: supplies, capacities and costs are assumptions, not PMC data.
- Label the dataset "semi-synthetic" in any report or slide.

## Mumbai Network Builder (web/network.html)

Open `http://localhost:5000/network.html` (or use the link in the console header). It loads the Mumbai network
(`cpp/data/mumbai_network.json`: 7 lakes, 3 treatment plants, 4 hubs, 24 BMC wards). Edit any supply, ward demand,
pipe capacity or cost and the C++ solver re-runs automatically (Dinic and min-cost max-flow). You can add nodes and
pipes, delete them, or load the ML demand forecast into the ward demands.

Data honesty: ward demand = 2011 census population share of BMC's reported city demand (4664 MLD); lake supplies sum
to the reported 3975 MLD; the lake split, plants, hubs, pipes, capacities and costs are illustrative assumptions.
Regenerate the files with `python cpp/data/make_mumbai.py`.
