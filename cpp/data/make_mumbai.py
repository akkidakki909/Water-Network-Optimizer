# Builds mumbai_network.json and mumbai_network.txt from the real 2011 census ward populations.
# Ward demand = population share of the BMC city-wide demand (4664 MLD). Lake supplies, plants, hubs and pipes are ILLUSTRATIVE.
import json, os
import pandas as pd
here = os.path.dirname(os.path.abspath(__file__))
cen = pd.read_csv(os.path.join(here, '..', '..', 'ml', 'data_real', 'ward_census.csv'))
pop = cen.groupby('Ward Name')['Total Population'].sum()
DEMAND = 4664
lakes = [('Bhatsa', 1800), ('Upper Vaitarna', 640), ('Middle Vaitarna', 455), ('Modak Sagar', 455), ('Tansa', 455), ('Vihar', 100), ('Tulsi', 70)]
plants = ['Panjrapur WTP', 'Pise WTP', 'Bhandup WTP']
hubs = ['Central Hub', 'South Hub', 'Western Hub', 'Eastern Hub']
groups = {'South Hub': ['A', 'B', 'C', 'D', 'E', 'F/S', 'F/N', 'G/S', 'G/N'],
          'Western Hub': ['H/E', 'H/W', 'K/E', 'K/W', 'P/S', 'P/N', 'R/S', 'R/C', 'R/N'],
          'Eastern Hub': ['L', 'M/E', 'M/W', 'N', 'S', 'T']}
nodes, ids = [], {}
def add(name, typ, layer, amt=0):
    i = len(nodes) + 1; ids[name] = i
    nodes.append({'id': i, 'name': name, 'type': typ, 'layer': layer, 'amount': amt})
for n, s in lakes: add(n, 'source', 0, s)
for n in plants: add(n, 'junction', 1)
for n in hubs: add(n, 'junction', 2)
dem = {w: round(pop[w] / pop.sum() * DEMAND) for w in pop.index}
for h, ws in groups.items():
    for w in ws: add(w, 'ward', 3, dem[w])
P = []
def pipe(a, b, cap, cost): P.append({'from': ids[a], 'to': ids[b], 'cap': cap, 'cost': cost})
for a, b, c, k in [('Bhatsa', 'Panjrapur WTP', 1900, 2), ('Upper Vaitarna', 'Pise WTP', 700, 2), ('Middle Vaitarna', 'Pise WTP', 500, 2),
                   ('Modak Sagar', 'Bhandup WTP', 500, 2), ('Tansa', 'Bhandup WTP', 500, 2), ('Vihar', 'Bhandup WTP', 120, 1), ('Tulsi', 'Bhandup WTP', 80, 1),
                   ('Panjrapur WTP', 'Western Hub', 1000, 2), ('Panjrapur WTP', 'Central Hub', 900, 3), ('Pise WTP', 'Central Hub', 800, 2),
                   ('Pise WTP', 'Western Hub', 300, 3), ('Bhandup WTP', 'Eastern Hub', 700, 2), ('Bhandup WTP', 'Central Hub', 450, 3),
                   ('Central Hub', 'South Hub', 1300, 1), ('Central Hub', 'Western Hub', 250, 2), ('Central Hub', 'Eastern Hub', 250, 2)]:
    pipe(a, b, c, k)
for h, ws in groups.items():
    for j, w in enumerate(ws): pipe(h, w, round(dem[w] * 1.2) + 5, 1 + j % 3)
json.dump({'city': 'Mumbai (BMC)', 'unit': 'MLD',
           'note': 'Ward demand = 2011 census population share of 4664 MLD. Lake supplies sum to 3975 MLD. Plants, hubs, pipes, capacities and costs are illustrative assumptions.',
           'nodes': nodes, 'pipes': P}, open(os.path.join(here, 'mumbai_network.json'), 'w'), indent=1)
src = [n for n in nodes if n['type'] == 'source']; snk = [n for n in nodes if n['type'] == 'ward']
L = ['%d %d' % (len(nodes), len(P)), str(len(src))] + ['%d %d' % (n['id'], n['amount']) for n in src] + [str(len(snk))] + ['%d %d' % (n['id'], n['amount']) for n in snk]
L += ['%d %d %d %d' % (p['from'], p['to'], p['cap'], p['cost']) for p in P]
open(os.path.join(here, 'mumbai_network.txt'), 'w').write('\n'.join(L) + '\n')
print(len(nodes), 'nodes', len(P), 'pipes; total demand', sum(dem.values()), 'supply', sum(s for _, s in lakes))
