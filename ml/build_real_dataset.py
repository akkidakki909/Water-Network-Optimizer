import os, sys, json, argparse
import numpy as np
import pandas as pd
import urllib.request, urllib.parse

ap = argparse.ArgumentParser()
ap.add_argument('--pop-col', default=None)
ap.add_argument('--name-col', default=None)
ap.add_argument('--wards', type=int, default=10)
ap.add_argument('--lat', type=float, default=18.52)
ap.add_argument('--lon', type=float, default=73.86)
ap.add_argument('--city-demand-mld', type=float, default=None)
ap.add_argument('--group-col', default=None)
ap.add_argument('--assumed-wards', action='store_true')
ap.add_argument('--scale', type=float, default=1.0)
ap.add_argument('--start', default='2023-01-01')
ap.add_argument('--end', default='2025-12-31')
a = ap.parse_args()

os.makedirs('data_real', exist_ok=True)
CEN = 'data_real/ward_census.csv'
WEA = 'data_real/weather.csv'

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8')

if a.assumed_wards:
    wards = pd.DataFrame({'ward': ['Aundh', 'Kothrud', 'Shivajinagar', 'Hadapsar', 'Bibwewadi', 'Dhankawadi', 'Warje', 'Kasba Peth', 'Sinhagad Road', 'Viman Nagar'],
                          'population': [210000, 280000, 250000, 320000, 230000, 240000, 190000, 170000, 260000, 220000]})
    wards['population'] = (wards['population'] * a.scale).round().astype(int)
    print('using ASSUMED ward populations (not census data)')
else:
    if not os.path.exists(CEN):
        sys.exit('Missing %s. Save the census CSV there.' % CEN)
    cen = pd.read_csv(CEN)
    print('census columns:', list(cen.columns))
    pc = a.pop_col
    if pc is None:
        cand = [c for c in cen.columns if 'pop' in c.lower()]
        tot = [c for c in cand if 'total' in c.lower() or 'person' in c.lower()]
        pick = tot or cand
        if not pick:
            sys.exit('No population column found. Use --pop-col "<name>".')
        pc = pick[0]
    nc = a.name_col
    if nc is None:
        cand = [c for c in cen.columns if 'ward' in c.lower() and 'name' in c.lower()] or [c for c in cen.columns if 'name' in c.lower()] or [c for c in cen.columns if 'ward' in c.lower()]
        nc = cand[0] if cand else None
    print('using population column:', pc, '| name column:', nc)
    cen[pc] = pd.to_numeric(cen[pc].astype(str).str.replace(',', ''), errors='coerce')
    cen = cen.dropna(subset=[pc])
    cen = cen[cen[pc] > 0]
    if a.group_col:
        cen = cen.groupby(a.group_col, as_index=False)[pc].sum()
        nc = a.group_col
    cen = cen.sort_values(pc, ascending=False).head(a.wards).copy()
    cen['ward'] = cen[nc].astype(str).str.strip() if nc else ['ward_%d' % i for i in range(len(cen))]
    cen['population'] = (cen[pc] * a.scale).round().astype(int)
    wards = cen[['ward', 'population']].drop_duplicates('ward').reset_index(drop=True)

if not os.path.exists(WEA):
    try:
        q = urllib.parse.urlencode({'latitude': a.lat, 'longitude': a.lon, 'start_date': a.start, 'end_date': a.end,
            'daily': 'temperature_2m_mean,precipitation_sum', 'timezone': 'Asia/Kolkata'})
        d = json.loads(get('https://archive-api.open-meteo.com/v1/archive?' + q))['daily']
        pd.DataFrame({'date': d['time'], 'temp': d['temperature_2m_mean'], 'rainfall': d['precipitation_sum']}).to_csv(WEA, index=False)
        print('saved', WEA)
    except Exception as e:
        sys.exit('Weather download failed (%s). Save date,temp,rainfall as %s' % (e, WEA))
w = pd.read_csv(WEA, parse_dates=['date']).dropna()

fixed = {(1, 26), (5, 1), (8, 15), (10, 2), (12, 25)}
w['is_weekend'] = (w['date'].dt.dayofweek >= 5).astype(int)
w['is_holiday'] = [1 if (d.month, d.day) in fixed else 0 for d in w['date']]
w['month'] = w['date'].dt.month

rng = np.random.default_rng(42)
wh = dict(zip(wards['ward'], rng.uniform(0.02, 0.10, len(wards))))
rows = []
for _, r in wards.iterrows():
    if a.city_demand_mld:
        base = a.city_demand_mld * 1e6 * r['population'] / wards['population'].sum()
    else:
        base = r['population'] * 135.0
    for _, x in w.iterrows():
        t = x['temp']; rain = x['rainfall']
        adj = 0.008 * (t - 27.0)
        if t > 33.0: adj += 0.06 + 0.002 * (t - 33.0)
        if x['is_weekend'] or x['is_holiday']: adj += wh[r['ward']]
        adj -= 0.05 * min(rain, 20.0) / 20.0 + (0.03 if rain > 2.0 else 0.0)
        dem = base * (1 + adj + rng.normal(0, 0.04))
        rows.append([x['date'].date(), r['ward'], r['population'], round(t, 1), round(rain, 1),
                     int(x['is_weekend']), int(x['is_holiday']), int(x['month']), round(dem, 2)])
out = pd.DataFrame(rows, columns=['date', 'ward', 'population', 'temp', 'rainfall', 'is_weekend', 'is_holiday', 'month', 'demand_litres'])
out.to_csv('data.csv', index=False)
print('saved data.csv:', len(out), 'rows,', out['ward'].nunique(), 'wards,', out['date'].min(), 'to', out['date'].max())
print(wards.to_string(index=False))
