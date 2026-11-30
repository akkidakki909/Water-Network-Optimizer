import os
import numpy as np
import pandas as pd

np.random.seed(42)

wards = {
    'Aundh': 210000,
    'Kothrud': 280000,
    'Shivajinagar': 250000,
    'Hadapsar': 320000,
    'Bibwewadi': 230000,
    'Dhankawadi': 240000,
    'Warje': 190000,
    'Kasba Peth': 170000,
    'Sinhagad Road': 260000,
    'Viman Nagar': 220000
}

# weekend bump differs by ward (residential wards rise more)
wh_ward = dict(zip(wards.keys(), [0.03, 0.10, 0.06, 0.09, 0.08, 0.07, 0.10, 0.02, 0.09, 0.03]))

dates = pd.date_range('2024-01-01', '2025-12-31')

holidays = set(pd.to_datetime([
    '2024-01-26', '2024-03-08', '2024-03-25', '2024-04-11', '2024-05-01',
    '2024-08-15', '2024-09-07', '2024-10-02', '2024-10-12', '2024-11-01',
    '2024-12-25', '2025-01-26', '2025-03-14', '2025-03-31', '2025-05-01',
    '2025-08-15', '2025-08-27', '2025-10-02', '2025-10-20', '2025-12-25'
]))

rows = []

for d in dates:
    m = d.month
    wknd = 1 if d.weekday() >= 5 else 0
    hldy = 1 if d in holidays else 0

    # seasonal temperature and rainfall for Pune
    if m in [3, 4, 5]:
        base_t = 35.0
        rain = np.random.choice([0.0, 2.0], p=[0.95, 0.05])
    elif m in [6, 7, 8, 9]:
        base_t = 27.0
        rain = np.random.exponential(12.0) if np.random.rand() < 0.65 else 0.0
    elif m in [10]:
        base_t = 30.0
        rain = np.random.exponential(5.0) if np.random.rand() < 0.25 else 0.0
    else:
        base_t = 25.0
        rain = 0.0

    t = round(float(base_t + np.random.normal(0, 2.0)), 1)
    rain = round(float(rain), 1)

    for w, pop in wards.items():
        base = pop * 135

        # temperature adjustment: linear plus a heatwave jump above 33C
        t_adj = (t - 27.0) * 0.008 + (0.06 + 0.002 * (t - 33.0) if t > 33.0 else 0.0)

        # weekend / holiday bump (people stay home)
        wh_adj = wh_ward[w] if (wknd or hldy) else 0.0

        # rainy day drop (reduced outdoor/gardening use)
        rain_adj = -0.05 * min(rain, 20.0) / 20.0 - (0.03 if rain > 2.0 else 0.0)

        # about 4% random noise
        noise = np.random.normal(0, 0.04)

        adj = 1.0 + t_adj + wh_adj + rain_adj + noise
        demand = int(base * adj)

        rows.append({
            'date': d.strftime('%Y-%m-%d'),
            'ward': w,
            'population': pop,
            'temp': t,
            'rainfall': rain,
            'is_weekend': wknd,
            'is_holiday': hldy,
            'month': m,
            'demand_litres': demand
        })

df = pd.DataFrame(rows)
out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data.csv')
df.to_csv(out_path, index=False)
print(f"Generated {len(df)} records, saved to {out_path}")
